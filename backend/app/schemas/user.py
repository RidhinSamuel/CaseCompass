"""Pydantic schemas for user auth and profile."""
import unicodedata
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from pydantic.networks import validate_email

from app.core.text_safety import reject_nul


def normalise_email(value: str) -> str:
    """The one email normalisation, used by register and login (CC-054, T-A3-5).

    Trim and lower-case, then let `email-validator` (through pydantic) apply its own
    normalisation: Unicode NFC for the local part and the domain, so an address typed in
    decomposed form ("cafe" + combining accent) is the same account as the precomposed one.
    Text that is not a valid address is returned trimmed, lower-cased and NFC only; the caller
    decides what to do with it (register rejects it, login finds no such user).
    """
    cleaned = value.strip().lower()
    try:
        return validate_email(cleaned)[1]
    except ValueError:
        return unicodedata.normalize("NFC", cleaned)


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)  # column is VARCHAR(255)

    @field_validator("email", mode="before")
    @classmethod
    def _normalise_email(cls, value):
        """Trim and lower-case, so Alice@x.com and alice@x.com are one account (CC-054)."""
        return normalise_email(value) if isinstance(value, str) else value

    @field_validator("full_name")
    @classmethod
    def _full_name_no_nul(cls, value: str | None) -> str | None:
        return reject_nul(value, "full_name")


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
