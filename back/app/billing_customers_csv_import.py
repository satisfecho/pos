"""Billing customers (Factura) CSV import for POS migration cutover (#467).

Parse → preview → confirm. Match key order comes from tenant setting
``billing_customer_import_match`` (default email_then_tax_id).
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import models

MAX_CUSTOMER_IMPORT_ROWS = 500

MatchMode = Literal["email_then_tax_id", "tax_id_then_email"]
DEFAULT_MATCH_MODE: MatchMode = "email_then_tax_id"
VALID_MATCH_MODES = frozenset({"email_then_tax_id", "tax_id_then_email"})

CSV_REQUIRED_HEADERS = frozenset({"name"})
CSV_OPTIONAL_HEADERS = frozenset(
    {
        "company_name",
        "tax_id",
        "address",
        "email",
        "phone",
        "birth_date",
    }
)
CSV_KNOWN_HEADERS = CSV_REQUIRED_HEADERS | CSV_OPTIONAL_HEADERS

CSV_HEADER_ALIASES: dict[str, str] = {
    "customer": "name",
    "customer_name": "name",
    "contact": "name",
    "contact_name": "name",
    "nombre": "name",
    "cliente": "name",
    "company": "company_name",
    "company name": "company_name",
    "razon_social": "company_name",
    "razón social": "company_name",
    "empresa": "company_name",
    "firma": "company_name",
    "cif": "tax_id",
    "nif": "tax_id",
    "vat": "tax_id",
    "vat_id": "tax_id",
    "taxid": "tax_id",
    "tax id": "tax_id",
    "direccion": "address",
    "dirección": "address",
    "adresse": "address",
    "mail": "email",
    "e-mail": "email",
    "correo": "email",
    "telefono": "phone",
    "teléfono": "phone",
    "tel": "phone",
    "mobile": "phone",
    "birthday": "birth_date",
    "dob": "birth_date",
    "fecha_nacimiento": "birth_date",
}


class BillingCustomersCsvRequest(BaseModel):
    csv: str = Field(min_length=1, max_length=2_000_000)


class BillingCustomerImportItemIn(BaseModel):
    name: str = Field(max_length=256)
    company_name: str | None = Field(default=None, max_length=256)
    tax_id: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=512)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=64)
    birth_date: str | None = Field(default=None, max_length=32)


class BillingCustomerImportPreviewRow(BaseModel):
    row_index: int
    name: str
    company_name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    birth_date: str | None = None
    valid: bool
    errors: list[str] = Field(default_factory=list)
    action: str  # create | update | skip
    match_key: str | None = None
    existing_customer_id: int | None = None


class BillingCustomerImportPreviewSummary(BaseModel):
    total: int
    valid: int
    invalid: int
    create: int
    update: int
    match_mode: str


class BillingCustomerImportPreviewResponse(BaseModel):
    items: list[BillingCustomerImportPreviewRow]
    summary: BillingCustomerImportPreviewSummary


class BillingCustomerImportConfirmRequest(BaseModel):
    items: list[BillingCustomerImportPreviewRow] = Field(
        min_length=1, max_length=MAX_CUSTOMER_IMPORT_ROWS
    )


class BillingCustomerImportConfirmResult(BaseModel):
    created: int
    updated: int
    skipped: int
    customer_ids: list[int]


def normalize_match_mode(raw: str | None) -> MatchMode:
    value = (raw or DEFAULT_MATCH_MODE).strip().casefold()
    if value not in VALID_MATCH_MODES:
        return DEFAULT_MATCH_MODE
    return value  # type: ignore[return-value]


def tenant_match_mode(tenant: models.Tenant | None) -> MatchMode:
    if tenant is None:
        return DEFAULT_MATCH_MODE
    return normalize_match_mode(getattr(tenant, "billing_customer_import_match", None))


def _normalize_email(email: str | None) -> str | None:
    if not email:
        return None
    text = email.strip().casefold()
    return text or None


def _normalize_tax_id(tax_id: str | None) -> str | None:
    if not tax_id:
        return None
    text = re.sub(r"\s+", "", tax_id.strip()).casefold()
    return text or None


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


def _parse_birth_date(raw: str | None) -> tuple[str | None, list[str]]:
    if not raw:
        return None, []
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            d = datetime.strptime(text, fmt).date()
            return d.isoformat(), []
        except ValueError:
            continue
    return None, ["invalid_birth_date"]


def parse_billing_customers_csv(text: str) -> list[BillingCustomerImportItemIn]:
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
        if canon in canon_headers:
            raise ValueError("duplicate_csv_headers")
        canon_headers.append(canon)
        header_map[orig] = canon

    if "name" not in canon_headers:
        raise ValueError("missing_name_column")

    items: list[BillingCustomerImportItemIn] = []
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
        if len(items) >= MAX_CUSTOMER_IMPORT_ROWS:
            raise ValueError("too_many_rows")

        items.append(
            BillingCustomerImportItemIn(
                name=(_csv_cell(mapped, "name") or "").strip(),
                company_name=_csv_cell(mapped, "company_name"),
                tax_id=_csv_cell(mapped, "tax_id"),
                address=_csv_cell(mapped, "address"),
                email=_csv_cell(mapped, "email"),
                phone=_csv_cell(mapped, "phone"),
                birth_date=_csv_cell(mapped, "birth_date"),
            )
        )

    if not items:
        raise ValueError("empty_csv")
    return items


def _index_customers(
    session: Session, tenant_id: int
) -> tuple[dict[str, models.BillingCustomer], dict[str, models.BillingCustomer]]:
    customers = session.exec(
        select(models.BillingCustomer).where(models.BillingCustomer.tenant_id == tenant_id)
    ).all()
    by_email: dict[str, models.BillingCustomer] = {}
    by_tax: dict[str, models.BillingCustomer] = {}
    for c in customers:
        em = _normalize_email(c.email)
        if em and em not in by_email:
            by_email[em] = c
        tid = _normalize_tax_id(c.tax_id)
        if tid and tid not in by_tax:
            by_tax[tid] = c
    return by_email, by_tax


def _find_match(
    *,
    email: str | None,
    tax_id: str | None,
    by_email: dict[str, models.BillingCustomer],
    by_tax: dict[str, models.BillingCustomer],
    match_mode: MatchMode,
) -> tuple[models.BillingCustomer | None, str | None]:
    em = _normalize_email(email)
    tid = _normalize_tax_id(tax_id)
    order: list[tuple[str, models.BillingCustomer | None]]
    if match_mode == "tax_id_then_email":
        order = [
            ("tax_id", by_tax.get(tid) if tid else None),
            ("email", by_email.get(em) if em else None),
        ]
    else:
        order = [
            ("email", by_email.get(em) if em else None),
            ("tax_id", by_tax.get(tid) if tid else None),
        ]
    for key, found in order:
        if found is not None:
            return found, key
    return None, None


def build_preview(
    session: Session,
    tenant_id: int,
    items: list[BillingCustomerImportItemIn],
    *,
    match_mode: MatchMode | None = None,
) -> BillingCustomerImportPreviewResponse:
    tenant = session.get(models.Tenant, tenant_id)
    mode = match_mode or tenant_match_mode(tenant)
    by_email, by_tax = _index_customers(session, tenant_id)
    preview_rows: list[BillingCustomerImportPreviewRow] = []
    summary = BillingCustomerImportPreviewSummary(
        total=len(items),
        valid=0,
        invalid=0,
        create=0,
        update=0,
        match_mode=mode,
    )

    for idx, item in enumerate(items):
        errors: list[str] = []
        name = (item.name or "").strip()
        if not name:
            errors.append("name_required")

        email = (item.email or "").strip() or None
        tax_id = (item.tax_id or "").strip() or None
        if not email and not tax_id:
            errors.append("email_or_tax_id_required")

        birth_iso, birth_errors = _parse_birth_date(item.birth_date)
        errors.extend(birth_errors)

        existing, match_key = _find_match(
            email=email,
            tax_id=tax_id,
            by_email=by_email,
            by_tax=by_tax,
            match_mode=mode,
        )
        action = "update" if existing else "create"
        valid = len(errors) == 0 and bool(name)

        row = BillingCustomerImportPreviewRow(
            row_index=idx,
            name=name,
            company_name=(item.company_name or "").strip() or None,
            tax_id=tax_id,
            address=(item.address or "").strip() or None,
            email=email,
            phone=(item.phone or "").strip() or None,
            birth_date=birth_iso,
            valid=valid,
            errors=errors,
            action=action if valid else "skip",
            match_key=match_key if existing and valid else None,
            existing_customer_id=existing.id if existing and valid else None,
        )
        preview_rows.append(row)
        if valid:
            summary.valid += 1
            if action == "create":
                summary.create += 1
            else:
                summary.update += 1
        else:
            summary.invalid += 1

    return BillingCustomerImportPreviewResponse(items=preview_rows, summary=summary)


def confirm_import(
    session: Session,
    tenant_id: int,
    rows: list[BillingCustomerImportPreviewRow],
) -> BillingCustomerImportConfirmResult:
    created = 0
    updated = 0
    skipped = 0
    customer_ids: list[int] = []

    for row in rows:
        if not row.valid or row.action == "skip":
            skipped += 1
            continue
        name = row.name.strip()
        if not name:
            skipped += 1
            continue

        birth: date | None = None
        if row.birth_date:
            try:
                birth = date.fromisoformat(row.birth_date)
            except ValueError:
                skipped += 1
                continue

        if row.action == "update" and row.existing_customer_id:
            customer = session.exec(
                select(models.BillingCustomer).where(
                    models.BillingCustomer.id == row.existing_customer_id,
                    models.BillingCustomer.tenant_id == tenant_id,
                )
            ).first()
            if not customer:
                skipped += 1
                continue
            customer.name = name
            if row.company_name is not None:
                customer.company_name = row.company_name
            if row.tax_id is not None:
                customer.tax_id = row.tax_id
            if row.address is not None:
                customer.address = row.address
            if row.email is not None:
                customer.email = row.email
            if row.phone is not None:
                customer.phone = row.phone
            if row.birth_date is not None:
                customer.birth_date = birth
            customer.updated_at = datetime.now(timezone.utc)
            session.add(customer)
            session.commit()
            session.refresh(customer)
            updated += 1
            customer_ids.append(customer.id)  # type: ignore[arg-type]
        else:
            customer = models.BillingCustomer(
                tenant_id=tenant_id,
                name=name,
                company_name=row.company_name,
                tax_id=row.tax_id,
                address=row.address,
                email=row.email,
                phone=row.phone,
                birth_date=birth,
            )
            session.add(customer)
            session.commit()
            session.refresh(customer)
            created += 1
            customer_ids.append(customer.id)  # type: ignore[arg-type]

    return BillingCustomerImportConfirmResult(
        created=created,
        updated=updated,
        skipped=skipped,
        customer_ids=customer_ids,
    )


def format_preview_report(preview: BillingCustomerImportPreviewResponse) -> str:
    lines = [
        f"match_mode={preview.summary.match_mode} total={preview.summary.total} "
        f"valid={preview.summary.valid} invalid={preview.summary.invalid} "
        f"create={preview.summary.create} update={preview.summary.update}"
    ]
    for row in preview.items:
        status = "OK" if row.valid else "INVALID"
        err = f" errors={','.join(row.errors)}" if row.errors else ""
        match = f" via={row.match_key}" if row.match_key else ""
        lines.append(
            f"  row {row.row_index}: {status} {row.action} name={row.name!r} "
            f"email={row.email!r} tax_id={row.tax_id!r}{match}{err}"
        )
    return "\n".join(lines)
