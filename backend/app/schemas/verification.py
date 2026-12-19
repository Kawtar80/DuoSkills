from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from app.schemas.common import (
    DecisionResult,
    InputModel,
    JustificationType,
    LongText,
    OutputModel,
)
from app.schemas.signature import RecommenderIdentity

Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class VerificationCreate(InputModel):
    recommender_id: int
    evidence_ids: list[int] = Field(min_length=1, max_length=50)


class VerificationEvidenceAdd(InputModel):
    evidence_id: int


class DecisionIn(InputModel):
    result: DecisionResult
    decision_comment: Comment | None = None

    @model_validator(mode="after")
    def _rejection_needs_comment(self):
        if self.result == "REJECTED" and not self.decision_comment:
            raise ValueError("decision_comment is required when rejecting evidence")
        return self


class CancelIn(InputModel):
    reason: LongText


class JustificationCreate(InputModel):
    description: LongText
    justification_type: JustificationType
    evidence_ids: list[int] = Field(default_factory=list, max_length=50)
    document_ids: list[int] = Field(default_factory=list, max_length=20)


class VerificationEvidenceOut(OutputModel):
    evidence_id: int
    submitted_by_student_id: int
    result: str
    decision_comment: str | None
    submitted_at: str
    decided_at: str | None


class VerificationOut(OutputModel):
    verification_id: int
    recommender_id: int
    recommender: RecommenderIdentity
    status: str
    created_at: str
    completed_at: str | None
    evidences: list[VerificationEvidenceOut]


class JustificationOut(OutputModel):
    justification_id: int
    description: str
    justification_type: str
    created_at: str
    creator_student_id: int | None
    creator_recommender_id: int | None
    evidence_ids: list[int]
    document_ids: list[int]


class HistoryOut(OutputModel):
    history_id: int
    verification_id: int
    actor_student_id: int | None
    actor_recommender_id: int | None
    event_type: str
    description: str | None
    created_at: str
