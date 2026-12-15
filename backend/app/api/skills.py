from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crud import skills
from app.dependencies.auth import CurrentUser, get_current_user, require_student
from app.schemas.common import Page, pagination
from app.schemas.skill import (
    SkillCreate,
    SkillOut,
    StudentSkillCreate,
    StudentSkillOut,
    StudentSkillUpdate,
    TrustBreakdown,
)
from app.services.trust import skill_trust

router = APIRouter(tags=["Skills"])


# --- Shared catalog --------------------------------------------------------------


@router.get("/skills", response_model=Page[SkillOut])
def list_skills(
    search: str | None = None,
    category: str | None = None,
    page: tuple[int, int] = Depends(pagination),
    _: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    limit, offset = page
    items, total = skills.list_skills(db, limit, offset, search, category)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/skills/{skill_id}", response_model=SkillOut)
def get_skill(skill_id: int, _: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return skills.get_skill(db, skill_id)


@router.post("/skills", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
def create_skill(body: SkillCreate, _: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return skills.create_skill(db, body.name, body.description, body.category)


# --- My Skills (student) ----------------------------------------------------------


def _student_skill_out(db: Session, student_id: int, link) -> dict:
    return {
        "skill": skills.get_skill(db, link.skill_id),
        "level": link.level,
        "trust": skill_trust(db, student_id, link.skill_id),
    }


@router.get("/students/me/skills", response_model=list[StudentSkillOut])
def list_my_skills(user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    return [_student_skill_out(db, user.id, link) for link in skills.list_student_skills(db, user.id)]


@router.post("/students/me/skills", response_model=StudentSkillOut, status_code=status.HTTP_201_CREATED)
def add_my_skill(body: StudentSkillCreate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    link = skills.add_student_skill(db, user.id, body.skill_id, body.level)
    return _student_skill_out(db, user.id, link)


@router.get("/students/me/skills/{skill_id}", response_model=StudentSkillOut)
def get_my_skill(skill_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    return _student_skill_out(db, user.id, skills.get_student_skill(db, user.id, skill_id))


@router.get("/students/me/skills/{skill_id}/trust", response_model=TrustBreakdown)
def get_my_skill_trust(skill_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    """Explainable confidence score for one of my skills (see README)."""
    skills.get_student_skill(db, user.id, skill_id)
    return skill_trust(db, user.id, skill_id)


@router.patch("/students/me/skills/{skill_id}", response_model=StudentSkillOut)
def update_my_skill(skill_id: int, body: StudentSkillUpdate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    link = skills.update_student_skill(db, user.id, skill_id, body.level)
    return _student_skill_out(db, user.id, link)


@router.delete("/students/me/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_my_skill(skill_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    skills.remove_student_skill(db, user.id, skill_id)
