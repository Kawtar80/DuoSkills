"""Experiences of a student and the skills they demonstrate (ExperienceSkill)."""

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.crud.skills import get_skill
from app.models import (
    Evidence,
    Experience,
    ExperienceSkill,
    Recommendation,
    RecommendationSkill,
    VerificationEvidence,
)
from app.services.access import get_owned_experience


def skill_ids_of(db: Session, experience_id: int) -> list[int]:
    return list(
        db.scalars(
            select(ExperienceSkill.skill_id)
            .where(ExperienceSkill.experience_id == experience_id)
            .order_by(ExperienceSkill.skill_id)
        )
    )


def to_out(db: Session, experience: Experience) -> dict:
    return {
        "experience_id": experience.experience_id,
        "student_id": experience.student_id,
        "title": experience.title,
        "description": experience.description,
        "start_date": experience.start_date,
        "end_date": experience.end_date,
        "skill_ids": skill_ids_of(db, experience.experience_id),
    }


def list_for_student(db: Session, student_id: int, limit: int, offset: int):
    query = select(Experience).where(Experience.student_id == student_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Experience.experience_id.desc()).limit(limit).offset(offset)
    ).all()
    return items, total


def create(db: Session, student_id: int, data: dict) -> Experience:
    experience = Experience(
        student_id=student_id,
        title=data["title"],
        description=data.get("description"),
        start_date=data["start_date"].isoformat() if data.get("start_date") else None,
        end_date=data["end_date"].isoformat() if data.get("end_date") else None,
    )
    db.add(experience)
    commit_or_conflict(db)
    db.refresh(experience)
    return experience


def is_locked(db: Session, experience_id: int) -> bool:
    """An experience is frozen once evidence about it was submitted for
    verification, or a recommendation about it was finalized: the verifier
    and the recommender vouched for THIS description."""
    submitted = db.scalar(
        select(
            exists()
            .where(Evidence.experience_id == experience_id)
            .where(VerificationEvidence.evidence_id == Evidence.evidence_id)
        )
    )
    finalized = db.scalar(
        select(
            exists()
            .where(Recommendation.experience_id == experience_id)
            .where(Recommendation.status == "FINALIZED")
        )
    )
    return bool(submitted or finalized)


def update(db: Session, student_id: int, experience_id: int, changes: dict) -> Experience:
    experience = get_owned_experience(db, student_id, experience_id)
    if is_locked(db, experience_id):
        raise ConflictError(
            "Experience cannot be modified: it has evidence submitted for verification "
            "or a finalized recommendation"
        )
    for field in ("start_date", "end_date"):
        if field in changes and changes[field] is not None:
            changes[field] = changes[field].isoformat()
    if "title" in changes and changes["title"] is None:
        raise BadRequestError("title cannot be empty")
    for field, value in changes.items():
        setattr(experience, field, value)
    # Dates may now be inconsistent with the unchanged one: the DB CHECK decides.
    commit_or_conflict(db)
    db.refresh(experience)
    return experience


def delete_experience(db: Session, student_id: int, experience_id: int) -> None:
    """Delete an experience that has no evidence and no recommendation.

    Its skill links are removed in the same transaction.
    """
    get_owned_experience(db, student_id, experience_id)
    if db.scalar(select(exists().where(Evidence.experience_id == experience_id))):
        raise ConflictError("Delete the evidence of this experience first")
    if db.scalar(select(exists().where(Recommendation.experience_id == experience_id))):
        raise ConflictError("This experience has recommendations and cannot be deleted")
    db.execute(delete(ExperienceSkill).where(ExperienceSkill.experience_id == experience_id))
    db.execute(delete(Experience).where(Experience.experience_id == experience_id))
    commit_or_conflict(db)


def _require_unlocked_skills(db: Session, experience_id: int) -> None:
    """Audit fix H1: once an experience is locked, its skill list is frozen.

    Otherwise a student could attach a new skill to an already-verified
    experience and the verified evidence would count for that skill too.
    """
    if is_locked(db, experience_id):
        raise ConflictError(
            "Skills of this experience cannot change: it has evidence submitted for "
            "verification or a finalized recommendation. Create a new experience instead."
        )


def link_skill(db: Session, student_id: int, experience_id: int, skill_id: int) -> None:
    get_owned_experience(db, student_id, experience_id)
    _require_unlocked_skills(db, experience_id)
    get_skill(db, skill_id)
    if db.get(ExperienceSkill, (experience_id, skill_id)) is not None:
        raise ConflictError("Skill already linked to this experience")
    db.add(ExperienceSkill(experience_id=experience_id, skill_id=skill_id))
    commit_or_conflict(db)


def unlink_skill(db: Session, student_id: int, experience_id: int, skill_id: int) -> None:
    """Refused if a recommendation about this experience vouches for the skill:
    the recommendation would then endorse a skill the experience no longer claims."""
    get_owned_experience(db, student_id, experience_id)
    _require_unlocked_skills(db, experience_id)
    link = db.get(ExperienceSkill, (experience_id, skill_id))
    if link is None:
        raise NotFoundError("Skill is not linked to this experience")
    used = db.scalar(
        select(
            exists()
            .where(Recommendation.experience_id == experience_id)
            .where(RecommendationSkill.recommendation_id == Recommendation.recommendation_id)
            .where(RecommendationSkill.skill_id == skill_id)
        )
    )
    if used:
        raise ConflictError("A recommendation endorses this skill for this experience")
    db.delete(link)
    commit_or_conflict(db)
