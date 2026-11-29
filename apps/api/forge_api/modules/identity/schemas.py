from __future__ import annotations

import uuid

from pydantic import BaseModel, EmailStr

from forge_api.core.schemas import ORM


class CompanyOut(ORM):
    id: uuid.UUID
    name: str
    slug: str
    country: str
    currency: str
    is_operator: bool


class UserOut(ORM):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    job_title: str | None = None
    is_active: bool
    company_id: uuid.UUID


class MeOut(BaseModel):
    user: UserOut
    company: CompanyOut
    permissions: list[str]


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class DemoLoginIn(BaseModel):
    persona: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    me: MeOut


class PersonaOut(BaseModel):
    key: str
    label: str
    blurb: str
    role: str
    company: str


class UserPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None
