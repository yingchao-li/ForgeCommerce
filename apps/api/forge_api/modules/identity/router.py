from __future__ import annotations

import uuid

from fastapi import APIRouter

from forge_api.core.config import get_settings
from forge_api.core.deps import DB, CompanyAdmin, CurrentUser, TenantUser
from forge_api.core.errors import Forbidden
from forge_api.core.security import create_access_token
from forge_api.modules.audit.models import record as audit
from forge_api.modules.identity import service
from forge_api.modules.identity.models import Role, User
from forge_api.modules.identity.schemas import (
    CompanyOut,
    DemoLoginIn,
    LoginIn,
    MeOut,
    PersonaOut,
    TokenOut,
    UserOut,
    UserPatch,
)

router = APIRouter(tags=["identity"])

PERMISSIONS: dict[str, list[str]] = {
    Role.BUYER.value: ["catalog:read", "cart:write", "quote:create", "order:create", "order:read"],
    Role.APPROVER.value: ["catalog:read", "cart:write", "quote:create", "quote:review", "order:create", "order:read"],
    Role.COMPANY_ADMIN.value: ["catalog:read", "cart:write", "quote:create", "quote:review", "order:create", "order:read", "company:manage"],
    Role.PLATFORM_ADMIN.value: ["admin:console", "inventory:manage", "contracts:manage", "erp:monitor", "erp:fault-inject", "demo:reset"],
}


def me_out(user: User) -> MeOut:
    return MeOut(user=UserOut.model_validate(user), company=CompanyOut.model_validate(user.company),
                 permissions=PERMISSIONS.get(user.role, []))


@router.get("/auth/personas", response_model=list[PersonaOut], summary="Demo role selector (disabled outside demo mode)")
def personas(db: DB) -> list[PersonaOut]:
    if not get_settings().demo_mode:
        raise Forbidden("Demo mode is disabled in this environment", code="DEMO_DISABLED")
    from sqlalchemy import func, select
    out = []
    for p in service.DEMO_PERSONAS:
        u = db.execute(select(User).where(func.lower(User.email) == p["email"], User.is_demo.is_(True))).scalar_one_or_none()
        if u:
            out.append(PersonaOut(key=p["key"], label=p["label"], blurb=p["blurb"], role=u.role, company=u.company.name))
    return out


@router.post("/auth/demo-login", response_model=TokenOut, summary="Sign in as a seeded demo persona (no password)")
def demo_login(body: DemoLoginIn, db: DB) -> TokenOut:
    user = service.demo_login(db, body.persona)
    audit(db, action="auth.demo_login", entity_type="user", entity_id=user.id, company_id=user.company_id, actor=user)
    db.commit()
    token, ttl = create_access_token(user.id)
    return TokenOut(access_token=token, expires_in=ttl, me=me_out(user))


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: DB) -> TokenOut:
    user = service.authenticate(db, body.email, body.password)
    audit(db, action="auth.login", entity_type="user", entity_id=user.id, company_id=user.company_id, actor=user)
    db.commit()
    token, ttl = create_access_token(user.id)
    return TokenOut(access_token=token, expires_in=ttl, me=me_out(user))


@router.get("/auth/me", response_model=MeOut)
def me(user: CurrentUser) -> MeOut:
    return me_out(user)


@router.get("/company", response_model=CompanyOut, tags=["company"])
def my_company(user: TenantUser) -> CompanyOut:
    return CompanyOut.model_validate(user.company)


@router.get("/companies/{company_id}/users", response_model=list[UserOut], tags=["company"])
def company_users(company_id: uuid.UUID, user: TenantUser, db: DB) -> list[UserOut]:
    # Path-supplied tenant ids are never trusted: they must equal the caller's own tenant.
    if company_id != user.company_id:
        raise Forbidden("You do not have access to this company", code="CROSS_TENANT_FORBIDDEN")
    return [UserOut.model_validate(u) for u in service.list_company_users(db, user.company_id)]


@router.patch("/company/users/{user_id}", response_model=UserOut, tags=["company"])
def patch_user(user_id: uuid.UUID, body: UserPatch, admin: CompanyAdmin, db: DB) -> UserOut:
    target = service.update_company_user(db, admin, user_id, role=body.role, is_active=body.is_active)
    audit(db, action="user.updated", entity_type="user", entity_id=target.id, company_id=admin.company_id, actor=admin,
          detail=body.model_dump(exclude_none=True))
    db.commit()
    return UserOut.model_validate(target)
