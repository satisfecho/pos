"""Staff bulk price adjust API under /products/bulk-price-adjust."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from . import models
from .db import get_session
from .permissions import Permission, require_permission
from .product_bulk_price import (
    ProductBulkPriceAdjustPreview,
    ProductBulkPriceAdjustRequest,
    ProductBulkPriceAdjustResult,
    build_preview,
    confirm_adjust,
)
from .rate_limits import admin_user_limit

router = APIRouter()


@router.post("/preview", response_model=ProductBulkPriceAdjustPreview)
@admin_user_limit()
def bulk_price_adjust_preview(
    request: Request,
    response: Response,
    body: ProductBulkPriceAdjustRequest,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> ProductBulkPriceAdjustPreview:
    _validate_body(body)
    return build_preview(session, current_user.tenant_id, body)


@router.post("/confirm", response_model=ProductBulkPriceAdjustResult)
@admin_user_limit()
def bulk_price_adjust_confirm(
    request: Request,
    response: Response,
    body: ProductBulkPriceAdjustRequest,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> ProductBulkPriceAdjustResult:
    _validate_body(body)
    return confirm_adjust(session, current_user.tenant_id, body)


def _validate_body(body: ProductBulkPriceAdjustRequest) -> None:
    if body.percent < -99.99 or body.percent > 1000:
        raise HTTPException(status_code=400, detail="percent_out_of_range")
    if body.rounding not in ("none", "ending_95", "ending_99", "ending_00", "step_10", "step_50"):
        raise HTTPException(status_code=400, detail="invalid_rounding")
