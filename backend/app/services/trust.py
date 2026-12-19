"""Confidence score of a student's skill: documented, explainable, recomputed.

The score is NOT stored: it is recomputed from the evidence each time, so it
can never drift from the data it is based on.

For a student S and a skill K, look at S's experiences linked to K
(ExperienceSkill), then count:

| Component              | What counts                                                        | Points   | Cap |
|------------------------|--------------------------------------------------------------------|----------|-----|
| Verification           | DISTINCT recommenders who ACCEPTED (and signed) at least one       | 25 each  | 50  |
|                        | evidence in a COMPLETED verification                               |          |     |
| Endorsement            | DISTINCT recommenders with a FINALIZED + signed recommendation     | 20 each  | 40  |
|                        | that names K, on one of S's experiences                            |          |     |
| Self-declared evidence | evidence on those experiences that is not verified (nor rejected)  | 5 each   | 10  |

confidence_score = sum of the capped components (0..100).

Design choices:
- Third-party verification weighs far more than self-declaration.
- Audit fix M4: both third-party components count DISTINCT recommenders, so
  one recommender can contribute at most 25 + 20 = 45 points, however many
  evidence items they verify. Reaching more requires several independent people.
- `level` (BEGINNER..EXPERT) is the student's own claim and is NOT part of
  the score: confidence measures credibility, not proficiency.

Limitation (audit H2, NOT fixed): recommender accounts are not identity-
verified. A student who controls two recommender accounts can still inflate
the score. That is why the response lists WHO verified/endorsed and carries
an explicit disclaimer: the score is not proof of real-world identity.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DigitalSignature,
    Evidence,
    Experience,
    ExperienceSkill,
    Recommendation,
    RecommendationSkill,
    Verification,
    VerificationEvidence,
)
from app.services.signatures import IDENTITY_DISCLAIMER, recommender_identity

VERIFIER_POINTS, VERIFIER_CAP = 25, 50
ENDORSEMENT_POINTS, ENDORSEMENT_CAP = 20, 40
SELF_DECLARED_POINTS, SELF_DECLARED_CAP = 5, 10


def skill_trust(db: Session, student_id: int, skill_id: int) -> dict:
    experience_ids = select(ExperienceSkill.experience_id).join(
        Experience, Experience.experience_id == ExperienceSkill.experience_id
    ).where(ExperienceSkill.skill_id == skill_id).where(Experience.student_id == student_id)

    evidence_ids = set(db.scalars(
        select(Evidence.evidence_id).where(Evidence.experience_id.in_(experience_ids))
    ))

    rows = db.execute(
        select(VerificationEvidence.evidence_id, Verification.status, VerificationEvidence.result,
               DigitalSignature.signature_id, Verification.recommender_id)
        .join(Verification, Verification.verification_id == VerificationEvidence.verification_id)
        .outerjoin(DigitalSignature,
                   (DigitalSignature.verification_id == VerificationEvidence.verification_id)
                   & (DigitalSignature.evidence_id == VerificationEvidence.evidence_id))
        .where(VerificationEvidence.evidence_id.in_(evidence_ids))
    ).all() if evidence_ids else []

    accepted = [(e, rid) for e, status, result, sig, rid in rows
                if status == "COMPLETED" and result == "ACCEPTED" and sig]
    verified = {e for e, _ in accepted}
    verifier_ids = sorted({rid for _, rid in accepted})
    pending = {e for e, status, _, _, _ in rows if status == "DRAFT"} - verified
    rejected = {e for e, status, result, _, _ in rows if status == "COMPLETED" and result == "REJECTED"} - verified
    self_declared = evidence_ids - verified - rejected

    endorser_ids = sorted(set(db.scalars(
        select(Recommendation.recommender_id)
        .join(RecommendationSkill, RecommendationSkill.recommendation_id == Recommendation.recommendation_id)
        .join(DigitalSignature, DigitalSignature.recommendation_id == Recommendation.recommendation_id)
        .where(Recommendation.status == "FINALIZED")
        .where(RecommendationSkill.skill_id == skill_id)
        .where(Recommendation.experience_id.in_(experience_ids))
    )))

    verifier_points = min(len(verifier_ids) * VERIFIER_POINTS, VERIFIER_CAP)
    endorsement_points = min(len(endorser_ids) * ENDORSEMENT_POINTS, ENDORSEMENT_CAP)
    self_points = min(len(self_declared) * SELF_DECLARED_POINTS, SELF_DECLARED_CAP)
    return {
        "verified_evidence_count": len(verified),
        "verifying_recommender_count": len(verifier_ids),
        "verified_evidence_points": verifier_points,
        "endorsing_recommender_count": len(endorser_ids),
        "endorsement_points": endorsement_points,
        "self_declared_evidence_count": len(self_declared),
        "self_declared_points": self_points,
        "pending_evidence_count": len(pending),
        "rejected_evidence_count": len(rejected),
        "confidence_score": verifier_points + endorsement_points + self_points,
        "verified_by": [recommender_identity(db, rid) for rid in verifier_ids],
        "endorsed_by": [recommender_identity(db, rid) for rid in endorser_ids],
        "explanation": (
            f"{len(verifier_ids)} distinct verifying recommender(s) x{VERIFIER_POINTS} (max {VERIFIER_CAP}) + "
            f"{len(endorser_ids)} distinct endorsing recommender(s) x{ENDORSEMENT_POINTS} (max {ENDORSEMENT_CAP}) + "
            f"{len(self_declared)} self-declared evidence x{SELF_DECLARED_POINTS} (max {SELF_DECLARED_CAP})"
        ),
        "identity_disclaimer": IDENTITY_DISCLAIMER,
    }
