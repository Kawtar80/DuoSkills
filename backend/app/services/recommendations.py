"""Recommendations written by a recommender about a student's experience.

Rules:
- A recommender may only recommend an experience they were invited to
  verify (see access.recommender_linked_to_experience). This blocks
  unsolicited recommendations on arbitrary students.
- Endorsed skills must be skills the experience claims (consistency).
- DRAFT: editable and deletable by its author, invisible to the student.
- FINALIZED: requires >= 1 skill, is signed by the server, is immutable and
  can never be deleted (also enforced by database triggers).
"""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict, flush_or_conflict
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.dependencies.auth import CurrentUser
from app.models import (
    DigitalSignature,
    Document,
    Experience,
    ExperienceSkill,
    Recommendation,
    RecommendationDocument,
    RecommendationSkill,
)
from app.services import signatures
from app.services.access import recommender_linked_to_experience


def _skill_ids(db: Session, recommendation_id: int) -> list[int]:
    return list(db.scalars(
        select(RecommendationSkill.skill_id)
        .where(RecommendationSkill.recommendation_id == recommendation_id)
        .order_by(RecommendationSkill.skill_id)
    ))


def _document_ids(db: Session, recommendation_id: int) -> list[int]:
    return list(db.scalars(
        select(RecommendationDocument.document_id)
        .where(RecommendationDocument.recommendation_id == recommendation_id)
        .order_by(RecommendationDocument.document_id)
    ))


def get_signature(db: Session, recommendation_id: int) -> DigitalSignature | None:
    return db.scalar(select(DigitalSignature).where(DigitalSignature.recommendation_id == recommendation_id))


def _signature_out(db: Session, recommendation_id: int) -> dict | None:
    signature = get_signature(db, recommendation_id)
    return signatures.to_out(db, signature) if signature else None


def to_out(db: Session, rec: Recommendation) -> dict:
    return {
        "recommendation_id": rec.recommendation_id,
        "recommender_id": rec.recommender_id,
        "recommender": signatures.recommender_identity(db, rec.recommender_id),
        "experience_id": rec.experience_id,
        "content": rec.content,
        "created_at": rec.created_at,
        "status": rec.status,
        "skill_ids": _skill_ids(db, rec.recommendation_id),
        "document_ids": _document_ids(db, rec.recommendation_id),
        "signature": _signature_out(db, rec.recommendation_id),
    }


def get_visible_recommendation(db: Session, user: CurrentUser, recommendation_id: int) -> Recommendation:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise NotFoundError("Recommendation not found")
    if user.is_recommender and rec.recommender_id == user.id:
        return rec
    if user.is_student and rec.status == "FINALIZED":
        if db.get(Experience, rec.experience_id).student_id == user.id:
            return rec
    raise NotFoundError("Recommendation not found")


def _get_own_draft(db: Session, recommender: CurrentUser, recommendation_id: int) -> Recommendation:
    rec = get_visible_recommendation(db, recommender, recommendation_id)
    if rec.recommender_id != recommender.id:
        raise NotFoundError("Recommendation not found")
    if rec.status != "DRAFT":
        raise ConflictError("A finalized recommendation is immutable")
    return rec


def _check_skills(db: Session, experience_id: int, skill_ids: list[int]) -> None:
    if len(set(skill_ids)) != len(skill_ids):
        raise BadRequestError("skill_ids contains duplicates")
    claimed = set(db.scalars(select(ExperienceSkill.skill_id).where(ExperienceSkill.experience_id == experience_id)))
    missing = [s for s in skill_ids if s not in claimed]
    if missing:
        raise ConflictError(f"Skills not linked to this experience: {missing}")


