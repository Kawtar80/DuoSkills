from app.schemas.common import OutputModel


class SignatureOut(OutputModel):
    signature_id: int
    recommender_id: int
    recommendation_id: int | None
    verification_id: int | None
    evidence_id: int | None
    algorithm: str
    signature_value: str
    signed_content_hash: str
    signed_content_reference: str | None
    certificate_reference: str | None
    verification_status: str
    signed_at: str


class SignatureCheckOut(OutputModel):
    """Result of re-computing a signature against the current database state."""

    signature_id: int
    valid: bool
    content_hash_matches: bool
    signature_matches: bool
    current_content_hash: str
    detail: str
