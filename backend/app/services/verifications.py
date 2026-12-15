"""Verification workflow: student submits evidence -> recommender decides,
justifications and authenticated documents are attached -> recommender
completes (and the server signs each accepted evidence) or someone cancels.

Life cycle:  DRAFT --complete--> COMPLETED   (immutable afterwards)
             DRAFT --cancel----> CANCELLED   (immutable afterwards)

Every state-changing function writes a VerificationHistory row in the same
transaction. Database triggers enforce the same rules as a safety net; the
checks below exist to return clear errors before reaching them.
"""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict, flush_or_conflict, utc_now_iso
from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.dependencies.auth import CurrentUser
from app.models import (
    DigitalSignature,
    Document,
    Justification,
    JustificationDocument,
    Recommender,
    Student,
    Verification,
    VerificationEvidence,
    VerificationEvidenceJustification,
    VerificationHistory,
    VerificationJustification,
)
from app.services import history, signatures
from app.services.access import (
    get_owned_evidence,
    get_visible_verification,
    verification_student_id,
)
from app.services.documents import (
    authenticated_in_verification,
    is_uploader,
    sha256_of_file,
    storage_path,
)

# --- Reading -------------------------------------------------------------------


def _links(db: Session, verification_id: int) -> list[VerificationEvidence]:
    return list(
        db.scalars(
            select(VerificationEvidence)
            .where(VerificationEvidence.verification_id == verification_id)
            .order_by(VerificationEvidence.evidence_id)
        )
    )


def to_out(db: Session, verification: Verification) -> dict:
    return {
        "verification_id": verification.verification_id,
        "recommender_id": verification.recommender_id,
        "recommender": signatures.recommender_identity(db, verification.recommender_id),
        "status": verification.status,
        "created_at": verification.created_at,
        "completed_at": verification.completed_at,
        "evidences": _links(db, verification.verification_id),
    }


def list_for_user(db: Session, user: CurrentUser, status: str | None, limit: int, offset: int):
    query = select(Verification)
    if user.is_recommender:
        query = query.where(Verification.recommender_id == user.id)
    else:
        query = query.where(
            exists()
            .where(VerificationEvidence.verification_id == Verification.verification_id)
            .where(VerificationEvidence.submitted_by_student_id == user.id)
        )
    if status:
        query = query.where(Verification.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Verification.verification_id.desc()).limit(limit).offset(offset)
    ).all()
    return items, total


def list_history(db: Session, user: CurrentUser, verification_id: int) -> list[VerificationHistory]:
    get_visible_verification(db, user, verification_id)
    return list(
        db.scalars(
            select(VerificationHistory)
            .where(VerificationHistory.verification_id == verification_id)
            .order_by(VerificationHistory.history_id)
        )
    )


def list_signatures(db: Session, user: CurrentUser, verification_id: int) -> list[dict]:
    get_visible_verification(db, user, verification_id)
    rows = db.scalars(
        select(DigitalSignature)
        .where(DigitalSignature.verification_id == verification_id)
        .order_by(DigitalSignature.signature_id)
    )
    return [signatures.to_out(db, signature) for signature in rows]


def list_justifications(db: Session, user: CurrentUser, verification_id: int) -> list[dict]:
    get_visible_verification(db, user, verification_id)
    justifications = db.scalars(
        select(Justification)
        .join(VerificationJustification, VerificationJustification.justification_id == Justification.justification_id)
        .where(VerificationJustification.verification_id == verification_id)
        .order_by(Justification.justification_id)
    )
    result = []
    for j in justifications:
        evidence_ids = db.scalars(
            select(VerificationEvidenceJustification.evidence_id)
            .where(VerificationEvidenceJustification.verification_id == verification_id)
            .where(VerificationEvidenceJustification.justification_id == j.justification_id)
            .order_by(VerificationEvidenceJustification.evidence_id)
        ).all()
        document_ids = db.scalars(
            select(JustificationDocument.document_id)
            .where(JustificationDocument.justification_id == j.justification_id)
            .order_by(JustificationDocument.document_id)
        ).all()
        result.append({
            "justification_id": j.justification_id,
            "description": j.description,
            "justification_type": j.justification_type,
            "created_at": j.created_at,
            "creator_student_id": j.creator_student_id,
            "creator_recommender_id": j.creator_recommender_id,
            "evidence_ids": list(evidence_ids),
            "document_ids": list(document_ids),
        })
    return result


# --- Guards ----------------------------------------------------------------------


def _require_draft(verification: Verification) -> None:
    if verification.status != "DRAFT":
        raise ConflictError(f"Verification is {verification.status} and can no longer change")


def _require_owner_student(db: Session, user: CurrentUser, verification: Verification) -> None:
    if not user.is_student or verification_student_id(db, verification.verification_id) != user.id:
        raise ForbiddenError("Only the student who requested this verification can do this")


