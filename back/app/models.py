from datetime import date, datetime, time, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON as SA_JSON, Column, Date, DateTime, Enum as SAEnum, Text, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlmodel import Field, Relationship, SQLModel

# JSONB on PostgreSQL; generic JSON so SQLite unit-test DDL can compile (create_all).
PgJSON = SA_JSON().with_variant(JSONB(), "postgresql")


# ============ TAX (VAT/IVA) ============


class Tax(SQLModel, table=True):
    """
    Per-tenant tax rates (e.g. IVA 10%, 21%, 0%) with validity period.
    Prices are tax-inclusive; used for invoice breakdown and reporting.
    """
    __tablename__ = "tax"
    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    name: str = Field(max_length=128)  # e.g. "IVA 10%", "IVA reducido"
    rate_percent: int = Field()  # 0, 10, 21
    valid_from: date = Field(sa_column=Column(Date, nullable=False))
    valid_to: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TaxCreate(SQLModel):
    """Create a tax rate (e.g. IVA 10%, 21%, 0%)."""
    name: str = Field(max_length=128)
    rate_percent: int = Field(ge=0, le=100)
    valid_from: date
    valid_to: date | None = None


class TaxUpdate(SQLModel):
    """Update tax (e.g. set valid_to when rate changes)."""
    name: str | None = None
    rate_percent: int | None = Field(default=None, ge=0, le=100)
    valid_from: date | None = None
    valid_to: date | None = None


class OrderStatus(str, Enum):
    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    out_for_delivery = "out_for_delivery"  # Courier picked up; en route to customer
    partially_delivered = "partially_delivered"  # Some items delivered, some not
    paid = "paid"
    completed = "completed"
    cancelled = "cancelled"


class OrderChannel(str, Enum):
    """How the order was placed / fulfilled (kitchen + courier distinguish channels)."""

    table = "table"  # dine-in (default)
    satisfecho_delivery = "satisfecho_delivery"  # first-party Satisfecho Delivery
    marketplace = "marketplace"  # third-party (Glovo/Uber); usually paired with delivery_integration_id


class BusinessType(str, Enum):
    restaurant = "restaurant"
    bar = "bar"
    cafe = "cafe"
    retail = "retail"
    service = "service"
    other = "other"


class UserRole(str, Enum):
    owner = "owner"
    admin = "admin"
    kitchen = "kitchen"
    bartender = "bartender"  # Prepares drinks and beverages
    waiter = "waiter"
    receptionist = "receptionist"
    accountant = "accountant"  # Reports viewer: report:read only (no order/settings writes)
    courier = "courier"  # Delivery driver – tenant-scoped, dedicated courier portal
    provider = "provider"  # Product provider (supplier) – no tenant, has provider_id
    platform_operator = "platform_operator"  # SaaS platform admin – no tenant, no provider


class Tenant(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Business Profile Fields
    business_type: BusinessType | None = Field(default=None)
    description: str | None = None
    phone: str | None = None
    whatsapp: str | None = None
    email: str | None = None
    address: str | None = None
    # City for public menu slug (name-city, #413); optional until set in Settings
    city: str | None = Field(default=None, max_length=120)
    # Unique public path segment for /public-menu/{slug}; numeric id still works
    public_slug: str | None = Field(default=None, max_length=160, index=True)
    # Optional BYOD hostname (e.g. menu.restaurant.com); Host → public menu (#570)
    custom_domain: str | None = Field(default=None, max_length=253, index=True)
    # Ownership proof (#574): resolve-host only when verified_at is set
    custom_domain_verified_at: datetime | None = Field(default=None)
    custom_domain_challenge: str | None = Field(default=None, max_length=64)
    # Public layout on verified custom domain (#595): menu_first (default) | storefront
    public_layout_template: str = Field(default="menu_first", max_length=32)
    storefront_nav_about: bool = Field(default=True)
    storefront_nav_book: bool = Field(default=True)
    storefront_nav_waitlist: bool = Field(default=True)
    website: str | None = None
    tax_id: str | None = None  # Tax ID / VAT number (e.g. DE123456789)
    cif: str | None = None  # CIF / NIF (Spain: B12345678)
    ccc: str | None = None  # Código Cuenta de Cotización (ES social security account); optional legal header
    logo_filename: str | None = None  # Stored in uploads/{tenant_id}/logo/
    header_background_filename: str | None = None  # Stored in uploads/{tenant_id}/header/
    # Public-facing pages (book, menu, reservation view): background color as hex (e.g. #1E22AA for RAL5002 Azul)
    public_background_color: str | None = None
    # Primary CTA / button colour on public pages (hex). Null → front uses blue OOBE default.
    public_primary_color: str | None = None
    opening_hours: str | None = (
        None  # JSON string: {"monday": {"open": "09:00", "close": "22:00", "closed": false}, ...}
    )
    immediate_payment_required: bool = Field(
        default=False
    )  # Require immediate payment for orders

    # Strict must-pay-to-close (#465): block unpaid close/finish/soft-delete (default off)
    strict_must_pay_to_close: bool = Field(default=False)
    strict_must_pay_dine_in: bool = Field(default=True)
    strict_must_pay_takeaway: bool = Field(default=True)
    strict_must_pay_delivery: bool = Field(default=False)
    strict_must_pay_allow_override: bool = Field(default=True)

    # Currency: store ISO 4217 code internally; frontend derives symbol via Intl.
    # Keep `currency` (symbol) for backward compatibility.
    currency_code: str | None = Field(
        default=None
    )  # ISO 4217, e.g. EUR, USD, MXN, INR, CNY, TWD
    currency: str | None = Field(default=None)  # Legacy symbol (€, $, etc.)

    # Default UI language for this tenant (e.g. en, es, ca, de, zh-CN, hi)
    default_language: str | None = Field(default=None)

    # IANA timezone for this tenant (e.g. America/Mazatlan, Europe/Madrid)
    timezone: str | None = Field(default=None)

    # ISO 3166-1 alpha-2 (e.g. ES, IN); used for contract-template presets and similar locale rules
    country_code: str | None = Field(default=None, max_length=2)

    stripe_secret_key: str | None = Field(
        default=None
    )  # Stripe secret key for this tenant
    stripe_publishable_key: str | None = Field(
        default=None
    )  # Stripe publishable key for this tenant
    # Guest Pay with crypto (Stripe stablecoin / Crypto payment method); requires Stripe keys + Dashboard enablement
    stripe_crypto_enabled: bool = Field(default=False)
    # Stripe Dashboard signing secret (whsec_…) for POST /public/webhooks/stripe/{tenant_id} (#596)
    stripe_webhook_secret: str | None = Field(default=None)

    revolut_merchant_secret: str | None = Field(
        default=None
    )  # Revolut Merchant API secret for this tenant (online payments via Revolut)
    # Revolut Merchant webhook signing secret for POST /public/webhooks/revolut/{tenant_id} (#596)
    revolut_webhook_secret: str | None = Field(default=None)

    # Owner onboarding checklist (#463): explicit cash-only path (no Stripe/Revolut)
    cash_only_payments_ack: bool = Field(default=False)

    # Inventory Management (commented out - migration not applied)
    # inventory_tracking_enabled: bool = Field(
    #     default=False
    # )  # Enable auto-deduction on orders

    # Warehouse transfers / adjust (#588): allow location qty below zero (default off)
    inventory_allow_negative_stock: bool = Field(default=False)

    # Location verification for GPS-based order validation
    latitude: float | None = Field(default=None)
    longitude: float | None = Field(default=None)
    location_radius_meters: int = Field(default=100)  # Default 100m radius
    location_check_enabled: bool = Field(default=False)

    # Per-tenant SMTP / email (optional; fallback to global config.env)
    smtp_host: str | None = Field(default=None)
    smtp_port: int | None = Field(default=None)
    smtp_use_tls: bool | None = Field(default=None)
    smtp_user: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)
    email_from: str | None = Field(default=None)
    email_from_name: str | None = Field(default=None)
    # Reservation confirmation email (plain text with {{placeholders}} incl. reservation_link_block_html,
    # restaurant_contact_block_html; see reservation_email_template.py)
    reservation_confirmation_email_subject: str | None = Field(default=None)
    reservation_confirmation_email_body: str | None = Field(default=None)

    # Per-tenant WhatsApp reminders (Twilio); fallback to platform TWILIO_* (#598)
    whatsapp_content_sid: str | None = Field(default=None, max_length=64)
    whatsapp_twilio_account_sid: str | None = Field(default=None, max_length=64)
    whatsapp_twilio_from: str | None = Field(default=None, max_length=32)
    whatsapp_twilio_auth_token_encrypted: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )

    # Working plan: notify owner when staff update the schedule
    working_plan_updated_at: datetime | None = Field(default=None)
    working_plan_owner_seen_at: datetime | None = Field(default=None)

    # Reservation options: pre-payment (discounted on meal), policies, reminders
    reservation_prepayment_cents: int | None = Field(default=None)
    reservation_prepayment_text: str | None = Field(
        default=None
    )  # Shown inside {{prepayment_notice}}; use {{prepayment_text}} alone only without {{prepayment_notice}} (see reservation_email_template.py)
    reservation_cancellation_policy: str | None = Field(default=None)
    reservation_arrival_tolerance_minutes: int | None = Field(default=None)  # e.g. 15
    # Planning: average seated session length; used to free tables for later reservation slots (null = legacy same-day block)
    reservation_average_table_turn_minutes: int | None = Field(default=None)
    # Interval between bookable start times on public grid (null or unset = 15 minutes)
    reservation_slot_minutes: int | None = Field(default=None)
    # When set (>0), caps total guests per time slot to min(physical reservable seats, this value).
    reservation_max_guests_per_slot: int | None = Field(default=None)
    # Tables kept out of reservation pool so walk-ins can be seated (smallest tables dropped first from pool)
    reservation_walk_in_tables_reserved: int = Field(default=0)
    reservation_dress_code: str | None = Field(default=None)
    reservation_reminder_24h_enabled: bool = Field(default=False)
    reservation_reminder_2h_enabled: bool = Field(default=False)
    # LiveKit reservation voice/chat agent (#466); master default off
    reservation_agent_enabled: bool = Field(default=False)
    reservation_agent_chat_enabled: bool = Field(default=True)
    reservation_agent_voice_enabled: bool = Field(default=True)
    # Post-visit thank-you + feedback/Google review email (#462); default off
    post_visit_thank_you_email_enabled: bool = Field(default=False)

    # Daily owner digest email (#464); default off
    daily_owner_digest_enabled: bool = Field(default=False)
    daily_owner_digest_send_time: str = Field(default="07:00", max_length=5)
    daily_owner_digest_include_unpaid: bool = Field(default=True)
    daily_owner_digest_include_low_stock: bool = Field(default=True)
    daily_owner_digest_extra_emails: str | None = Field(default=None)
    daily_owner_digest_last_sent_on: date | None = Field(
        default=None, sa_column=Column(Date, nullable=True)
    )

    # Guest birthday capture (reservations): default capture-only, no marketing outbound
    guest_birthday_capture_enabled: bool = Field(default=True)
    guest_birthday_marketing_enabled: bool = Field(default=False)
    guest_birthday_consent_text: str | None = Field(default=None)  # GDPR copy when marketing enabled

    # SMS marketing / win-back (#592); Twilio SMS; default off
    sms_marketing_enabled: bool = Field(default=False)
    sms_win_back_enabled: bool = Field(default=False)
    sms_win_back_days: int = Field(default=60)
    sms_consent_text: str | None = Field(default=None)
    sms_twilio_from: str | None = Field(default=None, max_length=32)

    # Satisfecho Delivery: flat fee + coverage (postal list and/or radius from lat/lng)
    delivery_fee_cents: int = Field(default=0)
    delivery_radius_meters: int | None = Field(default=None)
    delivery_postal_codes: str | None = Field(
        default=None
    )  # JSON array of allowed postal codes, e.g. ["28001","28002"]
    # Auto-assign courier when creating/paying Satisfecho Delivery with no courier (#593)
    delivery_auto_assign_enabled: bool = Field(default=False)

    # Public careers / "Trabaja con nosotros" (#447); default off
    careers_enabled: bool = Field(default=False)
    careers_why_text: str | None = Field(default=None)  # Owner-editable "why work here"
    careers_retention_days: int = Field(default=180)  # Auto-delete applications after N days

    # Public feedback page: optional "Write a review" link (Google Business Profile / Maps)
    public_google_review_url: str | None = Field(default=None, max_length=2048)
    # Public pages: optional Google Maps place or directions URL (Share link from Maps)
    public_google_maps_url: str | None = Field(default=None, max_length=2048)
    # Public pages: optional OpenStreetMap URL (share link from openstreetmap.org)
    public_openstreetmap_url: str | None = Field(default=None, max_length=2048)
    # Public pages: optional legal document URLs (fallback: PUBLIC_* in config.env)
    public_terms_of_service_url: str | None = Field(default=None, max_length=2048)
    public_privacy_policy_url: str | None = Field(default=None, max_length=2048)

    # Kitchen/Bar display: wait-time thresholds (minutes) for card color (green -> yellow -> orange -> red)
    kitchen_display_timer_yellow_minutes: int | None = Field(default=5)
    kitchen_display_timer_orange_minutes: int | None = Field(default=10)
    kitchen_display_timer_red_minutes: int | None = Field(default=15)
    # Kitchen SLA (#450): absolute vs % of expected; multi-item ticket aggregation
    kitchen_sla_threshold_mode: str = Field(default="absolute", max_length=32)
    kitchen_sla_ticket_aggregation: str = Field(default="max_line", max_length=32)
    kitchen_display_timer_yellow_percent: int = Field(default=70)
    kitchen_display_timer_orange_percent: int = Field(default=90)
    kitchen_display_timer_red_percent: int = Field(default=100)
    kitchen_expected_prep_by_category: dict | None = Field(
        default=None, sa_column=Column(PgJSON, nullable=True)
    )
    # KDS course pacing (#511): when True, product.course > 1 lines start held until fire
    course_pacing_enabled: bool = Field(default=False)

    # Waiter floor service run checklist (#555). Default flow FK is in SQL migration only
    # (avoids circular Tenant ↔ service_run_flow metadata).
    service_run_enabled: bool = Field(default=False)
    service_run_default_flow_id: int | None = Field(default=None, index=True)

    # POS checkout: up to 4 tip percentages (e.g. 5,10,15,20); empty list disables tips; null = legacy default in API
    tip_preset_percents: list | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))
    # VAT/IVA rate (0–100) applied to tip amount for invoice breakdown (tax-inclusive tip, same basis as menu prices)
    tip_tax_rate_percent: int | None = Field(default=0)
    # POS: "preset" = tip from tip_preset_percents; "overpayment" = staff enters amount paid, tip = difference (see OrderMarkPaid)
    tip_entry_mode: str = Field(default="preset", max_length=32)

    # Cash control (#471): when True (default), only owner/admin may PUT /orders/{id}/unmark-paid
    # Kept in sync with unmark_paid_roles for older clients.
    unmark_paid_managers_only: bool = Field(default=True)
    # Roles allowed to unmark paid (#471 Access rights); JSON list e.g. ["owner","admin"]. Owner always implied.
    unmark_paid_roles: list | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))

    # Report integrity (#472): when True (default), only owner may soft-delete paid/completed orders
    delete_paid_orders_owner_only: bool = Field(default=True)

    # Security (#481 / #401 follow-up): when True, tenant staff must enable TOTP
    require_staff_otp: bool = Field(default=False)

    # Default tax (IVA) applied system-wide when product has no tax override
    default_tax_id: int | None = Field(default=None, foreign_key="tax.id", index=True)
    # How guest/staff surfaces show unit prices (#455): inclusive (default) | exclusive.
    # Stored/billed amounts remain tax-inclusive; payable totals stay server-authoritative.
    price_display_mode: str = Field(default="inclusive", max_length=16)
    # Staff landing after login / brand home (#510/#523): dashboard | tables_canvas | waiter_floor
    staff_home_mode: str = Field(default="dashboard", max_length=32)
    # Waiter floor table detail: recent order history rows (#547); 0 hides; clamp 0-20
    waiter_floor_recent_orders_limit: int = Field(default=5)
    # Billing customer CSV import match precedence (#467): email_then_tax_id (default) | tax_id_then_email
    billing_customer_import_match: str = Field(default="email_then_tax_id", max_length=32)

    # KDS: unmapped products fall back to these prep stations (by category route)
    default_kitchen_station_id: int | None = Field(
        default=None, foreign_key="kitchen_station.id", index=True
    )
    default_bar_station_id: int | None = Field(
        default=None, foreign_key="kitchen_station.id", index=True
    )

    # Staff app: JSONB stores only disabled module keys; see tenant_ui_modules.resolve_tenant_ui_modules
    ui_modules: dict | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))

    # Tenant-defined subcategory names per category (merged into GET /catalog/categories)
    custom_subcategories: dict | None = Field(
        default=None, sa_column=Column(PgJSON, nullable=True)
    )

    # Staff clock-in: venue QR secret (hex digest of HMAC-SHA256); null = QR not required for clock actions
    clock_qr_token_hash: str | None = Field(default=None, max_length=128)
    # Fernet ciphertext of the plain token (same secret as hash pepper); enables admin re-download in Settings
    clock_qr_token_encrypted: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    # When clock QR is active, optionally require GPS within tenant latitude/longitude + location_radius_meters
    clock_qr_location_verify: bool = Field(default=False)

    # Spain VeriFactu-oriented fiscal invoicing (server-side issuance; AEAT wiring is separate)
    fiscal_mode: str = Field(default="off", max_length=16)  # off | test | live
    fiscal_invoice_series: str = Field(default="VF", max_length=32)
    fiscal_invoice_next_number: int = Field(default=1)
    fiscal_aeat_api_secret: str | None = Field(default=None, max_length=512)

    # Pre-cuenta / guest bill (non-fiscal) print disclaimer (#475): auto | on | off
    # auto = show when country_code or fiscal_country is ES
    precuenta_print_disclaimer_mode: str = Field(default="auto", max_length=8)

    # Thermal ESC/POS paper width for LAN print agent (58 → 32 cols, 80 → 48 cols)
    thermal_paper_mm: int = Field(default=58)
    # escpos = kitchen thermal; plain = ASCII for office printers (HP ENVY etc.)
    thermal_print_protocol: str = Field(default="escpos", max_length=16)
    # Guest bills/receipts: merge identical lines (same product, unit price, notes). Default on (#650).
    receipt_merge_identical_items: bool = Field(default=True)
    # Kitchen/bar tickets: classic (default, long header) | compact (#674)
    kitchen_ticket_layout: str = Field(default="classic", max_length=16)

    # Tenant MCP server (#494): off by default; keys managed in Settings → Integrations → MCP
    mcp_enabled: bool = Field(default=False)
    # When True (default), owner + admin may create/rotate/revoke keys; owner always may
    mcp_admin_may_manage_keys: bool = Field(default=True)

    # Floor dish-ready alerts (#496): sound + optional tablet vibrate when kitchen marks ready
    dish_ready_alert_enabled: bool = Field(default=True)
    # Sound preset: chime | bell | double (distinct from call-waiter / new-order)
    dish_ready_alert_sound: str = Field(default="chime", max_length=32)
    dish_ready_alert_vibrate: bool = Field(default=True)
    # When True, ready/pickup alerts go to all floor roles; default False = assigned waiter + managers (#497)
    dish_ready_alert_broadcast: bool = Field(default=False)

    # Germany TSE / KassenSichV (separate from VeriFactu — see docs/0072-tse-fiscal-compliance.md)
    fiscal_country: str | None = Field(default=None, max_length=2)  # e.g. DE, ES (UI hint)
    tse_mode: str = Field(default="off", max_length=16)  # off | test | live
    tse_client_id: str | None = Field(default=None, max_length=128)
    tse_api_secret: str | None = Field(default=None, max_length=512)
    tse_serial_number: str | None = Field(default=None, max_length=128)
    tse_signature_counter: int = Field(default=1)

    # Platform SaaS subscription (Satisfecho paywall — not restaurant guest payments)
    # none | trialing | active | canceled | past_due | grandfathered
    saas_subscription_status: str = Field(default="grandfathered", max_length=32)
    saas_trial_ends_at: datetime | None = Field(default=None)
    saas_subscription_ends_at: datetime | None = Field(default=None)
    saas_stripe_customer_id: str | None = Field(default=None, max_length=255)
    saas_stripe_subscription_id: str | None = Field(default=None, max_length=255)

    # Inactive tenant housekeeping (#442): soft-delete then hard-delete after grace
    soft_deleted_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    inactivity_warning_sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    hard_delete_after: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )

    # First-touch signup attribution (owner /register)
    signup_referrer_host: str | None = Field(default=None, max_length=253)
    signup_utm_source: str | None = Field(default=None, max_length=120)
    signup_utm_medium: str | None = Field(default=None, max_length=120)
    signup_utm_campaign: str | None = Field(default=None, max_length=120)
    signup_landing_path: str | None = Field(default=None, max_length=500)
    signup_source_category: str | None = Field(default=None, max_length=32, index=True)

    users: list["User"] = Relationship(back_populates="tenant")


class RegisterPageVisit(SQLModel, table=True):
    """Anonymous /register page hit for conversion metrics (no PII)."""

    __tablename__ = "register_page_visit"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True),
    )
    referrer_host: str | None = Field(default=None, max_length=253)
    utm_source: str | None = Field(default=None, max_length=120)
    utm_medium: str | None = Field(default=None, max_length=120)
    utm_campaign: str | None = Field(default=None, max_length=120)
    landing_path: str | None = Field(default=None, max_length=500)
    source_category: str = Field(default="unknown", max_length=32, index=True)


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str = Field(exclude=True)
    full_name: str | None = None
    token_version: int = Field(default=0)  # Increment to invalidate all tokens
    # DB type is user_role (migrations); SQLAlchemy default would be userrole — bind explicitly.
    role: UserRole = Field(
        default=UserRole.waiter,
        sa_column=Column(
            SAEnum(
                UserRole,
                name="user_role",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=False,
        ),
    )

    tenant_id: int | None = Field(default=None, foreign_key="tenant.id")
    tenant: Tenant | None = Relationship(back_populates="users")

    # Provider users: tenant_id is None, provider_id set; they manage provider catalog
    provider_id: int | None = Field(default=None, foreign_key="provider.id", index=True)

    # Optional TOTP (one-time password) for two-factor authentication
    otp_secret: str | None = Field(default=None, exclude=True)  # Never serialized in API responses
    otp_enabled: bool = Field(default=False)
    employee_number: str | None = Field(default=None, max_length=64)

    # Owner signup email verification (#442). Default True so existing / admin-created staff stay active.
    email_verified: bool = Field(default=True)
    email_verification_code_hash: str | None = Field(
        default=None, max_length=64, index=True, exclude=True
    )
    email_verification_sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    last_login_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )

    # Platform monthly feature digest (#453). Default subscribed; honor unsubscribe token.
    feature_digest_subscribed: bool = Field(default=True)
    feature_digest_unsub_token: str | None = Field(
        default=None, max_length=64, index=True, exclude=True
    )

    # Owner onboarding checklist (#463): per-user dismiss (re-open from Settings → Setup)
    onboarding_checklist_dismissed_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class OwnerSignupVerifyBody(SQLModel):
    email: str
    code: str = Field(min_length=6, max_length=6)


class OwnerSignupResendBody(SQLModel):
    email: str


class UserOtpRecoveryCode(SQLModel, table=True):
    """Hashed single-use recovery code for OTP lockout (#400). Plaintext is never stored."""

    __tablename__ = "user_otp_recovery_code"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    code_hash: str = Field(max_length=64, index=True)
    used_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class UserWebAuthnCredential(SQLModel, table=True):
    """Stored WebAuthn / passkey public credential for a staff user (#517)."""

    __tablename__ = "user_webauthn_credential"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    credential_id: str = Field(unique=True, index=True)
    public_key: str  # base64url COSE public key
    sign_count: int = Field(default=0)
    transports: str | None = None  # JSON array of transport strings
    device_type: str | None = Field(default=None, max_length=32)
    backed_up: bool = Field(default=False)
    friendly_name: str | None = Field(default=None, max_length=128)
    aaguid: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    last_used_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class WebAuthnSignupOptionsBody(SQLModel):
    tenant_name: str
    email: str
    full_name: str | None = None
    address: str | None = None
    phone: str | None = None
    maps_url: str | None = None


class WebAuthnSignupVerifyBody(SQLModel):
    challenge_id: str
    credential: dict


class WebAuthnLoginOptionsBody(SQLModel):
    email: str
    tenant_id: int | None = None


class WebAuthnLoginVerifyBody(SQLModel):
    challenge_id: str
    credential: dict
    tenant_id: int | None = None


class WebAuthnRegisterVerifyBody(SQLModel):
    challenge_id: str
    credential: dict
    friendly_name: str | None = None


class WebAuthnCredentialResponse(SQLModel):
    id: int
    friendly_name: str | None = None
    device_type: str | None = None
    backed_up: bool = False
    created_at: datetime | None = None
    last_used_at: datetime | None = None
    transports: list[str] | None = None


class PasswordResetToken(SQLModel, table=True):
    """Single-use token for self-service password reset (raw token is emailed; only hash is stored)."""

    __tablename__ = "password_reset_token"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    token_hash: str = Field(max_length=64, index=True)
    expires_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    used_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class RefreshTokenFamily(SQLModel, table=True):
    """One refresh-token family per login session; current_jti is the only live refresh (#597)."""

    __tablename__ = "refresh_token_family"

    id: str = Field(max_length=36, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    current_jti: str = Field(max_length=36, index=True)
    revoked_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    expires_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Customer(SQLModel, table=True):
    """
    End-user diner account (registration / login / order history).
    Separate from staff User and from tenant-scoped BillingCustomer (Factura CRM).
    """

    __tablename__ = "customer"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=255)
    hashed_password: str
    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    business_name: str | None = Field(default=None, max_length=255)
    tax_id: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    email_verified: bool = Field(default=False)
    email_verification_token_hash: str | None = Field(default=None, max_length=64, index=True)
    email_verification_sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    token_version: int = Field(default=0)
    # Optional TOTP (#583). Never serialize secrets on CustomerResponse /me.
    otp_secret: str | None = Field(default=None, max_length=64, exclude=True)
    otp_enabled: bool = Field(default=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class CustomerOtpRecoveryCode(SQLModel, table=True):
    """Hashed single-use recovery codes for end-user Customer MFA (#583)."""

    __tablename__ = "customer_otp_recovery_code"

    id: int | None = Field(default=None, primary_key=True)
    customer_id: int = Field(foreign_key="customer.id", index=True)
    code_hash: str = Field(max_length=64, index=True)
    used_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class CustomerRegister(SQLModel):
    email: str
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


class CustomerLogin(SQLModel):
    email: str
    password: str


class CustomerResendVerification(SQLModel):
    email: str


class CustomerResponse(SQLModel):
    id: int
    email: str
    full_name: str | None = None
    phone: str | None = None
    business_name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    email_verified: bool = False
    mfa_enabled: bool = False
    created_at: datetime | None = None


class LoginEvent(SQLModel, table=True):
    """Successful login audit row for platform operator metrics (no PII in API responses)."""

    __tablename__ = "login_event"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    role: UserRole | None = Field(
        default=None,
        sa_column=Column(
            SAEnum(
                UserRole,
                name="user_role",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=True,
        ),
    )
    tenant_id: int | None = Field(default=None, foreign_key="tenant.id", index=True)
    provider_id: int | None = Field(default=None, foreign_key="provider.id")
    login_scope: str | None = Field(default=None, max_length=32)
    logged_in_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class PlatformTenantSummary(SQLModel):
    id: int
    name: str
    created_at: datetime
    owner_email: str | None = None
    owner_name: str | None = None
    owner_login_count: int = 0
    owner_last_login_at: datetime | None = None
    # All staff/scope logins attributed to this tenant (login_event.tenant_id).
    tenant_login_count: int = 0
    tenant_last_login_at: datetime | None = None
    tenant_email: str | None = None
    tenant_phone: str | None = None
    public_slug: str | None = None
    city: str | None = None
    product_count: int = 0
    table_count: int = 0
    user_count: int = 0
    order_count: int = 0
    reservation_count: int = 0
    signup_referrer_host: str | None = None
    signup_utm_source: str | None = None
    signup_utm_medium: str | None = None
    signup_utm_campaign: str | None = None
    signup_landing_path: str | None = None
    signup_source_category: str | None = None


class PlatformActiveTenant(SQLModel):
    """Compact row for top-active tenant rankings."""

    id: int
    name: str
    login_count: int = 0
    last_login_at: datetime | None = None
    owner_email: str | None = None
    owner_name: str | None = None


class PlatformStaffContact(SQLModel):
    email: str
    full_name: str | None = None
    role: str
    login_count: int = 0
    last_login_at: datetime | None = None


class PlatformTenantDetail(PlatformTenantSummary):
    business_type: str | None = None
    description: str | None = None
    address: str | None = None
    website: str | None = None
    staff_users: list[PlatformStaffContact] = []


class SignupAttributionSourceRow(SQLModel):
    name: str
    signups: int
    percent: float


class SignupAttributionCategoryRow(SQLModel):
    category: str
    signups: int = 0


class SignupAttributionVisitCategoryRow(SQLModel):
    category: str
    visits: int = 0


class SignupAttributionReferrerRow(SQLModel):
    host: str
    signups: int


class PlatformSignupAttributionResponse(SQLModel):
    days: int
    signup_total: int
    visit_total: int
    conversion_percent: float | None = None
    by_category: list[SignupAttributionCategoryRow] = []
    visit_by_category: list[SignupAttributionVisitCategoryRow] = []
    sources: list[SignupAttributionSourceRow] = []
    top_referrers: list[SignupAttributionReferrerRow] = []


class RegisterPageVisitBody(SQLModel):
    referrer: str | None = None
    referrer_host: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    landing_path: str | None = None


class PlatformLoginSummary(SQLModel):
    logged_in_at: datetime
    role: str | None = None
    tenant_id: int | None = None
    tenant_name: str | None = None
    login_scope: str | None = None
    user_email: str | None = None


class PlatformUsageDay(SQLModel):
    """One UTC calendar day of platform usage (logins + tenant sign-ups)."""

    date: str  # YYYY-MM-DD
    logins: int = 0
    signups: int = 0


class PlatformMetricsResponse(SQLModel):
    tenant_count: int
    signups_last_30_days: int
    logins_total: int
    logins_last_24_hours: int
    logins_last_7_days: int
    last_login_at: datetime | None = None
    recent_tenants: list[PlatformTenantSummary]
    recent_logins: list[PlatformLoginSummary]
    usage_days: int = 30
    usage_series: list[PlatformUsageDay] = []
    # Kept for older clients; same payload as usage_series.
    usage_last_30_days: list[PlatformUsageDay] = []
    # Top tenants by login_event count in the selected usage window (default 30d).
    top_active_tenants: list[PlatformActiveTenant] = []


class PlatformUsageSeriesResponse(SQLModel):
    usage_days: int
    usage_series: list[PlatformUsageDay] = []
    top_active_tenants: list[PlatformActiveTenant] = []


class TenantMixin(SQLModel):
    tenant_id: int = Field(foreign_key="tenant.id")


class KitchenStation(SQLModel, table=True):
    """Prep station for kitchen/bar KDS views and optional ticket split (per product mapping)."""

    __tablename__ = "kitchen_station"
    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    name: str = Field(max_length=128)
    sort_order: int = Field(default=0)
    # Which full-screen KDS route lists this station: /kitchen vs /bar
    display_route: str = Field(default="kitchen", max_length=16)


class KitchenStationCreate(SQLModel):
    name: str = Field(max_length=128)
    sort_order: int = 0
    display_route: str = Field(default="kitchen", max_length=16)


class KitchenStationUpdate(SQLModel):
    name: str | None = Field(default=None, max_length=128)
    sort_order: int | None = None
    display_route: str | None = Field(default=None, max_length=16)


class KitchenStationDefaultsUpdate(SQLModel):
    default_kitchen_station_id: int | None = None
    default_bar_station_id: int | None = None


class ServiceRunFlow(TenantMixin, table=True):
    """Named waiter service-run template (Dinner / Lunch / VIP) (#555)."""

    __tablename__ = "service_run_flow"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=128)
    enabled: bool = Field(default=True)
    sort_order: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceRunStep(TenantMixin, table=True):
    """Ordered step inside a service-run flow (#555)."""

    __tablename__ = "service_run_step"
    __table_args__ = (
        UniqueConstraint("flow_id", "step_key", name="uq_service_run_step_flow_key"),
    )

    id: int | None = Field(default=None, primary_key=True)
    flow_id: int = Field(foreign_key="service_run_flow.id", index=True)
    step_key: str = Field(max_length=64)
    title: str = Field(max_length=128)
    instruction: str = Field(default="", max_length=500)
    reminders: list | None = Field(
        default_factory=list,
        sa_column=Column(PgJSON, nullable=False, server_default="[]"),
    )
    optional: bool = Field(default=False)
    enabled: bool = Field(default=True)
    sort_order: int = Field(default=0)
    trigger_hint: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TableServiceStepEvent(TenantMixin, table=True):
    """Append-only Done/Skip audit for waiter service-run steps (#555)."""

    __tablename__ = "table_service_step_event"

    id: int | None = Field(default=None, primary_key=True)
    table_id: int = Field(foreign_key="table.id", index=True)
    order_id: int | None = Field(default=None, foreign_key="order.id", index=True)
    flow_id: int | None = Field(default=None, foreign_key="service_run_flow.id", index=True)
    step_key: str = Field(max_length=64)
    status: str = Field(max_length=16)  # done | skipped
    fulfilled_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    fulfilled_by_user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    note: str | None = Field(default=None, max_length=280)


class ServiceRunFlowCreate(SQLModel):
    name: str = Field(max_length=128)
    enabled: bool = True
    sort_order: int = 0


class ServiceRunFlowUpdate(SQLModel):
    name: str | None = Field(default=None, max_length=128)
    enabled: bool | None = None
    sort_order: int | None = None


class ServiceRunStepPayload(SQLModel):
    step_key: str = Field(max_length=64)
    title: str = Field(max_length=128)
    instruction: str = Field(default="", max_length=500)
    reminders: list[str] | None = None
    optional: bool = False
    enabled: bool = True
    sort_order: int = 0
    trigger_hint: str | None = Field(default=None, max_length=64)


class ServiceRunStepsReplace(SQLModel):
    steps: list[ServiceRunStepPayload]


class ServiceRunSettingsUpdate(SQLModel):
    service_run_enabled: bool | None = None
    service_run_default_flow_id: int | None = None
    seed_default_dinner: bool | None = None


class ServiceRunStepFulfill(SQLModel):
    status: str  # done | skipped
    note: str | None = Field(default=None, max_length=280)


class ServiceRunTableOverrideUpdate(SQLModel):
    service_run_flow_id: int | None = None


class Product(TenantMixin, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    price_cents: int
    cost_cents: int | None = None  # Cost price for profit calculation
    description: str | None = None
    image_filename: str | None = None  # Stored in uploads/{tenant_id}/products/
    ingredients: str | None = None  # Comma-separated list
    category: str | None = Field(
        default=None, index=True
    )  # Main category: "Starters", "Main Course", "Desserts", "Beverages", "Sides"
    subcategory: str | None = Field(
        default=None, index=True
    )  # Subcategory: "Red Wine", "Appetizers", etc.
    tax_id: int | None = Field(default=None, foreign_key="tax.id", index=True)  # Override default tax
    # Availability window: customer-facing menu shows product only when today is in [available_from, available_until]
    available_from: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    available_until: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    kitchen_station_id: int | None = Field(
        default=None, foreign_key="kitchen_station.id", index=True
    )
    # Ready-made / packaged: order lines skip kitchen/bar KDS (#454)
    skip_kitchen: bool = Field(default=False)
    # Serving course for KDS pacing (#511); 1 = first course (default), up to 9
    course: int = Field(default=1, ge=1, le=9)
    # Optional expected prep minutes for kitchen SLA (#450); null = use category default
    expected_prep_minutes: int | None = Field(default=None)
    # Sellable-unit stock alert (Products UI; separate from inventory ingredient reorder)
    stock_alert_enabled: bool = Field(default=False)
    stock_qty: int = Field(default=0)
    stock_alert_level: int = Field(default=0)


class ProductQuestionType(str, Enum):
    """Type of product customization question."""
    choice = "choice"   # Single choice from options (e.g. Rare, Medium, Well done)
    scale = "scale"     # Numeric scale (e.g. spiciness 1-10)
    text = "text"       # Free text (e.g. personal note)


class ProductQuestion(TenantMixin, table=True):
    """
    Optional question/customization attached to a product (e.g. meat doneness, spice level).
    Linked to Product so it applies to both legacy products and products linked from TenantProduct.
    """
    __tablename__ = "product_question"
    id: int | None = Field(default=None, primary_key=True)
    product_id: int = Field(foreign_key="product.id", index=True)
    type: ProductQuestionType = Field(index=True)
    label: str = Field(max_length=256)  # e.g. "How would you like your meat?"
    # JSON: choice = list of strings OR {"choices": [...], "multi": bool}; scale = {"min", "max"}; text = null
    options: dict | list | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    sort_order: int = Field(default=0)
    required: bool = Field(default=False)


class ProductQuestionCreate(SQLModel):
    """Create a product customization question."""
    type: ProductQuestionType
    label: str = Field(max_length=256)
    # choice: list of strings; scale: {"min": int, "max": int}; text: omit or null
    options: dict | list | None = None
    sort_order: int = 0
    required: bool = False


class ProductQuestionUpdate(SQLModel):
    """Partial update for a product customization question (staff)."""

    type: ProductQuestionType | None = None
    label: str | None = Field(default=None, max_length=256)
    options: dict | list | None = None
    sort_order: int | None = None
    required: bool | None = None


class ProductQuestionReorder(SQLModel):
    """Set display order for all questions of a product (staff)."""

    question_ids: list[int]


# ============ PROVIDER & CATALOG SYSTEM ============


class Provider(SQLModel, table=True):
    """Product providers (wine suppliers, food distributors, etc.).
    When tenant_id is set, the provider is owned by that tenant (personal provider);
    only that tenant can add products to it. When tenant_id is None, it is a global
    provider (self-registered or platform); only provider users manage its products."""

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int | None = Field(
        default=None, foreign_key="tenant.id", index=True
    )  # If set, tenant-owned (personal) provider
    name: str = Field(index=True)  # Unique per tenant: (tenant_id, name)
    token: str = Field(
        default_factory=lambda: str(uuid4()), unique=True, index=True
    )  # Unique hash for secure URL access
    url: str | None = None
    api_endpoint: str | None = None
    is_active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Company / contact details (from registration or profile update)
    full_company_name: str | None = None
    address: str | None = None
    tax_number: str | None = None  # VAT ID / tax number
    phone: str | None = None
    email: str | None = None  # Company contact email
    bank_iban: str | None = None
    bank_bic: str | None = None
    bank_name: str | None = None
    bank_account_holder: str | None = None


class ProductCatalog(SQLModel, table=True):
    """
    Normalized product catalog - same product from different providers links here.
    This is the master product list that restaurants browse.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    description: str | None = None
    category: str | None = Field(index=True)  # e.g., "Wine", "Food", "Beverage"
    subcategory: str | None = Field(index=True)  # e.g., "Red Wine", "Appetizer"
    barcode: str | None = Field(index=True)  # For product matching across providers
    brand: str | None = None
    # Metadata for matching products across providers
    normalized_name: str | None = Field(
        index=True
    )  # Lowercased, normalized for matching
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProviderProduct(SQLModel, table=True):
    """
    Provider-specific product data (prices, images, availability).
    Same ProductCatalog item can have multiple ProviderProduct entries.
    """

    id: int | None = Field(default=None, primary_key=True)
    catalog_id: int = Field(
        foreign_key="productcatalog.id", index=True
    )  # Links to normalized product
    provider_id: int = Field(foreign_key="provider.id", index=True)
    external_id: str = Field(index=True)  # ID from provider's system
    name: str  # Provider's name for this product (may differ from catalog)
    price_cents: int | None = None  # Provider's price
    image_url: str | None = None  # Original remote URL
    image_filename: str | None = (
        None  # Local filename stored in uploads/providers/{provider_id}/products/
    )
    availability: bool = Field(default=True, index=True)
    # Additional provider-specific metadata
    country: str | None = None
    region: str | None = None
    grape_variety: str | None = None  # For wines
    volume_ml: int | None = None  # For beverages
    unit: str | None = None  # e.g., "bottle", "case", "kg"
    wine_category_id: str | None = (
        None  # Category ID from provider API (e.g., "18010" for Red Wine, "18011" for White Wine)
    )
    # Detailed wine information
    detailed_description: str | None = None  # Full detailed description from provider
    wine_style: str | None = None  # e.g., "Afrutados", "Crianza", etc.
    vintage: int | None = None  # Vintage year (anada)
    winery: str | None = None  # Winery/Bodega name
    aromas: str | None = None  # Aromas/flavors (comma-separated)
    elaboration: str | None = None  # Elaboration details (e.g., "Inox", "Barrica")
    # Timestamps for sync
    last_synced_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TenantProduct(SQLModel, table=True):
    """
    Restaurant's selected products with their own pricing.
    Links tenant's Product to ProductCatalog, optionally to a specific ProviderProduct.
    """

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    catalog_id: int = Field(foreign_key="productcatalog.id", index=True)
    provider_product_id: int | None = Field(
        default=None, foreign_key="providerproduct.id", index=True
    )
    # Link to existing Product table for backward compatibility
    product_id: int | None = Field(default=None, foreign_key="product.id", index=True)
    # Restaurant's own data
    name: str  # Restaurant can customize the name
    price_cents: int  # Restaurant's selling price (can add markup)
    cost_cents: int | None = None  # Cost price for profit calculation
    image_filename: str | None = None  # Restaurant's own image
    ingredients: str | None = None
    is_active: bool = Field(default=True, index=True)
    tax_id: int | None = Field(default=None, foreign_key="tax.id", index=True)  # Override default tax
    # Availability window: customer-facing menu shows product only when today is in [available_from, available_until]
    available_from: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    available_until: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Floor(TenantMixin, table=True):
    """Restaurant floor/zone for canvas layout (e.g., Main Floor, Terrace, VIP)"""

    id: int | None = Field(default=None, primary_key=True)
    name: str  # e.g., "Main Floor", "Terrace"
    sort_order: int = Field(default=0)
    is_active: bool = Field(default=True, index=True)  # False = hidden from public booking zones
    # indoor | outdoor | any — used with reservation seating_preference (terrace ↔ outdoor)
    seating_zone: str = Field(default="any", max_length=16)
    # Optional terrace/floor surcharge % (0 = off). Applied to table orders on this floor (#482).
    surcharge_percent: int = Field(default=0, ge=0, le=100)
    # Non-table décor for layout orientation (#524): [{id, kind, x, y, width, height, rotation}]
    decorations: list | None = Field(
        default_factory=list,
        sa_column=Column(PgJSON, nullable=False, server_default="[]"),
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Default waiter for tables on this floor (fallback when table has no explicit assignment)
    default_waiter_id: int | None = Field(default=None, foreign_key="user.id")
    # Optional service-run flow for all tables on this floor (#555)
    service_run_flow_id: int | None = Field(
        default=None, foreign_key="service_run_flow.id", index=True
    )


class TableGroup(TenantMixin, table=True):
    """Logical merge of N physical tables (same party, shared capacity rules)."""

    __tablename__ = "table_group"
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Table(TenantMixin, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str  # e.g., "Table 5"
    token: str = Field(default_factory=lambda: str(uuid4()), unique=True, index=True)
    # Canvas layout properties
    floor_id: int | None = Field(default=None, foreign_key="floor.id")
    x_position: float = Field(default=0)
    y_position: float = Field(default=0)
    rotation: float = Field(default=0)
    shape: str = Field(default="rectangle")  # rectangle, circle, oval
    width: float = Field(default=100)
    height: float = Field(default=60)
    seat_count: int = Field(default=4)
    table_group_id: int | None = Field(default=None, foreign_key="table_group.id", index=True)

    # Waiter assignment (overrides floor-level default)
    assigned_waiter_id: int | None = Field(default=None, foreign_key="user.id")

    # Table session and PIN security
    order_pin: str | None = Field(default=None)  # 4-digit PIN for ordering
    is_active: bool = Field(default=False, index=True)  # Whether table is accepting orders
    active_order_id: int | None = Field(default=None)  # Current shared order for this table
    activated_at: datetime | None = Field(default=None)  # When table was activated
    # Optional per-table service-run flow override (#555)
    service_run_flow_id: int | None = Field(
        default=None, foreign_key="service_run_flow.id", index=True
    )


class Shift(TenantMixin, table=True):
    """Working plan: who is scheduled to work on which date and time slot (kitchen, bar, waiters)."""
    __tablename__ = "shift"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    shift_date: date = Field(sa_column=Column(Date, nullable=False))
    start_time: time = Field(sa_column=Column(Time, nullable=False))
    end_time: time = Field(sa_column=Column(Time, nullable=False))
    label: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkSession(TenantMixin, table=True):
    """Recorded clock-in/out times for tenant staff (payroll / attendance); not the planned working plan."""

    __tablename__ = "work_session"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    started_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    ended_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    start_ip: str | None = Field(default=None, max_length=45)
    end_ip: str | None = Field(default=None, max_length=45)
    # When set (and session still open), staff is on break; active work timer pauses until break ends
    break_started_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))


class WorkSessionBreak(TenantMixin, table=True):
    """One break interval within an open or closed work session (audit / payroll)."""

    __tablename__ = "work_session_break"
    id: int | None = Field(default=None, primary_key=True)
    work_session_id: int = Field(foreign_key="work_session.id", index=True)
    started_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    ended_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))


class WorkSessionAdjustment(TenantMixin, table=True):
    """Owner/admin manual edit of clock times (audit trail)."""

    __tablename__ = "work_session_adjustment"
    id: int | None = Field(default=None, primary_key=True)
    work_session_id: int = Field(foreign_key="work_session.id", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    actor_user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    note: str = Field(default="")
    previous_started_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    previous_ended_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    new_started_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    new_ended_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))


class ReservationStatus(str, Enum):
    booked = "booked"
    seated = "seated"
    finished = "finished"
    cancelled = "cancelled"
    no_show = "no_show"


class Reservation(TenantMixin, table=True):
    """Table reservation: booked -> (optional) seated at table -> finished or cancelled."""
    __tablename__ = "reservation"
    id: int | None = Field(default=None, primary_key=True)
    customer_name: str
    customer_phone: str
    customer_email: str | None = Field(default=None, index=True)
    reservation_date: date = Field(sa_column=Column(Date, nullable=False))
    reservation_time: time = Field(sa_column=Column(Time, nullable=False))
    party_size: int
    status: ReservationStatus = Field(default=ReservationStatus.booked, index=True)
    table_id: int | None = Field(default=None, foreign_key="table.id")
    seated_at: datetime | None = Field(default=None)  # UTC when staff seated party (turn-time capacity)
    token: str | None = Field(default=None, unique=True, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Notes: reservation notes (this visit, e.g. baby stroller); customer profile (e.g. allergies); owner/internal
    client_notes: str | None = Field(default=None)  # Reservation notes (e.g. "We will arrive with a baby stroller")
    customer_notes: str | None = Field(default=None)  # Customer profile notes (e.g. "Allergic to nuts")
    owner_notes: str | None = Field(default=None)
    delay_notice: str | None = Field(default=None)  # Customer-notified delay (e.g. "We will arrive 1 hour late")
    # Client technical info (who created the reservation): IP, user-agent, fingerprint, screen
    client_ip: str | None = Field(default=None, max_length=45)
    client_user_agent: str | None = Field(default=None, max_length=512)
    client_fingerprint: str | None = Field(default=None, max_length=256)
    client_screen_width: int | None = Field(default=None)
    client_screen_height: int | None = Field(default=None)
    # When each reminder was sent (by staff or by heartbeat); null = not sent yet
    reminder_24h_sent_at: datetime | None = Field(default=None)
    reminder_2h_sent_at: datetime | None = Field(default=None)
    # Post-visit thank-you email (#462); set only after a successful send
    thank_you_email_sent_at: datetime | None = Field(default=None)
    # Booking preferences (public / staff): lunch vs dinner when opening hours have a break; seating; allergies
    service_type: str | None = Field(default=None, max_length=16)  # lunch | dinner
    seating_preference: str | None = Field(default=None, max_length=32)  # indoor | terrace | no_preference
    allergies_has: bool = Field(default=False)
    allergies_detail: str | None = Field(default=None)
    preferred_floor_id: int | None = Field(default=None, foreign_key="floor.id")
    # BCP 47-ish tag from booking request (?lang= / Accept-Language); overrides tenant default_language for emails
    locale: str | None = Field(default=None, max_length=16)
    # Guest birthday: month/day only (no year) for privacy; optional marketing consent
    guest_birthday_month: int | None = Field(default=None)  # 1–12
    guest_birthday_day: int | None = Field(default=None)  # 1–31
    guest_birthday_marketing_consent: bool = Field(default=False)
    # SMS marketing consent captured at booking (#592)
    sms_marketing_consent: bool = Field(default=False)


class SmsMarketingContact(TenantMixin, table=True):
    """Tenant-scoped SMS marketing opt-in/out for win-back (#592)."""

    __tablename__ = "sms_marketing_contact"
    id: int | None = Field(default=None, primary_key=True)
    phone_e164: str = Field(max_length=40, index=True)
    display_name: str | None = Field(default=None, max_length=200)
    opted_in: bool = Field(default=True)
    unsubscribe_token: str = Field(max_length=64, index=True)
    last_win_back_sent_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WaitingListStatus(str, Enum):
    waiting = "waiting"
    notified = "notified"
    seated = "seated"
    cancelled = "cancelled"
    no_show = "no_show"


class WaitingListEntry(TenantMixin, table=True):
    """Walk-in waiting list queue. preferred_date NULL = same-day; set = host calendar day (#579)."""

    __tablename__ = "waiting_list_entry"
    id: int | None = Field(default=None, primary_key=True)
    customer_name: str = Field(max_length=200)
    customer_phone: str | None = Field(default=None, max_length=40)
    customer_email: str | None = Field(default=None, max_length=320)
    party_size: int = Field(ge=1, le=99)
    status: WaitingListStatus = Field(default=WaitingListStatus.waiting, index=True)
    notify_whatsapp: bool = Field(default=False)
    notify_email: bool = Field(default=False)
    notified_at: datetime | None = Field(default=None)
    # Optional host calendar day (#579); NULL keeps same-day walk-in behaviour
    preferred_date: date | None = Field(default=None, index=True)
    # Seat binding (#561): set when status becomes seated
    table_id: int | None = Field(default=None, foreign_key="table.id", index=True)
    seated_at: datetime | None = Field(default=None)
    client_ip: str | None = Field(default=None, max_length=45)
    client_user_agent: str | None = Field(default=None, max_length=512)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Soft-delete (#558): hidden from active/staff lists; kept for audit
    deleted_at: datetime | None = Field(default=None)
    deleted_by_user_id: int | None = Field(default=None, foreign_key="user.id")


class GuestFeedback(TenantMixin, table=True):
    """Anonymous guest feedback submitted from the public /feedback/:tenantId page."""

    __tablename__ = "guest_feedback"
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    contact_name: str | None = Field(default=None, max_length=200)
    contact_email: str | None = Field(default=None, max_length=320)
    contact_phone: str | None = Field(default=None, max_length=40)
    reservation_id: int | None = Field(default=None, foreign_key="reservation.id")
    client_ip: str | None = Field(default=None, max_length=45)
    client_user_agent: str | None = Field(default=None, max_length=512)


class CareerApplicationStatus(str, Enum):
    new = "new"
    contacted = "contacted"
    closed = "closed"


class CareerApplication(TenantMixin, table=True):
    """Encrypted careers / CV application from public Trabaja con nosotros (#447)."""

    __tablename__ = "career_application"
    id: int | None = Field(default=None, primary_key=True)
    status: CareerApplicationStatus = Field(
        default=CareerApplicationStatus.new, index=True
    )
    # Fernet ciphertext of JSON: name, email, phone, message, optional cv_original_name
    pii_encrypted: str = Field(sa_column=Column(Text, nullable=False))
    # Encrypted file on disk: uploads/{tenant_id}/careers/{cv_stored_filename}
    cv_stored_filename: str | None = Field(default=None, max_length=255)
    cv_content_type: str | None = Field(default=None, max_length=128)
    expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True)
    )
    client_ip: str | None = Field(default=None, max_length=45)
    client_user_agent: str | None = Field(default=None, max_length=512)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CareerEmailChallenge(TenantMixin, table=True):
    """Short-lived email verification before careers application persist (#448)."""

    __tablename__ = "career_email_challenge"
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(max_length=320, index=True)
    code_hash: str = Field(max_length=64)
    sent_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True)
    )
    verified_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    submit_token_hash: str | None = Field(default=None, max_length=64, index=True)
    submit_token_expires_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    client_ip: str | None = Field(default=None, max_length=45)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PricePromotion(TenantMixin, table=True):
    """Tenant-scoped pricing promo (#322). MVP: percent_off_category."""

    __tablename__ = "price_promotion"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120)
    promo_type: str = Field(default="percent_off_category", max_length=32)
    percent_off: int = Field(ge=1, le=100)
    category: str = Field(max_length=120)
    channels: list | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    starts_at: datetime | None = Field(default=None)
    ends_at: datetime | None = Field(default=None)
    days_of_week: list | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    start_time_local: str | None = Field(default=None, max_length=5)
    end_time_local: str | None = Field(default=None, max_length=5)
    stackable: bool = Field(default=False)
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LoyaltyProgram(TenantMixin, table=True):
    """Per-tenant club loyalty config (points or stamps). One row per tenant (#327)."""

    __tablename__ = "loyalty_program"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_loyalty_program_tenant"),)

    id: int | None = Field(default=None, primary_key=True)
    enabled: bool = Field(default=False)
    program_name: str = Field(default="Club", max_length=120)
    mode: str = Field(default="points", max_length=16)  # points | stamps
    earn_units_per_order: int = Field(default=1, ge=0)
    redemption_threshold: int = Field(default=10, ge=1)
    reward_discount_cents: int = Field(default=500, ge=0)
    # Extra units once per year when member pays on their birthday (0 = disabled).
    birthday_bonus_units: int = Field(default=0, ge=0)
    # VIP thresholds on lifetime earn units (0 = that tier disabled). Gold should be >= silver when both set.
    vip_silver_min_lifetime_units: int = Field(default=0, ge=0)
    vip_gold_min_lifetime_units: int = Field(default=0, ge=0)
    # Referral: units awarded to referrer (and optionally invitee) on successful referred join (0 = off).
    referral_bonus_units: int = Field(default=0, ge=0)
    referral_invitee_bonus_units: int = Field(default=0, ge=0)
    # When False, join/balance stay available but Apple/Google pass issuance is off for this tenant.
    wallet_passes_enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LoyaltyMembership(TenantMixin, table=True):
    """Customer membership in a tenant loyalty program."""

    __tablename__ = "loyalty_membership"

    id: int | None = Field(default=None, primary_key=True)
    program_id: int = Field(foreign_key="loyalty_program.id", index=True)
    billing_customer_id: int | None = Field(
        default=None, foreign_key="billing_customer.id", index=True
    )
    display_name: str = Field(max_length=200)
    email: str | None = Field(default=None, max_length=320, index=True)
    phone: str | None = Field(default=None, max_length=40, index=True)
    member_token: str = Field(max_length=64, unique=True, index=True)
    balance: int = Field(default=0, ge=0)
    # Cumulative positive earn units (VIP tiers); redeem/adjust do not change this.
    lifetime_earn_units: int = Field(default=0, ge=0)
    referral_code: str = Field(max_length=32, unique=True, index=True)
    referred_by_membership_id: int | None = Field(
        default=None, foreign_key="loyalty_membership.id", index=True
    )
    referral_reward_granted: bool = Field(default=False)
    birthday_month: int | None = Field(default=None)  # 1–12
    birthday_day: int | None = Field(default=None)  # 1–31
    birthday_bonus_year: int | None = Field(default=None)  # last calendar year bonus awarded
    # Apple PassKit / Google Wallet (#343) — set when platform certs/issuer are configured.
    apple_pass_serial: str | None = Field(default=None, max_length=64, index=True)
    apple_auth_token: str | None = Field(default=None, max_length=64)
    apple_pass_updated_tag: str | None = Field(default=None, max_length=64)
    google_loyalty_object_id: str | None = Field(default=None, max_length=200)
    joined_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LoyaltyAppleDevice(SQLModel, table=True):
    """PassKit device registration for push-update of an existing loyalty pass (#343)."""

    __tablename__ = "loyalty_apple_device"
    __table_args__ = (
        UniqueConstraint(
            "membership_id",
            "device_library_identifier",
            name="uq_loyalty_apple_device_membership_device",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    membership_id: int = Field(foreign_key="loyalty_membership.id", index=True)
    device_library_identifier: str = Field(max_length=128, index=True)
    push_token: str = Field(max_length=255)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LoyaltyLedgerEntry(TenantMixin, table=True):
    """Append-only earn/redeem/adjust ledger. Balance never goes negative."""

    __tablename__ = "loyalty_ledger_entry"

    id: int | None = Field(default=None, primary_key=True)
    membership_id: int = Field(foreign_key="loyalty_membership.id", index=True)
    entry_type: str = Field(max_length=16)  # earn | redeem | adjust
    units: int  # signed: earn +, redeem -
    balance_after: int = Field(ge=0)
    order_id: int | None = Field(default=None, foreign_key="order.id", index=True)
    note: str | None = Field(default=None, max_length=500)
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BillingCustomer(TenantMixin, table=True):
    """Customer registered for tax invoicing (Factura). Company details for printing invoices."""
    __tablename__ = "billing_customer"
    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    name: str = Field(index=True)  # Contact or company name
    company_name: str | None = Field(default=None, index=True)  # Legal / company name for invoice
    tax_id: str | None = Field(default=None, index=True)  # CIF / NIF / VAT number
    address: str | None = None
    email: str | None = Field(default=None, index=True)
    phone: str | None = None
    birth_date: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    orders: list["Order"] = Relationship(back_populates="billing_customer")


class RestaurantGroup(SQLModel, table=True):
    """Multi-location organization: member tenants may share products and/or billing customers."""

    __tablename__ = "restaurant_group"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=256)
    join_code: str = Field(max_length=32, unique=True, index=True)
    share_products: bool = Field(default=False)
    share_customers: bool = Field(default=False)
    # Central kitchen member for branch fulfillment (#323); null = no hub designated
    hub_tenant_id: int | None = Field(default=None, foreign_key="tenant.id", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RestaurantGroupMember(SQLModel, table=True):
    """Links a tenant to a restaurant group (one group per tenant)."""

    __tablename__ = "restaurant_group_member"
    id: int | None = Field(default=None, primary_key=True)
    group_id: int = Field(foreign_key="restaurant_group.id", index=True)
    tenant_id: int = Field(foreign_key="tenant.id", unique=True, index=True)
    joined_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RestaurantGroupCreate(SQLModel):
    name: str = Field(max_length=256)
    share_products: bool = False
    share_customers: bool = False


class RestaurantGroupUpdate(SQLModel):
    name: str | None = Field(default=None, max_length=256)
    share_products: bool | None = None
    share_customers: bool | None = None


class RestaurantGroupJoin(SQLModel):
    join_code: str = Field(max_length=32)


class RestaurantGroupHubUpdate(SQLModel):
    """Set or clear the group's central kitchen (hub) tenant."""

    hub_tenant_id: int | None = None


class HubFulfillmentStatus(str, Enum):
    requested = "requested"
    preparing = "preparing"
    prepared_at_hq = "prepared_at_hq"
    cancelled = "cancelled"


class BranchHubFulfillment(SQLModel, table=True):
    """Transfer-style record: branch order prepared / fulfilled at group hub kitchen (#323)."""

    __tablename__ = "branch_hub_fulfillment"

    id: int | None = Field(default=None, primary_key=True)
    group_id: int = Field(foreign_key="restaurant_group.id", index=True)
    order_id: int = Field(foreign_key="order.id", unique=True, index=True)
    branch_tenant_id: int = Field(foreign_key="tenant.id", index=True)
    hub_tenant_id: int = Field(foreign_key="tenant.id", index=True)
    status: HubFulfillmentStatus = Field(
        default=HubFulfillmentStatus.requested, max_length=32, index=True
    )
    notes: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    prepared_at: datetime | None = None
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    prepared_by_user_id: int | None = Field(default=None, foreign_key="user.id")


class HubFulfillmentCreate(SQLModel):
    notes: str | None = None


class HubFulfillmentStatusUpdate(SQLModel):
    status: HubFulfillmentStatus
    notes: str | None = None


class FiscalInvoice(SQLModel, table=True):
    """Server-issued fiscal document row for an order (VeriFactu preparation; not a substitute for AEAT filing)."""

    __tablename__ = "fiscal_invoice"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    # Optional per-payer alta scoped to a payment leg (#443 / 0071 deferred F).
    # Null = classic one-alta-per-order document.
    order_payment_id: int | None = Field(
        default=None, foreign_key="order_payment.id", index=True
    )
    series: str = Field(max_length=32)
    doc_number: int = Field()
    full_number: str = Field(max_length=64)
    mode: str = Field(max_length=16)
    status: str = Field(default="issued", max_length=32)
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_payload: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    response_payload: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    verification_qr_content: str = Field(default="", sa_column=Column(Text, nullable=False))
    verification_text: str = Field(default="", sa_column=Column(Text, nullable=False))
    # alta | anulacion — see docs/0065-verifactu-production.md
    record_type: str = Field(default="alta", max_length=16)
    previous_hash: str = Field(default="", max_length=64)
    record_hash: str = Field(default="", max_length=64)
    cancels_fiscal_invoice_id: int | None = Field(default=None, foreign_key="fiscal_invoice.id")
    amount_cents: int = Field(default=0)
    submission_status: str = Field(default="local_only", max_length=32)
    sandbox_submitted_at: datetime | None = Field(default=None)


class TseTransaction(SQLModel, table=True):
    """German TSE signed transaction row (KassenSichV preparation; not a BSI certification claim)."""

    __tablename__ = "tse_transaction"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    process_type: str = Field(max_length=16)  # sale | storno | refund
    mode: str = Field(max_length=16)  # test | live
    tse_serial: str = Field(default="", max_length=128)
    signature_counter: int = Field(default=0)
    signature_value: str = Field(default="", sa_column=Column(Text, nullable=False))
    qr_content: str = Field(default="", sa_column=Column(Text, nullable=False))
    process_data: str = Field(default="", sa_column=Column(Text, nullable=False))
    transaction_number: int = Field(default=0)
    certificate_serial: str = Field(default="", max_length=128)
    time_start: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    time_end: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    amount_cents: int = Field(default=0)
    request_payload: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    response_payload: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    submission_status: str = Field(default="local_stub", max_length=32)
    storno_of_tse_transaction_id: int | None = Field(
        default=None, foreign_key="tse_transaction.id"
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Order(TenantMixin, table=True):
    id: int | None = Field(default=None, primary_key=True)
    # Null when soft-deleted and unlinked, or legacy cleanup; active orders always have a table.
    table_id: int | None = Field(default=None, foreign_key="table.id")
    status: OrderStatus = Field(default=OrderStatus.pending)
    notes: str | None = None  # General order notes
    session_id: str | None = Field(default=None, index=True)  # Unique session identifier per browser
    customer_name: str | None = Field(default=None, index=True)  # Optional customer name for restaurant staff
    billing_customer_id: int | None = Field(default=None, foreign_key="billing_customer.id", index=True)  # For Factura
    # Guest email from customer display (#434); invoice send may use BillingCustomer.email when linked
    invoice_email: str | None = Field(default=None, max_length=255, index=True)
    # Last successful staff invoice email send (#549); resend allowed with already-sent hint
    invoice_email_sent_at: datetime | None = Field(default=None)
    # End-user account (Customer); optional — distinct from billing_customer_id
    customer_id: int | None = Field(default=None, foreign_key="customer.id", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Cancellation tracking
    cancelled_at: datetime | None = None
    cancelled_by: str | None = None  # 'customer' or 'staff'
    
    # Customer requested bill / card terminal (public menu); idempotent timestamp
    bill_requested_at: datetime | None = None

    # Payment tracking
    paid_at: datetime | None = None
    paid_by_user_id: int | None = None  # Who marked it as paid (staff)
    payment_method: str | None = None  # 'stripe', 'cash', 'terminal', 'revolut', etc.
    revolut_order_id: str | None = None  # Revolut Merchant order id when paying via Revolut
    tip_percent_applied: int | None = None  # Preset % charged as tip when staff marked paid (null = no tip)
    tip_amount_cents: int | None = None  # Tip amount in cents (gross; VAT split uses tenant tip_tax_rate_percent)
    tip_attributed_user_id: int | None = Field(default=None, foreign_key="user.id")

    # Location verification tracking
    location_verified: bool | None = Field(default=None)  # None=not checked, True=inside, False=outside
    flagged_for_review: bool = Field(default=False)  # Order needs staff attention
    flag_reason: str | None = Field(default=None)  # Why order was flagged

    # Soft delete: exclude from orders list and book-keeping (e.g. test orders)
    deleted_at: datetime | None = Field(default=None)  # When marked as deleted
    deleted_by_user_id: int | None = Field(default=None, foreign_key="user.id")  # Who deleted it

    # Waiter marked urgent — guest is waiting for food (kitchen/bar display)
    staff_urgent: bool = Field(default=False, index=True)

    # Third-party delivery marketplaces (orders may omit table_id; kitchen uses same Order/OrderItem flow)
    delivery_integration_id: int | None = Field(
        default=None, foreign_key="delivery_marketplace_integration.id", index=True
    )
    external_order_ref: str | None = Field(default=None, max_length=256, index=True)

    # First-party Satisfecho Delivery (no delivery_integration_id); table_id stays null
    order_channel: OrderChannel = Field(default=OrderChannel.table, max_length=32, index=True)
    delivery_address: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    customer_phone: str | None = Field(default=None, max_length=40)
    courier_user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    delivery_fee_cents: int = Field(default=0)  # Snapshot of tenant delivery fee at create
    # Drop-off coords for staff/courier maps (#593); not exposed on public track
    delivery_latitude: float | None = Field(default=None)
    delivery_longitude: float | None = Field(default=None)
    # Floor/terrace surcharge snapshotted when paid; while unpaid, payable uses live floor % (#482)
    floor_surcharge_cents: int = Field(default=0)
    floor_surcharge_percent: int = Field(default=0)

    # Club loyalty (#327): order-level discount via order_discounts.order_level_discount_cents (#322)
    loyalty_membership_id: int | None = Field(
        default=None, foreign_key="loyalty_membership.id", index=True
    )
    loyalty_discount_cents: int = Field(default=0, ge=0)
    loyalty_units_redeemed: int = Field(default=0, ge=0)

    items: list["OrderItem"] = Relationship(back_populates="order")
    billing_customer: BillingCustomer | None = Relationship(back_populates="orders")
    customer: Customer | None = Relationship()


class OrderPayment(TenantMixin, table=True):
    """One payment leg against an order (split bill / partial pay). See docs/0071-split-bill.md."""

    __tablename__ = "order_payment"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    amount_cents: int = Field(ge=1)
    payment_method: str = Field(max_length=32)  # cash, terminal, stripe, other, …
    payer_label: str | None = Field(default=None, max_length=120)
    tip_amount_cents: int | None = Field(default=None, ge=0)
    stripe_payment_intent_id: str | None = Field(default=None, max_length=128)
    paid_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    paid_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    voided_at: datetime | None = None
    note: str | None = Field(default=None, max_length=500)


class OrderPaymentItem(TenantMixin, table=True):
    """Line allocation for a split-by-line payment leg (#318 / #331)."""

    __tablename__ = "order_payment_item"

    id: int | None = Field(default=None, primary_key=True)
    order_payment_id: int = Field(foreign_key="order_payment.id", index=True)
    order_item_id: int = Field(foreign_key="orderitem.id", index=True)
    amount_cents: int = Field(ge=1)


class OrderChangeEvent(TenantMixin, table=True):
    """Append-only audit row for material order changes (#473)."""

    __tablename__ = "order_change_event"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    actor_user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    action: str = Field(max_length=64, index=True)
    summary: str = Field(default="", max_length=500)
    payload: dict | list | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True),
    )


class TenantActivityEvent(TenantMixin, table=True):
    """Append-only tenant security/ops activity for owners (not every DB write)."""

    __tablename__ = "tenant_activity_event"

    id: int | None = Field(default=None, primary_key=True)
    actor_user_id: int | None = Field(default=None, foreign_key="user.id", index=True)
    action: str = Field(max_length=64, index=True)
    summary: str = Field(default="", max_length=500)
    payload: dict | list | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True),
    )


class OfflineOrderIdempotency(TenantMixin, table=True):
    """Ledger so staff offline cash sales sync without double-creating orders (#319)."""

    __tablename__ = "offline_order_idempotency"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "idempotency_key",
            name="uq_offline_order_idempotency_tenant_key",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    idempotency_key: str = Field(max_length=64, index=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReservationCreateIdempotency(TenantMixin, table=True):
    """Ledger so public/staff reservation creates can replay safely (#572)."""

    __tablename__ = "reservation_create_idempotency"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "idempotency_key",
            name="uq_reservation_create_idempotency_tenant_key",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    idempotency_key: str = Field(max_length=64, index=True)
    reservation_id: int = Field(foreign_key="reservation.id", index=True)
    request_hash: str = Field(max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class OrderItemStatus(str, Enum):
    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    delivered = "delivered"
    cancelled = "cancelled"


class OrderItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id")
    product_id: int = Field(foreign_key="product.id")
    product_name: str  # Snapshot of product name at order time
    quantity: int
    price_cents: int  # Snapshot of price at order time (tax-inclusive; after promo)
    cost_cents: int | None = None  # Snapshot of cost at order time for profit
    notes: str | None = None  # Item-specific notes (e.g., "no onions")
    # Structured answers to product questions: {"question_id": value} (value: str for choice/text, int for scale, list[str] for multi choice)
    customization_answers: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    # Human-readable snapshot at order time: "Q1: A · Q2: B, C" (kitchen / invoices)
    customization_summary: str | None = Field(default=None, max_length=1024)
    # Pizza-style modifiers: {"remove": [...], "add": [...], "substitute": [{"from","to"}, ...]}
    line_modifiers: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    line_modifiers_summary: str | None = Field(default=None, max_length=1024)
    # Price promo audit (#322): list price before discount; unit discount; promo snapshot
    list_price_cents: int | None = None
    discount_cents: int = Field(default=0, ge=0)
    promo_id: int | None = Field(default=None, foreign_key="price_promotion.id", index=True)
    promo_snapshot: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    # Tax snapshot at order time for invoice breakdown
    tax_id: int | None = Field(default=None, foreign_key="tax.id", index=True)
    tax_rate_percent: int | None = None  # e.g. 10, 21, 0
    tax_amount_cents: int | None = None  # Total tax for this line (quantity * unit_tax)
    
    # Item-level status tracking
    status: OrderItemStatus = Field(default=OrderItemStatus.pending, index=True)
    status_updated_at: datetime | None = None
    prepared_by_user_id: int | None = None  # Who marked it as ready
    delivered_by_user_id: int | None = None  # Who delivered it
    # Course pacing snapshot (#511)
    course: int = Field(default=1, ge=1, le=9)
    held: bool = Field(default=False, index=True)
    
    # Soft delete fields (NEVER actually delete)
    removed_by_customer: bool = Field(default=False, index=True)
    removed_at: datetime | None = None
    removed_reason: str | None = None
    removed_by_user_id: int | None = None  # If removed by staff
    
    # Audit fields for modifications
    modified_by_user_id: int | None = None  # Who modified this item (staff)
    modified_at: datetime | None = None  # When was it modified
    cancelled_reason: str | None = None  # Required when cancelling ready items (for tax authorities)

    # Session tracking and location flagging
    added_by_session: str | None = Field(default=None)  # Which browser session added this item
    location_flagged: bool = Field(default=False)  # Item was added from suspicious location
    
    order: Order = Relationship(back_populates="items")


# Request/Response Models
class UserRegister(SQLModel):
    tenant_name: str
    email: str
    password: str
    full_name: str | None = None
    # Optional first-touch attribution (also accepted as query params on POST /register)
    referrer: str | None = None
    referrer_host: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    landing_path: str | None = None


class UserCreate(SQLModel):
    """Model for creating a new user within a tenant (by admin/owner)."""
    email: str
    password: str
    full_name: str | None = None
    role: UserRole = UserRole.waiter


class UserUpdate(SQLModel):
    """Model for updating an existing user."""
    email: str | None = None
    full_name: str | None = None
    role: UserRole | None = None
    password: str | None = None  # Optional: only update if provided
    # Required (non-empty) when password is set: authenticates the caller before changing a password.
    actor_current_password: str | None = None


class UserResponse(SQLModel):
    """Public staff profile (no password hash, OTP secret, or other credential material)."""
    id: int
    email: str
    full_name: str | None = None
    role: UserRole
    tenant_id: int | None = None
    provider_id: int | None = None

    @classmethod
    def from_user(cls, user: "User") -> "UserResponse":
        if user.id is None:
            raise ValueError("User must be persisted before building a public profile")
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            tenant_id=user.tenant_id,
            provider_id=getattr(user, "provider_id", None),
        )


class ProductUpdate(SQLModel):
    name: str | None = None
    price_cents: int | None = None
    cost_cents: int | None = None
    ingredients: str | None = None
    category: str | None = None
    subcategory: str | None = None
    tax_id: int | None = None  # Override default tax; null = use tenant default
    available_from: date | None = None
    available_until: date | None = None
    kitchen_station_id: int | None = None  # null = clear mapping
    skip_kitchen: bool | None = None  # ready-made: skip KDS (#454)
    course: int | None = None  # serving course 1-9 for KDS pacing (#511)
    expected_prep_minutes: int | None = None  # null = clear override (use category)
    stock_alert_enabled: bool | None = None
    stock_qty: int | None = None
    stock_alert_level: int | None = None


class TableCreate(SQLModel):
    name: str
    floor_id: int | None = None


class TableUpdate(SQLModel):
    name: str | None = None
    floor_id: int | None = None
    x_position: float | None = None
    y_position: float | None = None
    rotation: float | None = None
    shape: str | None = None
    width: float | None = None
    height: float | None = None
    seat_count: int | None = None
    assigned_waiter_id: int | None = None


class TableGroupCreate(SQLModel):
    table_ids: list[int]
    # Staff confirm: allow joining multiple live parties (orders stay per table; not merged).
    allow_multiple_occupied: bool = False


class ReservationCreate(SQLModel):
    customer_name: str
    customer_phone: str
    customer_email: str | None = None
    reservation_date: str  # YYYY-MM-DD
    reservation_time: str  # HH:MM or HH:MM:SS
    party_size: int
    tenant_id: int | None = None  # Required only for public (no auth); staff ignore
    client_notes: str | None = None  # Reservation notes (e.g. baby stroller)
    customer_notes: str | None = None  # Customer profile (e.g. allergies)
    # Optional client technical info (sent by public booking form)
    client_fingerprint: str | None = None
    client_screen_width: int | None = None
    client_screen_height: int | None = None
    service_type: str | None = None  # lunch | dinner
    seating_preference: str | None = None  # indoor | terrace | no_preference
    allergies_has: bool | None = None
    allergies_detail: str | None = None
    preferred_floor_id: int | None = None
    guest_birthday_month: int | None = None  # 1–12; pair with day or both omit
    guest_birthday_day: int | None = None  # 1–31
    guest_birthday_marketing_consent: bool | None = None
    sms_marketing_consent: bool | None = None
    # Optional; prefer Idempotency-Key header (#572). Body field for agents/clients without headers.
    idempotency_key: str | None = Field(default=None, max_length=64)


class ReservationUpdate(SQLModel):
    customer_name: str | None = None
    customer_phone: str | None = None
    customer_email: str | None = None
    reservation_date: str | None = None
    reservation_time: str | None = None
    party_size: int | None = None
    client_notes: str | None = None
    customer_notes: str | None = None
    owner_notes: str | None = None
    delay_notice: str | None = Field(default=None, max_length=500)
    service_type: str | None = None
    seating_preference: str | None = None
    allergies_has: bool | None = None
    allergies_detail: str | None = None
    preferred_floor_id: int | None = None
    guest_birthday_month: int | None = None
    guest_birthday_day: int | None = None
    guest_birthday_marketing_consent: bool | None = None
    sms_marketing_consent: bool | None = None


class ReservationStatusUpdate(SQLModel):
    status: ReservationStatus


class ReservationSeat(SQLModel):
    table_id: int


class WaitingListEntryCreate(SQLModel):
    customer_name: str
    customer_phone: str | None = None
    customer_email: str | None = None
    party_size: int = Field(ge=1, le=99)
    notify_whatsapp: bool = False
    notify_email: bool = False
    # Optional YYYY-MM-DD for multi-day host calendar (#579); public forms omit
    preferred_date: str | date | None = None
    tenant_id: int | None = None  # Required for public create; staff use tenant from auth


class WaitingListStatusUpdate(SQLModel):
    status: WaitingListStatus
    # Required when status=seated (#561); ignored for other statuses
    table_id: int | None = None


class GuestFeedbackCreate(SQLModel):
    """Public POST body for /public/tenants/{id}/guest-feedback."""

    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    contact_name: str | None = Field(default=None, max_length=200)
    contact_email: str | None = Field(default=None, max_length=320)
    contact_phone: str | None = Field(default=None, max_length=40)
    reservation_token: str | None = Field(default=None, max_length=128)


class PricePromotionCreate(SQLModel):
    """Staff create body for a price promotion (#322)."""

    name: str = Field(max_length=120)
    promo_type: str = Field(default="percent_off_category", max_length=32)
    percent_off: int = Field(ge=1, le=100)
    category: str = Field(max_length=120)
    channels: list[str] | None = None
    starts_at: datetime | str | None = None
    ends_at: datetime | str | None = None
    days_of_week: list[int] | None = None
    start_time_local: str | None = Field(default=None, max_length=5)
    end_time_local: str | None = Field(default=None, max_length=5)
    stackable: bool = False
    enabled: bool = True


class PricePromotionUpdate(SQLModel):
    """Staff PATCH/PUT body for a price promotion (#322)."""

    name: str | None = Field(default=None, max_length=120)
    percent_off: int | None = Field(default=None, ge=1, le=100)
    category: str | None = Field(default=None, max_length=120)
    channels: list[str] | None = None
    starts_at: datetime | str | None = None
    ends_at: datetime | str | None = None
    days_of_week: list[int] | None = None
    start_time_local: str | None = Field(default=None, max_length=5)
    end_time_local: str | None = Field(default=None, max_length=5)
    stackable: bool | None = None
    enabled: bool | None = None


class LoyaltyProgramUpdate(SQLModel):
    """Staff PUT body for loyalty program settings."""

    enabled: bool | None = None
    program_name: str | None = Field(default=None, max_length=120)
    mode: str | None = Field(default=None, max_length=16)
    earn_units_per_order: int | None = Field(default=None, ge=0)
    redemption_threshold: int | None = Field(default=None, ge=1)
    reward_discount_cents: int | None = Field(default=None, ge=0)
    birthday_bonus_units: int | None = Field(default=None, ge=0)
    vip_silver_min_lifetime_units: int | None = Field(default=None, ge=0)
    vip_gold_min_lifetime_units: int | None = Field(default=None, ge=0)
    referral_bonus_units: int | None = Field(default=None, ge=0)
    referral_invitee_bonus_units: int | None = Field(default=None, ge=0)
    wallet_passes_enabled: bool | None = None


class LoyaltyJoinCreate(SQLModel):
    """Public join body for /public/tenants/{id}/loyalty/join."""

    display_name: str = Field(max_length=200)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    birthday_month: int | None = Field(default=None, ge=1, le=12)
    birthday_day: int | None = Field(default=None, ge=1, le=31)
    # Opaque referral code from an existing member (optional).
    referral_code: str | None = Field(default=None, max_length=32)


class LoyaltyRecoverCreate(SQLModel):
    """Public recover body: find existing membership by email or phone (#372)."""

    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)


class LoyaltyAdjustCreate(SQLModel):
    """Staff manual balance adjustment (owner/admin)."""

    delta_units: int
    note: str | None = Field(default=None, max_length=500)


class LoyaltyRedeemCreate(SQLModel):
    """Staff redeem one reward onto an unpaid order."""

    membership_id: int | None = None
    member_token: str | None = Field(default=None, max_length=64)


class OrderLoyaltyMembershipSet(SQLModel):
    """Link or clear a loyalty membership on an unpaid order (for earn-on-paid)."""

    loyalty_membership_id: int | None = None


class PublicReservationCreate(SQLModel):
    """Public booking: tenant_id required. Staff use ReservationCreate (no tenant_id)."""
    tenant_id: int
    customer_name: str
    customer_phone: str
    customer_email: str | None = None
    reservation_date: str
    reservation_time: str
    party_size: int
    client_notes: str | None = None
    customer_notes: str | None = None
    client_fingerprint: str | None = None
    client_screen_width: int | None = None
    client_screen_height: int | None = None
    service_type: str | None = None
    seating_preference: str | None = None
    allergies_has: bool | None = None
    allergies_detail: str | None = None
    preferred_floor_id: int | None = None
    guest_birthday_month: int | None = None
    guest_birthday_day: int | None = None
    guest_birthday_marketing_consent: bool | None = None
    sms_marketing_consent: bool | None = None


