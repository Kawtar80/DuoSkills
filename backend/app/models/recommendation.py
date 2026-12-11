from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, text
from app.core.database import Base


class Recommendation(Base):
    __tablename__ = "Recommendation"

    __table_args__ = (
        CheckConstraint("length(trim(content)) > 0"),

        CheckConstraint(
            "status IN ('DRAFT', 'FINALIZED')"
        ),
    )

    recommendation_id = Column(Integer, primary_key=True)

    recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    experience_id = Column(
        Integer,
        ForeignKey("Experience.experience_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    content = Column(Text, nullable=False)

    created_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )

    status = Column(
        Text,
        nullable=False,
        server_default=text("'DRAFT'")
    )