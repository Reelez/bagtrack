from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserOut

# bcrypt only uses the first 72 bytes; longer inputs are rejected explicitly.
_BCRYPT_MAX_BYTES = 72


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=_BCRYPT_MAX_BYTES)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
    expires_in: int
    user: UserOut
