"""Club loyalty HTTP: staff /loyalty + public loyalty/passkit (#327 / #624).

Order-linked `/orders/{order_id}/loyalty*` stays in `main.py` (coupled to orders).
Paths and auth match the previous `main.py` handlers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import loyalty_service as loyalty_svc
from . import loyalty_wallet
from . import models
from .contact_validation import normalize_email_address, normalize_phone_e164
from .db import get_session
from .permissions import Permission, require_permission
from .rate_limits import limiter, public_menu_ip_limit, rate_limit_key
from .settings import settings

router = APIRouter()
public_router = APIRouter()


@public_router.get("/public/tenants/{tenant_id}/loyalty")
@public_menu_ip_limit()
def public_loyalty_program_info(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """Public program summary when enabled (join page)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    program = loyalty_svc.get_program(session, tenant_id)
    if not program or not program.enabled:
        raise HTTPException(status_code=404, detail="Loyalty program is not enabled")
    return {
        "tenant_id": tenant_id,
        "tenant_name": tenant.name,
        "program_name": program.program_name,
        "mode": program.mode,
        "earn_units_per_order": program.earn_units_per_order,
        "redemption_threshold": program.redemption_threshold,
        "reward_discount_cents": program.reward_discount_cents,
        "vip_silver_min_lifetime_units": int(
            getattr(program, "vip_silver_min_lifetime_units", 0) or 0
        ),
        "vip_gold_min_lifetime_units": int(
            getattr(program, "vip_gold_min_lifetime_units", 0) or 0
        ),
        "referral_bonus_units": int(getattr(program, "referral_bonus_units", 0) or 0),
        "wallet": loyalty_svc.wallet_pass_status(program, include_detail=False),
    }


@public_router.post("/public/tenants/{tenant_id}/loyalty/join")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_loyalty_join_per_hour', 20)}/hour",
    key_func=rate_limit_key,
)
def public_loyalty_join(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.LoyaltyJoinCreate,
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    email = normalize_email_address(body.email) if body.email else None
    phone = None
    if body.phone:
        try:
            phone = normalize_phone_e164(body.phone, settings.default_phone_country)
        except ValueError:
            phone = body.phone.strip()[:40] or None
    membership = loyalty_svc.join_program(
        session,
        tenant_id=tenant_id,
        display_name=body.display_name,
        email=email,
        phone=phone,
        birthday_month=body.birthday_month,
        birthday_day=body.birthday_day,
        referral_code=body.referral_code,
    )
    program = loyalty_svc.get_program(session, tenant_id)
    pass_info = {}
    if program:
        pass_info = loyalty_wallet.prepare_passes_on_join(
            session, membership=membership, program=program, tenant=tenant
        )
    session.commit()
    session.refresh(membership)
    program = loyalty_svc.get_program(session, tenant_id)
    payload = {
        "ok": True,
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "wallet": pass_info.get("wallet")
        or loyalty_svc.wallet_pass_status(program, include_detail=False),
    }
    if pass_info.get("apple_pkpass_path"):
        payload["apple_pkpass_path"] = pass_info["apple_pkpass_path"]
    if pass_info.get("google_save_url"):
        payload["google_save_url"] = pass_info["google_save_url"]
    return payload


@public_router.post("/public/tenants/{tenant_id}/loyalty/recover")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_loyalty_join_per_hour', 20)}/hour",
    key_func=rate_limit_key,
)
def public_loyalty_recover(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.LoyaltyRecoverCreate,
    session: Session = Depends(get_session),
) -> dict:
    """Find an existing membership by email or phone and return the card token (#372)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    program = loyalty_svc.get_program(session, tenant_id)
    if not program or not program.enabled:
        raise HTTPException(status_code=404, detail="Loyalty program is not enabled")
    email = normalize_email_address(body.email) if body.email else None
    phone = None
    if body.phone:
        try:
            phone = normalize_phone_e164(body.phone, settings.default_phone_country)
        except ValueError:
            phone = body.phone.strip()[:40] or None
    if not email and not phone:
        raise HTTPException(status_code=400, detail="email or phone is required")
    membership = loyalty_svc.find_membership_by_contact(
        session, tenant_id=tenant_id, email=email, phone=phone
    )
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    pass_info = loyalty_wallet.prepare_passes_on_join(
        session, membership=membership, program=program, tenant=tenant
    )
    session.commit()
    session.refresh(membership)
    payload = {
        "ok": True,
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "wallet": pass_info.get("wallet")
        or loyalty_svc.wallet_pass_status(program, include_detail=False),
    }
    if pass_info.get("apple_pkpass_path"):
        payload["apple_pkpass_path"] = pass_info["apple_pkpass_path"]
    if pass_info.get("google_save_url"):
        payload["google_save_url"] = pass_info["google_save_url"]
    return payload


@public_router.get("/public/loyalty/members/{member_token}")
@public_menu_ip_limit()
def public_loyalty_balance(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=False, program=program
        ),
        "program": loyalty_svc.program_to_dict(program) if program else None,
        "wallet": loyalty_svc.wallet_pass_status(program, include_detail=False),
    }


@public_router.get("/public/loyalty/members/{member_token}/wallet")
@public_menu_ip_limit()
def public_loyalty_wallet_status(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    status_payload = loyalty_svc.wallet_pass_status(program, include_detail=False)
    status_payload["membership_id"] = membership.id
    if status_payload.get("apple_wallet_available"):
        status_payload["apple_pkpass_path"] = (
            f"/public/loyalty/members/{member_token}/wallet/apple.pkpass"
        )
    if status_payload.get("google_wallet_available") and getattr(
        membership, "google_loyalty_object_id", None
    ):
        try:
            status_payload["google_save_url"] = loyalty_wallet.google_save_url(
                membership.google_loyalty_object_id  # type: ignore[arg-type]
            )
        except Exception:
            pass
    elif status_payload.get("google_wallet_available"):
        tenant = session.get(models.Tenant, membership.tenant_id)
        if program and tenant:
            oid = loyalty_wallet.ensure_google_loyalty_object(
                session, membership=membership, program=program, tenant=tenant
            )
            session.commit()
            if oid:
                try:
                    status_payload["google_save_url"] = loyalty_wallet.google_save_url(oid)
                except Exception:
                    pass
    return status_payload


@public_router.get("/public/loyalty/members/{member_token}/wallet/apple.pkpass")
@public_menu_ip_limit()
def public_loyalty_apple_pkpass(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
):
    """Download a signed Apple Wallet .pkpass when platform certs are configured."""
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Membership not found")
    status = loyalty_svc.wallet_pass_status(program, include_detail=False)
    if not status.get("apple_wallet_available"):
        raise HTTPException(
            status_code=503,
            detail="Apple Wallet passes are not available",
        )
    try:
        data = loyalty_wallet.build_pkpass_bytes(
            membership=membership, program=program, tenant=tenant
        )
        session.add(membership)
        session.commit()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to build pass: {exc}") from exc
    return Response(
        content=data,
        media_type="application/vnd.apple.pkpass",
        headers={
            "Content-Disposition": f'attachment; filename="loyalty-{membership.id}.pkpass"',
        },
    )


@public_router.get("/public/loyalty/members/{member_token}/wallet/google")
@public_menu_ip_limit()
def public_loyalty_google_save(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Return Google Wallet save URL (JWT) when issuer is configured."""
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Membership not found")
    status = loyalty_svc.wallet_pass_status(program, include_detail=False)
    if not status.get("google_wallet_available"):
        raise HTTPException(
            status_code=503,
            detail="Google Wallet passes are not available",
        )
    oid = loyalty_wallet.ensure_google_loyalty_object(
        session, membership=membership, program=program, tenant=tenant
    )
    session.commit()
    if not oid:
        raise HTTPException(status_code=503, detail="Could not create Google Wallet object")
    try:
        save_url = loyalty_wallet.google_save_url(oid)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to build save URL: {exc}") from exc
    return {"ok": True, "google_save_url": save_url, "object_id": oid}


# ---- PassKit web service (Apple Wallet push-update) ----
# webServiceURL = {PUBLIC_APP_BASE_URL}{ROOT_PATH}/public/passkit


class _PassKitRegisterBody(BaseModel):
    pushToken: str = Field(min_length=1, max_length=255)


@public_router.post(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/"
    "{pass_type_identifier}/{serial_number}"
)
def passkit_register_device(
    device_library_identifier: str,
    pass_type_identifier: str,
    serial_number: str,
    body: _PassKitRegisterBody,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if pass_type_identifier != (settings.loyalty_apple_pass_type_id or "").strip():
        raise HTTPException(status_code=404, detail="Pass type not found")
    already = session.exec(
        select(models.LoyaltyAppleDevice).where(
            models.LoyaltyAppleDevice.membership_id == membership.id,
            models.LoyaltyAppleDevice.device_library_identifier == device_library_identifier,
        )
    ).first()
    loyalty_wallet.register_apple_device(
        session,
        membership=membership,
        device_library_identifier=device_library_identifier,
        push_token=body.pushToken,
    )
    session.commit()
    return Response(status_code=200 if already else 201)


@public_router.delete(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/"
    "{pass_type_identifier}/{serial_number}"
)
def passkit_unregister_device(
    device_library_identifier: str,
    pass_type_identifier: str,
    serial_number: str,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    loyalty_wallet.unregister_apple_device(
        session,
        membership=membership,
        device_library_identifier=device_library_identifier,
    )
    session.commit()
    return Response(status_code=200)


@public_router.get(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/{pass_type_identifier}"
)
def passkit_list_updatable_passes(
    device_library_identifier: str,
    pass_type_identifier: str,
    passesUpdatedSince: str | None = None,
    session: Session = Depends(get_session),
):
    serials, last_updated = loyalty_wallet.apple_serials_updated_since(
        session,
        device_library_identifier=device_library_identifier,
        pass_type_id=pass_type_identifier,
        passes_updated_since=passesUpdatedSince,
    )
    if not serials:
        return Response(status_code=204)
    return {"serialNumbers": serials, "lastUpdated": last_updated}


@public_router.get("/public/passkit/v1/passes/{pass_type_identifier}/{serial_number}")
def passkit_get_latest_pass(
    pass_type_identifier: str,
    serial_number: str,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if pass_type_identifier != (settings.loyalty_apple_pass_type_id or "").strip():
        raise HTTPException(status_code=404, detail="Pass type not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Pass not found")
    data = loyalty_wallet.build_pkpass_bytes(
        membership=membership, program=program, tenant=tenant
    )
    session.commit()
    return Response(
        content=data,
        media_type="application/vnd.apple.pkpass",
        headers={
            "Last-Modified": datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
        },
    )


@public_router.post("/public/passkit/v1/log")
def passkit_log() -> dict:
    return {"ok": True}


@router.get("/program")
def get_loyalty_program(
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
) -> dict:
    program = loyalty_svc.get_or_create_program(session, current_user.tenant_id)
    session.commit()
    session.refresh(program)
    return {
        **loyalty_svc.program_to_dict(program),
        "wallet": loyalty_svc.wallet_pass_status(program),
        "join_path": f"/loyalty/{current_user.tenant_id}",
    }


@router.put("/program")
def update_loyalty_program(
    body: models.LoyaltyProgramUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    program = loyalty_svc.get_or_create_program(session, current_user.tenant_id)
    if body.enabled is not None:
        program.enabled = body.enabled
    if body.program_name is not None:
        name = body.program_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="program_name cannot be empty")
        program.program_name = name[:120]
    if body.mode is not None:
        mode = body.mode.strip().lower()
        if mode not in ("points", "stamps"):
            raise HTTPException(status_code=400, detail="mode must be points or stamps")
        program.mode = mode
    if body.earn_units_per_order is not None:
        program.earn_units_per_order = body.earn_units_per_order
    if body.redemption_threshold is not None:
        program.redemption_threshold = body.redemption_threshold
    if body.reward_discount_cents is not None:
        program.reward_discount_cents = body.reward_discount_cents
    if body.birthday_bonus_units is not None:
        program.birthday_bonus_units = body.birthday_bonus_units
    if body.vip_silver_min_lifetime_units is not None:
        program.vip_silver_min_lifetime_units = body.vip_silver_min_lifetime_units
    if body.vip_gold_min_lifetime_units is not None:
        program.vip_gold_min_lifetime_units = body.vip_gold_min_lifetime_units
    if body.referral_bonus_units is not None:
        program.referral_bonus_units = body.referral_bonus_units
    if body.referral_invitee_bonus_units is not None:
        program.referral_invitee_bonus_units = body.referral_invitee_bonus_units
    if body.wallet_passes_enabled is not None:
        program.wallet_passes_enabled = body.wallet_passes_enabled
    silver = int(getattr(program, "vip_silver_min_lifetime_units", 0) or 0)
    gold = int(getattr(program, "vip_gold_min_lifetime_units", 0) or 0)
    if silver > 0 and gold > 0 and gold < silver:
        raise HTTPException(
            status_code=400,
            detail="vip_gold_min_lifetime_units must be >= vip_silver_min_lifetime_units",
        )
    program.updated_at = datetime.now(timezone.utc)
    session.add(program)
    session.commit()
    session.refresh(program)
    return loyalty_svc.program_to_dict(program)


@router.get("/memberships")
def list_loyalty_memberships(
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    q = select(models.LoyaltyMembership).where(
        models.LoyaltyMembership.tenant_id == current_user.tenant_id
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.where(
            (models.LoyaltyMembership.display_name.ilike(term))
            | (models.LoyaltyMembership.email.ilike(term))
            | (models.LoyaltyMembership.phone.ilike(term))
        )
    q = q.order_by(models.LoyaltyMembership.joined_at.desc()).limit(limit)
    rows = session.exec(q).all()
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return [
        loyalty_svc.membership_to_dict(m, include_token=True, program=program) for m in rows
    ]


@router.get("/memberships/{membership_id}")
def get_loyalty_membership(
    membership_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
) -> dict:
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    entries = session.exec(
        select(models.LoyaltyLedgerEntry)
        .where(models.LoyaltyLedgerEntry.membership_id == membership_id)
        .order_by(models.LoyaltyLedgerEntry.created_at.desc())
        .limit(50)
    ).all()
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "ledger": [loyalty_svc.ledger_to_dict(e) for e in entries],
    }


@router.post("/memberships/{membership_id}/adjust")
def adjust_loyalty_membership(
    membership_id: int,
    body: models.LoyaltyAdjustCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    entry = loyalty_svc.adjust_balance(
        session,
        membership=membership,
        delta_units=body.delta_units,
        note=body.note,
        created_by_user_id=current_user.id,  # type: ignore[arg-type]
    )
    session.commit()
    session.refresh(membership)
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "entry": loyalty_svc.ledger_to_dict(entry),
    }


@router.delete("/memberships/{membership_id}")
def delete_loyalty_membership(
    membership_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Hard-delete a loyalty membership (tenant-scoped). Ledger/devices cascade; orders unlink."""
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    session.delete(membership)
    session.commit()
    return {"ok": True, "id": membership_id}


