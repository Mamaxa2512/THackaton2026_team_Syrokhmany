"""Pydantic schemas for the `auth` domain."""

from datetime import datetime
from typing import Self

from pydantic import EmailStr, Field, model_validator

from app.core.schemas import CamelModel
from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.users.schemas import UserProfileRead


class VerificationCodeCreate(CamelModel):
    email: EmailStr


class VerificationCodeRead(CamelModel):
    expires_at: datetime


class SessionCreate(CamelModel):
    email: EmailStr
    code: str | None = Field(default=None, pattern=r"^\d{8}$")
    password: str | None = Field(default=None, min_length=1, max_length=PASSWORD_MAX_LENGTH)

    @model_validator(mode="after")
    def exactly_one_credential(self) -> Self:
        if (self.code is None) == (self.password is None):
            raise ValueError("Provide either a code or a password")
        return self


class SessionRead(CamelModel):
    user: UserProfileRead
    expires_at: datetime


class PasswordResetCreate(CamelModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{8}$")
    new_password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
    )