class PublicReservationUpdate(SQLModel):
    """Public update by token: delay notice, reservation notes, customer notes (only when status is booked)."""
    delay_notice: str | None = Field(default=None, max_length=500)
    client_notes: str | None = None
    customer_notes: str | None = None


class FloorCreate(SQLModel):
    name: str
    sort_order: int | None = None
    is_active: bool | None = None
    seating_zone: str | None = None  # indoor | outdoor | any
    surcharge_percent: int | None = None  # 0-100; default 0 = off (#482)
    decorations: list | None = None  # optional; usually empty on create (#524)


class FloorUpdate(SQLModel):
    name: str | None = None
    sort_order: int | None = None
    default_waiter_id: int | None = None
    is_active: bool | None = None
    seating_zone: str | None = None
    surcharge_percent: int | None = None  # 0-100; 0 = off (#482)
    decorations: list | None = None  # replace full décor list when set (#524)


class ShiftCreate(SQLModel):
    user_id: int
    date: str  # YYYY-MM-DD
    start_time: str  # HH:MM or HH:MM:SS
    end_time: str  # HH:MM or HH:MM:SS
    label: str | None = None


class ShiftUpdate(SQLModel):
    user_id: int | None = None
    date: str | None = None  # YYYY-MM-DD
    start_time: str | None = None
    end_time: str | None = None
    label: str | None = None


class ShiftBulkCreate(SQLModel):
    """Create the same shift on many days in a month (e.g. Mon–Fri). Weekdays use JS convention: 0=Sunday .. 6=Saturday."""

    user_id: int
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    weekdays: list[int] = Field(min_length=1)
    start_time: str
    end_time: str
    label: str | None = None
    skip_days_with_existing_shift: bool = True


class ShiftWeekCopy(SQLModel):
    """Copy all shifts from one ISO week (Mon–Sun) to another; week starts must be Mondays (YYYY-MM-DD)."""

    source_week_start: str
    target_week_start: str
    skip_days_with_existing_shift: bool = True


class OrderItemCreate(SQLModel):
    product_id: int
    # Guest/staff create + merge paths; reject zero/negative so payable totals cannot be shrunk (#440).
    quantity: int = Field(ge=1)
    notes: str | None = None
    source: str | None = None  # "tenant_product" or "product" to distinguish between TenantProduct and legacy Product
    # Values: str | int | list[str] (multi-select choice), etc.
    customization_answers: dict[str, Any] | None = None  # {"question_id": value}
    # Structured remove/add/substitute (validated in API); optional extra on top of product questions
    line_modifiers: dict[str, Any] | None = None


class OrderCreate(SQLModel):
    items: list[OrderItemCreate]
    notes: str | None = None
    session_id: str | None = None  # Session identifier for order isolation
    customer_name: str | None = None  # Optional customer name
    pin: str | None = None  # Required PIN for table ordering
    staff_access: str | None = None  # Staff link token: when valid, PIN is not required
    # Staff edit modal: add lines to this order (requires valid staff_access; same table).
    target_order_id: int | None = None
    latitude: float | None = None  # Optional GPS latitude for location verification
    longitude: float | None = None  # Optional GPS longitude for location verification


class SatisfechoDeliveryOrderCreate(SQLModel):
    """Staff create first-party Satisfecho Delivery order (no table, no marketplace integration)."""

    items: list[OrderItemCreate]
    delivery_address: str
    customer_phone: str | None = None
    customer_name: str | None = None
    notes: str | None = None  # delivery notes (stored on Order.notes)
    courier_user_id: int | None = None
    delivery_latitude: float | None = None
    delivery_longitude: float | None = None


class PublicSatisfechoDeliveryOrderCreate(SQLModel):
    """Public guest create for Satisfecho Delivery (address + phone required; no courier assign)."""

    items: list[OrderItemCreate]
    delivery_address: str
    customer_phone: str
    customer_name: str | None = None
    notes: str | None = None
    postal_code: str | None = None  # Required when tenant has delivery_postal_codes
    delivery_latitude: float | None = None  # Optional; used when tenant has delivery_radius_meters
    delivery_longitude: float | None = None


class OrderDeliveryUpdate(SQLModel):
    """Update delivery metadata on a Satisfecho Delivery order."""

    delivery_address: str | None = None
    customer_phone: str | None = None
    customer_name: str | None = None
    notes: str | None = None
    courier_user_id: int | None = None
    delivery_latitude: float | None = None
    delivery_longitude: float | None = None


class OrderStatusUpdate(SQLModel):
    status: OrderStatus
    # Owner/admin password when strict must-pay blocks unpaid → completed (#465)
    override_password: str | None = None


class StrictMustPayOverrideBody(SQLModel):
    """Optional password for strict must-pay-to-close emergency override (#465)."""

    override_password: str | None = None


class CourierOrderActionType(str, Enum):
    accept = "accept"
    reject = "reject"
    picked_up = "picked_up"
    delivered = "delivered"


class CourierOrderAction(SQLModel):
    """Courier portal fulfillment action on a delivery order."""

    action: CourierOrderActionType


class OrderItemStatusUpdate(SQLModel):
    status: OrderItemStatus
    user_id: int | None = None  # Optional: who made the change


class OrderItemBatchStatusEntry(SQLModel):
    """One line in a batch item-status update (#586)."""

    item_id: int
    status: OrderItemStatus


class OrderItemBatchStatusUpdate(SQLModel):
    """Update several order lines in one request (#586)."""

    items: list[OrderItemBatchStatusEntry]
    user_id: int | None = None  # Optional: who made the change


class OrderItemMarkDelivered(SQLModel):
    """Mark specific order lines as delivered (#586)."""

    item_ids: list[int]
    user_id: int | None = None


class OrderItemReplace(SQLModel):
    """Replace product on an unpaid, undelivered line (#586)."""

    product_id: int
    source: str | None = None  # "tenant_product" or "product" (same as OrderItemCreate)
    notes: str | None = None
    # When set, replaces customization; omit to clear customizations on replace
    customization_answers: dict | None = None
    line_modifiers: dict | None = None


class OrderItemRemove(SQLModel):
    reason: str | None = None  # Optional reason for removal


class OrderItemUpdate(SQLModel):
    quantity: int


class OrderItemCancel(SQLModel):
    reason: str  # Required reason when cancelling ready items (for tax authorities)


class OrderMarkPaid(SQLModel):
    payment_method: str = "cash"  # 'cash', 'terminal', 'stripe', etc.
    tip_percent: int | None = None  # 0 or omitted = no tip; otherwise must be in tenant tip_preset_percents
    # When tenant tip_entry_mode is "overpayment": required explicit tip in cents (0 = no tip)
    tip_amount_cents: int | None = None
    # Optional: amount charged on card/terminal (cents); must be >= subtotal + tip when set
    amount_paid_cents: int | None = None


class OrderPaymentCreate(SQLModel):
    """Staff records a partial or settling payment leg (#318).

    Provide either ``amount_cents`` (split by amount), non-empty ``order_item_ids``
    (split by line; amount is derived from those lines), or ``guest_session_id``
    (split by guest browser session; expands to that session's unallocated lines).
    """

    amount_cents: int | None = Field(default=None, ge=1)
    payment_method: str = "cash"
    payer_label: str | None = Field(default=None, max_length=120)
    tip_amount_cents: int | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=500)
    order_item_ids: list[int] | None = None
    guest_session_id: str | None = Field(default=None, max_length=128)


class GuestPaymentIntentCreate(SQLModel):
    """Optional body for guest Stripe PaymentIntent (#443 E multi-intent).

    Omit all fields to charge the full remaining balance (legacy behaviour).
    """

    amount_cents: int | None = Field(default=None, ge=1)
    order_item_ids: list[int] | None = None
    guest_session_id: str | None = Field(default=None, max_length=128)


class OfflineCashOrderCreate(SQLModel):
    """Staff offline → online sale sync (idempotent). See docs/0063-offline-capable-client.md.

    ``payment_intent``:
    - ``cash`` (default): create paid cash order on sync (MVP #319).
    - ``card``: create unpaid order; staff collects card online after reconnect (#333).
      Never stores PAN/CVV — intent metadata only.

    ``tip_amount_cents`` (optional, cash only): applied on sync with the paid cash order (#591).
    Rejected when ``payment_intent`` is ``card`` and tip > 0. No offline card tips.
    """

    idempotency_key: str = Field(min_length=8, max_length=64)
    table_id: int
    items: list[OrderItemCreate]
    notes: str | None = None
    customer_name: str | None = None
    # Client clock at queue time (advisory only; server timestamps win).
    client_created_at: datetime | None = None
    payment_intent: str = "cash"  # cash | card
    tip_amount_cents: int | None = Field(default=None, ge=0)


class OfflineAddItemsCreate(SQLModel):
    """Staff offline → online add-item to an open table order (#590).

    ``expected_fingerprint`` is captured at enqueue from the cached open order.
    When the server fingerprint differs, sync returns 409 unless ``force`` is true.
    """

    idempotency_key: str = Field(min_length=8, max_length=64)
    order_id: int
    table_id: int
    items: list[OrderItemCreate]
    expected_fingerprint: str = Field(min_length=8, max_length=64)
    force: bool = False
    client_created_at: datetime | None = None


class OrderBillingCustomerSet(SQLModel):
    """Set or clear the billing customer (Factura) for an order."""
    billing_customer_id: int | None = None


class OrderInvoiceEmailBody(SQLModel):
    """Staff send invoice / Factura HTML email to guest mailbox (#549)."""

    to_email: str
    billing_customer_id: int | None = None


class OrderStaffUrgentUpdate(SQLModel):
    """Mark or clear kitchen urgency (guest waiting for food)."""
    urgent: bool


class BillingCustomerCreate(SQLModel):
    name: str
    company_name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    birth_date: date | None = None


class BillingCustomerUpdate(SQLModel):
    name: str | None = None
    company_name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    birth_date: date | None = None


class OrderItemStaffUpdate(SQLModel):
    quantity: int | None = None
    notes: str | None = None
    line_modifiers: dict[str, Any] | None = None


