"""Business rules: recommendations, documents, signatures and history protection."""

import sqlite3

import pytest

from app.core.config import settings
from tests.conftest import upload_pdf


@pytest.fixture
def draft_recommendation(client, recommender, skill, experience, verification):
    _, r_headers = recommender
    response = client.post("/recommendations", headers=r_headers, json={
        "experience_id": experience["experience_id"], "content": "Great teammate", "skill_ids": []})
    assert response.status_code == 201, response.text
    return response.json()


def test_recommendation_requires_skill_to_finalize(client, recommender, skill, draft_recommendation):
    _, r_headers = recommender
    rid = draft_recommendation["recommendation_id"]
    response = client.post(f"/recommendations/{rid}/finalize", headers=r_headers)
    assert response.status_code == 409 and "skill" in response.json()["detail"]
    assert client.patch(f"/recommendations/{rid}", headers=r_headers,
                        json={"skill_ids": [skill["skill_id"]]}).status_code == 200
    assert client.post(f"/recommendations/{rid}/finalize", headers=r_headers).status_code == 200


def test_finalized_recommendation_is_immutable(client, recommender, skill, draft_recommendation):
    _, r_headers = recommender
    rid = draft_recommendation["recommendation_id"]
    client.patch(f"/recommendations/{rid}", headers=r_headers, json={"skill_ids": [skill["skill_id"]]})
    client.post(f"/recommendations/{rid}/finalize", headers=r_headers)
    assert client.patch(f"/recommendations/{rid}", headers=r_headers, json={"content": "edited"}).status_code == 409
    assert client.delete(f"/recommendations/{rid}", headers=r_headers).status_code == 409
    assert client.post(f"/recommendations/{rid}/finalize", headers=r_headers).status_code == 409


def test_recommendation_skills_must_match_experience(client, student, recommender, experience, verification):
    _, s_headers = student
    _, r_headers = recommender
    other_skill = client.post("/skills", headers=s_headers, json={"name": "Cooking"}).json()
    response = client.post("/recommendations", headers=r_headers, json={
        "experience_id": experience["experience_id"], "content": "x", "skill_ids": [other_skill["skill_id"]]})
    assert response.status_code == 409


def test_recommender_cannot_recommend_uninvited_experience(client, other_recommender, experience, verification):
    _, headers = other_recommender
    response = client.post("/recommendations", headers=headers, json={
        "experience_id": experience["experience_id"], "content": "Unsolicited"})
    assert response.status_code == 404


def test_skill_endorsed_by_recommendation_cannot_be_unlinked(client, student, recommender, skill, experience, draft_recommendation):
    _, s_headers = student
    _, r_headers = recommender
    rid = draft_recommendation["recommendation_id"]
    client.patch(f"/recommendations/{rid}", headers=r_headers, json={"skill_ids": [skill["skill_id"]]})
    response = client.delete(f"/experiences/{experience['experience_id']}/skills/{skill['skill_id']}", headers=s_headers)
    assert response.status_code == 409


def test_draft_recommendation_can_be_deleted(client, recommender, draft_recommendation):
    _, r_headers = recommender
    rid = draft_recommendation["recommendation_id"]
    assert client.delete(f"/recommendations/{rid}", headers=r_headers).status_code == 204
    assert client.get(f"/recommendations/{rid}", headers=r_headers).status_code == 404


def test_experience_locked_after_submission(client, student, experience, verification):
    _, s_headers = student
    response = client.patch(f"/experiences/{experience['experience_id']}", headers=s_headers, json={"title": "Changed"})
    assert response.status_code == 409


