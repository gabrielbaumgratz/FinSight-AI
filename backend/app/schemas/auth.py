"""Contratos de autenticação, usuários e organizações."""

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import Role


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    organization_name: str | None = Field(default=None, max_length=200)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or all(c.isalpha() for c in v):
            raise ValueError("Password must mix letters with digits or symbols")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - tipo do token, não segredo
    expires_in: int


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str


class MembershipOut(BaseModel):
    organization: OrganizationOut
    role: Role


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    full_name: str


class MeResponse(UserOut):
    memberships: list[MembershipOut]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)


class MemberAdd(BaseModel):
    email: EmailStr
    role: Role = Role.VIEWER


class MemberOut(BaseModel):
    user: UserOut
    role: Role


class MemberUpdate(BaseModel):
    role: Role