def _require_assigned_recommender(user: CurrentUser, verification: Verification) -> None:
    if not user.is_recommender or verification.recommender_id != user.id:
        raise ForbiddenError("Only the recommender assigned to this verification can do this")


# --- Actions ---------------------------------------------------------------------


def create(db: Session, student: CurrentUser, recommender_id: int, evidence_ids: list[int]) -> Verification:
    """A student asks a recommender to verify one or more of their evidence.

    A verification can never exist without evidence, so the request and its
    first evidence are saved together.
    """
    if len(set(evidence_ids)) != len(evidence_ids):
        raise BadRequestError("evidence_ids contains duplicates")
    recommender = db.get(Recommender, recommender_id)
    if recommender is None or recommender.status != "ACTIVE":
        raise NotFoundError("Recommender not found")
    # Identity trust: a person cannot verify their own evidence with a second account.
    if recommender.email.lower() == db.get(Student, student.id).email.lower():
        raise ConflictError("You cannot choose yourself as recommender")
    for evidence_id in evidence_ids:
        get_owned_evidence(db, student.id, evidence_id)

    verification = Verification(recommender_id=recommender_id)
    db.add(verification)
    flush_or_conflict(db)  # obtain verification_id
    history.record(db, verification.verification_id, student, "CREATED",
                   f"Verification requested from recommender #{recommender_id}")
    for evidence_id in evidence_ids:
        db.add(VerificationEvidence(
            verification_id=verification.verification_id,
            evidence_id=evidence_id,
            submitted_by_student_id=student.id,
        ))
        history.record(db, verification.verification_id, student, "EVIDENCE_SUBMITTED",
                       f"Evidence #{evidence_id} submitted")
    commit_or_conflict(db)
    db.refresh(verification)
    return verification


def add_evidence(db: Session, student: CurrentUser, verification_id: int, evidence_id: int) -> Verification:
    verification = get_visible_verification(db, student, verification_id)
    _require_owner_student(db, student, verification)
    _require_draft(verification)
    get_owned_evidence(db, student.id, evidence_id)
    if db.get(VerificationEvidence, (verification_id, evidence_id)) is not None:
        raise ConflictError("Evidence already in this verification")
    db.add(VerificationEvidence(
        verification_id=verification_id, evidence_id=evidence_id, submitted_by_student_id=student.id
    ))
    history.record(db, verification_id, student, "EVIDENCE_SUBMITTED", f"Evidence #{evidence_id} submitted")
    commit_or_conflict(db)
    return verification


def withdraw_evidence(db: Session, student: CurrentUser, verification_id: int, evidence_id: int) -> Verification:
    """Withdraw evidence from a DRAFT verification, before any final decision.

    Refused for the last evidence (cancel the verification instead) and when
    justifications already reference it.
    """
    verification = get_visible_verification(db, student, verification_id)
    _require_owner_student(db, student, verification)
    _require_draft(verification)
    link = db.get(VerificationEvidence, (verification_id, evidence_id))
    if link is None:
        raise NotFoundError("Evidence is not in this verification")
    if link.result in ("ACCEPTED", "REJECTED"):
        raise ConflictError("A decision was already recorded for this evidence")
    if len(_links(db, verification_id)) == 1:
        raise ConflictError("A verification needs at least one evidence; cancel it instead")
    if db.scalar(select(exists()
                        .where(VerificationEvidenceJustification.verification_id == verification_id)
                        .where(VerificationEvidenceJustification.evidence_id == evidence_id))):
        raise ConflictError("Justifications reference this evidence")
    db.delete(link)
    history.record(db, verification_id, student, "OTHER", f"Evidence #{evidence_id} withdrawn")
    commit_or_conflict(db)
    return verification


def record_decision(
    db: Session, recommender: CurrentUser, verification_id: int, evidence_id: int,
    result: str, comment: str | None,
) -> Verification:
    """The assigned recommender accepts, rejects or asks for more information.

    A decision can be changed while the verification is DRAFT; every change
    is kept in the history.
    """
    verification = get_visible_verification(db, recommender, verification_id)
    _require_assigned_recommender(recommender, verification)
    _require_draft(verification)
    link = db.get(VerificationEvidence, (verification_id, evidence_id))
    if link is None:
        raise NotFoundError("Evidence is not in this verification")
    link.result = result
    link.decision_comment = comment
    link.decided_at = utc_now_iso() if result in ("ACCEPTED", "REJECTED") else None
    history.record(db, verification_id, recommender, "DECISION_RECORDED",
                   f"Evidence #{evidence_id}: {result}" + (f" - {comment}" if comment else ""))
    commit_or_conflict(db)
    return verification


