from sqlalchemy import Column, Integer, ForeignKey
from app.core.database import Base


class JustificationDocument(Base):
    __tablename__ = "JustificationDocument"

    justification_id = Column(
        Integer,
        ForeignKey("Justification.justification_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    document_id = Column(
        Integer,
        ForeignKey("Document.document_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )