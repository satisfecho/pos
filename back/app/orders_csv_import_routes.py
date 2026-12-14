"""Historical orders CSV import API routes (#589)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from . import models
from .db import get_session
from .orders_csv_import import (
    OrderImportConfirmRequest,
    OrderImportConfirmResult,
    OrderImportPreviewResponse,
    OrdersCsvRequest,
    build_preview,
    confirm_import,
    parse_orders_csv,
)
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit

router = APIRouter()


def _http_detail_for_csv_parse_error(exc: Exception) -> tuple[int, str]:
    msg = str(exc)
    if msg.startswith("unknown_csv_columns:"):
        return 400, msg
    if msg in {
        "empty_csv",
        "duplicate_csv_headers",
        "too_many_rows",
        "too_many_orders",
        "missing_external_ref_column",
        "missing_ordered_at_column",
        "missing_product_name_column",
        "missing_quantity_column",
    }:
        return 400, msg
    if msg.startswith("row_"):
        return 400, "invalid_csv_row"
    return 400, "invalid_import_csv"


@router.post("/preview-csv", response_model=OrderImportPreviewResponse)
@admin_user_limit()
def orders_import_preview_csv(
    request: Request,
    response: Response,
    body: OrdersCsvRequest,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_DELETE))],
    session: Session = Depends(get_session),
) -> OrderImportPreviewResponse:
    try:
        items = parse_orders_csv(body.csv)
    except Exception as exc:
        status, detail = _http_detail_for_csv_parse_error(exc)
        raise HTTPException(status_code=status, detail=detail) from exc
    if not items:
        raise HTTPException(status_code=400, detail="import_empty")
    return build_preview(session, current_user.tenant_id, items)


@router.post("/confirm", response_model=OrderImportConfirmResult)
@admin_user_limit()
def orders_import_confirm(
    request: Request,
    response: Response,
    body: OrderImportConfirmRequest,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_DELETE))],
    session: Session = Depends(get_session),
) -> OrderImportConfirmResult:
    valid_count = sum(1 for r in body.items if r.valid and r.action == "create")
    skip_valid = sum(1 for r in body.items if r.valid and r.action == "skip")
    if valid_count == 0 and skip_valid == 0:
        raise HTTPException(status_code=400, detail="import_no_valid_rows")
    return confirm_import(session, current_user.tenant_id, body.items)
