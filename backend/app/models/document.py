from sqlalchemy import Column, Integer, Text, ForeignKey, CheckConstraint, text
from app.core.database import Base


class Document(Base):
    __tablename__ = "Document"

    __table_args__ = (
        CheckConstraint("length(trim(document_type)) > 0"),
        CheckConstraint("length(trim(file_name)) > 0"),
        CheckConstraint("length(trim(file_path)) > 0"),

        CheckConstraint(
            "length(file_hash) = 64 AND file_hash NOT GLOB '*[^0-9a-f]*'"
        ),

        CheckConstraint(
            "integrity_status IN ('PENDING', 'VALID', 'INVALID')"
        ),

        CheckConstraint(
            "authenticity_status IN "
            "('PENDING', 'AUTHENTIC', 'NOT_AUTHENTICATED', 'REJECTED')"
        ),

        CheckConstraint(
            "(uploaded_by_student_id IS NOT NULL AND uploaded_by_recommender_id IS NULL) "
            "OR (uploaded_by_student_id IS NULL AND uploaded_by_recommender_id IS NOT NULL)"
        ),
    )

    document_id = Column(Integer, primary_key=True)

    document_type = Column(Text, nullable=False)

    file_name = Column(Text, nullable=False)

    file_path = Column(Text, nullable=False)

    file_hash = Column(Text, nullable=False)

    integrity_status = Column(
        Text,
        nullable=False,
        server_default=text("'PENDING'")
    )

    authenticity_status = Column(
        Text,
        nullable=False,
        server_default=text("'PENDING'")
    )

    uploaded_at = Column(
        Text,
        nullable=False,
        server_default=text("(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
    )

    uploaded_by_student_id = Column(
        Integer,
        ForeignKey("Student.student_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    uploaded_by_recommender_id = Column(
        Integer,
        ForeignKey("Recommender.recommender_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )