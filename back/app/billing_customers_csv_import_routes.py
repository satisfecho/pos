"""Billing customers CSV import API routes (#467)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from .db import get_session
from . import models
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit
from .billing_customers_csv_import import (
    BillingCustomerImportConfirmRequest,
    BillingCustomerImportConfirmResult,
    BillingCustomerImportPreviewResponse,
    BillingCustomersCsvRequest,
    build_preview,
    confirm_import,
    parse_billing_customers_csv,
)

router = APIRouter()


def _http_detail_for_csv_parse_error(exc: Exception) -> tuple[int, str]:
    msg = str(exc)
    if msg.startswith("unknown_csv_columns:"):
        return 400, msg
    if msg in {
        "empty_csv",
        "missing_name_column",
        "duplicate_csv_headers",
        "too_many_rows",
    }:
        return 400, msg
    if msg.startswith("row_"):
        return 400, "invalid_csv_row"
    return 400, "invalid_import_csv"


@router.post("/preview-csv", response_model=BillingCustomerImportPreviewResponse)
@admin_user_limit()
def billing_customers_import_preview_csv(
    request: Request,
    response: Response,
    body: BillingCustomersCsvRequest,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_WRITE))
    ],
    session: Session = Depends(get_session),
) -> BillingCustomerImportPreviewResponse:
    try:
        items = parse_billing_customers_csv(body.csv)
    except Exception as exc:
        status, detail = _http_detail_for_csv_parse_error(exc)
        raise HTTPException(status_code=status, detail=detail) from exc
    if not items:
        raise HTTPException(status_code=400, detail="import_empty")
    return build_preview(session, current_user.tenant_id, items)


@router.post("/confirm", response_model=BillingCustomerImportConfirmResult)
@admin_user_limit()
def billing_customers_import_confirm(
    request: Request,
    response: Response,
    body: BillingCustomerImportConfirmRequest,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_WRITE))
    ],
    session: Session = Depends(get_session),
) -> BillingCustomerImportConfirmResult:
    valid_count = sum(1 for r in body.items if r.valid)
    if valid_count == 0:
        raise HTTPException(status_code=400, detail="import_no_valid_rows")
    return confirm_import(session, current_user.tenant_id, body.items)
