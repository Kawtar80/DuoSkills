"""Student and Recommender accounts.

Both tables have the same columns, so one set of functions handles both,
selected by `role`.
"""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.database import commit_or_conflict, utc_now_iso
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.security import hash_password, verify_password
from app.dependencies.auth import CurrentUser
from app.models import Recommender, Student, Verification, VerificationEvidence
from app.services import history

# An unusable password hash: verify_password() can never match it.
_DISABLED_PASSWORD_HASH = "!disabled"


def model_for(role: str) -> type[Student] | type[Recommender]:
    return Student if role == "student" else Recommender


def account_id(account: Student | Recommender) -> int:
    return account.student_id if isinstance(account, Student) else account.recommender_id


def to_account_dict(role: str, account: Student | Recommender) -> dict:
    return {
        "id": account_id(account),
        "role": role,
        "name": account.name,
        "email": account.email,
        "status": account.status,
    }


def get_by_email(db: Session, role: str, email: str):
    model = model_for(role)
    # The column is COLLATE NOCASE, but we compare lowercased anyway.
    return db.scalar(select(model).where(func.lower(model.email) == email.lower()))


def register(db: Session, role: str, name: str, email: str, password: str):
    """Create an account with a hashed password. 409 if the email is taken."""
    if get_by_email(db, role, email) is not None:
        raise ConflictError("An account with this email already exists")
    account = model_for(role)(name=name, email=email, password_hash=hash_password(password))
    db.add(account)
    commit_or_conflict(db)
    db.refresh(account)
    return account


def authenticate(db: Session, role: str, email: str, password: str):
    """Return the ACTIVE account matching the credentials, or None.

    The caller must answer with the same generic error in every failure case,
    so attackers cannot learn which emails exist.
    """
    account = get_by_email(db, role, email)
    if not verify_password(password, account.password_hash if account else None):
        return None
    if account.status != "ACTIVE":
        return None
    return account


def update_name(db: Session, account, name: str):
    account.name = name
    commit_or_conflict(db)
    db.refresh(account)
    return account


def change_password(db: Session, account, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, account.password_hash):
        raise BadRequestError("Current password is incorrect")
    account.password_hash = hash_password(new_password)
    commit_or_conflict(db)


def _cancel_open_verifications(db: Session, role: str, ident: int) -> None:
    """Cancel (no commit) every DRAFT verification the account takes part in:
    as the student who submitted the evidence, or as the assigned recommender."""
    query = select(Verification).where(Verification.status == "DRAFT")
    if role == "student":
        query = query.where(
            exists()
            .where(VerificationEvidence.verification_id == Verification.verification_id)
            .where(VerificationEvidence.submitted_by_student_id == ident)
        )
    else:
        query = query.where(Verification.recommender_id == ident)
    actor = CurrentUser(role=role, id=ident, account=None)
    for verification in db.scalars(query).all():
        verification.status = "CANCELLED"
        history.record(db, verification.verification_id, actor, "CANCELLED",
                       f"Automatically cancelled: the {role} deleted their account")
    db.flush()


def delete_account(db: Session, role: str, account) -> None:
    """Delete an account by ANONYMIZING it (never a physical DELETE).

    Why: the account is referenced by experiences, evidence, verification
    history and signatures (all ON DELETE RESTRICT). Physically deleting it
    would either fail or destroy the audit trail. Instead we erase personal
    data (name, email, password) and keep the anonymous row so history stays
    consistent. The schema's trigger only allows
    ACTIVE -> DELETION_PENDING -> ANONYMIZED, so we follow both steps
    inside ONE transaction.

    Audit fix M5: the account's open (DRAFT) verifications are cancelled
    first, each with a CANCELLED history entry, in the SAME transaction, so
    nobody can complete or sign a verification for a deleted account.
    """
    _cancel_open_verifications(db, role, account_id(account))
    now = utc_now_iso()
    account.status = "DELETION_PENDING"
    account.deletion_requested_at = now
    db.flush()  # trigger checks ACTIVE/DISABLED -> DELETION_PENDING

    ident = account_id(account)
    account.status = "ANONYMIZED"
    account.deleted_at = now
    account.anonymized_at = now
    account.name = "Anonymized user"
    account.email = f"anonymized-{role}-{ident}@deleted.invalid"
    account.password_hash = _DISABLED_PASSWORD_HASH
    commit_or_conflict(db)


def lookup_active_recommender(db: Session, email: str) -> Recommender:
    """Find a recommender by exact email, so a student can choose who verifies."""
    recommender = get_by_email(db, "recommender", email)
    if recommender is None or recommender.status != "ACTIVE":
        raise NotFoundError("Recommender not found")
    return recommender
