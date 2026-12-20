"""Platform operator portal — SaaS metrics and tenant oversight for platform admins."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlmodel import Session, select

from . import models
from .db import get_session
from .phone_utils import normalize_phone_to_e164
from .security import get_current_user
from .settings import settings

router = APIRouter()
public_router = APIRouter()

_MAX_SUPPORT_CONTACTS = 10

# High enough for AG Grid paging (default page size 500) as the client base grows.
_TENANT_LIST_LIMIT = 5000
# 7/30/90 = daily buckets; 365/1095 = monthly buckets (1y / 3y).
_ALLOWED_USAGE_DAYS = frozenset({7, 30, 90, 365, 1095})


def _resolve_usage_days(days: int) -> int:
    if days not in _ALLOWED_USAGE_DAYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="usage_days must be one of: 7, 30, 90, 365, 1095",
        )
    return days


def _require_platform_operator(
    current_user: Annotated[models.User, Depends(get_current_user)],
) -> models.User:
    if current_user.role != models.UserRole.platform_operator:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform operator account required",
        )
    if current_user.tenant_id is not None or current_user.provider_id is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform operator account required",
        )
    return current_user


def _safe_signup_landing_path(tenant: models.Tenant) -> str | None:
    """Sanitize stored landing paths on read so older rows do not expose secrets."""
    from .signup_attribution import normalize_landing_path

    return normalize_landing_path(getattr(tenant, "signup_landing_path", None))


def _count_for_tenant(session: Session, model: type, tenant_id: int) -> int:
    value = session.exec(
        select(func.count()).select_from(model).where(model.tenant_id == tenant_id)  # type: ignore[arg-type]
    ).one()
    return int(value or 0)


def _owner_for_tenant(session: Session, tenant_id: int) -> models.User | None:
    return session.exec(
        select(models.User)
        .where(
            models.User.tenant_id == tenant_id,
            models.User.role == models.UserRole.owner,
        )
        .order_by(models.User.id)  # type: ignore[arg-type]
        .limit(1)
    ).first()


def _login_stats_by_user_ids(
    session: Session, user_ids: list[int]
) -> dict[int, tuple[int, datetime | None]]:
    """Return {user_id: (login_count, last_login_at)} for the given users."""
    ids = [uid for uid in user_ids if uid is not None]
    if not ids:
        return {}
    rows = session.exec(
        select(
            models.LoginEvent.user_id,
            func.count(),
            func.max(models.LoginEvent.logged_in_at),
        )
        .where(models.LoginEvent.user_id.in_(ids))  # type: ignore[union-attr]
        .group_by(models.LoginEvent.user_id)
    ).all()
    out: dict[int, tuple[int, datetime | None]] = {}
    for user_id, count, last_at in rows:
        if user_id is None:
            continue
        out[int(user_id)] = (int(count or 0), last_at)
    return out


def _login_stats_by_tenant_ids(
    session: Session,
    tenant_ids: list[int],
    *,
    since: datetime | None = None,
) -> dict[int, tuple[int, datetime | None]]:
    """Return {tenant_id: (login_count, last_login_at)} for login_event.tenant_id."""
    ids = [tid for tid in tenant_ids if tid is not None]
    if not ids:
        return {}
    stmt = (
        select(
            models.LoginEvent.tenant_id,
            func.count(),
            func.max(models.LoginEvent.logged_in_at),
        )
        .where(models.LoginEvent.tenant_id.in_(ids))  # type: ignore[union-attr]
        .group_by(models.LoginEvent.tenant_id)
    )
    if since is not None:
        stmt = stmt.where(models.LoginEvent.logged_in_at >= since)
    rows = session.exec(stmt).all()
    out: dict[int, tuple[int, datetime | None]] = {}
    for tenant_id, count, last_at in rows:
        if tenant_id is None:
            continue
        out[int(tenant_id)] = (int(count or 0), last_at)
    return out


def _top_active_tenants(
    session: Session, *, days: int = 30, limit: int = 10
) -> list[models.PlatformActiveTenant]:
    """Rank tenants by login volume in the last N UTC days."""
    now = datetime.now(timezone.utc)
    start_day = (now - timedelta(days=days - 1)).date()
    since = datetime(start_day.year, start_day.month, start_day.day, tzinfo=timezone.utc)
    rows = session.exec(
        select(
            models.LoginEvent.tenant_id,
            func.count(),
            func.max(models.LoginEvent.logged_in_at),
        )
        .where(
            models.LoginEvent.tenant_id.is_not(None),  # type: ignore[union-attr]
            models.LoginEvent.logged_in_at >= since,
        )
        .group_by(models.LoginEvent.tenant_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()
    out: list[models.PlatformActiveTenant] = []
    for tenant_id, count, last_at in rows:
        if tenant_id is None:
            continue
        tenant = session.get(models.Tenant, int(tenant_id))
        if tenant is None:
            continue
        owner = _owner_for_tenant(session, int(tenant_id))
        out.append(
            models.PlatformActiveTenant(
                id=int(tenant_id),
                name=tenant.name,
                login_count=int(count or 0),
                last_login_at=last_at,
                owner_email=owner.email if owner else None,
                owner_name=owner.full_name if owner else None,
            )
        )
    return out


def _tenant_summary(
    session: Session,
    tenant: models.Tenant,
    *,
    owner: models.User | None = None,
    login_stats: dict[int, tuple[int, datetime | None]] | None = None,
    tenant_login_stats: dict[int, tuple[int, datetime | None]] | None = None,
) -> models.PlatformTenantSummary:
    tenant_id = tenant.id
    if tenant_id is None:
        raise ValueError("Tenant id is required")

    if owner is None:
        owner = _owner_for_tenant(session, tenant_id)

    owner_login_count = 0
    owner_last_login_at: datetime | None = None
    if owner is not None and owner.id is not None:
        stats = login_stats
        if stats is None:
            stats = _login_stats_by_user_ids(session, [owner.id])
        owner_login_count, owner_last_login_at = stats.get(owner.id, (0, None))

    t_stats = tenant_login_stats
    if t_stats is None:
        t_stats = _login_stats_by_tenant_ids(session, [tenant_id])
    tenant_login_count, tenant_last_login_at = t_stats.get(tenant_id, (0, None))

    return models.PlatformTenantSummary(
        id=tenant_id,
        name=tenant.name,
        created_at=tenant.created_at,
        owner_email=owner.email if owner else None,
        owner_name=owner.full_name if owner else None,
        owner_login_count=owner_login_count,
        owner_last_login_at=owner_last_login_at,
        tenant_login_count=tenant_login_count,
        tenant_last_login_at=tenant_last_login_at,
        tenant_email=tenant.email,
        tenant_phone=tenant.phone,
        public_slug=getattr(tenant, "public_slug", None),
        city=getattr(tenant, "city", None),
        product_count=_count_for_tenant(session, models.Product, tenant_id),
        table_count=_count_for_tenant(session, models.Table, tenant_id),
        user_count=_count_for_tenant(session, models.User, tenant_id),
        order_count=_count_for_tenant(session, models.Order, tenant_id),
        reservation_count=_count_for_tenant(session, models.Reservation, tenant_id),
        signup_referrer_host=getattr(tenant, "signup_referrer_host", None),
        signup_utm_source=getattr(tenant, "signup_utm_source", None),
        signup_utm_medium=getattr(tenant, "signup_utm_medium", None),
        signup_utm_campaign=getattr(tenant, "signup_utm_campaign", None),
        signup_landing_path=_safe_signup_landing_path(tenant),
        signup_source_category=getattr(tenant, "signup_source_category", None),
    )


def _tenant_detail(session: Session, tenant: models.Tenant) -> models.PlatformTenantDetail:
    tenant_id = tenant.id
    if tenant_id is None:
        raise ValueError("Tenant id is required")

    staff_rows = session.exec(
        select(models.User)
        .where(models.User.tenant_id == tenant_id)
        .order_by(models.User.role, models.User.email)  # type: ignore[arg-type]
    ).all()
    login_stats = _login_stats_by_user_ids(
        session, [u.id for u in staff_rows if u.id is not None]
    )
    owner = next((u for u in staff_rows if u.role == models.UserRole.owner), None)
    if owner is None:
        owner = _owner_for_tenant(session, tenant_id)

    summary = _tenant_summary(
        session, tenant, owner=owner, login_stats=login_stats
    )

    return models.PlatformTenantDetail(
        **summary.model_dump(),
        business_type=(
            tenant.business_type.value if tenant.business_type is not None else None
        ),
        description=tenant.description,
        address=tenant.address,
        website=tenant.website,
        staff_users=[
            models.PlatformStaffContact(
                email=u.email,
                full_name=u.full_name,
                role=u.role.value,
                login_count=login_stats.get(u.id, (0, None))[0] if u.id else 0,
                last_login_at=login_stats.get(u.id, (0, None))[1] if u.id else None,
            )
            for u in staff_rows
        ],
    )


def _usage_day_key(value: datetime) -> str:
    """Normalize DB timestamps to a UTC YYYY-MM-DD bucket key."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.date().isoformat()


