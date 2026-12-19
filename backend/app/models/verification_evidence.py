from sqlalchemy import (
    Column, Integer, Text, ForeignKey, ForeignKeyConstraint,
    CheckConstraint, text
)
from app.core.database import Base


class VerificationEvidence(Base):
    __tablename__ = "VerificationEvidence"

    __table_args__ = (
        CheckConstraint(
            "result IN ('PENDING', 'ACCEPTED', 'REJECTED', 'NEEDS_INFO')"
        ),

        CheckConstraint(
            "decided_at IS NULL OR julianday(decided_at) >= julianday(submitted_at)"
        ),

        CheckConstraint(
            "(result IN ('PENDING', 'NEEDS_INFO') AND decided_at IS NULL) "
            "OR (result IN ('ACCEPTED', 'REJECTED') AND decided_at IS NOT NULL)"
        ),

        CheckConstraint(
            "result <> 'REJECTED' OR length(trim(COALESCE(decision_comment, ''))) > 0"
        ),

        ForeignKeyConstraint(
            ["evidence_id", "submitted_by_student_id"],
            ["Evidence.evidence_id", "Evidence.created_by_student_id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT"
        ),
    )

    verification_id = Column(
        Integer,
        ForeignKey("Verification.verification_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    evidence_id = Column(Integer, primary_key=True)

    submitted_by_student_id = Column(Integer, nullable=False)

    result = Column(
        Text,
        nullable=False,
        server_default=text("'PENDING'")
    )

    decision_comment = Column(Text)

    submitted_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )

    decided_at = Column(Text)