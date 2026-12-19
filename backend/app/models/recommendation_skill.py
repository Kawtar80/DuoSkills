from sqlalchemy import Column, Integer, ForeignKey
from app.core.database import Base


class RecommendationSkill(Base):
    __tablename__ = "RecommendationSkill"

    recommendation_id = Column(
        Integer,
        ForeignKey("Recommendation.recommendation_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    skill_id = Column(
        Integer,
        ForeignKey("Skill.skill_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )