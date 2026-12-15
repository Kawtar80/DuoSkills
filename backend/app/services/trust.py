"""Confidence score of a student's skill: documented, explainable, recomputed.

The score is NOT stored: it is recomputed from the evidence each time, so it
can never drift from the data it is based on.

For a student S and a skill K, look at S's experiences linked to K
(ExperienceSkill), then count:

| Component                     | What counts                                                     | Points        | Cap |
|-------------------------------|-----------------------------------------------------------------|---------------|-----|
| Verified evidence             | evidence ACCEPTED in a COMPLETED verification AND signed         | 25 each       | 50  |
| Endorsements                  | distinct recommenders with a FINALIZED + signed recommendation   | 20 each       | 40  |
|                               | that names K, on one of S's experiences                          |               |     |
| Self-declared evidence        | evidence on those experiences that is not verified               | 5 each        | 10  |

confidence_score = sum of the capped components (0..100).

Design choices:
- Third-party verification weighs far more than self-declaration.
- Endorsements count distinct recommenders, so one recommender writing many
  recommendations does not inflate the score.
- `level` (BEGINNER..EXPERT) is the student's own claim and is NOT part of
  the score: confidence measures credibility, not proficiency.
"""

from sqlalchemy import func, select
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

VERIFIED_POINTS, VERIFIED_CAP = 25, 50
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
               DigitalSignature.signature_id)
        .join(Verification, Verification.verification_id == VerificationEvidence.verification_id)
        .outerjoin(DigitalSignature,
                   (DigitalSignature.verification_id == VerificationEvidence.verification_id)
                   & (DigitalSignature.evidence_id == VerificationEvidence.evidence_id))
        .where(VerificationEvidence.evidence_id.in_(evidence_ids))
    ).all() if evidence_ids else []

    verified = {e for e, status, result, sig in rows if status == "COMPLETED" and result == "ACCEPTED" and sig}
    pending = {e for e, status, _, _ in rows if status == "DRAFT"} - verified
    rejected = {e for e, status, result, _ in rows if status == "COMPLETED" and result == "REJECTED"} - verified
    self_declared = evidence_ids - verified - rejected

    endorsers = db.scalar(
        select(func.count(func.distinct(Recommendation.recommender_id)))
        .join(RecommendationSkill, RecommendationSkill.recommendation_id == Recommendation.recommendation_id)
        .join(DigitalSignature, DigitalSignature.recommendation_id == Recommendation.recommendation_id)
        .where(Recommendation.status == "FINALIZED")
        .where(RecommendationSkill.skill_id == skill_id)
        .where(Recommendation.experience_id.in_(experience_ids))
    ) or 0

    verified_points = min(len(verified) * VERIFIED_POINTS, VERIFIED_CAP)
    endorsement_points = min(endorsers * ENDORSEMENT_POINTS, ENDORSEMENT_CAP)
    self_points = min(len(self_declared) * SELF_DECLARED_POINTS, SELF_DECLARED_CAP)
    score = verified_points + endorsement_points + self_points
    return {
        "verified_evidence_count": len(verified),
        "verified_evidence_points": verified_points,
        "endorsing_recommender_count": endorsers,
        "endorsement_points": endorsement_points,
        "self_declared_evidence_count": len(self_declared),
        "self_declared_points": self_points,
        "pending_evidence_count": len(pending),
        "rejected_evidence_count": len(rejected),
        "confidence_score": score,
        "explanation": (
            f"{len(verified)} verified evidence x{VERIFIED_POINTS} (max {VERIFIED_CAP}) + "
            f"{endorsers} endorsing recommender(s) x{ENDORSEMENT_POINTS} (max {ENDORSEMENT_CAP}) + "
            f"{len(self_declared)} self-declared evidence x{SELF_DECLARED_POINTS} (max {SELF_DECLARED_CAP})"
        ),
    }