class TenantUpdate(SQLModel):
    name: str | None = None
    business_type: BusinessType | None = None
    description: str | None = None
    phone: str | None = None
    whatsapp: str | None = None
    email: str | None = None
    address: str | None = None
    city: str | None = None
    public_slug: str | None = None
    custom_domain: str | None = None
    public_layout_template: str | None = None
    storefront_nav_about: bool | None = None
    storefront_nav_book: bool | None = None
    storefront_nav_waitlist: bool | None = None
    website: str | None = None
    tax_id: str | None = None
    cif: str | None = None
    ccc: str | None = None
    opening_hours: str | None = None  # JSON string
    immediate_payment_required: bool | None = None
    strict_must_pay_to_close: bool | None = None
    strict_must_pay_dine_in: bool | None = None
    strict_must_pay_takeaway: bool | None = None
    strict_must_pay_delivery: bool | None = None
    strict_must_pay_allow_override: bool | None = None

    # Preferred configuration: ISO 4217 currency code.
    currency_code: str | None = None

    # Legacy symbol (still accepted, but currency_code is used for Stripe/formatting).
    currency: str | None = None

    default_language: str | None = None
    timezone: str | None = None
    country_code: str | None = Field(default=None, max_length=2)

    default_tax_id: int | None = None  # FK to tax.id; system-wide default IVA
    # inclusive (default) | exclusive — display only; billing stays tax-inclusive (#455)
    price_display_mode: str | None = None
    # dashboard (default) | tables_canvas | waiter_floor — staff login / brand home (#510/#523)
    staff_home_mode: str | None = None
    # Waiter floor recent order history rows (#547); 0-20; default 5
    waiter_floor_recent_orders_limit: int | None = None
    # email_then_tax_id (default) | tax_id_then_email — billing customer CSV upsert (#467)
    billing_customer_import_match: str | None = None

    stripe_secret_key: str | None = None
    stripe_publishable_key: str | None = None
    stripe_crypto_enabled: bool | None = None
    stripe_webhook_secret: str | None = None
    revolut_merchant_secret: str | None = None
    revolut_webhook_secret: str | None = None
    cash_only_payments_ack: bool | None = None
    # inventory_tracking_enabled: bool | None = None  # Commented out - migration not applied
    inventory_allow_negative_stock: bool | None = None

    # Location verification settings
    latitude: float | None = None
    longitude: float | None = None
    location_radius_meters: int | None = None
    location_check_enabled: bool | None = None

    # When staff clock QR is enabled, optionally require GPS at venue for clock actions
    clock_qr_location_verify: bool | None = None

    # Per-tenant SMTP / email (optional; fallback to global config)
    smtp_host: str | None = None
    smtp_port: int | None = None
    smtp_use_tls: bool | None = None
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    email_from_name: str | None = None
    reservation_confirmation_email_subject: str | None = None
    reservation_confirmation_email_body: str | None = None

    whatsapp_content_sid: str | None = None
    whatsapp_twilio_account_sid: str | None = None
    whatsapp_twilio_from: str | None = None
    whatsapp_twilio_auth_token: str | None = None

    # Public-facing pages background color (hex, e.g. #1E22AA for RAL5002 Azul)
    public_background_color: str | None = None
    # Primary CTA / button colour on public pages (hex); empty string clears
    public_primary_color: str | None = None

    # Reservation options (pre-payment, policies, reminders)
    reservation_prepayment_cents: int | None = None
    reservation_prepayment_text: str | None = None
    reservation_cancellation_policy: str | None = None
    reservation_arrival_tolerance_minutes: int | None = None
    reservation_average_table_turn_minutes: int | None = None
    reservation_slot_minutes: int | None = None
    reservation_max_guests_per_slot: int | None = None
    reservation_walk_in_tables_reserved: int | None = None
    reservation_dress_code: str | None = None
    reservation_reminder_24h_enabled: bool | None = None
    reservation_reminder_2h_enabled: bool | None = None
    reservation_agent_enabled: bool | None = None
    reservation_agent_chat_enabled: bool | None = None
    reservation_agent_voice_enabled: bool | None = None
    post_visit_thank_you_email_enabled: bool | None = None

    daily_owner_digest_enabled: bool | None = None
    daily_owner_digest_send_time: str | None = None
    daily_owner_digest_include_unpaid: bool | None = None
    daily_owner_digest_include_low_stock: bool | None = None
    daily_owner_digest_extra_emails: str | None = None
    # last_sent_on is worker-managed; not exposed on TenantUpdate

    guest_birthday_capture_enabled: bool | None = None
    guest_birthday_marketing_enabled: bool | None = None
    guest_birthday_consent_text: str | None = None

    sms_marketing_enabled: bool | None = None
    sms_win_back_enabled: bool | None = None
    sms_win_back_days: int | None = None
    sms_consent_text: str | None = None
    sms_twilio_from: str | None = None

    # Public careers / Trabaja con nosotros (#447)
    careers_enabled: bool | None = None
    careers_why_text: str | None = None
    careers_retention_days: int | None = None

    # Satisfecho Delivery fee + coverage
    delivery_fee_cents: int | None = None
    delivery_radius_meters: int | None = None
    delivery_postal_codes: str | None = None  # JSON array string or empty to clear
    delivery_auto_assign_enabled: bool | None = None

    # Public Google / Maps review link (shown on feedback thank-you page)
    public_google_review_url: str | None = None
    # Google Maps place or directions URL (book, reservation view, feedback)
    public_google_maps_url: str | None = None
    public_openstreetmap_url: str | None = None
    public_terms_of_service_url: str | None = None
    public_privacy_policy_url: str | None = None

    # Kitchen/Bar display timer thresholds (minutes)
    kitchen_display_timer_yellow_minutes: int | None = None
    kitchen_display_timer_orange_minutes: int | None = None
    kitchen_display_timer_red_minutes: int | None = None
    kitchen_sla_threshold_mode: str | None = None
    kitchen_sla_ticket_aggregation: str | None = None
    kitchen_display_timer_yellow_percent: int | None = None
    kitchen_display_timer_orange_percent: int | None = None
    kitchen_display_timer_red_percent: int | None = None
    kitchen_expected_prep_by_category: dict | None = None

    # Staff UI: show/hide sidebar, dashboard tiles, and routes per module
    ui_modules: dict[str, bool] | None = None

    # POS tips: up to 4 percentages (0–100 each); empty list disables tip buttons
    tip_preset_percents: list | None = None
    tip_tax_rate_percent: int | None = Field(default=None, ge=0, le=100)
    tip_entry_mode: str | None = None  # "preset" | "overpayment"
    # Cash control (#471): True = only owner/admin may unmark paid (legacy mirror of roles)
    unmark_paid_managers_only: bool | None = None
    unmark_paid_roles: list | None = None  # e.g. ["owner","admin","waiter"]
    # Report integrity (#472): True = only owner may soft-delete paid/completed orders
    delete_paid_orders_owner_only: bool | None = None
    # Security (#481): True = all tenant staff must use 2FA
    require_staff_otp: bool | None = None

    # VeriFactu / fiscal invoicing (Spain-oriented)
    fiscal_mode: str | None = Field(default=None, max_length=16)
    fiscal_invoice_series: str | None = Field(default=None, max_length=32)
    fiscal_aeat_api_secret: str | None = Field(default=None, max_length=512)

    # Pre-cuenta / guest bill disclaimer (#475): auto | on | off
    precuenta_print_disclaimer_mode: str | None = Field(default=None, max_length=8)

    # Thermal paper mm for LAN agent layout: 58 or 80
    thermal_paper_mm: int | None = None
    # escpos | plain
    thermal_print_protocol: str | None = Field(default=None, max_length=16)
    # Guest bills/receipts: merge identical printed lines (#650)
    receipt_merge_identical_items: bool | None = None
    # Kitchen/bar tickets: classic | compact (#674)
    kitchen_ticket_layout: str | None = Field(default=None, max_length=16)

    # Tenant MCP (#494)
    mcp_enabled: bool | None = None
    mcp_admin_may_manage_keys: bool | None = None

    # Floor dish-ready alerts (#496 / #497)
    dish_ready_alert_enabled: bool | None = None
    dish_ready_alert_sound: str | None = None
    dish_ready_alert_vibrate: bool | None = None
    dish_ready_alert_broadcast: bool | None = None

    # Germany TSE (separate from VeriFactu)
    fiscal_country: str | None = Field(default=None, max_length=2)
    tse_mode: str | None = Field(default=None, max_length=16)
    tse_client_id: str | None = Field(default=None, max_length=128)
    tse_api_secret: str | None = Field(default=None, max_length=512)


class TenantProductCreate(SQLModel):
    catalog_id: int
    provider_product_id: int | None = None
    name: str | None = None
    price_cents: int | None = None
    cost_cents: int | None = None
    available_from: date | None = None
    available_until: date | None = None


class ProviderCreate(SQLModel):
    """Body for tenant creating a personal provider (name required; optional contact)."""

    name: str
    url: str | None = None
    full_company_name: str | None = None
    address: str | None = None
    tax_number: str | None = None
    phone: str | None = None
    email: str | None = None


class PersonalProviderUpdate(SQLModel):
    """Partial update for a tenant-owned provider (Settings / staff API)."""

    name: str | None = None
    url: str | None = None
    full_company_name: str | None = None
    address: str | None = None
    tax_number: str | None = None
    phone: str | None = None
    email: str | None = None
    is_active: bool | None = None


class ProviderRegister(SQLModel):
    """Body for provider self-registration."""
    provider_name: str
    email: str
    password: str
    full_name: str | None = None
    full_company_name: str | None = None
    address: str | None = None
    tax_number: str | None = None
    phone: str | None = None
    bank_iban: str | None = None
    bank_bic: str | None = None
    bank_name: str | None = None
    bank_account_holder: str | None = None


class ProviderUpdate(SQLModel):
    """Body for provider profile update (company details)."""
    full_company_name: str | None = None
    address: str | None = None
    tax_number: str | None = None
    phone: str | None = None
    email: str | None = None
    bank_iban: str | None = None
    bank_bic: str | None = None
    bank_name: str | None = None
    bank_account_holder: str | None = None


class ProviderProductCreate(SQLModel):
    """Create a provider product: link to existing catalog item or create new catalog + product."""
    catalog_id: int | None = None  # If set, link to existing catalog item
    # For new catalog item (when catalog_id is None):
    name: str  # Product name (used for catalog and provider product)
    category: str | None = None
    subcategory: str | None = None
    description: str | None = None
    brand: str | None = None
    barcode: str | None = None
    # Provider product fields
    external_id: str = ""  # Provider's own ID
    price_cents: int | None = None
    availability: bool = True
    country: str | None = None
    region: str | None = None
    grape_variety: str | None = None
    volume_ml: int | None = None
    unit: str | None = None
    detailed_description: str | None = None
    wine_style: str | None = None
    vintage: int | None = None
    winery: str | None = None
    aromas: str | None = None
    elaboration: str | None = None


class ProviderProductUpdate(SQLModel):
    """Partial update for provider product."""
    name: str | None = None
    price_cents: int | None = None
    availability: bool | None = None
    country: str | None = None
    region: str | None = None
    grape_variety: str | None = None
    volume_ml: int | None = None
    unit: str | None = None
    detailed_description: str | None = None
    wine_style: str | None = None
    vintage: int | None = None
    winery: str | None = None
    aromas: str | None = None
    elaboration: str | None = None


class TenantProductUpdate(SQLModel):
    name: str | None = None
    price_cents: int | None = None
    cost_cents: int | None = None
    is_active: bool | None = None
    tax_id: int | None = None  # Override default tax; null = use tenant default
    available_from: date | None = None
    available_until: date | None = None


class I18nText(SQLModel, table=True):
    """Generic translated text storage.

    - `tenant_id` NULL: global/base translations (seeded).
    - `tenant_id` set: tenant overrides.
    """

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int | None = Field(default=None, foreign_key="tenant.id", index=True)

    entity_type: str = Field(index=True)  # e.g. "tenant", "product", "product_catalog"
    entity_id: int = Field(index=True)
    field: str = Field(index=True)  # e.g. "name", "description"
    lang: str = Field(index=True)  # e.g. "en", "es", "zh-CN"

    text: str


# ============ STAFF CONTRACTS (HR / legal metadata; files via API only) ============


class StaffContractKind(str, Enum):
    employee = "employee"
    freelancer = "freelancer"


class StaffContractStatus(str, Enum):
    draft = "draft"
    pending_signature = "pending_signature"
    active = "active"
    expired = "expired"
    superseded = "superseded"


class StaffContractPaymentStructure(str, Enum):
    """Employee payroll vs freelancer invoicing (tax handling differs by jurisdiction)."""

    payroll = "payroll"
    invoice = "invoice"


