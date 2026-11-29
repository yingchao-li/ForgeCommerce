from __future__ import annotations

import uuid

from fastapi import APIRouter, Header, Response
from sqlalchemy import select

from forge_api.core.config import get_settings
from forge_api.core.deps import DB, TenantUser
from forge_api.core.errors import NotFound
from forge_api.modules.inventory import service
from forge_api.modules.inventory.models import Reservation
from forge_api.modules.inventory.schemas import ReservationIn, ReservationOut

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/availability/{product_id}")
def availability(product_id: uuid.UUID, db: DB, _: TenantUser) -> dict[str, int]:
    on_hand, reserved, available = service.availability(db, product_id)
    return {"on_hand": on_hand, "reserved": reserved, "available": available}


@router.post("/reservations", response_model=ReservationOut, status_code=201,
             summary="Place a time-limited stock hold (409 INSUFFICIENT_STOCK when the units are not available)")
def create_reservation(body: ReservationIn, user: TenantUser, db: DB, response: Response,
                       idempotency_key: str | None = Header(default=None, max_length=80)) -> ReservationOut:
    res = service.reserve(db, product_id=body.product_id, quantity=body.quantity, company_id=user.company_id,
                          user_id=user.id, ttl_minutes=get_settings().reservation_ttl_minutes, idempotency_key=idempotency_key)
    db.commit()
    return ReservationOut.model_validate(res)


def _own(db: DB, user: TenantUser, rid: uuid.UUID) -> Reservation:
    res = db.execute(select(Reservation).where(Reservation.id == rid, Reservation.company_id == user.company_id)).scalar_one_or_none()
    if res is None:
        raise NotFound("Reservation not found")
    return res


@router.post("/reservations/{reservation_id}/release", response_model=ReservationOut)
def release_reservation(reservation_id: uuid.UUID, user: TenantUser, db: DB) -> ReservationOut:
    _own(db, user, reservation_id)
    res = service.release(db, reservation_id)
    db.commit()
    return ReservationOut.model_validate(res)
