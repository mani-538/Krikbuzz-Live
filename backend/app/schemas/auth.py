"""Pydantic schemas for authentication endpoints."""

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    """Request payload for POST /api/auth/signup."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()

    @field_validator("name", mode="after")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Trim whitespace and reject blank-only names."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank")
        return cleaned


class LoginRequest(BaseModel):
    """Request payload for POST /api/auth/login."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()


class UserPublic(BaseModel):
    """Safe user representation excluding password hashes and internal secrets."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    role: str


class SignupResponse(BaseModel):
    """Response payload for POST /api/auth/signup."""

    user: UserPublic


class LoginResponse(BaseModel):
    """Response payload for POST /api/auth/login."""

    token: str
    user: UserPublic
