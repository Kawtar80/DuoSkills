"""Database integrity through the SQLAlchemy layer (the app's own engine setup)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import Evidence, Experience, Skill, Student, StudentSkill


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.rollback()
    session.close()


def _student(db, email="s@example.com") -> Student:
    student = Student(name="S", email=email, password_hash="x")
    db.add(student)
    db.commit()
    return student


def test_foreign_keys_are_enforced_on_every_connection(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_invalid_foreign_key_is_rejected(db):
    db.add(StudentSkill(student_id=999, skill_id=999, level="BEGINNER"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_duplicate_primary_key_is_rejected(db):
    student = _student(db)
    skill = Skill(name="Python")
    db.add(skill)
    db.commit()
    db.add(StudentSkill(student_id=student.student_id, skill_id=skill.skill_id, level="BEGINNER"))
    db.commit()
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO StudentSkill VALUES (:s, :k, 'EXPERT')"),
                   {"s": student.student_id, "k": skill.skill_id})


def test_unique_email_is_case_insensitive(db):
    _student(db, "same@example.com")
    db.add(Student(name="T", email="SAME@example.com", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_missing_required_value_is_rejected(db):
    db.add(Student(name="S", email="a@example.com"))  # no password_hash
    with pytest.raises(IntegrityError):
        db.commit()


def test_check_constraints(db):
    db.add(Student(name="   ", email="b@example.com", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    student = _student(db)
    db.add(Experience(student_id=student.student_id, title="t", start_date="2025-02-01", end_date="2025-01-01"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_evidence_must_belong_to_experience_owner(db):
    """Composite FK (experience_id, created_by_student_id) -> Experience."""
    owner = _student(db, "owner@example.com")
    intruder = _student(db, "intruder@example.com")
    exp = Experience(student_id=owner.student_id, title="t")
    db.add(exp)
    db.commit()
    db.add(Evidence(experience_id=exp.experience_id, created_by_student_id=intruder.student_id, evidence_type="OTHER"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_referenced_student_cannot_be_deleted(db):
    student = _student(db)
    db.add(Experience(student_id=student.student_id, title="t"))
    db.commit()
    with pytest.raises(IntegrityError):
        db.execute(text("DELETE FROM Student WHERE student_id = :s"), {"s": student.student_id})


def test_invalid_account_status_transition_is_rejected(db):
    student = _student(db)
    student.status = "ANONYMIZED"
    student.deletion_requested_at = student.deleted_at = student.anonymized_at = "2026-01-01T00:00:00.000Z"
    with pytest.raises(IntegrityError):
        db.commit()


def test_all_schema_triggers_are_installed(db):
    count = db.execute(text("SELECT count(*) FROM sqlite_master WHERE type = 'trigger'")).scalar()
    assert count == 36
