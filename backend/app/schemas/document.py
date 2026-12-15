from app.schemas.common import AuthenticityStatus, InputModel, OutputModel


class DocumentOut(OutputModel):
    """file_path is deliberately NOT exposed (internal storage location)."""

    document_id: int
    document_type: str
    file_name: str
    file_hash: str
    integrity_status: str
    authenticity_status: str
    uploaded_at: str
    uploaded_by_student_id: int | None
    uploaded_by_recommender_id: int | None


class AuthenticityUpdate(InputModel):
    authenticity_status: AuthenticityStatus


class IntegrityCheckOut(OutputModel):
    document_id: int
    stored_hash: str
    computed_hash: str | None
    file_present: bool
    matches: bool
    integrity_status: str
