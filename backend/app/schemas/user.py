"""Pydantic schemas for user auth and profile."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)  # column is VARCHAR(255)

    @field_validator("email", mode="before")
    @classmethod
    def _normalise_email(cls, value):
        """Trim and lower-case, so Alice@x.com and alice@x.com are one account (CC-054)."""
        return value.strip().lower() if isinstance(value, str) else value


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
