from app.schemas.common import Email, InputModel, Name, OutputModel, Password, Role


class RegisterIn(InputModel):
    name: Name
    email: Email
    password: Password


class LoginIn(InputModel):
    email: Email
    password: str
    role: Role


class TokenOut(OutputModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: Role


class AccountOut(OutputModel):
    """Never contains password_hash or deletion bookkeeping."""

    id: int
    role: Role
    name: str
    email: str
    status: str


class AccountUpdateIn(InputModel):
    name: Name


class PasswordChangeIn(InputModel):
    current_password: str
    new_password: Password


class RecommenderPublicOut(OutputModel):
    """What a student may see about a recommender (no email echo needed)."""

    recommender_id: int
    name: str
