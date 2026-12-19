from sqlalchemy import Column, Integer, Text, CheckConstraint, text
from app.core.database import Base


class Recommender(Base):

    __tablename__ = "Recommender"

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0"),
        CheckConstraint("instr(email, '@') > 1"),
        CheckConstraint("length(password_hash) > 0"),
        CheckConstraint("status IN ('ACTIVE', 'DISABLED', 'DELETION_PENDING', 'ANONYMIZED')"),
        CheckConstraint("deleted_at IS NULL OR deletion_requested_at IS NOT NULL"),
        CheckConstraint("anonymized_at IS NULL OR deleted_at IS NOT NULL"),
        CheckConstraint("status <> 'DELETION_PENDING' OR deletion_requested_at IS NOT NULL"),
        CheckConstraint("status <> 'ANONYMIZED' OR anonymized_at IS NOT NULL"),
    )

    recommender_id = Column(Integer, primary_key=True)

    name = Column(Text, nullable=False)

    email = Column(Text(collation="NOCASE"), nullable=False, unique=True)

    password_hash = Column(Text, nullable=False)

    status = Column(Text, nullable=False, server_default=text("'ACTIVE'"))

    deletion_requested_at = Column(Text)

    deleted_at = Column(Text)

    anonymized_at = Column(Text)