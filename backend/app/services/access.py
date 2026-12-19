"""Authorization rules: who may see or act on which record.

Central place for ownership checks, so every router applies the SAME rules.
Convention: if the caller may not even SEE a record, we raise NotFoundError
(404), so the API never confirms that another user's record exists.
"""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.dependencies.auth import CurrentUser
from app.models import (
    Evidence,
    Experience,
    Recommendation,
    Verification,
    VerificationEvidence,
)

# --- Experiences -----------------------------------------------------------


def recommender_linked_to_experience(db: Session, recommender_id: int, experience_id: int) -> bool:
    """True if the student chose this recommender to verify evidence of this
    experience (in a verification that was not cancelled).

    This is the "invitation" that allows a recommender to read the experience
    and to write a recommendation about it.
    """
    return bool(
        db.scalar(
            select(
                exists()
                .where(Verification.recommender_id == recommender_id)
                .where(Verification.status != "CANCELLED")
                .where(VerificationEvidence.verification_id == Verification.verification_id)
                .where(Evidence.evidence_id == VerificationEvidence.evidence_id)
                .where(Evidence.experience_id == experience_id)
            )
        )
    )


def get_owned_experience(db: Session, student_id: int, experience_id: int) -> Experience:
    experience = db.get(Experience, experience_id)
    if experience is None or experience.student_id != student_id:
        raise NotFoundError("Experience not found")
    return experience


def get_visible_experience(db: Session, user: CurrentUser, experience_id: int) -> Experience:
    experience = db.get(Experience, experience_id)
    if experience is None:
        raise NotFoundError("Experience not found")
    if user.is_student and experience.student_id == user.id:
        return experience
    if user.is_recommender:
        wrote_recommendation = db.scalar(
            select(
                exists()
                .where(Recommendation.experience_id == experience_id)
                .where(Recommendation.recommender_id == user.id)
            )
        )
        if wrote_recommendation or recommender_linked_to_experience(db, user.id, experience_id):
            return experience
    raise NotFoundError("Experience not found")


# --- Evidence ----------------------------------------------------------------


def get_owned_evidence(db: Session, student_id: int, evidence_id: int) -> Evidence:
    evidence = db.get(Evidence, evidence_id)
    if evidence is None or evidence.created_by_student_id != student_id:
        raise NotFoundError("Evidence not found")
    return evidence


def get_visible_evidence(db: Session, user: CurrentUser, evidence_id: int) -> Evidence:
    """Owner student, or a recommender asked to verify this evidence."""
    evidence = db.get(Evidence, evidence_id)
    if evidence is None:
        raise NotFoundError("Evidence not found")
    if user.is_student and evidence.created_by_student_id == user.id:
        return evidence
    if user.is_recommender and db.scalar(
        select(
            exists()
            .where(VerificationEvidence.evidence_id == evidence_id)
            .where(Verification.verification_id == VerificationEvidence.verification_id)
            .where(Verification.recommender_id == user.id)
        )
    ):
        return evidence
    raise NotFoundError("Evidence not found")


# --- Verifications -------------------------------------------------------------


def verification_student_id(db: Session, verification_id: int) -> int | None:
    """The student who owns a verification = the submitter of its evidence.

    The Verification table has no student column; our service guarantees
    that every evidence in one verification comes from the same student
    and that a verification always has at least one evidence.
    """
    return db.scalar(
        select(VerificationEvidence.submitted_by_student_id)
        .where(VerificationEvidence.verification_id == verification_id)
        .limit(1)
    )


def get_visible_verification(db: Session, user: CurrentUser, verification_id: int) -> Verification:
    verification = db.get(Verification, verification_id)
    if verification is None:
        raise NotFoundError("Verification not found")
    if user.is_recommender and verification.recommender_id == user.id:
        return verification
    if user.is_student and verification_student_id(db, verification_id) == user.id:
        return verification
    raise NotFoundError("Verification not found")
