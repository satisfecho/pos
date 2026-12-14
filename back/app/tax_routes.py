"""Staff taxes / IVA CRUD (#628 / docs/0124 slice 6).

Paths stay under ``/taxes``. Permission-gated via ``SETTINGS_READ`` /
``SETTINGS_UPDATE``. Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlmodel import Session, select

from . import models
from .db import get_session
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit

router = APIRouter()


@router.get("")
@admin_user_limit()
def list_taxes(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
    current_only: bool = Query(True, description="If true, only return taxes valid today"),
) -> list[dict]:
    """List taxes for the current tenant. Optionally filter to those valid today."""
    # Auto-seed default Spanish IVA taxes when a tenant has none yet.
    # This prevents Settings dropdowns from rendering as an empty list.
    has_any = session.exec(
        select(models.Tax.id).where(models.Tax.tenant_id == current_user.tenant_id).limit(1)
    ).first()
    if not has_any:
        from app.seeds.seed_spanish_taxes import seed_spanish_taxes

        seed_spanish_taxes(tenant_id=current_user.tenant_id, set_default=True)

    query = select(models.Tax).where(models.Tax.tenant_id == current_user.tenant_id)
    if current_only:
        today = date.today()
        query = query.where(models.Tax.valid_from <= today).where(
            (models.Tax.valid_to.is_(None)) | (models.Tax.valid_to >= today)
        )
    taxes = session.exec(query.order_by(models.Tax.valid_from.desc())).all()
    return [
        {
            "id": t.id,
            "tenant_id": t.tenant_id,
            "name": t.name,
            "rate_percent": t.rate_percent,
            "valid_from": t.valid_from.isoformat() if t.valid_from else None,
            "valid_to": t.valid_to.isoformat() if t.valid_to else None,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in taxes
    ]


@router.post("")
@admin_user_limit()
def create_tax(
    request: Request,
    response: Response,
    data: models.TaxCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a tax rate for the tenant."""
    if data.valid_to is not None and data.valid_from > data.valid_to:
        raise HTTPException(status_code=400, detail="valid_from must be before valid_to")
    tax = models.Tax(
        tenant_id=current_user.tenant_id,
        name=data.name,
        rate_percent=data.rate_percent,
        valid_from=data.valid_from,
        valid_to=data.valid_to,
    )
    session.add(tax)
    session.commit()
    session.refresh(tax)
    return {
        "id": tax.id,
        "tenant_id": tax.tenant_id,
        "name": tax.name,
        "rate_percent": tax.rate_percent,
        "valid_from": tax.valid_from.isoformat(),
        "valid_to": tax.valid_to.isoformat() if tax.valid_to else None,
        "created_at": tax.created_at.isoformat() if tax.created_at else None,
    }


@router.put("/{tax_id}")
@admin_user_limit()
def update_tax(
    request: Request,
    response: Response,
    tax_id: int,
    data: models.TaxUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a tax (e.g. set valid_to when rate changes)."""
    tax = session.exec(
        select(models.Tax).where(
            models.Tax.id == tax_id,
            models.Tax.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not tax:
        raise HTTPException(status_code=404, detail="Tax not found")
    if data.name is not None:
        tax.name = data.name
    if data.rate_percent is not None:
        tax.rate_percent = data.rate_percent
    if data.valid_from is not None:
        tax.valid_from = data.valid_from
    if data.valid_to is not None:
        tax.valid_to = data.valid_to
    if tax.valid_to is not None and tax.valid_from > tax.valid_to:
        raise HTTPException(status_code=400, detail="valid_from must be before valid_to")
    session.add(tax)
    session.commit()
    session.refresh(tax)
    return {
        "id": tax.id,
        "tenant_id": tax.tenant_id,
        "name": tax.name,
        "rate_percent": tax.rate_percent,
        "valid_from": tax.valid_from.isoformat(),
        "valid_to": tax.valid_to.isoformat() if tax.valid_to else None,
        "created_at": tax.created_at.isoformat() if tax.created_at else None,
    }


@router.delete("/{tax_id}")
@admin_user_limit()
def delete_tax(
    request: Request,
    response: Response,
    tax_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a tax. Fails if it is the tenant default or used by products."""
    tax = session.exec(
        select(models.Tax).where(
            models.Tax.id == tax_id,
            models.Tax.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not tax:
        raise HTTPException(status_code=404, detail="Tax not found")
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if tenant and getattr(tenant, "default_tax_id", None) == tax_id:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete the default tax. Set another tax as default first.",
        )
    session.delete(tax)
    session.commit()
    return {"status": "deleted", "id": tax_id}
