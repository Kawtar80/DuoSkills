from typing import Annotated, Literal

from pydantic import StringConstraints

from app.schemas.common import EvidenceType, InputModel, OutputModel

Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]

# Derived, not stored: see crud/evidences.py::verification_status
EvidenceVerificationStatus = Literal["NOT_SUBMITTED", "PENDING", "VERIFIED", "REJECTED"]


class EvidenceCreate(InputModel):
    experience_id: int
    evidence_type: EvidenceType
    description: Description | None = None


class EvidenceUpdate(InputModel):
    evidence_type: EvidenceType | None = None
    description: Description | None = None


class EvidenceOut(OutputModel):
    evidence_id: int
    experience_id: int
    created_by_student_id: int
    evidence_type: str
    description: str | None
    created_at: str
    verification_status: EvidenceVerificationStatus
    is_locked: bool  # True once submitted to a verification: no more edits
