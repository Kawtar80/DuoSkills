from sqlalchemy import Column, Integer, ForeignKeyConstraint
from app.core.database import Base


class VerificationEvidenceJustification(Base):
    __tablename__ = "VerificationEvidenceJustification"

    __table_args__ = (
        ForeignKeyConstraint(
            ["verification_id", "evidence_id"],
            [
                "VerificationEvidence.verification_id",
                "VerificationEvidence.evidence_id"
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT"
        ),

        ForeignKeyConstraint(
            ["verification_id", "justification_id"],
            [
                "VerificationJustification.verification_id",
                "VerificationJustification.justification_id"
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT"
        ),
    )

    verification_id = Column(Integer, primary_key=True)

    evidence_id = Column(Integer, primary_key=True)

    justification_id = Column(Integer, primary_key=True)