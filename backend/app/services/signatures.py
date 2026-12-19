"""Digital signatures for finalized recommendations and verified evidence.

How it works (see DEVELOPMENT_NOTES.md, "Digital signatures"):

1. We build a *canonical payload*: a JSON document describing exactly what
   is being vouched for (content, skills, evidence, documents and their
   SHA-256 file hashes...). Keys are sorted, so the same data always gives
   the same bytes.
2. signed_content_hash = SHA-256(payload)
3. signature_value = HMAC-SHA256(server secret, algorithm|key id|signer|hash)

To verify, we rebuild the payload from the CURRENT database state and
recompute both values. If anything that was signed has changed (even by
someone editing the SQLite file directly, bypassing the triggers), the
hash no longer matches and the signature is reported invalid.

Limitation: HMAC proves the record was signed by THIS server on behalf of
the authenticated recommender; it is not a personal cryptographic signature
(the server holds the key). Upgrade path: per-recommender Ed25519 keys.
"""

import hashlib
import hmac
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFoundError
from app.dependencies.auth import CurrentUser
from app.models import (
    DigitalSignature,
    Document,
    Evidence,
    Experience,
    ExperienceSkill,
    JustificationDocument,
    Recommendation,
    RecommendationDocument,
    RecommendationSkill,
    Recommender,
    VerificationEvidence,
    VerificationEvidenceJustification,
)

ALGORITHM = "HMAC-SHA256"


