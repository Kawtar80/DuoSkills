"""Regression tests for the security audit corrections (H1, H3, M1, M2, M4/H2, M5).

Each former audit probe now asserts the CORRECTED behaviour, next to the
legitimate workflow that must keep working. Like every test, these run on a
fresh temporary database built from database/duoskills_schema.sql.
"""

import pytest

from app.core.config import parse_cors_origins, settings
from tests.conftest import new_user, upload_pdf
from tests.test_workflow import _prepare_completable


def _complete(client, recommender, verification):
    response = client.post(f"/verifications/{verification['verification_id']}/complete", headers=recommender[1])
    assert response.status_code == 200, response.text
    return response.json()


def _new_evidence(client, headers, experience_id):
    response = client.post("/evidences", headers=headers,
                           json={"experience_id": experience_id, "evidence_type": "OTHER"})
    assert response.status_code == 201
    return response.json()


def _request(client, headers, recommender_id, evidence_ids):
    response = client.post("/verifications", headers=headers,
                           json={"recommender_id": recommender_id, "evidence_ids": evidence_ids})
    assert response.status_code == 201, response.text
    return response.json()


def _evidence_signature(client, headers, verification):
    sigs = client.get(f"/verifications/{verification['verification_id']}/signatures", headers=headers).json()
    assert len(sigs) >= 1
    return sigs[0]


# --- H1: skill links frozen on locked experiences, and signed ------------------------


def test_h1_skill_links_editable_before_submission(client, student, experience, skill):
    _, h = student
    exp_id = experience["experience_id"]
    other = client.post("/skills", headers=h, json={"name": "Leadership"}).json()["skill_id"]
    assert client.post(f"/experiences/{exp_id}/skills", headers=h, json={"skill_id": other}).status_code == 201
    assert client.delete(f"/experiences/{exp_id}/skills/{other}", headers=h).status_code == 204


def test_h1_link_and_unlink_forbidden_once_submitted(client, student, experience, skill, verification):
    _, h = student
    exp_id = experience["experience_id"]
    python = client.post("/skills", headers=h, json={"name": "Python"}).json()["skill_id"]
    assert client.post(f"/experiences/{exp_id}/skills", headers=h, json={"skill_id": python}).status_code == 409
    assert client.delete(f"/experiences/{exp_id}/skills/{skill['skill_id']}", headers=h).status_code == 409
    assert client.get(f"/experiences/{exp_id}", headers=h).json()["skill_ids"] == [skill["skill_id"]]


def test_h1_verified_evidence_cannot_be_reused_for_new_skill(client, student, recommender, experience, evidence, verification):
    """Former probe P1: score inflation by linking a skill after verification."""
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    python = client.post("/skills", headers=h, json={"name": "Python"}).json()["skill_id"]
    assert client.post(f"/experiences/{experience['experience_id']}/skills", headers=h,
                       json={"skill_id": python}).status_code == 409
    client.post("/students/me/skills", headers=h, json={"skill_id": python, "level": "EXPERT"})
    trust = client.get(f"/students/me/skills/{python}/trust", headers=h).json()
    assert trust["verified_evidence_count"] == 0 and trust["confidence_score"] == 0


def test_h1_skill_ids_are_part_of_signed_content(client, student, recommender, experience, evidence, verification, raw_db):
    """Adding a skill directly in the database (bypassing the API) breaks the signature."""
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    sig = _evidence_signature(client, h, verification)
    assert client.get(f"/signatures/{sig['signature_id']}/verify", headers=h).json()["valid"] is True

    raw_db.execute("INSERT INTO Skill (skill_id, name) VALUES (777, 'Injected')")
    raw_db.execute("INSERT INTO ExperienceSkill VALUES (?, 777)", (experience["experience_id"],))
    raw_db.commit()
    check = client.get(f"/signatures/{sig['signature_id']}/verify", headers=h).json()
    assert check["valid"] is False and check["content_hash_matches"] is False


# --- H3: CORS -------------------------------------------------------------------------


