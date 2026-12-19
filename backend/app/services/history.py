"""Append-only verification history (audit trail).

Only this function writes to VerificationHistory. It never commits: the
history row is saved in the SAME transaction as the action it describes, so
an action can never be saved without its history entry (or the reverse).
The schema triggers `trg_history_no_update` / `trg_history_no_delete` make
the table append-only at database level.
"""

from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.models import VerificationHistory


def record(
    db: Session,
    verification_id: int,
    actor: CurrentUser | None,
    event_type: str,
    description: str | None = None,
) -> None:
    db.add(
        VerificationHistory(
            verification_id=verification_id,
            actor_student_id=actor.id if actor and actor.is_student else None,
            actor_recommender_id=actor.id if actor and actor.is_recommender else None,
            event_type=event_type,
            description=description,
        )
    )
