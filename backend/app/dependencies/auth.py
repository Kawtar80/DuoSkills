"""FastAPI dependencies that identify the caller and check their role.

Authentication ("who are you?") happens here. Authorization on individual
records ("may you touch THIS evidence?") happens in the CRUD/service layer,
because it needs the record itself.
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import Recommender, Student

_bearer = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login")


@dataclass
class CurrentUser:
    role: str  # "student" or "recommender"
    id: int
    account: Student | Recommender

    @property
    def is_student(self) -> bool:
        return self.role == "student"

    @property
    def is_recommender(self) -> bool:
        return self.role == "recommender"


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated or invalid token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """Validate the bearer token and load the account.

    The account is re-read on every request, so a disabled or deleted
    account is locked out immediately, even with a token that has not expired.
    """
    if credentials is None:
        raise _unauthorized()
    decoded = decode_access_token(credentials.credentials)
    if decoded is None:
        raise _unauthorized()
    role, account_id = decoded
    model = Student if role == "student" else Recommender
    account = db.get(model, account_id)
    if account is None or account.status != "ACTIVE":
        raise _unauthorized()
    return CurrentUser(role=role, id=account_id, account=account)


def require_student(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_student:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This action is reserved for students")
    return user


def require_recommender(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_recommender:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This action is reserved for recommenders"
        )
    return user
