from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, text
from app.core.database import Base


class VerificationHistory(Base):
    __tablename__ = "VerificationHistory"

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('CREATED', 'EVIDENCE_ADDED', 'EVIDENCE_SUBMITTED', "
            "'DECISION_RECORDED', 'JUSTIFICATION_ADDED', 'DOCUMENT_ADDED', "
            "'STATUS_CHANGED', 'COMPLETED', 'CANCELLED', 'OTHER')"
        ),

        CheckConstraint(
            "(actor_student_id IS NULL AND actor_recommender_id IS NULL) "
            "OR (actor_student_id IS NOT NULL AND actor_recommender_id IS NULL) "
            "OR (actor_student_id IS NULL AND actor_recommender_id IS NOT NULL)"
        ),
    )

    history_id = Column(Integer, primary_key=True)

    verification_id = Column(
        Integer,
        ForeignKey("Verification.verification_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    actor_student_id = Column(
        Integer,
        ForeignKey("Student.student_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    actor_recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    event_type = Column(Text, nullable=False)

    description = Column(Text)

    created_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )