"""Historical orders CSV import for POS migration cutover (#589).

Parse → preview → confirm. One CSV row per line item; rows share ``external_ref``
to form an order. Idempotent via ``Order.external_order_ref`` = ``migration:{ref}``.

Imported orders are always ``paid`` / items ``delivered``. No live fiscal invoice
numbers are allocated. Open table cutover is out of scope (never sets
``table.active_order_id``).
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import models

MAX_ORDER_IMPORT_LINE_ROWS = 2000
MAX_ORDER_IMPORT_ORDERS = 500
MIGRATION_REF_PREFIX = "migration:"

CSV_REQUIRED_HEADERS = frozenset({"external_ref", "ordered_at", "product_name", "quantity"})
CSV_OPTIONAL_HEADERS = frozenset(
    {
        "unit_price",
        "unit_price_cents",
        "price",
        "price_cents",
        "table",
        "table_name",
        "customer_name",
        "billing_customer_email",
        "billing_customer_tax_id",
        "payment_method",
        "notes",
        "total",
        "total_cents",
        "line_notes",
    }
)
CSV_KNOWN_HEADERS = CSV_REQUIRED_HEADERS | CSV_OPTIONAL_HEADERS

CSV_HEADER_ALIASES: dict[str, str] = {
    "external_ref": "external_ref",
    "order_ref": "external_ref",
    "order_id": "external_ref",
    "import_key": "external_ref",
    "legacy_id": "external_ref",
    "ref": "external_ref",
    "referencia": "external_ref",
    "pedido": "external_ref",
    "ordered_at": "ordered_at",
    "date": "ordered_at",
    "order_date": "ordered_at",
    "created_at": "ordered_at",
    "fecha": "ordered_at",
    "datetime": "ordered_at",
    "product_name": "product_name",
    "product": "product_name",
    "item": "product_name",
    "producto": "product_name",
    "artikel": "product_name",
    "quantity": "quantity",
    "qty": "quantity",
    "cantidad": "quantity",
    "menge": "quantity",
    "unit_price": "unit_price",
    "price": "price",
    "precio": "unit_price",
    "preis": "unit_price",
    "unit_price_cents": "unit_price_cents",
    "price_cents": "price_cents",
    "table": "table",
    "table_name": "table_name",
    "mesa": "table",
    "tisch": "table",
    "customer_name": "customer_name",
    "customer": "customer_name",
    "guest": "customer_name",
    "cliente": "customer_name",
    "billing_customer_email": "billing_customer_email",
    "customer_email": "billing_customer_email",
    "email": "billing_customer_email",
    "billing_customer_tax_id": "billing_customer_tax_id",
    "tax_id": "billing_customer_tax_id",
    "cif": "billing_customer_tax_id",
    "payment_method": "payment_method",
    "payment": "payment_method",
    "pago": "payment_method",
    "notes": "notes",
    "order_notes": "notes",
    "line_notes": "line_notes",
    "item_notes": "line_notes",
    "total": "total",
    "total_cents": "total_cents",
}


class OrdersCsvRequest(BaseModel):
    csv: str = Field(min_length=1, max_length=4_000_000)


class OrderImportLineIn(BaseModel):
    product_name: str = Field(max_length=256)
    quantity: int
    unit_price_cents: int | None = None
    line_notes: str | None = Field(default=None, max_length=500)


class OrderImportItemIn(BaseModel):
    """One logical order (may be built from multiple CSV line rows)."""

    external_ref: str = Field(max_length=200)
    ordered_at: str = Field(max_length=64)
    table: str | None = Field(default=None, max_length=128)
    customer_name: str | None = Field(default=None, max_length=256)
    billing_customer_email: str | None = Field(default=None, max_length=255)
    billing_customer_tax_id: str | None = Field(default=None, max_length=64)
    payment_method: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=2000)
    total_cents: int | None = None
    lines: list[OrderImportLineIn] = Field(min_length=1)


class OrderImportLinePreview(BaseModel):
    product_name: str
    quantity: int
    unit_price_cents: int | None = None
    product_id: int | None = None
    line_notes: str | None = None
    errors: list[str] = Field(default_factory=list)


class OrderImportPreviewRow(BaseModel):
    row_index: int
    name: str  # external_ref (shared MigrationCsv UI)
    external_ref: str
    ordered_at: str | None = None
    table_name: str | None = None
    table_id: int | None = None
    customer_name: str | None = None
    billing_customer_id: int | None = None
    payment_method: str | None = None
    notes: str | None = None
    total_cents: int | None = None
    lines_total_cents: int | None = None
    line_count: int = 0
    lines: list[OrderImportLinePreview] = Field(default_factory=list)
    valid: bool
    errors: list[str] = Field(default_factory=list)
    action: str  # create | skip
    existing_order_id: int | None = None


class OrderImportPreviewSummary(BaseModel):
    total: int
    valid: int
    invalid: int
    create: int
    update: int = 0
    skip: int = 0


class OrderImportPreviewResponse(BaseModel):
    items: list[OrderImportPreviewRow]
    summary: OrderImportPreviewSummary


class OrderImportConfirmRequest(BaseModel):
    items: list[OrderImportPreviewRow] = Field(min_length=1, max_length=MAX_ORDER_IMPORT_ORDERS)


class OrderImportConfirmResult(BaseModel):
    created: int
    updated: int = 0
    skipped: int
    order_ids: list[int]


def migration_external_order_ref(external_ref: str) -> str:
    key = (external_ref or "").strip()
    return f"{MIGRATION_REF_PREFIX}{key}"


def _normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).casefold()


def _normalize_csv_header(raw: str | None) -> str:
    h = (raw or "").strip().casefold()
    if not h:
        return ""
    if h in CSV_KNOWN_HEADERS:
        return h
    return CSV_HEADER_ALIASES.get(h, h)


def _detect_csv_dialect(sample: str) -> csv.Dialect:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel()
        if sample.count("\t") > sample.count(","):
            dialect.delimiter = "\t"
        return dialect


def _csv_cell(row: dict[str, str], key: str) -> str | None:
    raw = row.get(key)
    if raw is None:
        return None
    text = str(raw).strip()
    return text if text else None


def _parse_money_to_cents(text: str) -> int:
    cleaned = text.strip().replace(" ", "").replace("€", "").replace("$", "")
    if "," in cleaned and "." in cleaned:
        # 1.234,56 vs 1,234.56
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    value = float(cleaned)
    return int(round(value * 100))


def _parse_ordered_at(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    # DD/MM/YYYY or DD-MM-YYYY (optional time)
    m = re.match(
        r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?$",
        text,
    )
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hour = int(m.group(4) or 12)
        minute = int(m.group(5) or 0)
        second = int(m.group(6) or 0)
        try:
            return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        except ValueError:
            return None
    # ISO-ish
    iso = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        try:
            dt = datetime.strptime(text[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _resolve_unit_price_cents(mapped: dict[str, str]) -> int | None:
    for key in ("unit_price_cents", "price_cents"):
        raw = _csv_cell(mapped, key)
        if raw is not None:
            try:
                return int(float(raw.replace(",", ".")))
            except ValueError as exc:
                raise ValueError("invalid_unit_price_cents") from exc
    for key in ("unit_price", "price"):
        raw = _csv_cell(mapped, key)
        if raw is not None:
            try:
                return _parse_money_to_cents(raw)
            except ValueError as exc:
                raise ValueError("invalid_unit_price") from exc
    return None


def _resolve_total_cents(mapped: dict[str, str]) -> int | None:
    raw_cents = _csv_cell(mapped, "total_cents")
    if raw_cents is not None:
        try:
            return int(float(raw_cents.replace(",", ".")))
        except ValueError as exc:
            raise ValueError("invalid_total_cents") from exc
    raw = _csv_cell(mapped, "total")
    if raw is not None:
        try:
            return _parse_money_to_cents(raw)
        except ValueError as exc:
            raise ValueError("invalid_total") from exc
    return None


def parse_orders_csv(text: str) -> list[OrderImportItemIn]:
    """Parse CSV into logical orders (grouped by external_ref)."""
    cleaned = text.lstrip("\ufeff")
    if not cleaned.strip():
        raise ValueError("empty_csv")
    dialect = _detect_csv_dialect(cleaned[:4096])
    reader = csv.DictReader(io.StringIO(cleaned), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("empty_csv")

    canon_headers: list[str] = []
    header_map: dict[str, str] = {}
    for raw in reader.fieldnames:
        orig = (raw or "").strip()
        if not orig:
            continue
        canon = _normalize_csv_header(orig)
        if canon not in CSV_KNOWN_HEADERS:
            raise ValueError(f"unknown_csv_columns:{orig}")
        # Allow aliases that collapse to the same canon once.
        if canon in canon_headers:
            continue
        canon_headers.append(canon)
        header_map[orig] = canon

    for required in ("external_ref", "ordered_at", "product_name", "quantity"):
        if required not in canon_headers:
            raise ValueError(f"missing_{required}_column")

    # Group line rows by external_ref (first-seen order).
    order_map: dict[str, OrderImportItemIn] = {}
    order_keys: list[str] = []
    line_rows = 0

    for raw_row in reader:
        mapped: dict[str, str] = {}
        for k, v in (raw_row or {}).items():
            orig = (k or "").strip()
            if not orig:
                continue
            canon = header_map.get(orig) or _normalize_csv_header(orig)
            if canon:
                mapped[canon] = "" if v is None else str(v)
        if not any(str(v).strip() for v in mapped.values()):
            continue

        line_rows += 1
        if line_rows > MAX_ORDER_IMPORT_LINE_ROWS:
            raise ValueError("too_many_rows")

        external_ref = (_csv_cell(mapped, "external_ref") or "").strip()
        # Empty ref is a soft preview error (grouped under a synthetic key).
        key = external_ref if external_ref else f"__missing_ref_{line_rows}"

        product_name = (_csv_cell(mapped, "product_name") or "").strip()
        qty_text = _csv_cell(mapped, "quantity")
        try:
            quantity = int(float((qty_text or "0").replace(",", ".")))
        except ValueError as exc:
            raise ValueError(f"row_{line_rows}_invalid_quantity") from exc

        try:
            unit_price_cents = _resolve_unit_price_cents(mapped)
        except ValueError as exc:
            raise ValueError(f"row_{line_rows}_{exc}") from exc

        line = OrderImportLineIn(
            product_name=product_name,
            quantity=quantity,
            unit_price_cents=unit_price_cents,
            line_notes=_csv_cell(mapped, "line_notes"),
        )

        if key not in order_map:
            if len(order_map) >= MAX_ORDER_IMPORT_ORDERS:
                raise ValueError("too_many_orders")
            try:
                total_cents = _resolve_total_cents(mapped)
            except ValueError as exc:
                raise ValueError(f"row_{line_rows}_{exc}") from exc
            order_map[key] = OrderImportItemIn(
                external_ref=external_ref or "",
                ordered_at=(_csv_cell(mapped, "ordered_at") or "").strip(),
                table=_csv_cell(mapped, "table") or _csv_cell(mapped, "table_name"),
                customer_name=_csv_cell(mapped, "customer_name"),
                billing_customer_email=_csv_cell(mapped, "billing_customer_email"),
                billing_customer_tax_id=_csv_cell(mapped, "billing_customer_tax_id"),
                payment_method=_csv_cell(mapped, "payment_method"),
                notes=_csv_cell(mapped, "notes"),
                total_cents=total_cents,
                lines=[line],
            )
            order_keys.append(key)
        else:
            order = order_map[key]
            order.lines.append(line)
            # Fill optional header fields from later rows if first was blank.
            if not order.table:
                order.table = _csv_cell(mapped, "table") or _csv_cell(mapped, "table_name")
            if not order.customer_name:
                order.customer_name = _csv_cell(mapped, "customer_name")
            if not order.billing_customer_email:
                order.billing_customer_email = _csv_cell(mapped, "billing_customer_email")
            if not order.billing_customer_tax_id:
                order.billing_customer_tax_id = _csv_cell(mapped, "billing_customer_tax_id")
            if not order.payment_method:
                order.payment_method = _csv_cell(mapped, "payment_method")
            if not order.notes:
                order.notes = _csv_cell(mapped, "notes")
            if order.total_cents is None:
                try:
                    order.total_cents = _resolve_total_cents(mapped)
                except ValueError as exc:
                    raise ValueError(f"row_{line_rows}_{exc}") from exc

    if not order_map:
        raise ValueError("empty_csv")
    return [order_map[k] for k in order_keys]


def _products_by_name(session: Session, tenant_id: int) -> dict[str, models.Product]:
    products = session.exec(
        select(models.Product).where(models.Product.tenant_id == tenant_id)
    ).all()
    out: dict[str, models.Product] = {}
    for p in products:
        key = _normalize_name(p.name)
        if key and key not in out:
            out[key] = p
    return out


def _tables_by_name(session: Session, tenant_id: int) -> dict[str, models.Table]:
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id)
    ).all()
    out: dict[str, models.Table] = {}
    for t in tables:
        key = _normalize_name(t.name)
        if key and key not in out:
            out[key] = t
    return out


def _billing_customers(
    session: Session, tenant_id: int
) -> tuple[dict[str, models.BillingCustomer], dict[str, models.BillingCustomer]]:
    rows = session.exec(
        select(models.BillingCustomer).where(models.BillingCustomer.tenant_id == tenant_id)
    ).all()
    by_email: dict[str, models.BillingCustomer] = {}
    by_tax: dict[str, models.BillingCustomer] = {}
    for c in rows:
        if c.email:
            ek = c.email.strip().casefold()
            if ek and ek not in by_email:
                by_email[ek] = c
        if c.tax_id:
            tk = c.tax_id.strip().casefold()
            if tk and tk not in by_tax:
                by_tax[tk] = c
    return by_email, by_tax


def _existing_migration_orders(session: Session, tenant_id: int) -> dict[str, models.Order]:
    orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == tenant_id,
            models.Order.external_order_ref.is_not(None),  # type: ignore[attr-defined]
            models.Order.deleted_at.is_(None),  # type: ignore[union-attr]
        )
    ).all()
    out: dict[str, models.Order] = {}
    for o in orders:
        ref = (o.external_order_ref or "").strip()
        if ref.startswith(MIGRATION_REF_PREFIX):
            out[ref] = o
    return out


def build_preview(
    session: Session,
    tenant_id: int,
    items: list[OrderImportItemIn],
) -> OrderImportPreviewResponse:
    products = _products_by_name(session, tenant_id)
    tables = _tables_by_name(session, tenant_id)
    by_email, by_tax = _billing_customers(session, tenant_id)
    existing = _existing_migration_orders(session, tenant_id)

    preview_rows: list[OrderImportPreviewRow] = []
    summary = OrderImportPreviewSummary(total=len(items), valid=0, invalid=0, create=0, skip=0)

    for idx, item in enumerate(items):
        errors: list[str] = []
        external_ref = (item.external_ref or "").strip()
        if not external_ref:
            errors.append("external_ref_required")
        if len(external_ref) > 200:
            errors.append("external_ref_too_long")

        ordered_dt = _parse_ordered_at(item.ordered_at)
        if ordered_dt is None:
            errors.append("ordered_at_invalid")

        table_name = (item.table or "").strip() or None
        table_id: int | None = None
        if table_name:
            table = tables.get(_normalize_name(table_name))
            if table:
                table_id = table.id
            else:
                errors.append("table_not_found")

        billing_customer_id: int | None = None
        email = (item.billing_customer_email or "").strip()
        tax_id = (item.billing_customer_tax_id or "").strip()
        if email or tax_id:
            matched = None
            if email:
                matched = by_email.get(email.casefold())
            if matched is None and tax_id:
                matched = by_tax.get(tax_id.casefold())
            if matched:
                billing_customer_id = matched.id
            else:
                errors.append("billing_customer_not_found")

        payment_method = (item.payment_method or "").strip() or "import"
        if len(payment_method) > 32:
            errors.append("payment_method_too_long")

        line_previews: list[OrderImportLinePreview] = []
        lines_total = 0
        if not item.lines:
            errors.append("lines_required")
        for line in item.lines:
            line_errors: list[str] = []
            pname = (line.product_name or "").strip()
            if not pname:
                line_errors.append("product_name_required")
            if line.quantity < 1 or line.quantity > 999:
                line_errors.append("quantity_out_of_range")
            product = products.get(_normalize_name(pname)) if pname else None
            product_id = product.id if product else None
            if pname and product is None:
                line_errors.append("product_not_found")

            unit_cents = line.unit_price_cents
            if unit_cents is None and product is not None:
                unit_cents = product.price_cents
            if unit_cents is None:
                line_errors.append("unit_price_required")
            elif unit_cents < 0:
                line_errors.append("unit_price_negative")
            else:
                lines_total += unit_cents * max(line.quantity, 0)

            if line_errors:
                errors.extend(line_errors)
            line_previews.append(
                OrderImportLinePreview(
                    product_name=pname,
                    quantity=line.quantity,
                    unit_price_cents=unit_cents,
                    product_id=product_id,
                    line_notes=line.line_notes,
                    errors=line_errors,
                )
            )

        if item.total_cents is not None and item.total_cents >= 0 and line_previews:
            if abs(item.total_cents - lines_total) > 1:
                errors.append("total_mismatch")

        mig_ref = migration_external_order_ref(external_ref) if external_ref else ""
        existing_order = existing.get(mig_ref) if mig_ref else None
        if existing_order:
            action = "skip"
        else:
            action = "create"

        valid = len(errors) == 0 and bool(external_ref) and ordered_dt is not None
        row = OrderImportPreviewRow(
            row_index=idx,
            name=external_ref,
            external_ref=external_ref,
            ordered_at=ordered_dt.isoformat() if ordered_dt else None,
            table_name=table_name,
            table_id=table_id,
            customer_name=(item.customer_name or "").strip() or None,
            billing_customer_id=billing_customer_id,
            payment_method=payment_method if valid else None,
            notes=(item.notes or "").strip() or None,
            total_cents=item.total_cents,
            lines_total_cents=lines_total if line_previews else None,
            line_count=len(line_previews),
            lines=line_previews,
            valid=valid,
            errors=errors,
            action=action if valid else "skip",
            existing_order_id=existing_order.id if existing_order else None,
        )
        preview_rows.append(row)
        if valid:
            summary.valid += 1
            if action == "create":
                summary.create += 1
            else:
                summary.skip += 1
        else:
            summary.invalid += 1

    return OrderImportPreviewResponse(items=preview_rows, summary=summary)


def confirm_import(
    session: Session,
    tenant_id: int,
    rows: list[OrderImportPreviewRow],
) -> OrderImportConfirmResult:
    created = 0
    skipped = 0
    order_ids: list[int] = []
    existing = _existing_migration_orders(session, tenant_id)

    for row in rows:
        if not row.valid or row.action == "skip":
            skipped += 1
            if row.existing_order_id:
                order_ids.append(row.existing_order_id)
            continue
        if row.action != "create":
            skipped += 1
            continue

        mig_ref = migration_external_order_ref(row.external_ref)
        if mig_ref in existing:
            skipped += 1
            order_ids.append(existing[mig_ref].id)  # type: ignore[arg-type]
            continue

        ordered_dt = _parse_ordered_at(row.ordered_at or "")
        if ordered_dt is None:
            skipped += 1
            continue

        if not row.lines or any(
            not ln.product_id or ln.unit_price_cents is None or ln.quantity < 1 for ln in row.lines
        ):
            skipped += 1
            continue

        note_parts: list[str] = ["[imported historical order]"]
        if row.notes:
            note_parts.append(row.notes)
        notes = " ".join(note_parts)

        order = models.Order(
            tenant_id=tenant_id,
            table_id=row.table_id,
            status=models.OrderStatus.paid,
            notes=notes,
            customer_name=row.customer_name,
            billing_customer_id=row.billing_customer_id,
            created_at=ordered_dt,
            paid_at=ordered_dt,
            payment_method=(row.payment_method or "import")[:32],
            external_order_ref=mig_ref,
            order_channel=models.OrderChannel.table,
        )
        session.add(order)
        session.commit()
        session.refresh(order)

        for ln in row.lines:
            assert ln.product_id is not None
            assert ln.unit_price_cents is not None
            session.add(
                models.OrderItem(
                    order_id=order.id,  # type: ignore[arg-type]
                    product_id=ln.product_id,
                    product_name=ln.product_name,
                    quantity=ln.quantity,
                    price_cents=ln.unit_price_cents,
                    notes=ln.line_notes,
                    status=models.OrderItemStatus.delivered,
                )
            )
        session.commit()

        existing[mig_ref] = order
        created += 1
        order_ids.append(order.id)  # type: ignore[arg-type]

    return OrderImportConfirmResult(
        created=created,
        updated=0,
        skipped=skipped,
        order_ids=order_ids,
    )


def format_preview_report(preview: OrderImportPreviewResponse) -> str:
    lines = [
        f"total={preview.summary.total} valid={preview.summary.valid} "
        f"invalid={preview.summary.invalid} create={preview.summary.create} "
        f"skip={preview.summary.skip}"
    ]
    for row in preview.items:
        status = "OK" if row.valid else "INVALID"
        err = f" errors={','.join(row.errors)}" if row.errors else ""
        lines.append(
            f"  order {row.row_index}: {status} {row.action} ref={row.external_ref!r} "
            f"at={row.ordered_at} lines={row.line_count} "
            f"total_cents={row.lines_total_cents}{err}"
        )
    return "\n".join(lines)


def parse_json_import_payload(raw: Any) -> list[OrderImportItemIn]:
    if isinstance(raw, dict):
        items_raw = raw.get("items")
        if not isinstance(items_raw, list):
            raise ValueError("invalid_json_structure")
        return [OrderImportItemIn.model_validate(x) for x in items_raw]
    if isinstance(raw, list):
        return [OrderImportItemIn.model_validate(x) for x in raw]
    raise ValueError("invalid_json_structure")
