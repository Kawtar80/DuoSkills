"""Evidence: supporting proof attached to one of the student's experiences."""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict
from app.core.errors import BadRequestError, ConflictError
from app.models import Evidence, Verification, VerificationEvidence
from app.services.access import get_owned_evidence, get_owned_experience


def is_submitted(db: Session, evidence_id: int) -> bool:
    """Once evidence appears in any verification it is locked. The schema
    trigger `trg_evidence_immutable_after_submission` enforces the same rule
    in the database; this check only gives a clearer error message first."""
    return bool(
        db.scalar(select(exists().where(VerificationEvidence.evidence_id == evidence_id)))
    )


def verification_status(db: Session, evidence_id: int) -> str:
    """Derived status (the Evidence table has no status column):

    - VERIFIED:      ACCEPTED in at least one COMPLETED verification
    - PENDING:       in at least one DRAFT verification
    - REJECTED:      only REJECTED in completed verifications
    - NOT_SUBMITTED: never submitted (or only in cancelled verifications)
    """
    rows = db.execute(
        select(Verification.status, VerificationEvidence.result)
        .join(Verification, Verification.verification_id == VerificationEvidence.verification_id)
        .where(VerificationEvidence.evidence_id == evidence_id)
    ).all()
    if any(status == "COMPLETED" and result == "ACCEPTED" for status, result in rows):
        return "VERIFIED"
    if any(status == "DRAFT" for status, _ in rows):
        return "PENDING"
    if any(status == "COMPLETED" and result == "REJECTED" for status, result in rows):
        return "REJECTED"
    return "NOT_SUBMITTED"


def to_out(db: Session, evidence: Evidence) -> dict:
    return {
        "evidence_id": evidence.evidence_id,
        "experience_id": evidence.experience_id,
        "created_by_student_id": evidence.created_by_student_id,
        "evidence_type": evidence.evidence_type,
        "description": evidence.description,
        "created_at": evidence.created_at,
        "verification_status": verification_status(db, evidence.evidence_id),
        "is_locked": is_submitted(db, evidence.evidence_id),
    }


def list_for_student(db: Session, student_id: int, limit: int, offset: int, experience_id: int | None):
    query = select(Evidence).where(Evidence.created_by_student_id == student_id)
    if experience_id is not None:
        query = query.where(Evidence.experience_id == experience_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Evidence.evidence_id.desc()).limit(limit).offset(offset)).all()
    return items, total


def create(db: Session, student_id: int, experience_id: int, evidence_type: str, description: str | None) -> Evidence:
    # Ownership check: 404 if the experience is not the student's.
    # (The composite FK (experience_id, created_by_student_id) enforces it too.)
    get_owned_experience(db, student_id, experience_id)
    evidence = Evidence(
        experience_id=experience_id,
        created_by_student_id=student_id,
        evidence_type=evidence_type,
        description=description,
    )
    db.add(evidence)
    commit_or_conflict(db)
    db.refresh(evidence)
    return evidence


def update(db: Session, student_id: int, evidence_id: int, changes: dict) -> Evidence:
    evidence = get_owned_evidence(db, student_id, evidence_id)
    if is_submitted(db, evidence_id):
        raise ConflictError("Evidence cannot be modified after submission")
    if "evidence_type" in changes and changes["evidence_type"] is None:
        raise BadRequestError("evidence_type cannot be empty")
    for field, value in changes.items():
        setattr(evidence, field, value)
    commit_or_conflict(db)
    db.refresh(evidence)
    return evidence


def delete_evidence(db: Session, student_id: int, evidence_id: int) -> None:
    """Submitted evidence is never deleted: it belongs to a verification record."""
    evidence = get_owned_evidence(db, student_id, evidence_id)
    if is_submitted(db, evidence_id):
        raise ConflictError("Evidence submitted for verification cannot be deleted")
    db.delete(evidence)
    commit_or_conflict(db)
