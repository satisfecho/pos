"""Tables (+ floors) CSV import for POS migration cutover (#467).

Parse → preview → confirm. Idempotent by table name (case-insensitive) per tenant.
Floor column creates a floor when missing.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import models
from .table_helpers import get_tenant_floor

MAX_TABLE_IMPORT_ROWS = 500

CSV_REQUIRED_HEADERS = frozenset({"name"})
CSV_OPTIONAL_HEADERS = frozenset({"seats", "seat_count", "floor", "floor_name"})
CSV_KNOWN_HEADERS = CSV_REQUIRED_HEADERS | CSV_OPTIONAL_HEADERS

CSV_HEADER_ALIASES: dict[str, str] = {
    "table": "name",
    "table_name": "name",
    "table name": "name",
    "mesa": "name",
    "tisch": "name",
    "nombre": "name",
    "seats": "seats",
    "seat": "seats",
    "seat_count": "seat_count",
    "capacity": "seats",
    "capacidad": "seats",
    "plätze": "seats",
    "plaetze": "seats",
    "floor": "floor",
    "floor_name": "floor_name",
    "zone": "floor",
    "area": "floor",
    "piso": "floor",
    "planta": "floor",
    "sala": "floor",
    "etage": "floor",
}


class TablesCsvRequest(BaseModel):
    csv: str = Field(min_length=1, max_length=2_000_000)


class TableImportItemIn(BaseModel):
    name: str = Field(max_length=128)
    seats: int | None = None
    floor: str | None = Field(default=None, max_length=128)


class TableImportPreviewRow(BaseModel):
    row_index: int
    name: str
    seat_count: int | None = None
    floor_name: str | None = None
    floor_id: int | None = None
    floor_will_create: bool = False
    valid: bool
    errors: list[str] = Field(default_factory=list)
    action: str  # create | update | skip
    existing_table_id: int | None = None


class TableImportPreviewSummary(BaseModel):
    total: int
    valid: int
    invalid: int
    create: int
    update: int
    floors_to_create: int = 0


class TableImportPreviewResponse(BaseModel):
    items: list[TableImportPreviewRow]
    summary: TableImportPreviewSummary


class TableImportConfirmRequest(BaseModel):
    items: list[TableImportPreviewRow] = Field(min_length=1, max_length=MAX_TABLE_IMPORT_ROWS)


class TableImportConfirmResult(BaseModel):
    created: int
    updated: int
    skipped: int
    floors_created: int
    table_ids: list[int]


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


def parse_tables_csv(text: str) -> list[TableImportItemIn]:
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

    items: list[TableImportItemIn] = []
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
        if len(items) >= MAX_TABLE_IMPORT_ROWS:
            raise ValueError("too_many_rows")

        name = (_csv_cell(mapped, "name") or "").strip()
        seats_text = _csv_cell(mapped, "seats") or _csv_cell(mapped, "seat_count")
        seats: int | None = None
        if seats_text is not None:
            try:
                seats = int(float(seats_text.replace(",", ".")))
            except ValueError as exc:
                raise ValueError(f"row_{len(items)}_invalid_seats") from exc
        floor = _csv_cell(mapped, "floor") or _csv_cell(mapped, "floor_name")
        items.append(TableImportItemIn(name=name, seats=seats, floor=floor))

    if not items:
        raise ValueError("empty_csv")
    return items


def _existing_tables_by_name(session: Session, tenant_id: int) -> dict[str, models.Table]:
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id)
    ).all()
    out: dict[str, models.Table] = {}
    for t in tables:
        key = _normalize_name(t.name)
        if key and key not in out:
            out[key] = t
    return out


def _floors_by_name(session: Session, tenant_id: int) -> dict[str, models.Floor]:
    floors = session.exec(
        select(models.Floor).where(models.Floor.tenant_id == tenant_id)
    ).all()
    out: dict[str, models.Floor] = {}
    for f in floors:
        key = _normalize_name(f.name)
        if key and key not in out:
            out[key] = f
    return out


def build_preview(
    session: Session,
    tenant_id: int,
    items: list[TableImportItemIn],
) -> TableImportPreviewResponse:
    existing = _existing_tables_by_name(session, tenant_id)
    floors = _floors_by_name(session, tenant_id)
    preview_rows: list[TableImportPreviewRow] = []
    summary = TableImportPreviewSummary(
        total=len(items), valid=0, invalid=0, create=0, update=0, floors_to_create=0
    )
    pending_floor_keys: set[str] = set()

    for idx, item in enumerate(items):
        errors: list[str] = []
        name = (item.name or "").strip()
        if not name:
            errors.append("name_required")

        seat_count = item.seats if item.seats is not None else 4
        if seat_count < 1 or seat_count > 99:
            errors.append("seats_out_of_range")
            seat_count = None

        floor_name = (item.floor or "").strip() or None
        floor_id: int | None = None
        floor_will_create = False
        if floor_name:
            fkey = _normalize_name(floor_name)
            existing_floor = floors.get(fkey)
            if existing_floor:
                floor_id = existing_floor.id
            else:
                floor_will_create = True
                if fkey not in pending_floor_keys:
                    pending_floor_keys.add(fkey)

        existing_table = existing.get(_normalize_name(name)) if name else None
        action = "update" if existing_table else "create"
        valid = len(errors) == 0 and bool(name) and seat_count is not None

        row = TableImportPreviewRow(
            row_index=idx,
            name=name,
            seat_count=seat_count,
            floor_name=floor_name,
            floor_id=floor_id,
            floor_will_create=floor_will_create if valid else False,
            valid=valid,
            errors=errors,
            action=action if valid else "skip",
            existing_table_id=existing_table.id if existing_table and valid else None,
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

    summary.floors_to_create = len(pending_floor_keys)
    return TableImportPreviewResponse(items=preview_rows, summary=summary)


def confirm_import(
    session: Session,
    tenant_id: int,
    rows: list[TableImportPreviewRow],
) -> TableImportConfirmResult:
    created = 0
    updated = 0
    skipped = 0
    floors_created = 0
    table_ids: list[int] = []
    floors = _floors_by_name(session, tenant_id)

    def ensure_floor(floor_name: str | None, floor_id: int | None) -> int | None:
        nonlocal floors_created
        if floor_id is not None:
            if get_tenant_floor(session, floor_id, tenant_id) is None:
                return None
            return floor_id
        if not floor_name:
            return None
        key = _normalize_name(floor_name)
        existing = floors.get(key)
        if existing:
            return existing.id
        floor = models.Floor(tenant_id=tenant_id, name=floor_name.strip())
        session.add(floor)
        session.commit()
        session.refresh(floor)
        floors[key] = floor
        floors_created += 1
        return floor.id

    for row in rows:
        if not row.valid or row.action == "skip":
            skipped += 1
            continue
        if row.seat_count is None or row.seat_count < 1:
            skipped += 1
            continue
        name = row.name.strip()
        if not name:
            skipped += 1
            continue

        if row.floor_id is not None and get_tenant_floor(session, row.floor_id, tenant_id) is None:
            skipped += 1
            continue
        resolved_floor_id = ensure_floor(row.floor_name, row.floor_id)

        if row.action == "update" and row.existing_table_id:
            table = session.exec(
                select(models.Table).where(
                    models.Table.id == row.existing_table_id,
                    models.Table.tenant_id == tenant_id,
                )
            ).first()
            if not table:
                skipped += 1
                continue
            table.name = name
            table.seat_count = row.seat_count
            if resolved_floor_id is not None:
                table.floor_id = resolved_floor_id
            session.add(table)
            session.commit()
            session.refresh(table)
            updated += 1
            table_ids.append(table.id)  # type: ignore[arg-type]
        else:
            table = models.Table(
                tenant_id=tenant_id,
                name=name,
                seat_count=row.seat_count,
                floor_id=resolved_floor_id,
            )
            session.add(table)
            session.commit()
            session.refresh(table)
            created += 1
            table_ids.append(table.id)  # type: ignore[arg-type]

    return TableImportConfirmResult(
        created=created,
        updated=updated,
        skipped=skipped,
        floors_created=floors_created,
        table_ids=table_ids,
    )


def format_preview_report(preview: TableImportPreviewResponse) -> str:
    lines = [
        f"total={preview.summary.total} valid={preview.summary.valid} "
        f"invalid={preview.summary.invalid} create={preview.summary.create} "
        f"update={preview.summary.update} floors_to_create={preview.summary.floors_to_create}"
    ]
    for row in preview.items:
        status = "OK" if row.valid else "INVALID"
        err = f" errors={','.join(row.errors)}" if row.errors else ""
        floor_bit = ""
        if row.floor_name:
            floor_bit = f" floor={row.floor_name}"
            if row.floor_will_create:
                floor_bit += "(new)"
        lines.append(
            f"  row {row.row_index}: {status} {row.action} name={row.name!r} "
            f"seats={row.seat_count}{floor_bit}{err}"
        )
    return "\n".join(lines)


def parse_json_import_payload(raw: Any) -> list[TableImportItemIn]:
    if isinstance(raw, dict):
        items_raw = raw.get("items")
        if not isinstance(items_raw, list):
            raise ValueError("invalid_json_structure")
        return [TableImportItemIn.model_validate(x) for x in items_raw]
    if isinstance(raw, list):
        return [TableImportItemIn.model_validate(x) for x in raw]
    raise ValueError("invalid_json_structure")
