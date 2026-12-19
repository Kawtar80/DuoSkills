"""End-to-end: Student -> Skill -> Experience -> Evidence -> Verification
-> Justification + Document -> Authenticity -> Decision -> Completion
-> Signatures -> Recommendation -> Confidence score."""

from tests.conftest import upload_pdf


def _prepare_completable(client, student, recommender, evidence, verification):
    """Student attaches an authenticated document; recommender accepts."""
    _, s_headers = student
    _, r_headers = recommender
    vid, eid = verification["verification_id"], evidence["evidence_id"]

    doc = upload_pdf(client, s_headers)
    just = client.post(f"/verifications/{vid}/justifications", headers=s_headers, json={
        "description": "Signed attestation from the club president",
        "justification_type": "CORROBORATION",
        "evidence_ids": [eid],
        "document_ids": [doc["document_id"]],
    })
    assert just.status_code == 201, just.text
    assert client.patch(f"/documents/{doc['document_id']}/authenticity", headers=r_headers,
                        json={"authenticity_status": "AUTHENTIC"}).status_code == 200
    decision = client.post(f"/verifications/{vid}/evidences/{eid}/decision", headers=r_headers,
                           json={"result": "ACCEPTED", "decision_comment": "Confirmed with the club"})
    assert decision.status_code == 200, decision.text
    return doc


