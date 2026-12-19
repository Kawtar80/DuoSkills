"""Uploaded documents: storage, integrity (SHA-256) and authenticity.

Trust model:
- Integrity ("has the file been modified?"): the SERVER computes the SHA-256
  of the uploaded bytes; the client never supplies the hash. The hash can be
  recomputed at any time (integrity check) and is re-checked before a
  verification is completed.
- Authenticity ("is this a genuine document?"): decided by a human, the
  recommender responsible for a DRAFT verification that uses the document.
"""

import hashlib
import re
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import commit_or_conflict
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.dependencies.auth import CurrentUser
from app.models import (
    Document,
    Experience,
    JustificationDocument,
    Recommendation,
    RecommendationDocument,
    Verification,
    VerificationHistory,
    VerificationJustification,
)
from app.services import history
from app.services.access import verification_student_id

# Accepted extensions and the "magic bytes" their content must start with.
# Checking the content (not only the name) stops e.g. an .exe renamed .pdf.
_ALLOWED_TYPES = {
    ".pdf": [b"%PDF-"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".txt": None,  # checked as valid UTF-8 text instead
}
_CHUNK = 64 * 1024


class PayloadTooLargeError(BadRequestError):
    status_code = 413


def _safe_file_name(raw: str | None) -> str:
    name = Path(raw or "document").name  # drop any directory part
    name = re.sub(r"[^\w.\- ]", "_", name).strip() or "document"
    return name[:200]


def storage_path(document: Document) -> Path:
    """Absolute path of a stored file, refusing anything outside storage."""
    base = settings.document_storage_dir.resolve()
    path = (base / document.file_path).resolve()
    if base not in path.parents:
        raise ConflictError("Invalid document storage path")
    return path


def sha256_of_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def upload(db: Session, user: CurrentUser, file: UploadFile, document_type: str) -> Document:
    document_type = document_type.strip()
    if not document_type or len(document_type) > 50:
        raise BadRequestError("document_type must be 1 to 50 characters")
    file_name = _safe_file_name(file.filename)
    extension = Path(file_name).suffix.lower()
    if extension not in _ALLOWED_TYPES:
        raise BadRequestError(f"Allowed file types: {', '.join(sorted(_ALLOWED_TYPES))}")

    # Read with a size limit (never load an unbounded upload in memory).
    content = bytearray()
    while chunk := file.file.read(_CHUNK):
        content.extend(chunk)
        if len(content) > settings.max_upload_size_bytes:
            raise PayloadTooLargeError("File is too large")
    if not content:
        raise BadRequestError("File is empty")

    signatures = _ALLOWED_TYPES[extension]
    if signatures is None:
        try:
            bytes(content).decode("utf-8")
        except UnicodeDecodeError:
            raise BadRequestError("Text files must be UTF-8") from None
    elif not any(content.startswith(sig) for sig in signatures):
        raise BadRequestError("File content does not match its extension")

    storage_dir = settings.document_storage_dir
    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{extension}"  # never reuse the client's name on disk
    stored_path = storage_dir / stored_name
    stored_path.write_bytes(content)

    document = Document(
        document_type=document_type,
        file_name=file_name,
        file_path=stored_name,
        file_hash=hashlib.sha256(content).hexdigest(),
        integrity_status="VALID",  # hash computed by the server from the bytes it stored
        authenticity_status="PENDING",  # a human (recommender) must review it
        uploaded_by_student_id=user.id if user.is_student else None,
        uploaded_by_recommender_id=user.id if user.is_recommender else None,
    )
    db.add(document)
    try:
        commit_or_conflict(db)
    except Exception:
        stored_path.unlink(missing_ok=True)  # no orphan file if the insert fails
        raise
    db.refresh(document)
    return document


def is_uploader(user: CurrentUser, document: Document) -> bool:
    if user.is_student:
        return document.uploaded_by_student_id == user.id
    return document.uploaded_by_recommender_id == user.id


def _verifications_using(db: Session, document_id: int) -> list[Verification]:
    return list(
        db.scalars(
            select(Verification)
            .join(VerificationJustification, VerificationJustification.verification_id == Verification.verification_id)
            .join(JustificationDocument, JustificationDocument.justification_id == VerificationJustification.justification_id)
            .where(JustificationDocument.document_id == document_id)
            .distinct()
        )
    )


def get_visible_document(db: Session, user: CurrentUser, document_id: int) -> Document:
    """Uploader; participants of a verification using it; the author of a
    recommendation using it, or the student once that recommendation is final."""
    document = db.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found")
    if is_uploader(user, document):
        return document
    for verification in _verifications_using(db, document_id):
        if user.is_recommender and verification.recommender_id == user.id:
            return document
        if user.is_student and verification_student_id(db, verification.verification_id) == user.id:
            return document
    recommendations = db.scalars(
        select(Recommendation)
        .join(RecommendationDocument, RecommendationDocument.recommendation_id == Recommendation.recommendation_id)
        .where(RecommendationDocument.document_id == document_id)
    )
    for rec in recommendations:
        if user.is_recommender and rec.recommender_id == user.id:
            return document
        if user.is_student and rec.status == "FINALIZED":
            if db.get(Experience, rec.experience_id).student_id == user.id:
                return document
    raise NotFoundError("Document not found")


def file_path_for_download(db: Session, user: CurrentUser, document_id: int) -> tuple[Document, Path]:
    document = get_visible_document(db, user, document_id)
    path = storage_path(document)
    if not path.is_file():
        raise NotFoundError("Document file is missing from storage")
    return document, path


def check_integrity(db: Session, user: CurrentUser, document_id: int) -> dict:
    """Recompute the file hash and compare it with the stored one.

    If the file changed and the document is still editable, it is marked
    INVALID. A document frozen by a completed verification keeps its row
    (the trigger forbids updates), but the mismatch is still reported.
    """
    document = get_visible_document(db, user, document_id)
    computed = sha256_of_file(storage_path(document))
    matches = computed == document.file_hash
    if not matches and document.integrity_status != "INVALID":
        document.integrity_status = "INVALID"
        try:
            commit_or_conflict(db)
        except ConflictError:
            pass  # frozen record: the response still reports matches=False
        db.refresh(document)
    return {
        "document_id": document.document_id,
        "stored_hash": document.file_hash,
        "computed_hash": computed,
        "file_present": computed is not None,
        "matches": matches,
        "integrity_status": "INVALID" if not matches else document.integrity_status,
    }


def set_authenticity(db: Session, recommender: CurrentUser, document_id: int, status: str) -> Document:
    """Record the recommender's authenticity decision on a document.

    Allowed only for the recommender of a DRAFT verification that uses the
    document. Marking AUTHENTIC first re-checks file integrity.
    """
    document = db.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found")
    drafts = [
        v for v in _verifications_using(db, document_id)
        if v.recommender_id == recommender.id and v.status == "DRAFT"
    ]
    if not drafts:
        if any(v.recommender_id == recommender.id for v in _verifications_using(db, document_id)):
            raise ConflictError("The verification using this document is closed")
        raise NotFoundError("Document not found")

    if status == "AUTHENTIC":
        computed = sha256_of_file(storage_path(document))
        if computed != document.file_hash or document.integrity_status != "VALID":
            document.integrity_status = "INVALID"
            commit_or_conflict(db)
            raise ConflictError("Document integrity check failed: it cannot be authenticated")

    old_status = document.authenticity_status
    if status != old_status:
        # Only write the row when the value changes. Confirming an existing
        # status is a history-only action, which also works for a document
        # frozen by another completed verification (the trigger forbids any
        # UPDATE of such a document).
        document.authenticity_status = status
    for verification in drafts:
        history.record(
            db,
            verification.verification_id,
            recommender,
            "STATUS_CHANGED",
            authenticity_event_description(document_id, old_status, status),
        )
    commit_or_conflict(db)
    db.refresh(document)
    return document


# --- Per-verification authenticity (audit fix M1) ------------------------------
#
# Document.authenticity_status is global: a document marked AUTHENTIC in one
# verification would otherwise count in every other one. The schema has no
# per-verification authenticity column (and must not be changed), so the
# per-verification decision is read from the append-only history, written in
# one exact format by authenticity_event_description() below.


def _authenticity_prefix(document_id: int) -> str:
    # The ":" after the id keeps "#1" from matching "#12".
    return f"Document #{document_id} authenticity:"


def authenticity_event_description(document_id: int, old_status: str, new_status: str) -> str:
    return f"{_authenticity_prefix(document_id)} {old_status} -> {new_status}"


def authenticated_in_verification(db: Session, verification: Verification, document_id: int) -> bool:
    """True if THIS verification's recommender, inside THIS verification,
    last recorded the document as AUTHENTIC.

    Only STATUS_CHANGED events whose actor is the assigned recommender are
    considered; those are written exclusively by set_authenticity().
    """
    prefix = _authenticity_prefix(document_id)
    descriptions = db.scalars(
        select(VerificationHistory.description)
        .where(VerificationHistory.verification_id == verification.verification_id)
        .where(VerificationHistory.event_type == "STATUS_CHANGED")
        .where(VerificationHistory.actor_recommender_id == verification.recommender_id)
        .order_by(VerificationHistory.history_id)
    )
    latest = None
    for description in descriptions:
        if description and description.startswith(prefix):
            latest = description
    return latest is not None and latest.endswith("-> AUTHENTIC")


def delete_document(db: Session, user: CurrentUser, document_id: int) -> None:
    """Only the uploader, and only while no justification or recommendation uses it."""
    document = db.get(Document, document_id)
    if document is None or not is_uploader(user, document):
        raise NotFoundError("Document not found")
    used = db.scalar(select(exists().where(JustificationDocument.document_id == document_id))) or db.scalar(
        select(exists().where(RecommendationDocument.document_id == document_id))
    )
    if used:
        raise ConflictError("Document is used by a justification or a recommendation")
    path = storage_path(document)
    db.delete(document)
    commit_or_conflict(db)
    path.unlink(missing_ok=True)  # delete the file only after the DB commit succeeded
