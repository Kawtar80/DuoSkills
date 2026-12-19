"""Shared Pydantic building blocks."""

import re
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

T = TypeVar("T")


class InputModel(BaseModel):
    """Base for request bodies.

    extra="forbid" rejects unknown fields (422). This blocks "mass assignment":
    a client cannot sneak in fields such as `status` or `student_id`.
    """

    model_config = ConfigDict(extra="forbid")


class OutputModel(BaseModel):
    """Base for responses: can be built directly from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    """Paginated list response."""

    items: list[T]
    total: int
    limit: int
    offset: int


def pagination(
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, int]:
    """Clamp pagination values (also used as a FastAPI dependency)."""
    return max(1, min(limit, 100)), max(0, offset)


# --- Reusable field types -------------------------------------------------

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Password = Annotated[str, Field(min_length=8, max_length=128)]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL_RE.match(value):
        raise ValueError("invalid email address")
    return value


Email = Annotated[str, AfterValidator(_check_email)]

Role = Literal["student", "recommender"]
SkillLevel = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED", "EXPERT"]
EvidenceType = Literal[
    "DOCUMENTARY", "DIGITAL_LINK", "PHYSICAL_ARTIFACT", "THIRD_PARTY_CONFIRMATION", "OTHER"
]
JustificationType = Literal["EXPLANATION", "CORROBORATION", "CONTEXT", "OTHER"]
DecisionResult = Literal["ACCEPTED", "REJECTED", "NEEDS_INFO"]
AuthenticityStatus = Literal["AUTHENTIC", "NOT_AUTHENTICATED", "REJECTED"]