def test_full_trust_flow(client, student, recommender, skill, experience, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    vid, eid, sid = verification["verification_id"], evidence["evidence_id"], skill["skill_id"]
    assert client.post("/students/me/skills", headers=s_headers,
                       json={"skill_id": sid, "level": "ADVANCED"}).status_code == 201

    # Evidence is now locked and pending
    ev = client.get(f"/evidences/{eid}", headers=s_headers).json()
    assert ev["is_locked"] and ev["verification_status"] == "PENDING"

    # The recommender can see the evidence and the experience it was invited to verify
    assert client.get(f"/evidences/{eid}", headers=r_headers).status_code == 200
    assert client.get(f"/experiences/{experience['experience_id']}", headers=r_headers).status_code == 200

    _prepare_completable(client, student, recommender, evidence, verification)

    completed = client.post(f"/verifications/{vid}/complete", headers=r_headers)
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED" and completed.json()["completed_at"]

    # One signature per accepted evidence, and it verifies
    sigs = client.get(f"/verifications/{vid}/signatures", headers=s_headers).json()
    assert len(sigs) == 1 and sigs[0]["evidence_id"] == eid and sigs[0]["algorithm"] == "HMAC-SHA256"
    check = client.get(f"/signatures/{sigs[0]['signature_id']}/verify", headers=s_headers).json()
    assert check["valid"] is True

    assert client.get(f"/evidences/{eid}", headers=s_headers).json()["verification_status"] == "VERIFIED"

    # Complete audit trail, in order
    events = [h["event_type"] for h in client.get(f"/verifications/{vid}/history", headers=s_headers).json()]
    assert events == ["CREATED", "EVIDENCE_SUBMITTED", "DOCUMENT_ADDED", "JUSTIFICATION_ADDED",
                      "STATUS_CHANGED", "DECISION_RECORDED", "COMPLETED"]

    # Recommendation: draft invisible to student, finalize, signed
    rec = client.post("/recommendations", headers=r_headers, json={
        "experience_id": experience["experience_id"], "content": "Alice led the team with maturity.",
        "skill_ids": [sid]})
    assert rec.status_code == 201, rec.text
    rid = rec.json()["recommendation_id"]
    assert client.get(f"/recommendations/{rid}", headers=s_headers).status_code == 404
    final = client.post(f"/recommendations/{rid}/finalize", headers=r_headers)
    assert final.status_code == 200 and final.json()["signature"]["recommendation_id"] == rid
    assert client.get(f"/recommendations/{rid}", headers=s_headers).status_code == 200
    rec_sig = final.json()["signature"]["signature_id"]
    assert client.get(f"/signatures/{rec_sig}/verify", headers=s_headers).json()["valid"] is True

    # Confidence score: 1 verified evidence (25) + 1 endorsing recommender (20)
    trust = client.get(f"/students/me/skills/{sid}/trust", headers=s_headers).json()
    assert trust["verified_evidence_count"] == 1 and trust["endorsing_recommender_count"] == 1
    assert trust["confidence_score"] == 45


def test_cannot_complete_without_decision_or_authenticated_document(client, student, recommender, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    vid, eid = verification["verification_id"], evidence["evidence_id"]

    response = client.post(f"/verifications/{vid}/complete", headers=r_headers)
    assert response.status_code == 409 and "no final decision" in response.json()["detail"]

    client.post(f"/verifications/{vid}/evidences/{eid}/decision", headers=r_headers, json={"result": "ACCEPTED"})
    response = client.post(f"/verifications/{vid}/complete", headers=r_headers)
    assert response.status_code == 409 and "authenticated" in response.json()["detail"]

    # A document that is attached but NOT authenticated is not enough
    doc = upload_pdf(client, s_headers)
    client.post(f"/verifications/{vid}/justifications", headers=s_headers, json={
        "description": "proof", "justification_type": "EXPLANATION",
        "evidence_ids": [eid], "document_ids": [doc["document_id"]]})
    assert client.post(f"/verifications/{vid}/complete", headers=r_headers).status_code == 409


def test_rejection_requires_comment(client, recommender, evidence, verification):
    _, r_headers = recommender
    url = f"/verifications/{verification['verification_id']}/evidences/{evidence['evidence_id']}/decision"
    assert client.post(url, headers=r_headers, json={"result": "REJECTED"}).status_code == 422
    assert client.post(url, headers=r_headers, json={"result": "REJECTED", "decision_comment": "Unreadable"}).status_code == 200


def test_closed_verification_is_frozen(client, student, recommender, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    vid, eid = verification["verification_id"], evidence["evidence_id"]
    _prepare_completable(client, student, recommender, evidence, verification)
    assert client.post(f"/verifications/{vid}/complete", headers=r_headers).status_code == 200

    assert client.post(f"/verifications/{vid}/evidences/{eid}/decision", headers=r_headers,
                       json={"result": "REJECTED", "decision_comment": "changed my mind"}).status_code == 409
    assert client.post(f"/verifications/{vid}/cancel", headers=r_headers, json={"reason": "x"}).status_code == 409
    assert client.post(f"/verifications/{vid}/complete", headers=r_headers).status_code == 409
    assert client.post(f"/verifications/{vid}/justifications", headers=s_headers, json={
        "description": "late", "justification_type": "OTHER"}).status_code == 409
    # Evidence of a completed verification can never be changed or deleted
    assert client.patch(f"/evidences/{eid}", headers=s_headers, json={"description": "edited"}).status_code == 409
    assert client.delete(f"/evidences/{eid}", headers=s_headers).status_code == 409


def test_cancel_verification(client, student, recommender, evidence, verification):
    _, s_headers = student
    _, r_headers = recommender
    vid = verification["verification_id"]
    assert client.post(f"/verifications/{vid}/cancel", headers=s_headers, json={"reason": ""}).status_code == 422
    response = client.post(f"/verifications/{vid}/cancel", headers=s_headers, json={"reason": "Wrong recommender"})
    assert response.status_code == 200 and response.json()["status"] == "CANCELLED"
    assert client.post(f"/verifications/{vid}/complete", headers=r_headers).status_code == 409
    history = client.get(f"/verifications/{vid}/history", headers=r_headers).json()
    assert history[-1]["event_type"] == "CANCELLED" and history[-1]["description"] == "Wrong recommender"


def test_add_and_withdraw_evidence(client, student, experience, evidence, verification):
    _, s_headers = student
    vid = verification["verification_id"]
    second = client.post("/evidences", headers=s_headers, json={
        "experience_id": experience["experience_id"], "evidence_type": "OTHER"}).json()
    assert client.post(f"/verifications/{vid}/evidences", headers=s_headers,
                       json={"evidence_id": second["evidence_id"]}).status_code == 201
    assert client.post(f"/verifications/{vid}/evidences", headers=s_headers,
                       json={"evidence_id": second["evidence_id"]}).status_code == 409
    assert client.delete(f"/verifications/{vid}/evidences/{second['evidence_id']}", headers=s_headers).status_code == 200
    # Withdrawn evidence becomes editable again
    assert client.patch(f"/evidences/{second['evidence_id']}", headers=s_headers, json={"description": "ok"}).status_code == 200
    # The last evidence cannot be withdrawn
    assert client.delete(f"/verifications/{vid}/evidences/{evidence['evidence_id']}", headers=s_headers).status_code == 409


def test_verification_requires_evidence(client, student, recommender):
    _, s_headers = student
    recommender_id, _ = recommender
    assert client.post("/verifications", headers=s_headers,
                       json={"recommender_id": recommender_id, "evidence_ids": []}).status_code == 422


def test_cannot_choose_yourself_as_recommender(client, student, evidence):
    from tests.conftest import new_user
    _, s_headers = student
    same_person_id, _ = new_user(client, "recommender", "alice@example.com")
    response = client.post("/verifications", headers=s_headers,
                           json={"recommender_id": same_person_id, "evidence_ids": [evidence["evidence_id"]]})
    assert response.status_code == 409
