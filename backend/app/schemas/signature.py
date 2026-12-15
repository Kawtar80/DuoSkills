from typing import Literal

from app.schemas.common import OutputModel


class RecommenderIdentity(OutputModel):
    """Who vouched for something, shown so the reader can judge the source.

    `identity_verified` is always False: DuoSkills does not verify that the
    account belongs to the real person or organisation it claims to be.
    """

    recommender_id: int
    name: str
    email: str
    identity_verified: Literal[False] = False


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
    signer: RecommenderIdentity


class SignatureCheckOut(OutputModel):
    """Result of re-computing a signature against the current data and files."""

    signature_id: int
    valid: bool
    content_hash_matches: bool
    signature_matches: bool
    files_intact: bool
    current_content_hash: str
    detail: str
    identity_disclaimer: str
