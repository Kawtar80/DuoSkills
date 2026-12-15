from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import CurrentUser, get_current_user, require_recommender, require_student
from app.schemas.common import Page, pagination
from app.schemas.signature import SignatureOut
from app.schemas.verification import (
    CancelIn,
    DecisionIn,
    HistoryOut,
    JustificationCreate,
    JustificationOut,
    VerificationCreate,
    VerificationEvidenceAdd,
    VerificationOut,
)
from app.services import verifications
from app.services.access import get_visible_verification

router = APIRouter(prefix="/verifications", tags=["Verifications"])


@router.get("", response_model=Page[VerificationOut])
def list_verifications(
    status_filter: Literal["DRAFT", "COMPLETED", "CANCELLED"] | None = Query(None, alias="status"),
    page: tuple[int, int] = Depends(pagination),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Students: verifications of their evidence. Recommenders: assigned to them."""
    limit, offset = page
    items, total = verifications.list_for_user(db, user, status_filter, limit, offset)
    return {"items": [verifications.to_out(db, v) for v in items], "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=VerificationOut, status_code=status.HTTP_201_CREATED)
def request_verification(body: VerificationCreate, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    verification = verifications.create(db, user, body.recommender_id, body.evidence_ids)
    return verifications.to_out(db, verification)


@router.get("/{verification_id}", response_model=VerificationOut)
def get_verification(verification_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return verifications.to_out(db, get_visible_verification(db, user, verification_id))


@router.post("/{verification_id}/evidences", response_model=VerificationOut, status_code=status.HTTP_201_CREATED)
def add_evidence(verification_id: int, body: VerificationEvidenceAdd, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    return verifications.to_out(db, verifications.add_evidence(db, user, verification_id, body.evidence_id))


@router.delete("/{verification_id}/evidences/{evidence_id}", response_model=VerificationOut)
def withdraw_evidence(verification_id: int, evidence_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)):
    return verifications.to_out(db, verifications.withdraw_evidence(db, user, verification_id, evidence_id))


@router.post("/{verification_id}/evidences/{evidence_id}/decision", response_model=VerificationOut)
def record_decision(
    verification_id: int, evidence_id: int, body: DecisionIn,
    user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db),
):
    verification = verifications.record_decision(
        db, user, verification_id, evidence_id, body.result, body.decision_comment
    )
    return verifications.to_out(db, verification)


@router.get("/{verification_id}/justifications", response_model=list[JustificationOut])
def list_justifications(verification_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return verifications.list_justifications(db, user, verification_id)


@router.post("/{verification_id}/justifications", response_model=JustificationOut, status_code=status.HTTP_201_CREATED)
def add_justification(verification_id: int, body: JustificationCreate, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Student owner or assigned recommender; documents must be your own uploads."""
    return verifications.add_justification(db, user, verification_id, body.model_dump())


@router.post("/{verification_id}/complete", response_model=VerificationOut)
def complete_verification(verification_id: int, user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db)):
    """Close the verification; each ACCEPTED evidence gets a digital signature."""
    return verifications.to_out(db, verifications.complete(db, user, verification_id))


@router.post("/{verification_id}/cancel", response_model=VerificationOut)
def cancel_verification(verification_id: int, body: CancelIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return verifications.to_out(db, verifications.cancel(db, user, verification_id, body.reason))


@router.get("/{verification_id}/history", response_model=list[HistoryOut])
def get_history(verification_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Append-only audit trail (read-only: there is no endpoint to change it)."""
    return verifications.list_history(db, user, verification_id)


@router.get("/{verification_id}/signatures", response_model=list[SignatureOut])
def get_signatures(verification_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return verifications.list_signatures(db, user, verification_id)
