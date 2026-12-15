from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import CurrentUser, get_current_user, require_recommender
from app.schemas.document import AuthenticityUpdate, DocumentOut, IntegrityCheckOut
from app.services import documents

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(..., description="PDF, PNG, JPG or UTF-8 TXT"),
    document_type: str = Form(..., description="e.g. CERTIFICATE, ATTESTATION, PHOTO"),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a supporting document. The server computes its SHA-256 hash."""
    return documents.upload(db, user, file, document_type)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return documents.get_visible_document(db, user, document_id)


@router.get("/{document_id}/download", response_class=FileResponse)
def download_document(document_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    document, path = documents.file_path_for_download(db, user, document_id)
    return FileResponse(
        path,
        filename=document.file_name,
        headers={"X-Content-SHA256": document.file_hash, "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{document_id}/integrity-check", response_model=IntegrityCheckOut)
def integrity_check(document_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Recompute the file's SHA-256 and compare it with the stored hash."""
    return documents.check_integrity(db, user, document_id)


@router.patch("/{document_id}/authenticity", response_model=DocumentOut)
def set_authenticity(
    document_id: int, body: AuthenticityUpdate,
    user: CurrentUser = Depends(require_recommender), db: Session = Depends(get_db),
):
    """Recommender of a DRAFT verification using this document records its authenticity."""
    return documents.set_authenticity(db, user, document_id, body.authenticity_status)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    documents.delete_document(db, user, document_id)
