from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crud import experiences
from app.dependencies.auth import CurrentUser, get_current_user, require_student
from app.schemas.common import Page, pagination
from app.schemas.experience import (
    ExperienceCreate,
    ExperienceOut,
    ExperienceSkillLink,
    ExperienceUpdate,
)
from app.services.access import get_visible_experience

router = APIRouter(prefix="/experiences", tags=["Experiences"])


@router.get("", response_model=Page[ExperienceOut])
def list_my_experiences(
    page: tuple[int, int] = Depends(pagination),
    user: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    limit, offset = page
    items, total = experiences.list_for_student(db, user.id, limit, offset)
    return {"items": [experiences.to_out(db, e) for e in items], "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def create_experience(body: ExperienceCreate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    return experiences.to_out(db, experiences.create(db, user.id, body.model_dump()))


@router.get("/{experience_id}", response_model=ExperienceOut)
def get_experience(experience_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Owner student, or a recommender invited to verify it."""
    return experiences.to_out(db, get_visible_experience(db, user, experience_id))


@router.patch("/{experience_id}", response_model=ExperienceOut)
def update_experience(experience_id: int, body: ExperienceUpdate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True)
    return experiences.to_out(db, experiences.update(db, user.id, experience_id, changes))


@router.delete("/{experience_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(experience_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    experiences.delete_experience(db, user.id, experience_id)


@router.post("/{experience_id}/skills", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def link_skill(experience_id: int, body: ExperienceSkillLink, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    experiences.link_skill(db, user.id, experience_id, body.skill_id)
    return experiences.to_out(db, get_visible_experience(db, user, experience_id))


@router.delete("/{experience_id}/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def unlink_skill(experience_id: int, skill_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    experiences.unlink_skill(db, user.id, experience_id, skill_id)