def test_tampered_document_is_detected_and_cannot_be_authenticated(client, student, recommender, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    vid = verification["verification_id"]
    doc = upload_pdf(client, s_headers)
    client.post(f"/verifications/{vid}/justifications", headers=s_headers, json={
        "description": "proof", "justification_type": "CORROBORATION",
        "evidence_ids": [evidence["evidence_id"]], "document_ids": [doc["document_id"]]})

    # Someone modifies the stored file on disk
    stored = next(settings.document_storage_dir.iterdir())
    stored.write_bytes(b"%PDF-1.4 forged content")

    check = client.post(f"/documents/{doc['document_id']}/integrity-check", headers=r_headers).json()
    assert check["matches"] is False and check["integrity_status"] == "INVALID"
    response = client.patch(f"/documents/{doc['document_id']}/authenticity", headers=r_headers,
                            json={"authenticity_status": "AUTHENTIC"})
    assert response.status_code == 409


def test_only_assigned_recommender_can_authenticate_document(client, student, other_recommender, evidence, verification):
    _, s_headers = student
    _, other_headers = other_recommender
    doc = upload_pdf(client, s_headers)
    client.post(f"/verifications/{verification['verification_id']}/justifications", headers=s_headers, json={
        "description": "proof", "justification_type": "CORROBORATION",
        "evidence_ids": [evidence["evidence_id"]], "document_ids": [doc["document_id"]]})
    response = client.patch(f"/documents/{doc['document_id']}/authenticity", headers=other_headers,
                            json={"authenticity_status": "AUTHENTIC"})
    assert response.status_code == 404


def test_document_used_by_justification_cannot_be_deleted(client, student, evidence, verification):
    _, s_headers = student
    doc = upload_pdf(client, s_headers)
    client.post(f"/verifications/{verification['verification_id']}/justifications", headers=s_headers, json={
        "description": "proof", "justification_type": "CORROBORATION",
        "evidence_ids": [evidence["evidence_id"]], "document_ids": [doc["document_id"]]})
    assert client.delete(f"/documents/{doc['document_id']}", headers=s_headers).status_code == 409


def test_cannot_attach_someone_elses_document(client, student, other_student, evidence, verification):
    _, s_headers = student
    _, other_headers = other_student
    foreign_doc = upload_pdf(client, other_headers)
    response = client.post(f"/verifications/{verification['verification_id']}/justifications", headers=s_headers, json={
        "description": "proof", "justification_type": "CORROBORATION", "document_ids": [foreign_doc["document_id"]]})
    assert response.status_code == 404


# --- Protection against low-level tampering (database triggers) ---------------------


def _complete(client, student, recommender, evidence, verification):
    from tests.test_workflow import _prepare_completable
    _prepare_completable(client, student, recommender, evidence, verification)
    _, r_headers = recommender
    assert client.post(f"/verifications/{verification['verification_id']}/complete", headers=r_headers).status_code == 200


def test_history_and_signatures_are_append_only_in_database(client, student, recommender, evidence, verification, raw_db):
    _complete(client, student, recommender, evidence, verification)
    for statement in (
        "UPDATE VerificationHistory SET description = 'rewritten'",
        "DELETE FROM VerificationHistory",
        "UPDATE DigitalSignature SET signature_value = 'forged'",
        "DELETE FROM DigitalSignature",
        "DELETE FROM Verification",
        "UPDATE Evidence SET description = 'edited'",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            raw_db.execute(statement)


def test_signature_detects_content_changed_behind_the_api(client, student, recommender, evidence, verification, raw_db):
    """Even if someone bypasses the triggers (drops them), verification fails."""
    _, s_headers = student
    _complete(client, student, recommender, evidence, verification)
    sig = client.get(f"/verifications/{verification['verification_id']}/signatures", headers=s_headers).json()[0]

    raw_db.execute("DROP TRIGGER trg_evidence_immutable_after_submission")
    raw_db.execute("UPDATE Evidence SET description = 'Forged: national champion'")
    raw_db.commit()

    check = client.get(f"/signatures/{sig['signature_id']}/verify", headers=s_headers).json()
    assert check["valid"] is False and check["content_hash_matches"] is False


def test_forged_signature_value_is_detected(client, student, recommender, evidence, verification, raw_db):
    _, s_headers = student
    _complete(client, student, recommender, evidence, verification)
    sig = client.get(f"/verifications/{verification['verification_id']}/signatures", headers=s_headers).json()[0]
    raw_db.execute("DROP TRIGGER trg_signature_no_update")
    raw_db.execute("UPDATE DigitalSignature SET signature_value = ?", ("0" * 64,))
    raw_db.commit()
    check = client.get(f"/signatures/{sig['signature_id']}/verify", headers=s_headers).json()
    assert check["valid"] is False and check["signature_matches"] is False
