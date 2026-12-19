from sqlalchemy import (
    Column, Integer, Text, ForeignKey, ForeignKeyConstraint,
    CheckConstraint, text
)
from app.core.database import Base


class DigitalSignature(Base):
    __tablename__ = "DigitalSignature"

    __table_args__ = (
        CheckConstraint("length(trim(algorithm)) > 0"),
        CheckConstraint("length(signature_value) > 0"),
        CheckConstraint("length(signed_content_hash) > 0"),

        CheckConstraint(
            "verification_status IN ('PENDING', 'VALID', 'INVALID')"
        ),

        CheckConstraint(
            "(recommendation_id IS NOT NULL AND verification_id IS NULL AND evidence_id IS NULL) "
            "OR "
            "(recommendation_id IS NULL AND verification_id IS NOT NULL AND evidence_id IS NOT NULL)"
        ),

        ForeignKeyConstraint(
            ["verification_id", "evidence_id"],
            [
                "VerificationEvidence.verification_id",
                "VerificationEvidence.evidence_id"
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT"
        ),
    )

    signature_id = Column(Integer, primary_key=True)

    recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    recommendation_id = Column(
        Integer,
        ForeignKey("Recommendation.recommendation_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    verification_id = Column(Integer)

    evidence_id = Column(Integer)

    algorithm = Column(Text, nullable=False)

    signature_value = Column(Text, nullable=False)

    signed_content_hash = Column(Text, nullable=False)

    signed_content_reference = Column(Text)

    certificate_reference = Column(Text)

    verification_status = Column(
        Text,
        nullable=False,
        server_default=text("'PENDING'")
    )

    signed_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )