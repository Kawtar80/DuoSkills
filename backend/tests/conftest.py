"""Test setup.

SAFETY: every test runs against a brand-new temporary SQLite file created
from database/duoskills_schema.sql (with all its triggers). The real
development database (database/duoskills.db) is never opened.
"""

import os

# Must be set BEFORE importing the app: config reads them at import time.
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-not-for-production-0123456789"
os.environ["SIGNATURE_SECRET_KEY"] = "test-signature-secret-key-not-for-production-0123"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"  # app engine is never used by tests
os.environ["CORS_ALLOWED_ORIGINS"] = "http://localhost:5173"

import sqlite3  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from pwdlib import PasswordHash  # noqa: E402
from pwdlib.hashers.argon2 import Argon2Hasher  # noqa: E402

from app.core import security  # noqa: E402
from app.core.config import BACKEND_DIR, settings  # noqa: E402
from app.core.database import create_db_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402

# Tests only: cheaper Argon2 parameters (production keeps the recommended ones).
security._password_hash = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=1024, parallelism=1),))

SCHEMA_FILE = BACKEND_DIR / "database" / "duoskills_schema.sql"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    return path


@pytest.fixture
def session_factory(db_path):
    engine = create_db_engine(f"sqlite:///{db_path}")
    yield sessionmaker(autocommit=False, autoflush=False, bind=engine)
    engine.dispose()


@pytest.fixture
def raw_db(db_path):
    """Direct sqlite3 connection (FKs ON) to simulate low-level tampering."""
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()


@pytest.fixture
def client(session_factory, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "storage")

    def _override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# --- Helpers ----------------------------------------------------------------------

PASSWORD = "correct-horse-battery"
PDF_BYTES = b"%PDF-1.4\n% DuoSkills test document\n"


def register(client, role: str, email: str, name: str = "Test User") -> dict:
    response = client.post(f"/auth/register/{role}", json={"name": name, "email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return response.json()


def login(client, role: str, email: str) -> dict:
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD, "role": role})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def new_user(client, role: str, email: str) -> tuple[int, dict]:
    account = register(client, role, email)
    return account["id"], login(client, role, email)


def upload_pdf(client, headers, content: bytes = PDF_BYTES, name: str = "proof.pdf") -> dict:
    response = client.post(
        "/documents",
        headers=headers,
        files={"file": (name, content, "application/pdf")},
        data={"document_type": "CERTIFICATE"},
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def student(client):
    return new_user(client, "student", "alice@example.com")


@pytest.fixture
def other_student(client):
    return new_user(client, "student", "bob@example.com")


@pytest.fixture
def recommender(client):
    return new_user(client, "recommender", "coach@example.com")


@pytest.fixture
def other_recommender(client):
    return new_user(client, "recommender", "mallory@example.com")


@pytest.fixture
def skill(client, student):
    _, headers = student
    response = client.post("/skills", headers=headers, json={"name": "Teamwork", "category": "Soft skills"})
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def experience(client, student, skill):
    _, headers = student
    response = client.post(
        "/experiences",
        headers=headers,
        json={"title": "Football team captain", "start_date": "2024-09-01", "end_date": "2025-06-30"},
    )
    assert response.status_code == 201
    exp = response.json()
    assert client.post(f"/experiences/{exp['experience_id']}/skills", headers=headers,
                       json={"skill_id": skill["skill_id"]}).status_code == 201
    return exp


@pytest.fixture
def evidence(client, student, experience):
    _, headers = student
    response = client.post(
        "/evidences",
        headers=headers,
        json={"experience_id": experience["experience_id"], "evidence_type": "DOCUMENTARY",
              "description": "Club attestation"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def verification(client, student, recommender, evidence):
    _, headers = student
    recommender_id, _ = recommender
    response = client.post(
        "/verifications", headers=headers,
        json={"recommender_id": recommender_id, "evidence_ids": [evidence["evidence_id"]]},
    )
    assert response.status_code == 201, response.text
    return response.json()
