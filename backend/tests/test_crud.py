"""CRUD behaviour: success paths, 404, 409 and 422."""


def test_skill_catalog(client, student, skill):
    _, headers = student
    assert client.get(f"/skills/{skill['skill_id']}", headers=headers).json()["name"] == "Teamwork"
    assert client.get("/skills/9999", headers=headers).status_code == 404
    page = client.get("/skills", headers=headers, params={"search": "team"}).json()
    assert page["total"] == 1 and page["items"][0]["skill_id"] == skill["skill_id"]
    # Duplicate name, case-insensitive
    assert client.post("/skills", headers=headers, json={"name": "TEAMWORK"}).status_code == 409
    assert client.post("/skills", headers=headers, json={"name": ""}).status_code == 422


def test_my_skills_crud(client, student, skill):
    _, headers = student
    sid = skill["skill_id"]
    created = client.post("/students/me/skills", headers=headers, json={"skill_id": sid, "level": "BEGINNER"})
    assert created.status_code == 201
    assert created.json()["trust"]["confidence_score"] == 0
    assert client.post("/students/me/skills", headers=headers,
                       json={"skill_id": sid, "level": "BEGINNER"}).status_code == 409
    assert client.post("/students/me/skills", headers=headers,
                       json={"skill_id": 9999, "level": "BEGINNER"}).status_code == 404
    assert client.post("/students/me/skills", headers=headers,
                       json={"skill_id": sid, "level": "MASTER"}).status_code == 422
    updated = client.patch(f"/students/me/skills/{sid}", headers=headers, json={"level": "EXPERT"})
    assert updated.status_code == 200 and updated.json()["level"] == "EXPERT"
    assert len(client.get("/students/me/skills", headers=headers).json()) == 1
    assert client.delete(f"/students/me/skills/{sid}", headers=headers).status_code == 204
    assert client.get(f"/students/me/skills/{sid}", headers=headers).status_code == 404


def test_experience_crud(client, student, skill):
    _, headers = student
    created = client.post("/experiences", headers=headers,
                          json={"title": "Volunteering", "start_date": "2025-01-01"})
    assert created.status_code == 201
    exp_id = created.json()["experience_id"]
    assert client.get(f"/experiences/{exp_id}", headers=headers).json()["title"] == "Volunteering"
    assert client.get("/experiences", headers=headers).json()["total"] == 1

    patched = client.patch(f"/experiences/{exp_id}", headers=headers, json={"description": "Food bank"})
    assert patched.json()["description"] == "Food bank" and patched.json()["title"] == "Volunteering"

    # end before the stored start date: rejected by the database CHECK
    assert client.patch(f"/experiences/{exp_id}", headers=headers, json={"end_date": "2024-01-01"}).status_code == 409

    assert client.post(f"/experiences/{exp_id}/skills", headers=headers, json={"skill_id": skill["skill_id"]}).status_code == 201
    assert client.post(f"/experiences/{exp_id}/skills", headers=headers, json={"skill_id": skill["skill_id"]}).status_code == 409
    assert client.delete(f"/experiences/{exp_id}/skills/{skill['skill_id']}", headers=headers).status_code == 204

    assert client.delete(f"/experiences/{exp_id}", headers=headers).status_code == 204
    assert client.get(f"/experiences/{exp_id}", headers=headers).status_code == 404


def test_experience_validation(client, student):
    _, headers = student
    assert client.post("/experiences", headers=headers, json={"title": "  "}).status_code == 422
    assert client.post("/experiences", headers=headers,
                       json={"title": "x", "start_date": "2025-05-01", "end_date": "2025-01-01"}).status_code == 422
    assert client.post("/experiences", headers=headers, json={"title": "x", "start_date": "not-a-date"}).status_code == 422
    assert client.post("/experiences", headers=headers, json={"title": "x", "student_id": 99}).status_code == 422


def test_evidence_crud(client, student, experience):
    _, headers = student
    created = client.post("/evidences", headers=headers,
                          json={"experience_id": experience["experience_id"], "evidence_type": "DIGITAL_LINK"})
    assert created.status_code == 201
    body = created.json()
    assert body["verification_status"] == "NOT_SUBMITTED" and body["is_locked"] is False
    eid = body["evidence_id"]

    assert client.patch(f"/evidences/{eid}", headers=headers, json={"description": "Link to repo"}).json()["description"] == "Link to repo"
    assert client.get("/evidences", headers=headers, params={"experience_id": experience["experience_id"]}).json()["total"] == 1
    assert client.post("/evidences", headers=headers,
                       json={"experience_id": experience["experience_id"], "evidence_type": "UNKNOWN"}).status_code == 422
    assert client.post("/evidences", headers=headers,
                       json={"experience_id": 9999, "evidence_type": "OTHER"}).status_code == 404
    assert client.delete(f"/evidences/{eid}", headers=headers).status_code == 204
    assert client.get(f"/evidences/{eid}", headers=headers).status_code == 404


def test_experience_with_evidence_cannot_be_deleted(client, student, experience, evidence):
    _, headers = student
    assert client.delete(f"/experiences/{experience['experience_id']}", headers=headers).status_code == 409


def test_pagination_is_bounded(client, student):
    _, headers = student
    for i in range(3):
        client.post("/experiences", headers=headers, json={"title": f"Exp {i}"})
    page = client.get("/experiences", headers=headers, params={"limit": 2, "offset": 0}).json()
    assert len(page["items"]) == 2 and page["total"] == 3
    page = client.get("/experiences", headers=headers, params={"limit": 100000}).json()
    assert page["limit"] == 100


def test_document_upload_and_validation(client, student):
    _, headers = student
    from tests.conftest import upload_pdf
    doc = upload_pdf(client, headers)
    assert len(doc["file_hash"]) == 64 and doc["integrity_status"] == "VALID"
    assert doc["authenticity_status"] == "PENDING" and "file_path" not in doc
    download = client.get(f"/documents/{doc['document_id']}/download", headers=headers)
    assert download.status_code == 200 and download.content.startswith(b"%PDF")

    # Content that does not match the extension
    bad = client.post("/documents", headers=headers, files={"file": ("x.pdf", b"MZ\x90\x00", "application/pdf")},
                      data={"document_type": "CERTIFICATE"})
    assert bad.status_code == 400
    # Forbidden extension
    exe = client.post("/documents", headers=headers, files={"file": ("x.exe", b"MZ", "application/octet-stream")},
                      data={"document_type": "CERTIFICATE"})
    assert exe.status_code == 400

    assert client.delete(f"/documents/{doc['document_id']}", headers=headers).status_code == 204
    assert client.get(f"/documents/{doc['document_id']}", headers=headers).status_code == 404


def test_upload_size_limit(client, student, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "max_upload_size_bytes", 100)
    _, headers = student
    response = client.post("/documents", headers=headers,
                           files={"file": ("big.pdf", b"%PDF-" + b"0" * 200, "application/pdf")},
                           data={"document_type": "CERTIFICATE"})
    assert response.status_code == 413


def test_health_endpoints(client):
    assert client.get("/").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
