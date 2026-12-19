from sqlalchemy import Column, Integer, Text, CheckConstraint
from app.core.database import Base


class Skill(Base):

    __tablename__ = "Skill"

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0"),
    )

    skill_id = Column(Integer, primary_key=True)

    name = Column(Text, nullable=False)

    description = Column(Text)

    category = Column(Text)