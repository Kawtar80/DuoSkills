from datetime import date
from typing import Annotated

from pydantic import StringConstraints, model_validator

from app.schemas.common import InputModel, OutputModel, ShortText

Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class _DatesMixin:
    @model_validator(mode="after")
    def _check_dates(self):
        start, end = getattr(self, "start_date", None), getattr(self, "end_date", None)
        if start and end and end < start:
            raise ValueError("end_date must be on or after start_date")
        return self


class ExperienceCreate(_DatesMixin, InputModel):
    title: ShortText
    description: Description | None = None
    start_date: date | None = None
    end_date: date | None = None


class ExperienceUpdate(_DatesMixin, InputModel):
    """Partial update: only the fields sent are changed."""

    title: ShortText | None = None
    description: Description | None = None
    start_date: date | None = None
    end_date: date | None = None


class ExperienceSkillLink(InputModel):
    skill_id: int


class ExperienceOut(OutputModel):
    experience_id: int
    student_id: int
    title: str
    description: str | None
    start_date: str | None
    end_date: str | None
    skill_ids: list[int] = []
