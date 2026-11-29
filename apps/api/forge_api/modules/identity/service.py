from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from forge_api.core.config import get_settings
from forge_api.core.errors import Conflict, Forbidden, NotFound, Unauthorized
from forge_api.core.security import verify_password
from forge_api.core.types import utcnow
from forge_api.modules.identity.models import Company, Role, User

# Demo personas are resolved by e-mail and must belong to a seeded demo user (is_demo = true).
DEMO_PERSONAS = [
    {"key": "alpha-buyer", "email": "lena.hoffmann@alpha-automation.example", "label": "Buyer · Company Alpha",
     "blurb": "Browses the catalogue, sees Alpha's negotiated prices, creates quotes and orders."},
    {"key": "alpha-approver", "email": "markus.weber@alpha-automation.example", "label": "Approver · Company Alpha",
     "blurb": "Reviews and approves quotations submitted by Alpha buyers."},
    {"key": "alpha-admin", "email": "sofia.keller@alpha-automation.example", "label": "Company Admin · Company Alpha",
     "blurb": "Manages Alpha users and views Alpha contracts and spend."},
    {"key": "beta-buyer", "email": "jan.devries@beta-industrial.example", "label": "Buyer · Company Beta",
     "blurb": "A different tenant with different contract prices. Used to demonstrate tenant isolation."},
    {"key": "platform-operator", "email": "ops@forgecommerce-demo.example", "label": "Platform Operator (demo console)",
     "blurb": "Opens the Enterprise Admin Console: orders, inventory, ERP monitor and fault injection. Demo data only."},
]


def get_user(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.execute(select(User).where(func.lower(User.email) == email.lower())).scalar_one_or_none()
    # Uniform failure: never reveal whether the e-mail exists. Users without a password hash cannot log in by password.
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        raise Unauthorized("Invalid e-mail or password")
    user.last_login_at = utcnow()
    return user


def demo_login(db: Session, persona_key: str) -> User:
    if not get_settings().demo_mode:
        raise Forbidden("Demo mode is disabled in this environment", code="DEMO_DISABLED")
    persona = next((p for p in DEMO_PERSONAS if p["key"] == persona_key), None)
    if persona is None:
        raise NotFound("Unknown demo persona")
    user = db.execute(select(User).where(func.lower(User.email) == persona["email"], User.is_demo.is_(True))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise NotFound("Demo persona is not seeded")
    user.last_login_at = utcnow()
    return user


def list_company_users(db: Session, company_id: uuid.UUID) -> list[User]:
    return list(db.execute(select(User).where(User.company_id == company_id).order_by(User.full_name)).scalars())


def update_company_user(db: Session, admin: User, user_id: uuid.UUID, *, role: str | None, is_active: bool | None) -> User:
    target = db.execute(select(User).where(User.id == user_id, User.company_id == admin.company_id)).scalar_one_or_none()
    if target is None:
        raise NotFound("User not found")  # also hides users of other tenants
    if role is not None:
        if role not in {Role.BUYER.value, Role.APPROVER.value, Role.COMPANY_ADMIN.value}:
            raise Conflict("Role cannot be assigned by a company administrator", code="ROLE_NOT_ASSIGNABLE")
        target.role = role
    if is_active is not None:
        if target.id == admin.id and not is_active:
            raise Conflict("You cannot deactivate your own account", code="SELF_DEACTIVATION")
        target.is_active = is_active
    return target


def get_company(db: Session, company_id: uuid.UUID) -> Company:
    c = db.get(Company, company_id)
    if c is None:
        raise NotFound("Company not found")
    return c
