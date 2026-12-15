from typing import Annotated

from pydantic import StringConstraints

from app.schemas.common import InputModel, Name, OutputModel, SkillLevel
from app.schemas.signature import RecommenderIdentity

Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class SkillCreate(InputModel):
    name: Name
    description: Description | None = None
    category: Category | None = None


class SkillOut(OutputModel):
    skill_id: int
    name: str
    description: str | None
    category: str | None


class StudentSkillCreate(InputModel):
    skill_id: int
    level: SkillLevel


class StudentSkillUpdate(InputModel):
    level: SkillLevel


class TrustBreakdown(OutputModel):
    """Every component of the confidence score, so the score is explainable."""

    verified_evidence_count: int  # informational: points come from distinct recommenders
    verifying_recommender_count: int
    verified_evidence_points: int
    endorsing_recommender_count: int
    endorsement_points: int
    self_declared_evidence_count: int
    self_declared_points: int
    pending_evidence_count: int
    rejected_evidence_count: int
    confidence_score: int
    verified_by: list[RecommenderIdentity]
    endorsed_by: list[RecommenderIdentity]
    explanation: str
    identity_disclaimer: str


class StudentSkillOut(OutputModel):
    skill: SkillOut
    level: str
    trust: TrustBreakdown