def _usage_month_key(value: datetime) -> str:
    """UTC calendar month as YYYY-MM-01."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return f"{value.year:04d}-{value.month:02d}-01"


def _iter_month_starts(start_day, end_day):
    """Yield first-of-month dates from start_day's month through end_day's month."""
    cur = start_day.replace(day=1)
    end = end_day.replace(day=1)
    while cur <= end:
        yield cur
        if cur.month == 12:
            cur = cur.replace(year=cur.year + 1, month=1)
        else:
            cur = cur.replace(month=cur.month + 1)


def _usage_last_n_days(session: Session, *, days: int = 30) -> list[models.PlatformUsageDay]:
    """Login + sign-up series for the last N UTC days.

    Windows ≤90 days use daily buckets. Longer windows (1y / 3y) use monthly buckets.
    """
    now = datetime.now(timezone.utc)
    start_day = (now - timedelta(days=days - 1)).date()
    end_day = now.date()
    start = datetime(start_day.year, start_day.month, start_day.day, tzinfo=timezone.utc)
    use_months = days > 90

    if use_months:
        login_bucket = func.date_trunc("month", models.LoginEvent.logged_in_at)
        signup_bucket = func.date_trunc("month", models.Tenant.created_at)
        key_fn = _usage_month_key
    else:
        login_bucket = func.date_trunc("day", models.LoginEvent.logged_in_at)
        signup_bucket = func.date_trunc("day", models.Tenant.created_at)
        key_fn = _usage_day_key

    login_rows = session.exec(
        select(login_bucket, func.count())
        .where(models.LoginEvent.logged_in_at >= start)
        .group_by(login_bucket)
    ).all()
    signup_rows = session.exec(
        select(signup_bucket, func.count())
        .where(models.Tenant.created_at >= start)
        .group_by(signup_bucket)
    ).all()

    login_counts: dict[str, int] = {}
    for bucket, count in login_rows:
        if bucket is None:
            continue
        login_counts[key_fn(bucket)] = int(count or 0)

    signup_counts: dict[str, int] = {}
    for bucket, count in signup_rows:
        if bucket is None:
            continue
        signup_counts[key_fn(bucket)] = int(count or 0)

    out: list[models.PlatformUsageDay] = []
    if use_months:
        for month_start in _iter_month_starts(start_day, end_day):
            key = month_start.isoformat()
            out.append(
                models.PlatformUsageDay(
                    date=key,
                    logins=login_counts.get(key, 0),
                    signups=signup_counts.get(key, 0),
                )
            )
        return out

    for offset in range(days):
        day = start_day + timedelta(days=offset)
        key = day.isoformat()
        out.append(
            models.PlatformUsageDay(
                date=key,
                logins=login_counts.get(key, 0),
                signups=signup_counts.get(key, 0),
            )
        )
    return out


def _login_summary(
    session: Session, row: models.LoginEvent
) -> models.PlatformLoginSummary:
    user_email: str | None = None
    if row.user_id is not None:
        user = session.get(models.User, row.user_id)
        if user:
            user_email = user.email

    tenant_name: str | None = None
    if row.tenant_id is not None:
        tenant = session.get(models.Tenant, row.tenant_id)
        if tenant:
            tenant_name = tenant.name

    return models.PlatformLoginSummary(
        logged_in_at=row.logged_in_at,
        role=row.role.value if row.role else None,
        tenant_id=row.tenant_id,
        tenant_name=tenant_name,
        login_scope=row.login_scope,
        user_email=user_email,
    )


@router.get("/me")
def platform_me(
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
) -> dict:
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
    }


@router.get("/tenants", response_model=list[models.PlatformTenantSummary])
def platform_tenants(
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
) -> list[models.PlatformTenantSummary]:
    tenants = session.exec(
        select(models.Tenant)
        .order_by(models.Tenant.created_at.desc())  # type: ignore[arg-type]
        .limit(_TENANT_LIST_LIMIT)
    ).all()
    tenant_ids = [t.id for t in tenants if t.id is not None]
    owners = session.exec(
        select(models.User)
        .where(
            models.User.tenant_id.in_(tenant_ids),  # type: ignore[union-attr]
            models.User.role == models.UserRole.owner,
        )
        .order_by(models.User.id)  # type: ignore[arg-type]
    ).all()
    owner_by_tenant: dict[int, models.User] = {}
    for user in owners:
        if user.tenant_id is None:
            continue
        # First owner by id wins (matches _owner_for_tenant).
        if user.tenant_id not in owner_by_tenant:
            owner_by_tenant[user.tenant_id] = user
    login_stats = _login_stats_by_user_ids(
        session, [u.id for u in owner_by_tenant.values() if u.id is not None]
    )
    tenant_login_stats = _login_stats_by_tenant_ids(session, tenant_ids)
    return [
        _tenant_summary(
            session,
            t,
            owner=owner_by_tenant.get(t.id) if t.id is not None else None,
            login_stats=login_stats,
            tenant_login_stats=tenant_login_stats,
        )
        for t in tenants
        if t.id is not None
    ]


@router.get("/tenants/{tenant_id}", response_model=models.PlatformTenantDetail)
def platform_tenant_detail(
    tenant_id: int,
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
) -> models.PlatformTenantDetail:
    tenant = session.get(models.Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    return _tenant_detail(session, tenant)


@router.get("/signup-attribution", response_model=models.PlatformSignupAttributionResponse)
def platform_signup_attribution(
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
    days: int = Query(30, description="Attribution window in days: 7, 30, or 90"),
) -> models.PlatformSignupAttributionResponse:
    from .signup_attribution import aggregate_signup_attribution

    if days not in (7, 30, 90):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="days must be one of: 7, 30, 90",
        )
    payload = aggregate_signup_attribution(session, days=days)
    return models.PlatformSignupAttributionResponse(**payload)


@router.get("/usage", response_model=models.PlatformUsageSeriesResponse)
def platform_usage(
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
    days: int = Query(30, description="Usage window in days: 7, 30, 90, 365, or 1095"),
) -> models.PlatformUsageSeriesResponse:
    usage_days = _resolve_usage_days(days)
    series = _usage_last_n_days(session, days=usage_days)
    return models.PlatformUsageSeriesResponse(
        usage_days=usage_days,
        usage_series=series,
        top_active_tenants=_top_active_tenants(session, days=usage_days, limit=10),
    )


@router.get("/metrics", response_model=models.PlatformMetricsResponse)
def platform_metrics(
    current_user: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
    usage_days: int = Query(30, description="Usage window in days: 7, 30, 90, 365, or 1095"),
) -> models.PlatformMetricsResponse:
    now = datetime.now(timezone.utc)
    since_30d = now - timedelta(days=30)
    since_24h = now - timedelta(hours=24)
    since_7d = now - timedelta(days=7)
    resolved_usage_days = _resolve_usage_days(usage_days)

    tenant_count = session.exec(select(func.count()).select_from(models.Tenant)).one()
    signups_last_30_days = session.exec(
        select(func.count())
        .select_from(models.Tenant)
        .where(models.Tenant.created_at >= since_30d)
    ).one()

    recent_tenants = session.exec(
        select(models.Tenant)
        .order_by(models.Tenant.created_at.desc())  # type: ignore[arg-type]
        .limit(10)
    ).all()

    logins_total = session.exec(
        select(func.count()).select_from(models.LoginEvent)
    ).one()
    logins_last_24_hours = session.exec(
        select(func.count())
        .select_from(models.LoginEvent)
        .where(models.LoginEvent.logged_in_at >= since_24h)
    ).one()
    logins_last_7_days = session.exec(
        select(func.count())
        .select_from(models.LoginEvent)
        .where(models.LoginEvent.logged_in_at >= since_7d)
    ).one()

    recent_login_rows = session.exec(
        select(models.LoginEvent)
        .order_by(models.LoginEvent.logged_in_at.desc())  # type: ignore[arg-type]
        .limit(20)
    ).all()
    last_login_at = recent_login_rows[0].logged_in_at if recent_login_rows else None
    usage_series = _usage_last_n_days(session, days=resolved_usage_days)

    return models.PlatformMetricsResponse(
        tenant_count=int(tenant_count or 0),
        signups_last_30_days=int(signups_last_30_days or 0),
        logins_total=int(logins_total or 0),
        logins_last_24_hours=int(logins_last_24_hours or 0),
        logins_last_7_days=int(logins_last_7_days or 0),
        last_login_at=last_login_at,
        recent_tenants=[
            _tenant_summary(session, t) for t in recent_tenants if t.id is not None
        ],
        recent_logins=[_login_summary(session, row) for row in recent_login_rows],
        usage_days=resolved_usage_days,
        usage_series=usage_series,
        usage_last_30_days=usage_series,
        top_active_tenants=_top_active_tenants(
            session, days=resolved_usage_days, limit=10
        ),
    )


class PlatformSupportContactPublic(BaseModel):
    id: int | None = None
    display_name: str
    whatsapp: str
    sort_order: int = 0
    enabled: bool = True


class PlatformSupportContactWrite(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    whatsapp: str = Field(min_length=8, max_length=32)
    sort_order: int = 0
    enabled: bool = True


class PlatformSupportContactsReplace(BaseModel):
    contacts: list[PlatformSupportContactWrite] = Field(default_factory=list)


def _support_contact_public(row: models.PlatformSupportContact) -> PlatformSupportContactPublic:
    return PlatformSupportContactPublic(
        id=row.id,
        display_name=row.display_name,
        whatsapp=row.whatsapp,
        sort_order=row.sort_order,
        enabled=bool(row.enabled),
    )


def _list_support_contacts(
    session: Session, *, enabled_only: bool = False
) -> list[models.PlatformSupportContact]:
    stmt = select(models.PlatformSupportContact).order_by(
        models.PlatformSupportContact.sort_order,  # type: ignore[arg-type]
        models.PlatformSupportContact.id,  # type: ignore[arg-type]
    )
    if enabled_only:
        stmt = stmt.where(models.PlatformSupportContact.enabled.is_(True))  # type: ignore[attr-defined]
    return list(session.exec(stmt).all())


@router.get("/support-contacts", response_model=list[PlatformSupportContactPublic])
def list_platform_support_contacts(
    _: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
) -> list[PlatformSupportContactPublic]:
    return [_support_contact_public(row) for row in _list_support_contacts(session)]


@router.put("/support-contacts", response_model=list[PlatformSupportContactPublic])
def replace_platform_support_contacts(
    body: PlatformSupportContactsReplace,
    _: Annotated[models.User, Depends(_require_platform_operator)],
    session: Session = Depends(get_session),
) -> list[PlatformSupportContactPublic]:
    if len(body.contacts) > _MAX_SUPPORT_CONTACTS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"At most {_MAX_SUPPORT_CONTACTS} support contacts allowed",
        )

    default_region = (getattr(settings, "default_phone_country", None) or "ES").upper()[:2]
    normalized: list[tuple[str, str, int, bool]] = []
    seen_names: set[str] = set()
    for idx, item in enumerate(body.contacts):
        name = (item.display_name or "").strip()
        if not name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="display_name is required",
            )
        name_key = name.casefold()
        if name_key in seen_names:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Duplicate display_name: {name}",
            )
        seen_names.add(name_key)
        e164 = normalize_phone_to_e164(item.whatsapp, default_region)
        if not e164:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid WhatsApp number for {name}",
            )
        normalized.append((name, e164, int(item.sort_order if item.sort_order else idx), bool(item.enabled)))

    for row in session.exec(select(models.PlatformSupportContact)).all():
        session.delete(row)
    session.commit()

    now = datetime.now(timezone.utc)
    created: list[models.PlatformSupportContact] = []
    for name, e164, sort_order, enabled in normalized:
        row = models.PlatformSupportContact(
            display_name=name,
            whatsapp=e164,
            sort_order=sort_order,
            enabled=enabled,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        created.append(row)
    session.commit()
    for row in created:
        session.refresh(row)
    return [_support_contact_public(row) for row in _list_support_contacts(session)]


@public_router.get(
    "/public/platform-support-contacts",
    response_model=list[PlatformSupportContactPublic],
)
def public_platform_support_contacts(
    session: Session = Depends(get_session),
) -> list[PlatformSupportContactPublic]:
    """Enabled support WhatsApp contacts for staff dashboard Need help? buttons."""
    return [
        _support_contact_public(row)
        for row in _list_support_contacts(session, enabled_only=True)
    ]