def add_justification(db: Session, user: CurrentUser, verification_id: int, data: dict) -> dict:
    """Attach a justification (text + optional own documents) to a DRAFT
    verification, optionally linked to some of its evidence."""
    verification = get_visible_verification(db, user, verification_id)
    _require_draft(verification)

    evidence_ids, document_ids = data["evidence_ids"], data["document_ids"]
    if len(set(evidence_ids)) != len(evidence_ids) or len(set(document_ids)) != len(document_ids):
        raise BadRequestError("evidence_ids and document_ids must not contain duplicates")
    in_verification = {link.evidence_id for link in _links(db, verification_id)}
    unknown = [e for e in evidence_ids if e not in in_verification]
    if unknown:
        raise BadRequestError(f"Evidence not in this verification: {unknown}")
    for document_id in document_ids:
        document = db.get(Document, document_id)
        if document is None or not is_uploader(user, document):
            raise NotFoundError(f"Document #{document_id} not found among your documents")

    justification = Justification(
        description=data["description"],
        justification_type=data["justification_type"],
        creator_student_id=user.id if user.is_student else None,
        creator_recommender_id=user.id if user.is_recommender else None,
    )
    db.add(justification)
    flush_or_conflict(db)
    jid = justification.justification_id
    db.add(VerificationJustification(verification_id=verification_id, justification_id=jid))
    flush_or_conflict(db)  # the evidence link below references this row
    for evidence_id in evidence_ids:
        db.add(VerificationEvidenceJustification(
            verification_id=verification_id, evidence_id=evidence_id, justification_id=jid
        ))
    for document_id in document_ids:
        db.add(JustificationDocument(justification_id=jid, document_id=document_id))
        history.record(db, verification_id, user, "DOCUMENT_ADDED",
                       f"Document #{document_id} attached to justification #{jid}")
    history.record(db, verification_id, user, "JUSTIFICATION_ADDED",
                   f"Justification #{jid} ({data['justification_type']}) for evidence {evidence_ids}")
    commit_or_conflict(db)
    return next(j for j in list_justifications(db, user, verification_id) if j["justification_id"] == jid)


def _completion_problems(db: Session, verification: Verification) -> list[str]:
    """Same rules as the trigger `trg_verification_completion_guard`, plus:
    - a fresh SHA-256 check of every supporting document;
    - (audit fix M1) the document must have been authenticated by THIS
      verification's recommender inside THIS verification, not merely carry
      AUTHENTIC from another verification."""
    verification_id = verification.verification_id
    links = _links(db, verification_id)
    if not links:
        return ["A verification requires at least one evidence"]
    problems = []
    for link in links:
        if link.result not in ("ACCEPTED", "REJECTED"):
            problems.append(f"Evidence #{link.evidence_id} has no final decision")
            continue
        documents = db.scalars(
            select(Document)
            .join(JustificationDocument, JustificationDocument.document_id == Document.document_id)
            .join(VerificationEvidenceJustification,
                  VerificationEvidenceJustification.justification_id == JustificationDocument.justification_id)
            .where(VerificationEvidenceJustification.verification_id == verification_id)
            .where(VerificationEvidenceJustification.evidence_id == link.evidence_id)
            .where(Document.integrity_status == "VALID")
            .where(Document.authenticity_status == "AUTHENTIC")
        ).all()
        usable = [
            d for d in documents
            if authenticated_in_verification(db, verification, d.document_id)
            and sha256_of_file(storage_path(d)) == d.file_hash
        ]
        if not usable:
            problems.append(
                f"Evidence #{link.evidence_id} needs a justification with an intact document "
                "authenticated by this verification's recommender"
            )
    return problems


def complete(db: Session, recommender: CurrentUser, verification_id: int) -> Verification:
    """Close the verification and sign every ACCEPTED evidence.

    Status change, history entry and signatures are one transaction: either
    everything is saved or nothing is.
    """
    verification = get_visible_verification(db, recommender, verification_id)
    _require_assigned_recommender(recommender, verification)
    _require_draft(verification)
    problems = _completion_problems(db, verification)
    if problems:
        raise ConflictError("Verification cannot be completed: " + "; ".join(problems))

    verification.status = "COMPLETED"
    verification.completed_at = utc_now_iso()
    flush_or_conflict(db)  # completion trigger runs here
    history.record(db, verification_id, recommender, "COMPLETED", "Verification completed")
    for link in _links(db, verification_id):
        if link.result == "ACCEPTED":
            signatures.sign_verification_evidence(db, recommender.id, link)
    commit_or_conflict(db)
    db.refresh(verification)
    return verification


def cancel(db: Session, user: CurrentUser, verification_id: int, reason: str) -> Verification:
    """The owner student or the assigned recommender cancels a DRAFT verification."""
    verification = get_visible_verification(db, user, verification_id)
    _require_draft(verification)
    verification.status = "CANCELLED"
    history.record(db, verification_id, user, "CANCELLED", reason)
    commit_or_conflict(db)
    db.refresh(verification)
    return verification
