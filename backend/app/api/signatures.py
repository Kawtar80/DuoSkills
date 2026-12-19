from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import CurrentUser, get_current_user
from app.schemas.signature import SignatureCheckOut, SignatureOut
from app.services import signatures

router = APIRouter(prefix="/signatures", tags=["Signatures"])


@router.get("/{signature_id}", response_model=SignatureOut)
def get_signature(signature_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return signatures.to_out(db, signatures.get_visible_signature(db, user, signature_id))


@router.get("/{signature_id}/verify", response_model=SignatureCheckOut)
def verify_signature(signature_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Recompute the signed content and re-hash the signed files, then check the signature.

    Note: a valid signature does NOT prove the real-world identity of the signer.
    """
    signature = signatures.get_visible_signature(db, user, signature_id)
    return signatures.check_signature(db, signature)
