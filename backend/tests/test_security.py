"""Authorization: users can only reach what they are allowed to."""

from tests.conftest import upload_pdf


def test_student_cannot_access_another_students_data(client, other_student, experience, evidence, verification):
    _, headers = other_student
    exp_id, ev_id, vid = experience["experience_id"], evidence["evidence_id"], verification["verification_id"]
    # Reads: 404, so existence is not even revealed
    assert client.get(f"/experiences/{exp_id}", headers=headers).status_code == 404
    assert client.get(f"/evidences/{ev_id}", headers=headers).status_code == 404
    assert client.get(f"/verifications/{vid}", headers=headers).status_code == 404
    assert client.get(f"/verifications/{vid}/history", headers=headers).status_code == 404
    # Writes
    assert client.patch(f"/experiences/{exp_id}", headers=headers, json={"title": "hacked"}).status_code == 404
    assert client.delete(f"/evidences/{ev_id}", headers=headers).status_code == 404
    assert client.post("/evidences", headers=headers,
                       json={"experience_id": exp_id, "evidence_type": "OTHER"}).status_code == 404
    assert client.post(f"/verifications/{vid}/cancel", headers=headers, json={"reason": "x"}).status_code == 404
    # Lists only contain own data
    assert client.get("/experiences", headers=headers).json()["total"] == 0
    assert client.get("/verifications", headers=headers).json()["total"] == 0


def test_student_cannot_submit_someone_elses_evidence(client, other_student, recommender, evidence):
    _, headers = other_student
    recommender_id, _ = recommender
    response = client.post("/verifications", headers=headers,
                           json={"recommender_id": recommender_id, "evidence_ids": [evidence["evidence_id"]]})
    assert response.status_code == 404


def test_unassigned_recommender_cannot_act_on_verification(client, other_recommender, evidence, verification):
    _, headers = other_recommender
    vid, eid = verification["verification_id"], evidence["evidence_id"]
    assert client.get(f"/verifications/{vid}", headers=headers).status_code == 404
    assert client.post(f"/verifications/{vid}/evidences/{eid}/decision", headers=headers,
                       json={"result": "ACCEPTED"}).status_code == 404
    assert client.post(f"/verifications/{vid}/complete", headers=headers).status_code == 404
    assert client.get(f"/evidences/{eid}", headers=headers).status_code == 404


def test_student_cannot_decide_on_own_evidence(client, student, evidence, verification):
    _, headers = student
    url = f"/verifications/{verification['verification_id']}/evidences/{evidence['evidence_id']}/decision"
    assert client.post(url, headers=headers, json={"result": "ACCEPTED"}).status_code == 403
    assert client.post(f"/verifications/{verification['verification_id']}/complete", headers=headers).status_code == 403


def test_recommender_cannot_manage_student_evidence(client, recommender, evidence, verification):
    _, headers = recommender
    vid = verification["verification_id"]
    assert client.post(f"/verifications/{vid}/evidences", headers=headers,
                       json={"evidence_id": evidence["evidence_id"]}).status_code == 403
    assert client.patch(f"/evidences/{evidence['evidence_id']}", headers=headers,
                        json={"description": "x"}).status_code == 403


def test_documents_are_private(client, student, other_student, recommender):
    _, s_headers = student
    _, other_headers = other_student
    _, r_headers = recommender
    doc = upload_pdf(client, s_headers)
    for headers in (other_headers, r_headers):
        assert client.get(f"/documents/{doc['document_id']}", headers=headers).status_code == 404
        assert client.get(f"/documents/{doc['document_id']}/download", headers=headers).status_code == 404
        assert client.delete(f"/documents/{doc['document_id']}", headers=headers).status_code == 404


def test_upload_filename_cannot_escape_storage(client, student):
    from app.core.config import settings
    _, headers = student
    doc = upload_pdf(client, headers, name="../../etc/passwd.pdf")
    assert "/" not in doc["file_name"] and ".." not in doc["file_name"].replace("..pdf", "")
    stored = list(settings.document_storage_dir.iterdir())
    assert len(stored) == 1 and stored[0].parent == settings.document_storage_dir


def test_signatures_are_private(client, other_student, other_recommender):
    # Unknown id and inaccessible id look the same
    _, headers = other_student
    assert client.get("/signatures/1", headers=headers).status_code == 404
    assert client.get("/signatures/1/verify", headers=headers).status_code == 404


def test_no_sensitive_fields_in_responses(client, student, recommender, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    doc = upload_pdf(client, s_headers)
    bodies = [
        client.get("/accounts/me", headers=s_headers).text,
        client.get(f"/verifications/{verification['verification_id']}", headers=r_headers).text,
        client.get(f"/documents/{doc['document_id']}", headers=s_headers).text,
    ]
    for body in bodies:
        assert "password" not in body and "file_path" not in body and "$argon2" not in body


def test_database_errors_do_not_leak_schema_details(client, student):
    _, headers = student
    response = client.patch("/experiences/1", headers=headers, json={"title": "x"})
    assert response.status_code == 404
    created = client.post("/experiences", headers=headers, json={"title": "x", "start_date": "2025-05-01"}).json()
    response = client.patch(f"/experiences/{created['experience_id']}", headers=headers, json={"end_date": "2025-01-01"})
    assert response.status_code == 409
    assert "Experience" not in response.json()["detail"] and "CHECK" not in response.json()["detail"]
