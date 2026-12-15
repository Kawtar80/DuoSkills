"""Skill catalog (shared by all users) and each student's own skills ("My Skills").

The catalog has no owner column, so ordinary users may only create and read
skills. Renaming or deleting a shared skill would affect other students and
needs an admin role that does not exist yet (see DEVELOPMENT_NOTES.md).
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict
from app.core.errors import ConflictError, NotFoundError
from app.models import Skill, StudentSkill


def get_skill(db: Session, skill_id: int) -> Skill:
    skill = db.get(Skill, skill_id)
    if skill is None:
        raise NotFoundError("Skill not found")
    return skill


def list_skills(db: Session, limit: int, offset: int, search: str | None, category: str | None):
    query = select(Skill)
    if search:
        query = query.where(Skill.name.ilike(f"%{search.strip()}%"))
    if category:
        query = query.where(func.lower(Skill.category) == category.strip().lower())
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Skill.name).limit(limit).offset(offset)).all()
    return items, total


def create_skill(db: Session, name: str, description: str | None, category: str | None) -> Skill:
    """Create a catalog skill. Names are unique case-insensitively (409)
    so the catalog does not fill up with 'Python', 'python', 'PYTHON'."""
    existing = db.scalar(select(Skill).where(func.lower(Skill.name) == name.lower()))
    if existing is not None:
        raise ConflictError(f"Skill already exists with id {existing.skill_id}")
    skill = Skill(name=name, description=description, category=category)
    db.add(skill)
    commit_or_conflict(db)
    db.refresh(skill)
    return skill


# --- StudentSkill ("My Skills") --------------------------------------------


def get_student_skill(db: Session, student_id: int, skill_id: int) -> StudentSkill:
    link = db.get(StudentSkill, (student_id, skill_id))
    if link is None:
        raise NotFoundError("This skill is not in your skills")
    return link


def list_student_skills(db: Session, student_id: int) -> list[StudentSkill]:
    return db.scalars(
        select(StudentSkill)
        .where(StudentSkill.student_id == student_id)
        .order_by(StudentSkill.skill_id)
    ).all()


def add_student_skill(db: Session, student_id: int, skill_id: int, level: str) -> StudentSkill:
    get_skill(db, skill_id)  # 404 instead of a raw foreign key error
    if db.get(StudentSkill, (student_id, skill_id)) is not None:
        raise ConflictError("This skill is already in your skills")
    link = StudentSkill(student_id=student_id, skill_id=skill_id, level=level)
    db.add(link)
    commit_or_conflict(db)
    return link


def update_student_skill(db: Session, student_id: int, skill_id: int, level: str) -> StudentSkill:
    link = get_student_skill(db, student_id, skill_id)
    link.level = level
    commit_or_conflict(db)
    return link


def remove_student_skill(db: Session, student_id: int, skill_id: int) -> None:
    """Removing a self-declared skill does not touch evidence or verifications."""
    link = get_student_skill(db, student_id, skill_id)
    db.delete(link)
    commit_or_conflict(db)
