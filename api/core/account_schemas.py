from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from core.bodies import Body
from core.security import LONGEST_PASSWORD

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
# Length rules for new passwords are checked in the service, so the reason can be explained.
Password = Annotated[str, StringConstraints(min_length=1, max_length=LONGEST_PASSWORD)]
Token = Annotated[str, StringConstraints(min_length=20, max_length=100)]


class SignUp(Body):
    full_name: Name
    email: EmailStr
    password: Password
    locale: Literal["en", "sw"] = "en"


class SignInBody(Body):
    email: EmailStr
    password: Password


class EmailOnly(Body):
    email: EmailStr


class TokenAndPassword(Body):
    token: Token
    password: Password


class PasswordOnly(Body):
    password: Password


class Code(Body):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=20)]


class Message(BaseModel):
    message: str


class Me(BaseModel):
    id: UUID
    full_name: str
    email: str
    locale: str
    is_admin: bool
    is_owner: bool
    two_step_on: bool
    hq_open: bool
    """True only for an admin who has just entered a two-step code."""


class SignInResult(BaseModel):
    me: Me | None
    """Nothing when a two-step code is still needed. Until then the person is not signed in."""


class TwoStepStart(BaseModel):
    secret: str
    address: str
    """For the QR code."""


class RecoveryCodes(BaseModel):
    codes: list[str] = Field(description="Shown once. Each code works once.")


class LoginRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    user_id: UUID | None
    typed_email: str | None
    result: str
    address: str | None
    user_agent: str | None


class LoginRecords(BaseModel):
    items: list[LoginRecord]
    next: UUID | None
