"""Authentication, accounts and sensitive data exposure."""

from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from tests.conftest import PASSWORD, login, register


def test_register_does_not_expose_password_hash(client):
    body = register(client, "student", "Alice@Example.com")
    assert body["email"] == "alice@example.com"  # normalized
    assert "password" not in str(body).lower()


def test_password_is_hashed_in_database(client, raw_db):
    register(client, "student", "alice@example.com")
    stored = raw_db.execute("SELECT password_hash FROM Student").fetchone()[0]
    assert stored != PASSWORD and stored.startswith("$argon2")


def test_duplicate_email_is_rejected_case_insensitively(client):
    register(client, "student", "alice@example.com")
    response = client.post("/auth/register/student",
                           json={"name": "A", "email": "ALICE@example.com", "password": PASSWORD})
    assert response.status_code == 409


def test_register_validation_errors(client):
    bad = [
        {"name": "A", "email": "not-an-email", "password": PASSWORD},
        {"name": "A", "email": "a@example.com", "password": "short"},
        {"name": "   ", "email": "a@example.com", "password": PASSWORD},
        {"name": "A", "email": "a@example.com", "password": PASSWORD, "status": "ACTIVE"},  # unknown field
    ]
    for payload in bad:
        assert client.post("/auth/register/student", json=payload).status_code == 422, payload


def test_login_wrong_password_and_unknown_email_give_same_error(client):
    register(client, "student", "alice@example.com")
    wrong = client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong-password", "role": "student"})
    unknown = client.post("/auth/login", json={"email": "nobody@example.com", "password": PASSWORD, "role": "student"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_with_wrong_role_fails(client):
    register(client, "student", "alice@example.com")
    response = client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD, "role": "recommender"})
    assert response.status_code == 401


def test_protected_endpoint_requires_token(client):
    assert client.get("/accounts/me").status_code == 401
    assert client.get("/accounts/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_expired_and_forged_tokens_are_rejected(client):
    account = register(client, "student", "alice@example.com")
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    expired = jwt.encode({"sub": f"student:{account['id']}", "role": "student", "exp": past},
                         settings.jwt_secret_key, algorithm="HS256")
    forged = jwt.encode({"sub": f"student:{account['id']}", "role": "student",
                         "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                        "attacker-secret-attacker-secret-attacker", algorithm="HS256")
    none_alg = jwt.encode({"sub": f"student:{account['id']}", "role": "student"}, None, algorithm="none")
    for token in (expired, forged, none_alg):
        assert client.get("/accounts/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_me_and_update_name(client, student):
    _, headers = student
    assert client.get("/accounts/me", headers=headers).json()["role"] == "student"
    response = client.patch("/accounts/me", headers=headers, json={"name": "Alice B."})
    assert response.status_code == 200 and response.json()["name"] == "Alice B."


def test_change_password(client, student):
    _, headers = student
    assert client.post("/accounts/me/password", headers=headers,
                       json={"current_password": "wrong-one", "new_password": "new-password-123"}).status_code == 400
    assert client.post("/accounts/me/password", headers=headers,
                       json={"current_password": PASSWORD, "new_password": "new-password-123"}).status_code == 204
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": "new-password-123",
                                            "role": "student"}).status_code == 200


def test_account_deletion_anonymizes_and_locks_out(client, student, raw_db):
    _, headers = student
    assert client.delete("/accounts/me", headers=headers).status_code == 204
    # The old token no longer works, even though it has not expired.
    assert client.get("/accounts/me", headers=headers).status_code == 401
    row = raw_db.execute("SELECT name, email, status, anonymized_at FROM Student").fetchone()
    assert row[0] == "Anonymized user" and "alice" not in row[1]
    assert row[2] == "ANONYMIZED" and row[3] is not None
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD,
                                            "role": "student"}).status_code == 401


def test_role_restrictions(client, student, recommender):
    _, student_headers = student
    _, recommender_headers = recommender
    assert client.post("/experiences", headers=recommender_headers, json={"title": "x"}).status_code == 403
    assert client.post("/recommendations", headers=student_headers,
                       json={"experience_id": 1, "content": "x"}).status_code == 403


def test_recommender_lookup(client, student, recommender):
    _, headers = student
    response = client.get("/recommenders/lookup", headers=headers, params={"email": "COACH@example.com"})
    assert response.status_code == 200
    assert set(response.json()) == {"recommender_id", "name"}
    assert client.get("/recommenders/lookup", headers=headers,
                      params={"email": "nobody@example.com"}).status_code == 404


def test_login_still_works_for_second_login(client):
    register(client, "recommender", "r@example.com")
    assert login(client, "recommender", "r@example.com")
