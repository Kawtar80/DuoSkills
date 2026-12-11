from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, text
from app.core.database import Base


class Justification(Base):
    __tablename__ = "Justification"

    __table_args__ = (
        CheckConstraint("length(trim(description)) > 0"),

        CheckConstraint(
            "justification_type IN ('EXPLANATION', 'CORROBORATION', 'CONTEXT', 'OTHER')"
        ),

        CheckConstraint(
            "(creator_student_id IS NOT NULL AND creator_recommender_id IS NULL) "
            "OR (creator_student_id IS NULL AND creator_recommender_id IS NOT NULL)"
        ),
    )

    justification_id = Column(Integer, primary_key=True)

    description = Column(Text, nullable=False)

    justification_type = Column(Text, nullable=False)

    created_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )

    creator_student_id = Column(
        Integer,
        ForeignKey("Student.student_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    creator_recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )