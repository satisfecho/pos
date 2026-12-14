"""Staff price-promotion CRUD (#322). Paths stay under /promos."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from . import models
from . import promo_service as promo_svc
from .db import get_session
from .permissions import Permission, require_permission

router = APIRouter()


@router.get("")
def list_promos(
    current_user: Annotated[models.User, Depends(require_permission(Permission.PROMO_READ))],
    session: Session = Depends(get_session),
    include_disabled: bool = Query(default=True),
) -> list[dict]:
    q = select(models.PricePromotion).where(
        models.PricePromotion.tenant_id == current_user.tenant_id
    )
    if not include_disabled:
        q = q.where(models.PricePromotion.enabled == True)  # noqa: E712
    rows = session.exec(q.order_by(models.PricePromotion.id.desc())).all()
    return [promo_svc.promo_to_dict(p) for p in rows]


@router.post("")
def create_promo(
    body: models.PricePromotionCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PROMO_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    promo = models.PricePromotion(
        tenant_id=current_user.tenant_id,
        name="",
        percent_off=1,
        category="",
    )
    promo_svc.validate_and_apply_body(promo, body, creating=True)
    session.add(promo)
    session.commit()
    session.refresh(promo)
    return promo_svc.promo_to_dict(promo)


@router.put("/{promo_id}")
def update_promo(
    promo_id: int,
    body: models.PricePromotionUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PROMO_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    promo = session.get(models.PricePromotion, promo_id)
    if not promo or promo.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Promo not found")
    promo_svc.validate_and_apply_body(promo, body, creating=False)
    session.add(promo)
    session.commit()
    session.refresh(promo)
    return promo_svc.promo_to_dict(promo)


@router.delete("/{promo_id}")
def delete_promo(
    promo_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PROMO_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    promo = session.get(models.PricePromotion, promo_id)
    if not promo or promo.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Promo not found")
    # Soft-disable so order_item.promo_id FK stays valid
    promo.enabled = False
    promo.updated_at = datetime.now(timezone.utc)
    session.add(promo)
    session.commit()
    return {"ok": True, "id": promo_id, "enabled": False}
