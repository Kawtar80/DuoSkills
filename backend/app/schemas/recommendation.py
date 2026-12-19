from pydantic import Field

from app.schemas.common import InputModel, LongText, OutputModel
from app.schemas.signature import RecommenderIdentity, SignatureOut


class RecommendationCreate(InputModel):
    experience_id: int
    content: LongText
    skill_ids: list[int] = Field(default_factory=list, max_length=30)


class RecommendationUpdate(InputModel):
    content: LongText | None = None
    skill_ids: list[int] | None = Field(default=None, max_length=30)


class RecommendationDocumentLink(InputModel):
    document_id: int


class RecommendationOut(OutputModel):
    recommendation_id: int
    recommender_id: int
    recommender: RecommenderIdentity
    experience_id: int
    content: str
    created_at: str
    status: str
    skill_ids: list[int]
    document_ids: list[int]
    signature: SignatureOut | None = None
