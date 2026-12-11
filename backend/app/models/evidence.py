from sqlalchemy import (
    Column, Integer, Text, ForeignKey, ForeignKeyConstraint,
    CheckConstraint, UniqueConstraint, text
)
from app.core.database import Base


class Evidence(Base):
    __tablename__ = "Evidence"

    __table_args__ = (
        UniqueConstraint("evidence_id", "created_by_student_id"),

        CheckConstraint(
            "evidence_type IN ('DOCUMENTARY', 'DIGITAL_LINK', "
            "'PHYSICAL_ARTIFACT', 'THIRD_PARTY_CONFIRMATION', 'OTHER')"
        ),

        ForeignKeyConstraint(
            ["experience_id", "created_by_student_id"],
            ["Experience.experience_id", "Experience.student_id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT"
        ),
    )

    evidence_id = Column(Integer, primary_key=True)

    experience_id = Column(Integer, nullable=False)

    created_by_student_id = Column(Integer, nullable=False)

    evidence_type = Column(Text, nullable=False)

    description = Column(Text)

    created_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )