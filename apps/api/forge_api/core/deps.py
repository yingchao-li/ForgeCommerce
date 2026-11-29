from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from forge_api.core.db import get_db
from forge_api.core.errors import Forbidden, Unauthorized
from forge_api.core.security import decode_access_token
from forge_api.modules.identity.models import Role, User

bearer = HTTPBearer(auto_error=False, description="Access token from /auth/login or /auth/demo-login")

TENANT_ROLES = {Role.BUYER.value, Role.APPROVER.value, Role.COMPANY_ADMIN.value}


def get_current_user(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: Annotated[Session, Depends(get_db)]) -> User:
    """Authentication. The token only names the user: role and tenant are ALWAYS re-read from the database, so a
    tampered or stale claim can never widen access, and deactivation takes effect immediately."""
    if creds is None:
        raise Unauthorized("Authentication required")
    user = db.get(User, decode_access_token(creds.credentials))
    if user is None or not user.is_active:
        raise Unauthorized("Account not found or deactivated")
    return user


def require_roles(*roles: Role):  # type: ignore[no-untyped-def]
    allowed = {r.value for r in roles}

    def dep(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in allowed:
            raise Forbidden("Your role does not permit this action", code="ROLE_FORBIDDEN",
                            details={"required": sorted(allowed)})
        return user
    return dep


def tenant_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role not in TENANT_ROLES:
        raise Forbidden("This endpoint is for customer accounts", code="TENANT_ROLE_REQUIRED")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
TenantUser = Annotated[User, Depends(tenant_user)]
CompanyAdmin = Annotated[User, Depends(require_roles(Role.COMPANY_ADMIN))]
PlatformAdmin = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN))]
DB = Annotated[Session, Depends(get_db)]
