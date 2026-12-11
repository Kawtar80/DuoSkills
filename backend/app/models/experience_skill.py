from sqlalchemy import Column, Integer, ForeignKey
from app.core.database import Base


class ExperienceSkill(Base):
    __tablename__ = "ExperienceSkill"

    experience_id = Column(
        Integer,
        ForeignKey("Experience.experience_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    skill_id = Column(
        Integer,
        ForeignKey("Skill.skill_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )