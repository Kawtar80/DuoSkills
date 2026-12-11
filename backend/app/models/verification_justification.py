from sqlalchemy import Column, Integer, ForeignKey
from app.core.database import Base


class VerificationJustification(Base):
    __tablename__ = "VerificationJustification"

    verification_id = Column(
        Integer,
        ForeignKey("Verification.verification_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    justification_id = Column(
        Integer,
        ForeignKey("Justification.justification_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )