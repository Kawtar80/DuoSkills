from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token
from app.crud import accounts
from app.dependencies.auth import CurrentUser, get_current_user, require_student
from app.schemas.account import (
    AccountOut,
    AccountUpdateIn,
    LoginIn,
    PasswordChangeIn,
    RecommenderPublicOut,
    RegisterIn,
    TokenOut,
)
from app.schemas.common import Email

router = APIRouter(tags=["Authentication & accounts"])


@router.post("/auth/register/student", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def register_student(body: RegisterIn, db: Session = Depends(get_db)):
    account = accounts.register(db, "student", body.name, body.email, body.password)
    return accounts.to_account_dict("student", account)


@router.post("/auth/register/recommender", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def register_recommender(body: RegisterIn, db: Session = Depends(get_db)):
    account = accounts.register(db, "recommender", body.name, body.email, body.password)
    return accounts.to_account_dict("recommender", account)


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    """Exchange email + password + role for a bearer access token.

    Copy `access_token` into the **Authorize** button of /docs.
    """
    account = accounts.authenticate(db, body.role, body.email, body.password)
    if account is None:
        # Same message for unknown email, wrong password and inactive account.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    token, expires_in = create_access_token(body.role, accounts.account_id(account))
    return {"access_token": token, "expires_in": expires_in, "role": body.role}


@router.get("/accounts/me", response_model=AccountOut)
def read_me(user: CurrentUser = Depends(get_current_user)):
    return accounts.to_account_dict(user.role, user.account)


@router.patch("/accounts/me", response_model=AccountOut)
def update_me(body: AccountUpdateIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    account = accounts.update_name(db, user.account, body.name)
    return accounts.to_account_dict(user.role, account)


@router.post("/accounts/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: PasswordChangeIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    accounts.change_password(db, user.account, body.current_password, body.new_password)


@router.delete("/accounts/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete my account: personal data is anonymized, the audit trail is kept."""
    accounts.delete_account(db, user.role, user.account)


@router.get("/recommenders/lookup", response_model=RecommenderPublicOut)
def lookup_recommender(
    email: Email = Query(...),
    _: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Find an active recommender by exact email (to request a verification)."""
    return accounts.lookup_active_recommender(db, email)