def test_h3_allowed_origin_gets_cors_headers_without_credentials(client):
    response = client.options("/auth/login", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in response.headers


def test_h3_unknown_origin_is_not_allowed(client):
    response = client.options("/auth/login", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers
    simple = client.get("/", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in simple.headers


def test_h3_origin_configuration_is_strict():
    assert parse_cors_origins("") == []
    assert parse_cors_origins(" http://localhost:5173 , https://app.example.org:8443 ") == [
        "http://localhost:5173", "https://app.example.org:8443"]
    for bad in ("*", "https://*.example.org", "http://localhost:5173/", "localhost:5173", "ftp://x.org"):
        with pytest.raises(RuntimeError):
            parse_cors_origins(bad)


# --- M4 / H2: distinct-recommender scoring and visible identity -----------------------


def test_m4_one_recommender_counts_once(client, student, recommender, skill, experience, evidence, verification):
    """Former probe P14: one recommender verifying two evidence gave 50 points."""
    _, h = student
    second = _new_evidence(client, h, experience["experience_id"])
    client.post(f"/verifications/{verification['verification_id']}/evidences", headers=h,
                json={"evidence_id": second["evidence_id"]})
    _prepare_completable(client, student, recommender, evidence, verification)
    _prepare_completable(client, student, recommender, second, verification)
    _complete(client, recommender, verification)
    client.post("/students/me/skills", headers=h, json={"skill_id": skill["skill_id"], "level": "ADVANCED"})
    trust = client.get(f"/students/me/skills/{skill['skill_id']}/trust", headers=h).json()
    assert trust["verified_evidence_count"] == 2
    assert trust["verifying_recommender_count"] == 1
    assert trust["verified_evidence_points"] == 25 and trust["confidence_score"] == 25


def test_m4_two_independent_recommenders_reach_cap(client, student, recommender, other_recommender, skill, experience, evidence, verification):
    _, h = student
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    second = _new_evidence(client, h, experience["experience_id"])
    v2 = _request(client, h, other_recommender[0], [second["evidence_id"]])
    _prepare_completable(client, student, other_recommender, second, v2)
    _complete(client, other_recommender, v2)
    client.post("/students/me/skills", headers=h, json={"skill_id": skill["skill_id"], "level": "ADVANCED"})
    trust = client.get(f"/students/me/skills/{skill['skill_id']}/trust", headers=h).json()
    assert trust["verifying_recommender_count"] == 2 and trust["verified_evidence_points"] == 50
    assert {r["email"] for r in trust["verified_by"]} == {"coach@example.com", "mallory@example.com"}


def test_h2_sockpuppet_is_capped_and_identity_is_visible(client, student, skill, experience, evidence):
    """Former probe P4: a student's own second recommender account. Not preventable
    without identity verification, but capped at 45 and shown to the reader."""
    _, h = student
    fake = new_user(client, "recommender", "alice.other@example.com")
    second = _new_evidence(client, h, experience["experience_id"])
    v = _request(client, h, fake[0], [evidence["evidence_id"], second["evidence_id"]])
    _prepare_completable(client, student, fake, evidence, v)
    _prepare_completable(client, student, fake, second, v)
    _complete(client, fake, v)
    rec = client.post("/recommendations", headers=fake[1], json={
        "experience_id": experience["experience_id"], "content": "Amazing", "skill_ids": [skill["skill_id"]]}).json()
    assert client.post(f"/recommendations/{rec['recommendation_id']}/finalize", headers=fake[1]).status_code == 200

    client.post("/students/me/skills", headers=h, json={"skill_id": skill["skill_id"], "level": "EXPERT"})
    trust = client.get(f"/students/me/skills/{skill['skill_id']}/trust", headers=h).json()
    assert trust["confidence_score"] == 45  # was reachable to 70+ before the fix
    assert trust["verified_by"] == trust["endorsed_by"] == [{
        "recommender_id": fake[0], "name": "Test User", "email": "alice.other@example.com",
        "identity_verified": False}]
    assert "NOT verified" in trust["identity_disclaimer"]


def test_h2_recommender_identity_exposed_on_verification_recommendation_and_signature(client, student, recommender, skill, experience, evidence, verification):
    _, h = student
    assert verification["recommender"]["email"] == "coach@example.com"
    assert verification["recommender"]["identity_verified"] is False
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    sig = _evidence_signature(client, h, verification)
    assert sig["signer"]["recommender_id"] == recommender[0]
    check = client.get(f"/signatures/{sig['signature_id']}/verify", headers=h).json()
    assert "NOT verified" in check["identity_disclaimer"]
    rec = client.post("/recommendations", headers=recommender[1], json={
        "experience_id": experience["experience_id"], "content": "Solid", "skill_ids": [skill["skill_id"]]}).json()
    assert rec["recommender"]["name"] == "Test User"
    final = client.post(f"/recommendations/{rec['recommendation_id']}/finalize", headers=recommender[1]).json()
    assert final["signature"]["signer"]["email"] == "coach@example.com"


def test_h2_identity_never_contains_password_data(client, student, recommender, evidence, verification):
    body = client.get(f"/verifications/{verification['verification_id']}", headers=student[1]).text
    assert "password" not in body and "$argon2" not in body


# --- M1: authenticity must come from THIS verification's recommender ------------------


def _second_verification_reusing(client, student, experience, recommender_for_v2, doc):
    _, h = student
    ev2 = _new_evidence(client, h, experience["experience_id"])
    v2 = _request(client, h, recommender_for_v2[0], [ev2["evidence_id"]])
    response = client.post(f"/verifications/{v2['verification_id']}/justifications", headers=h, json={
        "description": "Same attestation", "justification_type": "CORROBORATION",
        "evidence_ids": [ev2["evidence_id"]], "document_ids": [doc["document_id"]]})
    assert response.status_code == 201
    client.post(f"/verifications/{v2['verification_id']}/evidences/{ev2['evidence_id']}/decision",
                headers=recommender_for_v2[1], json={"result": "ACCEPTED"})
    return v2


def test_m1_reused_document_needs_review_by_new_recommender(client, student, recommender, other_recommender, experience, evidence, verification):
    """Former probe P3: R2 completed using R1's authentication."""
    doc = _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    v2 = _second_verification_reusing(client, student, experience, other_recommender, doc)

    blocked = client.post(f"/verifications/{v2['verification_id']}/complete", headers=other_recommender[1])
    assert blocked.status_code == 409 and "authenticated by this verification's recommender" in blocked.json()["detail"]

    # Legitimate path: R2 reviews the document. It is frozen by the completed
    # verification, so this is recorded as a history-only confirmation.
    confirm = client.patch(f"/documents/{doc['document_id']}/authenticity", headers=other_recommender[1],
                           json={"authenticity_status": "AUTHENTIC"})
    assert confirm.status_code == 200, confirm.text
    _complete(client, other_recommender, v2)
    history = client.get(f"/verifications/{v2['verification_id']}/history", headers=student[1]).json()
    assert any(e["event_type"] == "STATUS_CHANGED" and e["actor_recommender_id"] == other_recommender[0] for e in history)


def test_m1_same_recommender_must_also_review_in_new_verification(client, student, recommender, experience, evidence, verification):
    doc = _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    v2 = _second_verification_reusing(client, student, experience, recommender, doc)
    assert client.post(f"/verifications/{v2['verification_id']}/complete", headers=recommender[1]).status_code == 409


def test_m1_latest_decision_wins(client, student, recommender, evidence, verification):
    doc = _prepare_completable(client, student, recommender, evidence, verification)
    assert client.patch(f"/documents/{doc['document_id']}/authenticity", headers=recommender[1],
                        json={"authenticity_status": "NOT_AUTHENTICATED"}).status_code == 200
    assert client.post(f"/verifications/{verification['verification_id']}/complete", headers=recommender[1]).status_code == 409
    assert client.patch(f"/documents/{doc['document_id']}/authenticity", headers=recommender[1],
                        json={"authenticity_status": "AUTHENTIC"}).status_code == 200
    _complete(client, recommender, verification)


def test_m1_document_id_prefix_does_not_collide():
    from app.services.documents import authenticity_event_description, _authenticity_prefix
    assert not authenticity_event_description(12, "PENDING", "AUTHENTIC").startswith(_authenticity_prefix(1))


# --- M2: signature verification re-hashes the actual files ---------------------------


def test_m2_modified_file_invalidates_signature(client, student, recommender, evidence, verification):
    """Former probe P2: a file replaced on disk still verified as valid."""
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    sig = _evidence_signature(client, h, verification)
    next(settings.document_storage_dir.iterdir()).write_bytes(b"%PDF-1.4 forged")
    response = client.get(f"/signatures/{sig['signature_id']}/verify", headers=h)
    assert response.status_code == 200
    check = response.json()
    assert check["valid"] is False and check["files_intact"] is False
    assert check["content_hash_matches"] is True and check["signature_matches"] is True


def test_m2_missing_file_fails_safely(client, student, recommender, evidence, verification):
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    sig = _evidence_signature(client, h, verification)
    for stored in settings.document_storage_dir.iterdir():
        stored.unlink()
    response = client.get(f"/signatures/{sig['signature_id']}/verify", headers=h)
    assert response.status_code == 200
    assert response.json()["valid"] is False and response.json()["files_intact"] is False


def test_m2_deleted_signed_record_fails_safely(client, student, recommender, evidence, verification, raw_db):
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    sig = _evidence_signature(client, h, verification)
    raw_db.execute("PRAGMA foreign_keys = OFF")
    raw_db.execute("DROP TRIGGER trg_verification_evidence_delete_guard")
    raw_db.execute("DROP TRIGGER trg_evidence_justification_delete_guard")
    raw_db.execute("DELETE FROM VerificationEvidenceJustification")
    raw_db.execute("DELETE FROM VerificationEvidence")
    raw_db.commit()
    # The student's ownership came from the deleted rows: 404, never a 500.
    assert client.get(f"/signatures/{sig['signature_id']}/verify", headers=h).status_code == 404
    # The assigned recommender can still check it: fails safely.
    response = client.get(f"/signatures/{sig['signature_id']}/verify", headers=recommender[1])
    assert response.status_code == 200
    assert response.json()["valid"] is False and "no longer exists" in response.json()["detail"]


def test_m2_recommendation_document_tampering_detected(client, student, recommender, skill, experience, evidence, verification):
    _, rh = recommender
    doc = upload_pdf(client, rh, content=b"%PDF-1.4 recommendation letter")
    rec = client.post("/recommendations", headers=rh, json={
        "experience_id": experience["experience_id"], "content": "Reliable", "skill_ids": [skill["skill_id"]]}).json()
    rid = rec["recommendation_id"]
    assert client.post(f"/recommendations/{rid}/documents", headers=rh, json={"document_id": doc["document_id"]}).status_code == 201
    final = client.post(f"/recommendations/{rid}/finalize", headers=rh).json()
    sig_id = final["signature"]["signature_id"]
    assert client.get(f"/signatures/{sig_id}/verify", headers=rh).json()["valid"] is True
    stored = [p for p in settings.document_storage_dir.iterdir() if p.read_bytes() == b"%PDF-1.4 recommendation letter"]
    stored[0].write_bytes(b"%PDF-1.4 altered letter")
    assert client.get(f"/signatures/{sig_id}/verify", headers=rh).json()["valid"] is False


# --- M5: account deletion cancels open verifications ---------------------------------


def test_m5_student_deletion_cancels_drafts_with_history(client, student, recommender, evidence, verification):
    """Former probe P8: recommender could still complete after the student left."""
    _prepare_completable(client, student, recommender, evidence, verification)
    assert client.delete("/accounts/me", headers=student[1]).status_code == 204
    vid = verification["verification_id"]
    view = client.get(f"/verifications/{vid}", headers=recommender[1]).json()
    assert view["status"] == "CANCELLED"
    assert client.post(f"/verifications/{vid}/complete", headers=recommender[1]).status_code == 409
    last = client.get(f"/verifications/{vid}/history", headers=recommender[1]).json()[-1]
    assert last["event_type"] == "CANCELLED" and last["actor_student_id"] == student[0]
    assert "deleted their account" in last["description"]


def test_m5_recommender_deletion_cancels_their_drafts(client, student, recommender, evidence, verification):
    assert client.delete("/accounts/me", headers=recommender[1]).status_code == 204
    vid = verification["verification_id"]
    assert client.get(f"/verifications/{vid}", headers=student[1]).json()["status"] == "CANCELLED"
    last = client.get(f"/verifications/{vid}/history", headers=student[1]).json()[-1]
    assert last["event_type"] == "CANCELLED" and last["actor_recommender_id"] == recommender[0]


def test_m5_completed_verifications_and_signatures_survive_deletion(client, student, recommender, other_recommender, experience, evidence, verification, raw_db):
    _prepare_completable(client, student, recommender, evidence, verification)
    _complete(client, recommender, verification)
    _, h = student
    second = _new_evidence(client, h, experience["experience_id"])
    draft = _request(client, h, other_recommender[0], [second["evidence_id"]])

    assert client.delete("/accounts/me", headers=recommender[1]).status_code == 204
    statuses = dict(raw_db.execute("SELECT verification_id, status FROM Verification").fetchall())
    assert statuses[verification["verification_id"]] == "COMPLETED"
    assert statuses[draft["verification_id"]] == "DRAFT"  # another recommender's draft is untouched
    sig = _evidence_signature(client, h, verification)
    assert client.get(f"/signatures/{sig['signature_id']}/verify", headers=h).json()["valid"] is True