class StaffContract(SQLModel, table=True):
    __tablename__ = "staff_contract"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    contract_group_id: UUID = Field(sa_column=Column(PGUUID(as_uuid=True), nullable=False, index=True))
    version: int = Field(default=1, ge=1)
    subject_user_id: int = Field(foreign_key="user.id", index=True)
    kind: StaffContractKind = Field(
        sa_column=Column(
            SAEnum(
                StaffContractKind,
                name="staff_contract_kind",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=False,
        ),
    )
    status: StaffContractStatus = Field(
        default=StaffContractStatus.draft,
        sa_column=Column(
            SAEnum(
                StaffContractStatus,
                name="staff_contract_status",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=False,
        ),
    )
    role_title: str = Field(default="", max_length=256)
    start_date: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    end_date: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    compensation_summary: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    tax_identifier_subject: str | None = Field(default=None, max_length=128)
    payment_structure: StaffContractPaymentStructure = Field(
        default=StaffContractPaymentStructure.payroll,
        sa_column=Column(
            SAEnum(
                StaffContractPaymentStructure,
                name="staff_contract_payment_structure",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=False,
        ),
    )
    payment_terms: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    jurisdiction_note: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    template_key: str | None = Field(default=None, max_length=64)
    notes_internal: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    document_filename: str | None = Field(default=None, max_length=512)
    document_uploaded_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class StaffContractCreate(SQLModel):
    subject_user_id: int
    kind: StaffContractKind
    status: StaffContractStatus = StaffContractStatus.draft
    role_title: str = Field(default="", max_length=256)
    start_date: date | None = None
    end_date: date | None = None
    compensation_summary: str | None = None
    tax_identifier_subject: str | None = Field(default=None, max_length=128)
    payment_structure: StaffContractPaymentStructure | None = None
    payment_terms: str | None = None
    jurisdiction_note: str | None = None
    template_key: str | None = Field(default=None, max_length=64)
    notes_internal: str | None = None


class StaffContractUpdate(SQLModel):
    kind: StaffContractKind | None = None
    status: StaffContractStatus | None = None
    role_title: str | None = Field(default=None, max_length=256)
    start_date: date | None = None
    end_date: date | None = None
    compensation_summary: str | None = None
    tax_identifier_subject: str | None = Field(default=None, max_length=128)
    payment_structure: StaffContractPaymentStructure | None = None
    payment_terms: str | None = None
    jurisdiction_note: str | None = None
    template_key: str | None = Field(default=None, max_length=64)
    notes_internal: str | None = None


class StaffContractRead(SQLModel):
    """API shape; sensitive fields omitted by router when caller is not management."""

    id: int
    tenant_id: int
    contract_group_id: str
    version: int
    subject_user_id: int
    subject_email: str | None = None
    subject_full_name: str | None = None
    kind: StaffContractKind
    status: StaffContractStatus
    role_title: str
    start_date: date | None
    end_date: date | None
    compensation_summary: str | None
    tax_identifier_subject: str | None = None
    payment_structure: StaffContractPaymentStructure
    payment_terms: str | None
    jurisdiction_note: str | None
    template_key: str | None
    notes_internal: str | None = None
    has_document: bool = False
    document_uploaded_at: datetime | None = None
    created_by_user_id: int | None
    created_at: datetime
    updated_at: datetime


class StaffContractTemplate(SQLModel, table=True):
    """Per-tenant contract document body with {{placeholders}}; key matches staff_contract.template_key."""

    __tablename__ = "staff_contract_template"
    __table_args__ = (UniqueConstraint("tenant_id", "template_key", name="uq_staff_contract_template_tenant_key"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    template_key: str = Field(max_length=64)
    name: str = Field(max_length=256)
    body: str = Field(default="", sa_column=Column(Text, nullable=False))
    # BCP 47 language tag (e.g. es, en-IN); optional for legacy rows
    locale: str | None = Field(default=None, max_length=16)
    kind: StaffContractKind | None = Field(
        default=None,
        sa_column=Column(
            SAEnum(
                StaffContractKind,
                name="staff_contract_kind",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=True,
        ),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class StaffContractTemplateCreate(SQLModel):
    template_key: str = Field(max_length=64, min_length=1)
    name: str = Field(max_length=256, min_length=1)
    body: str = ""
    locale: str | None = Field(default=None, max_length=16)
    kind: StaffContractKind | None = None


class StaffContractTemplateUpdate(SQLModel):
    name: str | None = Field(default=None, max_length=256)
    body: str | None = None
    locale: str | None = Field(default=None, max_length=16)
    kind: StaffContractKind | None = None


class StaffContractTemplateRead(SQLModel):
    id: int
    tenant_id: int
    template_key: str
    name: str
    body: str
    locale: str | None = None
    kind: StaffContractKind | None = None
    created_at: datetime
    updated_at: datetime


class StaffContractTemplatePreset(SQLModel, table=True):
    """System-wide contract template catalog (region + locale); copied into tenant templates on import."""

    __tablename__ = "staff_contract_template_preset"

    id: int | None = Field(default=None, primary_key=True)
    region_code: str = Field(max_length=8)
    locale: str = Field(max_length=16)
    template_key: str = Field(max_length=64)
    name: str = Field(max_length=256)
    body: str = Field(default="", sa_column=Column(Text, nullable=False))
    kind: StaffContractKind | None = Field(
        default=None,
        sa_column=Column(
            SAEnum(
                StaffContractKind,
                name="staff_contract_kind",
                native_enum=True,
                create_type=False,
                values_callable=lambda cls: [m.value for m in cls],
            ),
            nullable=True,
        ),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class StaffContractTemplatePresetRead(SQLModel):
    id: int
    region_code: str
    locale: str
    template_key: str
    name: str
    body: str
    kind: StaffContractKind | None = None
    relevance: str  # e.g. region_language, region, global_language, global, other


class StaffContractTemplateImportPreset(SQLModel):
    preset_id: int = Field(ge=1)
    template_key: str | None = Field(default=None, max_length=64)


# ============ OPENING HOURS SCHEDULE (baseline + date overrides) ============


class OpeningHoursBaselineSchedule(SQLModel, table=True):
    """Weekly opening-hours JSON that applies from effective_from onward until a later baseline."""

    __tablename__ = "opening_hours_baseline_schedule"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    effective_from: date = Field(sa_column=Column(Date, nullable=False))
    opening_hours: str = Field(sa_column=Column(Text, nullable=False))
    note: str | None = Field(default=None, max_length=512)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class OpeningHoursDateOverride(SQLModel, table=True):
    """Closed day/range or alternate weekly-pattern hours between date_from and date_to (inclusive)."""

    __tablename__ = "opening_hours_date_override"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    date_from: date = Field(sa_column=Column(Date, nullable=False))
    date_to: date = Field(sa_column=Column(Date, nullable=False))
    closed: bool = Field(default=False)
    opening_hours: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    note: str | None = Field(default=None, max_length=512)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class OpeningHoursBaselineCreate(SQLModel):
    effective_from: date
    opening_hours: str = Field(min_length=2)
    note: str | None = Field(default=None, max_length=512)


class OpeningHoursOverrideCreate(SQLModel):
    date_from: date
    date_to: date
    closed: bool = Field(default=False)
    opening_hours: str | None = None
    note: str | None = Field(default=None, max_length=512)


# ============ DELIVERY MARKETPLACE INTEGRATIONS ============


class DeliveryMarketplaceIntegration(SQLModel, table=True):
    """Per-tenant connection to a delivery brand (credentials encrypted at rest)."""

    __tablename__ = "delivery_marketplace_integration"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    provider_key: str = Field(max_length=64, index=True)
    connection_status: str = Field(default="disconnected", max_length=32)
    credentials_encrypted: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    external_store_id: str | None = Field(default=None, max_length=256)
    enabled: bool = Field(default=False)
    webhook_ingest_token: str = Field(max_length=64, unique=True, index=True)
    last_test_at: datetime | None = None
    last_test_ok: bool | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeliveryCatalogMapping(SQLModel, table=True):
    """Maps external menu SKU to POS product for a given integration."""

    __tablename__ = "delivery_catalog_mapping"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    integration_id: int = Field(foreign_key="delivery_marketplace_integration.id", index=True)
    external_item_id: str = Field(max_length=256)
    product_id: int | None = Field(default=None, foreign_key="product.id")
    notes: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeliveryIntegrationEventLog(SQLModel, table=True):
    """Inbound webhook/API trail and mapping failures (no raw secrets)."""

    __tablename__ = "delivery_integration_event_log"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    integration_id: int | None = Field(
        default=None, foreign_key="delivery_marketplace_integration.id", index=True
    )
    provider_key: str = Field(max_length=64)
    event_type: str = Field(max_length=64)
    summary: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    detail: dict | None = Field(default=None, sa_column=Column(JSONB, nullable=True))
    success: bool = Field(default=True)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeliveryIntegrationUpsert(SQLModel):
    provider_key: str = Field(max_length=64)
    enabled: bool = False
    external_store_id: str | None = Field(default=None, max_length=256)
    credentials: dict | None = None  # replaced server-side; never echoed back


class DeliveryCatalogMappingWrite(SQLModel):
    external_item_id: str = Field(max_length=256)
    product_id: int | None = None
    notes: str | None = None


# ============ SOCIAL MARKETING (OAuth + scheduled posts) ============


class SocialOauthState(SQLModel, table=True):
    """Short-lived CSRF/state row for OAuth redirect flows."""

    __tablename__ = "social_oauth_state"

    state: str = Field(primary_key=True, max_length=64)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    provider_key: str = Field(max_length=32)
    redirect_uri: str = Field(default="", sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SocialConnection(SQLModel, table=True):
    """Per-tenant provider connection (tokens encrypted at rest)."""

    __tablename__ = "social_connection"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    provider_key: str = Field(max_length=32, index=True)
    connection_status: str = Field(default="disconnected", max_length=32)
    oauth_payload_encrypted: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    meta_page_id: str | None = Field(default=None, max_length=64)
    meta_page_name: str | None = Field(default=None, max_length=512)
    instagram_account_id: str | None = Field(default=None, max_length=64)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SocialPost(SQLModel, table=True):
    """Composed marketing post (image + caption) with schedule time."""

    __tablename__ = "social_post"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    caption: str = Field(default="", sa_column=Column(Text, nullable=False))
    image_filename: str = Field(max_length=256)
    schedule_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    status: str = Field(default="queued", max_length=32)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SocialPostTarget(SQLModel, table=True):
    """One row per outbound channel (Meta Page, Instagram Business, …)."""

    __tablename__ = "social_post_target"

    id: int | None = Field(default=None, primary_key=True)
    social_post_id: int = Field(foreign_key="social_post.id", index=True)
    channel_key: str = Field(max_length=64)
    status: str = Field(default="pending", max_length=32)
    external_id: str | None = Field(default=None, max_length=256)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))


class PrintAgent(TenantMixin, table=True):
    """LAN print agent registered for a tenant (#317). Raw token shown once; only hash stored."""

    __tablename__ = "print_agent"
    __table_args__ = (
        UniqueConstraint("tenant_id", "device_id", name="uq_print_agent_tenant_device"),
        UniqueConstraint("token_hash", name="uq_print_agent_token_hash"),
    )

    id: int | None = Field(default=None, primary_key=True)
    device_id: str = Field(max_length=64)
    display_name: str = Field(default="Print agent", max_length=120)
    token_hash: str = Field(max_length=64, index=True)
    last_seen_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    revoked_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    # Heartbeat payload from LAN agent (hosts, model probe, dry_run); not editable in cloud.
    last_report: dict | None = Field(default=None, sa_column=Column(PgJSON, nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class PrintJob(TenantMixin, table=True):
    """Queued kitchen/receipt print job for a LAN agent (#317)."""

    __tablename__ = "print_job"

    id: int | None = Field(default=None, primary_key=True)
    job_type: str = Field(max_length=16)  # kitchen | receipt
    printer_role: str = Field(default="receipt", max_length=32)
    status: str = Field(default="pending", max_length=16)
    order_id: int | None = Field(default=None, foreign_key="order.id", index=True)
    payload: dict = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    claimed_by_agent_id: int | None = Field(default=None, foreign_key="print_agent.id")
    claimed_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    completed_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    error_message: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class PrintJobCreate(SQLModel):
    """Staff request to enqueue a kitchen or receipt print job."""

    job_type: str = Field(max_length=16)  # kitchen | receipt
    order_id: int | None = None
    printer_role: str | None = Field(default=None, max_length=32)
    payload: dict[str, Any] | None = None


class PrintAgentCreate(SQLModel):
    """Create a print agent; raw token returned once."""

    device_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(default="Print agent", max_length=120)


class PrintAgentHeartbeat(SQLModel):
    """Optional LAN status from the print agent (hosts + model probe)."""

    dry_run: bool | None = None
    printers: list[dict[str, Any]] | None = None
    agent_version: str | None = Field(default=None, max_length=32)


class PrintTestJobCreate(SQLModel):
    """Enqueue a sample ticket for kitchen, bar, or receipt."""

    printer_role: str = Field(max_length=32)  # kitchen | bar | receipt


class PrintJobComplete(SQLModel):
    """Agent ack for a claimed job."""

    status: str = Field(max_length=16)  # done | failed
    error_message: str | None = Field(default=None, max_length=500)


class NewsletterCampaign(SQLModel, table=True):
    """Staff newsletter campaign: compose once, send rate-limited via tenant SMTP (#435)."""

    __tablename__ = "newsletter_campaign"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    subject: str = Field(max_length=200)
    body_html: str = Field(sa_column=Column(Text, nullable=False))
    body_text: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    audience_source: str = Field(default="billing_customers", max_length=32)
    status: str = Field(default="queued", max_length=32)
    schedule_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    consent_confirmed: bool = Field(default=False)
    recipient_count: int = Field(default=0)
    sent_count: int = Field(default=0)
    failed_count: int = Field(default=0)
    open_count: int = Field(default=0)
    click_count: int = Field(default=0)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NewsletterRecipient(SQLModel, table=True):
    """One outbound newsletter message; tracking_token is opaque (no email in public URLs)."""

    __tablename__ = "newsletter_recipient"

    id: int | None = Field(default=None, primary_key=True)
    campaign_id: int = Field(foreign_key="newsletter_campaign.id", index=True)
    email: str = Field(max_length=320)
    tracking_token: str = Field(max_length=64, unique=True, index=True)
    status: str = Field(default="pending", max_length=32)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    opened_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    click_count: int = Field(default=0)
    sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformMailSettings(SQLModel, table=True):
    """Singleton (id=1) platform SMTP + digest locale for operator-owned mail (#453)."""

    __tablename__ = "platform_mail_settings"

    id: int = Field(default=1, primary_key=True)
    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int | None = Field(default=None)
    smtp_use_tls: bool | None = Field(default=None)
    smtp_user: str | None = Field(default=None, max_length=255)
    smtp_password: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    email_from: str | None = Field(default=None, max_length=320)
    email_from_name: str | None = Field(default=None, max_length=255)
    locale: str = Field(default="en", max_length=16)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformActivationSettings(SQLModel, table=True):
    """Singleton (id=1) platform activation / daily usage email toggles (#600)."""

    __tablename__ = "platform_activation_settings"

    id: int = Field(default=1, primary_key=True)
    enabled: bool = Field(default=False)
    notify_emails: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    event_first_menu_item: bool = Field(default=True)
    event_first_table: bool = Field(default=True)
    event_first_qr_menu: bool = Field(default=True)
    event_first_order: bool = Field(default=True)
    event_first_staff: bool = Field(default=True)
    event_three_login_days: bool = Field(default=True)
    daily_summary_enabled: bool = Field(default=False)
    daily_summary_send_time: str = Field(default="08:00", max_length=5)
    daily_summary_last_sent_on: date | None = Field(
        default=None, sa_column=Column(Date, nullable=True)
    )
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformTenantActivationEvent(SQLModel, table=True):
    """Idempotent per-tenant activation milestone marker (#600)."""

    __tablename__ = "platform_tenant_activation_event"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "event_key", name="uq_platform_tenant_activation_event"
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    event_key: str = Field(max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notified_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class PlatformFeatureDigestCampaign(SQLModel, table=True):
    """Platform operator monthly feature digest campaign (#453)."""

    __tablename__ = "platform_feature_digest_campaign"

    id: int | None = Field(default=None, primary_key=True)
    subject: str = Field(max_length=200)
    body_html: str = Field(sa_column=Column(Text, nullable=False))
    body_text: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    status: str = Field(default="queued", max_length=32)
    schedule_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    recipient_count: int = Field(default=0)
    sent_count: int = Field(default=0)
    failed_count: int = Field(default=0)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformFeatureDigestRecipient(SQLModel, table=True):
    """One outbound platform feature-digest message (#453)."""

    __tablename__ = "platform_feature_digest_recipient"

    id: int | None = Field(default=None, primary_key=True)
    campaign_id: int = Field(foreign_key="platform_feature_digest_campaign.id", index=True)
    user_id: int | None = Field(default=None, foreign_key="user.id")
    email: str = Field(max_length=320)
    status: str = Field(default="pending", max_length=32)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformSignupCongratsSettings(SQLModel, table=True):
    """Singleton (id=1) platform signup congratulations mail (#658)."""

    __tablename__ = "platform_signup_congrats_settings"

    id: int = Field(default=1, primary_key=True)
    enabled: bool = Field(default=True)
    delay_days: int = Field(default=2)
    cc_email: str | None = Field(default="ralf.roeber@amvara.de", max_length=320)
    eligible_from: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformSignupCongratsTemplate(SQLModel, table=True):
    """Per-language subject/body for signup congratulations mail (#658)."""

    __tablename__ = "platform_signup_congrats_template"

    locale: str = Field(primary_key=True, max_length=16)
    subject: str = Field(max_length=200)
    body_html: str = Field(sa_column=Column(Text, nullable=False))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformSignupCongratsLog(SQLModel, table=True):
    """Idempotent per-tenant signup congratulations send log (#658)."""

    __tablename__ = "platform_signup_congrats_log"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_platform_signup_congrats_log_tenant"),
    )

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: int = Field(foreign_key="tenant.id", index=True)
    locale: str = Field(default="en", max_length=16)
    status: str = Field(default="pending", max_length=32)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    sent_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformSupportContact(SQLModel, table=True):
    """Named platform support WhatsApp contact (e.g. Yoel, Ralf) for staff Need help?."""

    __tablename__ = "platform_support_contact"

    id: int | None = Field(default=None, primary_key=True)
    display_name: str = Field(max_length=80)
    whatsapp: str = Field(max_length=32)
    sort_order: int = Field(default=0)
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TenantMcpKey(TenantMixin, table=True):
    """Tenant MCP integration key (#494). Raw secret shown once; only hash stored."""

    __tablename__ = "tenant_mcp_key"
    __table_args__ = (UniqueConstraint("token_hash", name="uq_tenant_mcp_key_token_hash"),)

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(default="MCP key", max_length=120)
    scope: str = Field(default="mcp:read", max_length=32)  # mcp:read | mcp:write_menu
    token_hash: str = Field(max_length=64, index=True)
    token_prefix: str = Field(max_length=16)
    created_by_user_id: int | None = Field(default=None, foreign_key="user.id")
    last_used_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    revoked_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class TenantMcpAudit(TenantMixin, table=True):
    """Append-only MCP tool call audit (#494). No secrets in args_summary."""

    __tablename__ = "tenant_mcp_audit"

    id: int | None = Field(default=None, primary_key=True)
    key_id: int | None = Field(default=None, foreign_key="tenant_mcp_key.id", index=True)
    tool_name: str = Field(default="", max_length=64)
    args_summary: str = Field(default="", max_length=500)
    client_ip: str | None = Field(default=None, max_length=64)
    success: bool = Field(default=True)
    error_message: str | None = Field(default=None, max_length=300)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class TenantMcpKeyCreate(SQLModel):
    """Create an MCP key; raw secret returned once."""

    name: str = Field(default="MCP key", min_length=1, max_length=120)
    scope: str = Field(default="mcp:read", max_length=32)


class TenantMcpKeyRotate(SQLModel):
    """Optional body when rotating (new name kept if omitted)."""

    name: str | None = Field(default=None, max_length=120)