def _canonical_hash(payload: dict) -> str:
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _mac(recommender_id: int, content_hash: str, key_id: str) -> str:
    message = f"{ALGORITHM}|{key_id}|recommender:{recommender_id}|{content_hash}"
    return hmac.new(
        settings.signature_secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _experience_payload(db: Session, experience_id: int) -> dict:
    experience = db.get(Experience, experience_id)
    # Audit fix H1: the skills the experience claims are part of what is signed,
    # so adding/removing a skill afterwards (even directly in the DB) is detected.
    skill_ids = sorted(
        db.scalars(select(ExperienceSkill.skill_id).where(ExperienceSkill.experience_id == experience_id))
    )
    return {
        "experience_id": experience.experience_id,
        "student_id": experience.student_id,
        "title": experience.title,
        "description": experience.description,
        "start_date": experience.start_date,
        "end_date": experience.end_date,
        "skill_ids": skill_ids,
    }


def recommendation_payload(db: Session, recommendation: Recommendation) -> dict:
    rec_id = recommendation.recommendation_id
    skill_ids = sorted(
        db.scalars(
            select(RecommendationSkill.skill_id).where(RecommendationSkill.recommendation_id == rec_id)
        )
    )
    documents = db.execute(
        select(Document.document_id, Document.file_hash)
        .join(RecommendationDocument, RecommendationDocument.document_id == Document.document_id)
        .where(RecommendationDocument.recommendation_id == rec_id)
        .order_by(Document.document_id)
    ).all()
    return {
        "type": "recommendation",
        "recommendation_id": rec_id,
        "recommender_id": recommendation.recommender_id,
        "content": recommendation.content,
        "created_at": recommendation.created_at,
        "skill_ids": skill_ids,
        "documents": [{"document_id": d, "file_hash": h} for d, h in documents],
        "experience": _experience_payload(db, recommendation.experience_id),
    }


def verification_evidence_payload(
    db: Session, recommender_id: int, link: VerificationEvidence
) -> dict:
    evidence = db.get(Evidence, link.evidence_id)
    documents = db.execute(
        select(Document.document_id, Document.file_hash)
        .join(JustificationDocument, JustificationDocument.document_id == Document.document_id)
        .join(
            VerificationEvidenceJustification,
            VerificationEvidenceJustification.justification_id
            == JustificationDocument.justification_id,
        )
        .where(VerificationEvidenceJustification.verification_id == link.verification_id)
        .where(VerificationEvidenceJustification.evidence_id == link.evidence_id)
        .distinct()
        .order_by(Document.document_id)
    ).all()
    return {
        "type": "verification_evidence",
        "verification_id": link.verification_id,
        "recommender_id": recommender_id,
        "result": link.result,
        "decision_comment": link.decision_comment,
        "decided_at": link.decided_at,
        "evidence": {
            "evidence_id": evidence.evidence_id,
            "evidence_type": evidence.evidence_type,
            "description": evidence.description,
            "created_by_student_id": evidence.created_by_student_id,
            "created_at": evidence.created_at,
        },
        "documents": [{"document_id": d, "file_hash": h} for d, h in documents],
        "experience": _experience_payload(db, evidence.experience_id),
    }


def _new_signature(recommender_id: int, payload: dict, reference: str, **target) -> DigitalSignature:
    content_hash = _canonical_hash(payload)
    return DigitalSignature(
        recommender_id=recommender_id,
        algorithm=ALGORITHM,
        signature_value=_mac(recommender_id, content_hash, settings.signature_key_id),
        signed_content_hash=content_hash,
        signed_content_reference=reference,
        certificate_reference=settings.signature_key_id,
        # Computed by the server from the data it just validated, hence VALID.
        # The row is immutable afterwards (trigger); live checks use check_signature().
        verification_status="VALID",
        **target,
    )


def sign_recommendation(db: Session, recommendation: Recommendation) -> DigitalSignature:
    """Add (not commit) the signature of a FINALIZED recommendation."""
    signature = _new_signature(
        recommendation.recommender_id,
        recommendation_payload(db, recommendation),
        f"recommendation:{recommendation.recommendation_id}",
        recommendation_id=recommendation.recommendation_id,
    )
    db.add(signature)
    return signature


def sign_verification_evidence(
    db: Session, recommender_id: int, link: VerificationEvidence
) -> DigitalSignature:
    """Add (not commit) the signature of an ACCEPTED evidence in a COMPLETED verification."""
    signature = _new_signature(
        recommender_id,
        verification_evidence_payload(db, recommender_id, link),
        f"verification:{link.verification_id}/evidence:{link.evidence_id}",
        verification_id=link.verification_id,
        evidence_id=link.evidence_id,
    )
    db.add(signature)
    return signature


IDENTITY_DISCLAIMER = (
    "The signer is identified by the name and email of a DuoSkills recommender account. "
    "This identity is NOT verified against a real-world identity."
)


def _documents_intact(db: Session, payload: dict) -> tuple[bool, list[int]]:
    """Audit fix M2: re-hash the ACTUAL stored files of every signed document.

    Returns (all_intact, ids_of_missing_or_modified_documents). Never raises:
    a missing file, a missing row or an invalid storage path counts as "not intact".
    """
    # Local import: documents -> access -> ... must not import signatures at load time.
    from app.services.documents import sha256_of_file, storage_path

    broken = []
    for item in payload.get("documents", []):
        document = db.get(Document, item["document_id"])
        try:
            computed = sha256_of_file(storage_path(document)) if document else None
        except Exception:
            computed = None
        if computed is None or not hmac.compare_digest(computed, item["file_hash"]):
            broken.append(item["document_id"])
    return not broken, broken


def _current_payload(db: Session, signature: DigitalSignature) -> dict | None:
    """Rebuild the signed payload from current data, or None if the signed
    record no longer exists (only possible by bypassing the triggers)."""
    if signature.recommendation_id is not None:
        rec = db.get(Recommendation, signature.recommendation_id)
        return recommendation_payload(db, rec) if rec else None
    link = db.get(VerificationEvidence, (signature.verification_id, signature.evidence_id))
    return verification_evidence_payload(db, signature.recommender_id, link) if link else None


def check_signature(db: Session, signature: DigitalSignature) -> dict:
    """Recompute content hash, HMAC and file hashes from current data. Read-only.

    Fails safely: any problem gives valid=False with an explanation, never a 500.
    """
    result = {
        "signature_id": signature.signature_id,
        "valid": False,
        "content_hash_matches": False,
        "signature_matches": False,
        "files_intact": False,
        "current_content_hash": "",
        "identity_disclaimer": IDENTITY_DISCLAIMER,
    }
    try:
        payload = _current_payload(db, signature)
    except Exception:
        payload = None
    if payload is None:
        return {**result, "detail": "The signed record no longer exists or cannot be read"}

    current_hash = _canonical_hash(payload)
    hash_ok = hmac.compare_digest(current_hash, signature.signed_content_hash)
    files_ok, broken = _documents_intact(db, payload)

    if signature.algorithm != ALGORITHM or signature.certificate_reference != settings.signature_key_id:
        mac_ok, detail = False, "Signature uses an unknown algorithm or key"
    else:
        expected = _mac(signature.recommender_id, signature.signed_content_hash, signature.certificate_reference)
        mac_ok = hmac.compare_digest(expected, signature.signature_value)
        if not mac_ok:
            detail = "Signature value does not match: the signature record was forged or altered"
        elif not hash_ok:
            detail = "Signed content has changed since signing"
        elif not files_ok:
            detail = f"Signed document files are missing or modified: {broken}"
        else:
            detail = "Signature is valid: signed content and files are unchanged"
    return {
        **result,
        "valid": hash_ok and mac_ok and files_ok,
        "content_hash_matches": hash_ok,
        "signature_matches": mac_ok,
        "files_intact": files_ok,
        "current_content_hash": current_hash,
        "detail": detail,
    }


def recommender_identity(db: Session, recommender_id: int) -> dict:
    """Who vouched: shown so readers can judge the source themselves.
    `identity_verified` is always False (see IDENTITY_DISCLAIMER)."""
    recommender = db.get(Recommender, recommender_id)
    return {
        "recommender_id": recommender_id,
        "name": recommender.name,
        "email": recommender.email,
        "identity_verified": False,
    }


def to_out(db: Session, signature: DigitalSignature) -> dict:
    return {
        "signature_id": signature.signature_id,
        "recommender_id": signature.recommender_id,
        "recommendation_id": signature.recommendation_id,
        "verification_id": signature.verification_id,
        "evidence_id": signature.evidence_id,
        "algorithm": signature.algorithm,
        "signature_value": signature.signature_value,
        "signed_content_hash": signature.signed_content_hash,
        "signed_content_reference": signature.signed_content_reference,
        "certificate_reference": signature.certificate_reference,
        "verification_status": signature.verification_status,
        "signed_at": signature.signed_at,
        "signer": recommender_identity(db, signature.recommender_id),
    }


def get_visible_signature(db: Session, user: CurrentUser, signature_id: int) -> DigitalSignature:
    # Imported here to avoid a circular import (these services use signatures).
    from app.services.access import get_visible_verification
    from app.services.recommendations import get_visible_recommendation

    signature = db.get(DigitalSignature, signature_id)
    if signature is None:
        raise NotFoundError("Signature not found")
    try:
        if signature.recommendation_id is not None:
            get_visible_recommendation(db, user, signature.recommendation_id)
        else:
            get_visible_verification(db, user, signature.verification_id)
    except NotFoundError:
        raise NotFoundError("Signature not found") from None
    return signature
