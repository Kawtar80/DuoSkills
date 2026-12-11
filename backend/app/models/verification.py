from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, text
from app.core.database import Base


class Verification(Base):
    __tablename__ = "Verification"

    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'COMPLETED', 'CANCELLED')"
        ),

        CheckConstraint(
            "completed_at IS NULL OR julianday(completed_at) >= julianday(created_at)"
        ),

        CheckConstraint(
            "(status = 'COMPLETED' AND completed_at IS NOT NULL) "
            "OR (status <> 'COMPLETED' AND completed_at IS NULL)"
        ),
    )

    verification_id = Column(Integer, primary_key=True)

    recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    status = Column(
        Text,
        nullable=False,
        server_default=text("'DRAFT'")
    )

    created_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )

    completed_at = Column(Text)