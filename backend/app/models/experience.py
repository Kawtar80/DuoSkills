from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, UniqueConstraint
from app.core.database import Base


class Experience(Base):

    __tablename__ = "Experience"

    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0"),
        CheckConstraint("start_date IS NULL OR date(start_date) IS NOT NULL"),
        CheckConstraint("end_date IS NULL OR date(end_date) IS NOT NULL"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR date(end_date) >= date(start_date)"
        ),
        UniqueConstraint("experience_id", "student_id"),
    )

    experience_id = Column(Integer, primary_key=True)

    student_id = Column(
        Integer,
        ForeignKey("Student.student_id", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False
    )

    title = Column(Text, nullable=False)

    description = Column(Text)

    start_date = Column(Text)

    end_date = Column(Text)