def list_for_user(db: Session, user: CurrentUser, experience_id: int | None, status: str | None, limit: int, offset: int):
    query = select(Recommendation)
    if user.is_recommender:
        query = query.where(Recommendation.recommender_id == user.id)
    else:
        query = (query.join(Experience, Experience.experience_id == Recommendation.experience_id)
                 .where(Experience.student_id == user.id)
                 .where(Recommendation.status == "FINALIZED"))
    if experience_id is not None:
        query = query.where(Recommendation.experience_id == experience_id)
    if status:
        query = query.where(Recommendation.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Recommendation.recommendation_id.desc()).limit(limit).offset(offset)).all()
    return items, total


def create(db: Session, recommender: CurrentUser, experience_id: int, content: str, skill_ids: list[int]) -> Recommendation:
    experience = db.get(Experience, experience_id)
    if experience is None or not recommender_linked_to_experience(db, recommender.id, experience_id):
        raise NotFoundError("Experience not found")
    _check_skills(db, experience_id, skill_ids)
    rec = Recommendation(recommender_id=recommender.id, experience_id=experience_id, content=content)
    db.add(rec)
    flush_or_conflict(db)
    for skill_id in skill_ids:
        db.add(RecommendationSkill(recommendation_id=rec.recommendation_id, skill_id=skill_id))
    commit_or_conflict(db)
    db.refresh(rec)
    return rec


def update(db: Session, recommender: CurrentUser, recommendation_id: int, changes: dict) -> Recommendation:
    rec = _get_own_draft(db, recommender, recommendation_id)
    if changes.get("content") is not None:
        rec.content = changes["content"]
    if changes.get("skill_ids") is not None:
        _check_skills(db, rec.experience_id, changes["skill_ids"])
        db.execute(delete(RecommendationSkill).where(RecommendationSkill.recommendation_id == recommendation_id))
        for skill_id in changes["skill_ids"]:
            db.add(RecommendationSkill(recommendation_id=recommendation_id, skill_id=skill_id))
    commit_or_conflict(db)
    db.refresh(rec)
    return rec


def attach_document(db: Session, recommender: CurrentUser, recommendation_id: int, document_id: int) -> Recommendation:
    rec = _get_own_draft(db, recommender, recommendation_id)
    document = db.get(Document, document_id)
    if document is None or document.uploaded_by_recommender_id != recommender.id:
        raise NotFoundError("Document not found among your documents")
    if db.get(RecommendationDocument, (recommendation_id, document_id)) is not None:
        raise ConflictError("Document already attached")
    db.add(RecommendationDocument(recommendation_id=recommendation_id, document_id=document_id))
    commit_or_conflict(db)
    return rec


def delete_draft(db: Session, recommender: CurrentUser, recommendation_id: int) -> None:
    _get_own_draft(db, recommender, recommendation_id)
    db.execute(delete(RecommendationSkill).where(RecommendationSkill.recommendation_id == recommendation_id))
    db.execute(delete(RecommendationDocument).where(RecommendationDocument.recommendation_id == recommendation_id))
    db.execute(delete(Recommendation).where(Recommendation.recommendation_id == recommendation_id))
    commit_or_conflict(db)


def finalize(db: Session, recommender: CurrentUser, recommendation_id: int) -> Recommendation:
    """Finalize and sign, in one transaction."""
    rec = _get_own_draft(db, recommender, recommendation_id)
    skill_ids = _skill_ids(db, recommendation_id)
    if not skill_ids:
        raise ConflictError("A recommendation requires at least one skill")
    _check_skills(db, rec.experience_id, skill_ids)  # experience may have changed since drafting
    bad_docs = db.scalars(
        select(Document.document_id)
        .join(RecommendationDocument, RecommendationDocument.document_id == Document.document_id)
        .where(RecommendationDocument.recommendation_id == recommendation_id)
        .where(Document.integrity_status != "VALID")
    ).all()
    if bad_docs:
        raise ConflictError(f"Documents failed integrity checks: {list(bad_docs)}")
    rec.status = "FINALIZED"
    flush_or_conflict(db)  # finalize trigger runs here
    signatures.sign_recommendation(db, rec)
    commit_or_conflict(db)
    db.refresh(rec)
    return rec
