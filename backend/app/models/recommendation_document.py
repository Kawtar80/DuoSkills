from sqlalchemy import Column, Integer, ForeignKey
from app.core.database import Base


class RecommendationDocument(Base):
    __tablename__ = "RecommendationDocument"

    recommendation_id = Column(
        Integer,
        ForeignKey("Recommendation.recommendation_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    document_id = Column(
        Integer,
        ForeignKey("Document.document_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )