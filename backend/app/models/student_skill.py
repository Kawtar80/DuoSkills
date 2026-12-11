from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint
from app.core.database import Base


class StudentSkill(Base):
    __tablename__ = "StudentSkill"

    __table_args__ = (
        CheckConstraint(
            "level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')"
        ),
    )

    student_id = Column(
        Integer,
        ForeignKey("Student.student_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    skill_id = Column(
        Integer,
        ForeignKey("Skill.skill_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=True
    )

    level = Column(Text, nullable=False)