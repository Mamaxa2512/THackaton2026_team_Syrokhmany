"""Pydantic schemas for the `auth` domain."""

from datetime import datetime

from pydantic import EmailStr, Field

from app.core.schemas import CamelModel
from app.users.schemas import UserRead


class VerificationCodeCreate(CamelModel):
    email: EmailStr


class VerificationCodeRead(CamelModel):
    expires_at: datetime


class SessionCreate(CamelModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{8}$")


class SessionRead(CamelModel):
    user: UserRead
    expires_at: datetime
