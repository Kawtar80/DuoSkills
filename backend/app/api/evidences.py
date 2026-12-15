from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crud import evidences
from app.dependencies.auth import CurrentUser, get_current_user, require_student
from app.schemas.common import Page, pagination
from app.schemas.evidence import EvidenceCreate, EvidenceOut, EvidenceUpdate
from app.services.access import get_visible_evidence

router = APIRouter(prefix="/evidences", tags=["Evidence"])


@router.get("", response_model=Page[EvidenceOut])
def list_my_evidence(
    experience_id: int | None = None,
    page: tuple[int, int] = Depends(pagination),
    user: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    limit, offset = page
    items, total = evidences.list_for_student(db, user.id, limit, offset, experience_id)
    return {"items": [evidences.to_out(db, e) for e in items], "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def create_evidence(body: EvidenceCreate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    evidence = evidences.create(db, user.id, body.experience_id, body.evidence_type, body.description)
    return evidences.to_out(db, evidence)


@router.get("/{evidence_id}", response_model=EvidenceOut)
def get_evidence(evidence_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return evidences.to_out(db, get_visible_evidence(db, user, evidence_id))


@router.patch("/{evidence_id}", response_model=EvidenceOut)
def update_evidence(evidence_id: int, body: EvidenceUpdate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    """Refused (409) once the evidence was submitted for verification."""
    evidence = evidences.update(db, user.id, evidence_id, body.model_dump(exclude_unset=True))
    return evidences.to_out(db, evidence)


@router.delete("/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(evidence_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    """Refused (409) once the evidence was submitted for verification."""
    evidences.delete_evidence(db, user.id, evidence_id)
