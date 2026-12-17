from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_SETTINGS_FILE = Path(__file__).resolve()
# Host layout: repo/back/app/settings.py → parents[2] is repo root (config.env).
# Docker layout: /app/app/settings.py with ./config.env mounted at /app/config.env → parents[1].
_PROJECT_ROOT = _SETTINGS_FILE.parents[2]
_ENV_ROOT_CANDIDATES = (_SETTINGS_FILE.parents[2], _SETTINGS_FILE.parents[1])

# Only use absolute paths so loading works regardless of CWD (e.g. uvicorn reload subprocess).
# Include only paths that are readable files (Docker Desktop file mounts can race exists() vs open).
_ENV_FILE_PATHS: list[Path] = []
for _root in _ENV_ROOT_CANDIDATES:
    for _name in ("config.env", ".env"):
        _p = _root / _name
        if _p in _ENV_FILE_PATHS:
            continue
        try:
            if not _p.is_file():
                continue
            with _p.open("r", encoding="utf-8"):
                pass
        except OSError:
            continue
        _ENV_FILE_PATHS.append(_p)

# Documented placeholders in config.env.example / Settings defaults (JWT + Fernet seed).
_PLACEHOLDER_SECRET_PREFIX = "CHANGE_THIS"


def _is_placeholder_secret(value: str) -> bool:
    """True when value still uses the documented CHANGE_THIS… placeholder prefix."""
    return (value or "").strip().upper().startswith(_PLACEHOLDER_SECRET_PREFIX)


class Settings(BaseSettings):
    """
    App configuration.

    This project uses `config.env` (non-dot env file) because some environments
    block creating `.env*` files. If you do have a `.env`, it will also be read.
    """

    model_config = SettingsConfigDict(
        env_file=_ENV_FILE_PATHS if _ENV_FILE_PATHS else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_host: str = Field(default="localhost", validation_alias="DB_HOST")
    db_port: int = Field(default=5432, validation_alias="DB_PORT")
    db_user: str = Field(default="pos", validation_alias="DB_USER")
    db_password: str = Field(default="pos", validation_alias="DB_PASSWORD")
    db_name: str = Field(default="pos", validation_alias="DB_NAME")
    # SQLAlchemy QueuePool (explicit; do not rely on 5+10 defaults). See docs/0107-*.
    db_pool_size: int = Field(default=10, validation_alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=20, validation_alias="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, validation_alias="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(default=1800, validation_alias="DB_POOL_RECYCLE")

    secret_key: str = Field(
        default="CHANGE_THIS_IN_PRODUCTION", validation_alias="SECRET_KEY"
    )
    algorithm: str = Field(default="HS256", validation_alias="ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30, validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )

    # Refresh token settings (separate secret for security)
    refresh_secret_key: str = Field(
        default="CHANGE_THIS_REFRESH_SECRET_IN_PRODUCTION",
        validation_alias="REFRESH_SECRET_KEY",
    )
    refresh_token_expire_days: int = Field(
        default=7, validation_alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )

    stripe_secret_key: str = Field(default="", validation_alias="STRIPE_SECRET_KEY")
    stripe_publishable_key: str = Field(
        default="", validation_alias="STRIPE_PUBLISHABLE_KEY"
    )
    stripe_currency: str = Field(default="eur", validation_alias="STRIPE_CURRENCY")
    stripe_webhook_secret: str = Field(
        default="",
        validation_alias="STRIPE_WEBHOOK_SECRET",
        description="Platform fallback signing secret for guest Stripe payment webhooks (not SaaS billing)",
    )

    # Platform SaaS paywall (restaurant signup monetization — not guest order Stripe keys)
    saas_paywall_enabled: bool = Field(
        default=False,
        validation_alias="SAAS_PAYWALL_ENABLED",
        description="When true, new tenants must start a trial or paid plan before staff app access",
    )
    saas_trial_days: int = Field(default=14, validation_alias="SAAS_TRIAL_DAYS")
    saas_plan_price_cents: int = Field(
        default=4900,
        validation_alias="SAAS_PLAN_PRICE_CENTS",
        description="Displayed monthly plan price in cents (e.g. 4900 = €49)",
    )
    saas_plan_currency: str = Field(default="eur", validation_alias="SAAS_PLAN_CURRENCY")
    saas_stripe_price_id: str = Field(
        default="",
        validation_alias="SAAS_STRIPE_PRICE_ID",
        description="Stripe Price ID for platform subscription Checkout (optional; trial works without it)",
    )
    saas_stripe_webhook_secret: str = Field(
        default="",
        validation_alias="SAAS_STRIPE_WEBHOOK_SECRET",
        description="Stripe webhook signing secret for platform SaaS subscription events (whsec_...)",
    )

    # Revolut Merchant API (optional global fallback; tenants can set per-tenant key)
    revolut_merchant_secret: str = Field(
        default="", validation_alias="REVOLUT_MERCHANT_SECRET"
    )
    revolut_webhook_secret: str = Field(
        default="",
        validation_alias="REVOLUT_WEBHOOK_SECRET",
        description="Platform fallback signing secret for guest Revolut payment webhooks",
    )

    # CORS configuration (comma-separated exact origins; no * in production — see validator)
    cors_origins: str = Field(
        default=(
            "http://localhost:4202,http://127.0.0.1:4202,"
            "http://localhost:4200,http://127.0.0.1:4200"
        ),
        validation_alias="CORS_ORIGINS",
        description=(
            "Comma-separated front-end origins (protocol + host + port). "
            "Production rejects '*' (credentialed CORS must use an explicit allowlist)."
        ),
    )
    
    # Email configuration (primary SMTP; ops default is domain mailbox / km0digital).
    smtp_host: str = Field(default="smtp.gmail.com", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_user: str = Field(default="", validation_alias="SMTP_USER")
    smtp_password: str = Field(default="", validation_alias="SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=True, validation_alias="SMTP_USE_TLS")
    email_from: str = Field(
        default="noreply@satisfecho.de",
        validation_alias="EMAIL_FROM",
        description="From address when tenant has none; use a domain you control (not example.com).",
    )
    email_from_name: str = Field(default="POS2 System", validation_alias="EMAIL_FROM_NAME")
    # Optional second SMTP host used only when primary global send/connect fails.
    # Ops example: Gmail App Password as fallback when km0digital primary fails.
    smtp_fallback_host: str = Field(default="", validation_alias="SMTP_FALLBACK_HOST")
    smtp_fallback_port: int = Field(default=587, validation_alias="SMTP_FALLBACK_PORT")
    smtp_fallback_user: str = Field(default="", validation_alias="SMTP_FALLBACK_USER")
    smtp_fallback_password: str = Field(default="", validation_alias="SMTP_FALLBACK_PASSWORD")
    smtp_fallback_use_tls: bool = Field(default=True, validation_alias="SMTP_FALLBACK_USE_TLS")
    email_fallback_from: str = Field(
        default="",
        validation_alias="EMAIL_FALLBACK_FROM",
        description="From address when sending via SMTP fallback; defaults to SMTP_FALLBACK_USER.",
    )

    # WhatsApp (Twilio) – optional; when set, reminders can be sent via WhatsApp when customer_phone is present
    twilio_account_sid: str = Field(default="", validation_alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str = Field(default="", validation_alias="TWILIO_AUTH_TOKEN")
    twilio_whatsapp_from: str = Field(
        default="",
        validation_alias="TWILIO_WHATSAPP_FROM",
        description="E.g. +14155238886 (Twilio sandbox) or your WhatsApp Business number",
    )
    twilio_whatsapp_content_sid: str = Field(
        default="",
        validation_alias="TWILIO_WHATSAPP_CONTENT_SID",
        description="Optional Twilio ContentSid (HX…) for Meta-approved reservation reminder templates",
    )
    twilio_sms_from: str = Field(
        default="",
        validation_alias="TWILIO_SMS_FROM",
        description="E.164 SMS sender for marketing win-back (#592), e.g. +14155552671; distinct from TWILIO_WHATSAPP_FROM",
    )
    default_phone_country: str = Field(
        default="ES",
        validation_alias="DEFAULT_PHONE_COUNTRY",
        description="ISO 3166-1 alpha-2 country code for normalizing phone numbers without + prefix",
    )
    # Base URL of the public frontend (for links in emails, e.g. reservation view/change/cancel).
    # When set, reservation reminder emails include a link to /reservation?token=...
    public_app_base_url: str = Field(
        default="",
        validation_alias="PUBLIC_APP_BASE_URL",
        description="e.g. https://satisfecho.de or http://127.0.0.1:4202 — required for password-reset and reservation email links; if empty, POST /password-reset/request returns 503",
    )

    # Product-wide legal URLs when a tenant has not set its own (landing, auth pages).
    public_terms_of_service_url: str = Field(
        default="",
        validation_alias="PUBLIC_TERMS_OF_SERVICE_URL",
        description="https://… terms of service; optional. If empty, /public/legal-urls falls back to PUBLIC_APP_BASE_URL + /terms when base is set.",
    )
    public_privacy_policy_url: str = Field(
        default="",
        validation_alias="PUBLIC_PRIVACY_POLICY_URL",
        description="https://… privacy policy; optional. If empty, legal-urls falls back to PUBLIC_APP_BASE_URL + /privacy when base is set.",
    )

    # Password reset links in email point to {PUBLIC_APP_BASE_URL}/reset-password?token=...
    password_reset_token_expire_minutes: int = Field(
        default=60,
        validation_alias="PASSWORD_RESET_TOKEN_EXPIRE_MINUTES",
    )

    # Owner (restaurant) signup 6-digit email verification (#442)
    owner_signup_verification_expire_minutes: int = Field(
        default=30,
        validation_alias="OWNER_SIGNUP_VERIFICATION_EXPIRE_MINUTES",
    )
    # Non-production only: force a known 6-digit code for local/smoke tests (ignored when PRODUCTION=true)
    owner_signup_fixed_code: str = Field(
        default="",
        validation_alias="OWNER_SIGNUP_FIXED_CODE",
    )
    # Same mailbox as /platform login seed (ensure_platform_operator); used for signup notify
    platform_operator_email: str = Field(
        default="",
        validation_alias="PLATFORM_OPERATOR_EMAIL",
    )

    # Meta (Facebook / Instagram marketing OAuth + Graph API)
    meta_app_id: str = Field(default="", validation_alias="META_APP_ID")
    meta_app_secret: str = Field(default="", validation_alias="META_APP_SECRET")
    meta_graph_version: str = Field(default="v21.0", validation_alias="META_GRAPH_VERSION")
    meta_oauth_redirect_uri: str = Field(
        default="",
        validation_alias="META_OAUTH_REDIRECT_URI",
        description="Optional full OAuth redirect URL; if empty, derived from PUBLIC_APP_BASE_URL + ROOT_PATH.",
    )

    # Optional vision API for menu photo → product bulk import (Products page)
    product_vision_api_key: str = Field(default="", validation_alias="PRODUCT_VISION_API_KEY")
    product_vision_api_url: str = Field(
        default="https://api.openai.com/v1/chat/completions",
        validation_alias="PRODUCT_VISION_API_URL",
    )
    product_vision_model: str = Field(default="gpt-4o-mini", validation_alias="PRODUCT_VISION_MODEL")

    # LiveKit Agents for guest reservations (voice + chat). Off until URL/key/secret
    # and pilot tenant allowlist are set. See docs/0093-livekit-reservation-agents.md.
    livekit_url: str = Field(
        default="",
        validation_alias="LIVEKIT_URL",
        description="wss://… LiveKit server URL (Cloud or self-hosted)",
    )
    livekit_api_key: str = Field(default="", validation_alias="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field(default="", validation_alias="LIVEKIT_API_SECRET")
    livekit_reservation_agent_tenant_ids: str = Field(
        default="",
        validation_alias="LIVEKIT_RESERVATION_AGENT_TENANT_IDS",
        description="Comma-separated pilot tenant ids; empty = public session mint disabled",
    )
    livekit_reservation_agent_token_ttl_seconds: int = Field(
        default=3600,
        validation_alias="LIVEKIT_RESERVATION_AGENT_TOKEN_TTL_SECONDS",
        description="Guest LiveKit access token lifetime for reservation agent rooms",
    )

    # Production mode (enables secure cookies, stricter CORS, etc.)
    is_production: bool = Field(default=False, validation_alias="PRODUCTION")

    # Opt-in to mount Swagger/ReDoc/OpenAPI when PRODUCTION=true (default: off in prod).
    # Dev/local keeps docs available without setting this.
    enable_api_docs: bool = Field(default=False, validation_alias="ENABLE_API_DOCS")

    # When behind a reverse proxy that mounts the API at a subpath (e.g. /api), set this so
    # OpenAPI docs and spec URLs are correct (e.g. /api/docs, /api/openapi.json).
    root_path: str = Field(default="", validation_alias="ROOT_PATH")

    # Rate limiting (see ROADMAP.md / satisfecho/pos ROADMAP)
    rate_limit_enabled: bool = Field(default=True, validation_alias="RATE_LIMIT_ENABLED")
    rate_limit_redis_url: str = Field(
        default="", validation_alias="RATE_LIMIT_REDIS_URL"
    )  # Empty = use REDIS_URL
    rate_limit_global_per_minute: int = Field(
        default=100, validation_alias="RATE_LIMIT_GLOBAL_PER_MINUTE"
    )
    rate_limit_login_per_15min: int = Field(
        default=5, validation_alias="RATE_LIMIT_LOGIN_PER_15MIN"
    )
    # Self-hosted login CAPTCHA after N failed attempts (#452); additive to rate limits
    login_captcha_enabled: bool = Field(default=True, validation_alias="LOGIN_CAPTCHA_ENABLED")
    login_captcha_after_failures: int = Field(
        default=3,
        validation_alias="LOGIN_CAPTCHA_AFTER_FAILURES",
        description="Failed POST /token attempts per IP before CAPTCHA is required",
    )
    login_captcha_ttl_seconds: int = Field(
        default=300,
        validation_alias="LOGIN_CAPTCHA_TTL_SECONDS",
        description="Challenge lifetime in seconds",
    )
    login_captcha_fixed_code: str = Field(
        default="",
        validation_alias="LOGIN_CAPTCHA_FIXED_CODE",
        description="Non-production only: fixed CAPTCHA answer for smoke/pytest",
    )
    rate_limit_register_per_hour: int = Field(
        default=3, validation_alias="RATE_LIMIT_REGISTER_PER_HOUR"
    )
    rate_limit_payment_per_minute: int = Field(
        default=10, validation_alias="RATE_LIMIT_PAYMENT_PER_MINUTE"
    )
    rate_limit_public_menu_per_minute: int = Field(
        default=30, validation_alias="RATE_LIMIT_PUBLIC_MENU_PER_MINUTE"
    )
    rate_limit_upload_per_hour: int = Field(
        default=10, validation_alias="RATE_LIMIT_UPLOAD_PER_HOUR"
    )
    rate_limit_admin_per_minute: int = Field(
        default=30, validation_alias="RATE_LIMIT_ADMIN_PER_MINUTE"
    )
    rate_limit_payment_per_order_per_hour: int = Field(
        default=3, validation_alias="RATE_LIMIT_PAYMENT_PER_ORDER_PER_HOUR"
    )
    rate_limit_reservation_delay_per_hour: int = Field(
        default=8,
        validation_alias="RATE_LIMIT_RESERVATION_DELAY_PER_HOUR",
        description="Max delay-notice submissions per IP per reservation per hour (public token flow)",
    )
    rate_limit_guest_feedback_per_hour: int = Field(
        default=15,
        validation_alias="RATE_LIMIT_GUEST_FEEDBACK_PER_HOUR",
        description="Max guest feedback submissions per IP per hour (public form)",
    )
    rate_limit_loyalty_join_per_hour: int = Field(
        default=20,
        validation_alias="RATE_LIMIT_LOYALTY_JOIN_PER_HOUR",
        description="Max loyalty join submissions per IP per hour (public form)",
    )
    rate_limit_waiting_list_per_hour: int = Field(
        default=10,
        validation_alias="RATE_LIMIT_WAITING_LIST_PER_HOUR",
        description="Max waiting-list submissions per IP per hour (public form)",
    )
    rate_limit_careers_per_hour: int = Field(
        default=10,
        validation_alias="RATE_LIMIT_CAREERS_PER_HOUR",
        description="Max careers application submissions per IP per hour (public form)",
    )
    rate_limit_careers_code_per_hour: int = Field(
        default=5,
        validation_alias="RATE_LIMIT_CAREERS_CODE_PER_HOUR",
        description="Max careers verification code requests per IP per hour",
    )
    # Optional dedicated Fernet key for careers PII/CV (#447); else derived from SECRET_KEY
    careers_encryption_key: str = Field(
        default="",
        validation_alias="CAREERS_ENCRYPTION_KEY",
        description="Optional url-safe Fernet key (or any secret) for careers at-rest encryption",
    )
    # Careers public apply: 6-digit email confirmation before storing application (#448)
    careers_verification_expire_minutes: int = Field(
        default=30,
        validation_alias="CAREERS_VERIFICATION_EXPIRE_MINUTES",
    )
    careers_submit_token_expire_minutes: int = Field(
        default=15,
        validation_alias="CAREERS_SUBMIT_TOKEN_EXPIRE_MINUTES",
    )
    # Non-production only: force a known 6-digit code for local/smoke tests
    careers_fixed_code: str = Field(
        default="",
        validation_alias="CAREERS_FIXED_CODE",
    )
    rate_limit_password_reset_per_hour: int = Field(
        default=5,
        validation_alias="RATE_LIMIT_PASSWORD_RESET_PER_HOUR",
        description="Max password-reset email requests per IP per hour",
    )
    # WebAuthn / passkeys (#517)
    webauthn_enabled: bool = Field(default=True, validation_alias="WEBAUTHN_ENABLED")
    webauthn_rp_id: str = Field(
        default="",
        validation_alias="WEBAUTHN_RP_ID",
        description="Fixed RP ID (e.g. satisfecho.de). Empty = derive from request Origin host.",
    )
    webauthn_rp_name: str = Field(
        default="Satisfecho",
        validation_alias="WEBAUTHN_RP_NAME",
    )
    webauthn_origins: str = Field(
        default="",
        validation_alias="WEBAUTHN_ORIGINS",
        description="Comma-separated allowed Origins. Empty = reuse CORS_ORIGINS.",
    )
    webauthn_challenge_ttl_seconds: int = Field(
        default=300,
        validation_alias="WEBAUTHN_CHALLENGE_TTL_SECONDS",
    )
    rate_limit_webauthn_per_15min: int = Field(
        default=20,
        validation_alias="RATE_LIMIT_WEBAUTHN_PER_15MIN",
        description="Max WebAuthn ceremony requests per IP per 15 minutes",
    )
    # Tenant MCP (#494) — dedicated buckets (Redis counters + SlowAPI on /mcp)
    mcp_platform_enabled: bool = Field(
        default=True,
        validation_alias="MCP_PLATFORM_ENABLED",
        description="Platform kill switch for tenant MCP endpoint",
    )
    rate_limit_mcp_per_key_per_minute: int = Field(
        default=60, validation_alias="RATE_LIMIT_MCP_PER_KEY_PER_MINUTE"
    )
    rate_limit_mcp_per_key_per_hour: int = Field(
        default=1000, validation_alias="RATE_LIMIT_MCP_PER_KEY_PER_HOUR"
    )
    rate_limit_mcp_per_tenant_per_minute: int = Field(
        default=120, validation_alias="RATE_LIMIT_MCP_PER_TENANT_PER_MINUTE"
    )
    rate_limit_mcp_heavy_per_minute: int = Field(
        default=10, validation_alias="RATE_LIMIT_MCP_HEAVY_PER_MINUTE"
    )
    rate_limit_mcp_write_per_minute: int = Field(
        default=20, validation_alias="RATE_LIMIT_MCP_WRITE_PER_MINUTE"
    )

    # Club loyalty wallet (optional; see docs/0066-club-loyalty.md — PassKit / Google Wallet)
    loyalty_apple_pass_type_id: str = Field(
        default="", validation_alias="LOYALTY_APPLE_PASS_TYPE_ID"
    )
    loyalty_apple_team_id: str = Field(default="", validation_alias="LOYALTY_APPLE_TEAM_ID")
    loyalty_apple_pass_cert_path: str = Field(
        default="", validation_alias="LOYALTY_APPLE_PASS_CERT_PATH"
    )
    loyalty_apple_pass_key_path: str = Field(
        default="", validation_alias="LOYALTY_APPLE_PASS_KEY_PATH"
    )
    loyalty_apple_wwdr_cert_path: str = Field(
        default="", validation_alias="LOYALTY_APPLE_WWDR_CERT_PATH"
    )
    loyalty_google_issuer_id: str = Field(
        default="", validation_alias="LOYALTY_GOOGLE_ISSUER_ID"
    )
    loyalty_google_service_account_json: str = Field(
        default="",
        validation_alias="LOYALTY_GOOGLE_SERVICE_ACCOUNT_JSON",
        description="Path to Google service-account JSON (never commit real keys)",
    )
    # Optional APNs .p8 for PassKit push-update (HTTP/2). When empty, Apple pass still
    # downloads/updates via web service; devices only learn of changes after a push or re-open.
    loyalty_apple_apns_key_path: str = Field(
        default="", validation_alias="LOYALTY_APPLE_APNS_KEY_PATH"
    )
    loyalty_apple_apns_key_id: str = Field(
        default="", validation_alias="LOYALTY_APPLE_APNS_KEY_ID"
    )
    # Override PassKit webServiceURL base (must be https in production). Empty → derived from
    # PUBLIC_APP_BASE_URL + ROOT_PATH + /public/passkit
    loyalty_apple_web_service_base_url: str = Field(
        default="", validation_alias="LOYALTY_APPLE_WEB_SERVICE_BASE_URL"
    )

    # VeriFactu / fiscal middleware (see docs/0065 + docs/0074)
    fiscal_middleware_provider: str = Field(
        default="generic",
        validation_alias="FISCAL_MIDDLEWARE_PROVIDER",
        description="mock | generic | fiskaly_sign_es (chosen primary: Fiskaly SIGN ES)",
    )
    fiscal_middleware_base_url: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_BASE_URL",
        description="Optional middleware base URL override; empty uses Fiskaly defaults when provider=fiskaly_sign_es",
    )
    fiscal_middleware_api_key: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_API_KEY",
        description="Legacy shared API key (fallback if TEST/LIVE-specific unset)",
    )
    fiscal_middleware_api_secret: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_API_SECRET",
        description="Legacy shared API secret (fallback if TEST/LIVE-specific unset)",
    )
    fiscal_middleware_test_api_key: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_TEST_API_KEY",
        description="Fiskaly SIGN ES sandbox/TEST API key (never commit real values)",
    )
    fiscal_middleware_test_api_secret: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_TEST_API_SECRET",
        description="Fiskaly SIGN ES sandbox/TEST API secret (never commit real values)",
    )
    fiscal_middleware_live_api_key: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_LIVE_API_KEY",
        description="Fiskaly SIGN ES production/LIVE API key (never commit real values)",
    )
    fiscal_middleware_live_api_secret: str = Field(
        default="",
        validation_alias="FISCAL_MIDDLEWARE_LIVE_API_SECRET",
        description="Fiskaly SIGN ES production/LIVE API secret (never commit real values)",
    )
    fiscal_fiskaly_client_id: str = Field(
        default="",
        validation_alias="FISCAL_FISKALY_CLIENT_ID",
        description="Legacy default SIGN ES client UUID (fallback if TEST/LIVE-specific unset)",
    )
    fiscal_fiskaly_test_client_id: str = Field(
        default="",
        validation_alias="FISCAL_FISKALY_TEST_CLIENT_ID",
        description="Default Fiskaly SIGN ES client UUID for TEST/sandbox",
    )
    fiscal_fiskaly_live_client_id: str = Field(
        default="",
        validation_alias="FISCAL_FISKALY_LIVE_CLIENT_ID",
        description="Default Fiskaly SIGN ES client UUID for LIVE",
    )
    fiscal_live_unlock: bool = Field(
        default=False,
        validation_alias="FISCAL_LIVE_UNLOCK",
        description="When true and provider credentials ready, tenants may select fiscal_mode=live",
    )

    # German TSE / KassenSichV (see docs/0072 + docs/0074)
    tse_provider: str = Field(
        default="generic",
        validation_alias="TSE_PROVIDER",
        description="mock | generic | fiskaly_sign_de (chosen primary: Fiskaly SIGN DE)",
    )
    tse_provider_base_url: str = Field(
        default="",
        validation_alias="TSE_PROVIDER_BASE_URL",
        description="Optional cloud TSE base URL override; empty uses Fiskaly defaults when provider=fiskaly_sign_de",
    )
    tse_provider_api_key: str = Field(
        default="",
        validation_alias="TSE_PROVIDER_API_KEY",
        description="API key for cloud TSE provider (never commit real values)",
    )
    tse_provider_api_secret: str = Field(
        default="",
        validation_alias="TSE_PROVIDER_API_SECRET",
        description="API secret for Fiskaly SIGN DE auth (never commit real values)",
    )
    tse_fiskaly_tss_id: str = Field(
        default="",
        validation_alias="TSE_FISKALY_TSS_ID",
        description="Fiskaly SIGN DE TSS UUID (platform or shared TSS for MVP)",
    )
    tse_live_unlock: bool = Field(
        default=False,
        validation_alias="TSE_LIVE_UNLOCK",
        description="When true and provider credentials ready, tenants may select tse_mode=live",
    )

    @model_validator(mode="after")
    def _reject_placeholder_secrets_in_production(self) -> "Settings":
        """Refuse to boot in production with world-known JWT/crypto placeholder secrets (#423)."""
        if not self.is_production:
            return self
        bad: list[str] = []
        if _is_placeholder_secret(self.secret_key):
            bad.append("SECRET_KEY")
        if _is_placeholder_secret(self.refresh_secret_key):
            bad.append("REFRESH_SECRET_KEY")
        if bad:
            raise ValueError(
                "Production refuses placeholder secrets: "
                + ", ".join(bad)
                + ". Set strong random values (see config.env.example; "
                "deploy-amvara9.sh generates them on virgin deploy)."
            )
        return self

    @model_validator(mode="after")
    def _reject_wildcard_cors_in_production(self) -> "Settings":
        """Refuse CORS_ORIGINS=* in production (#421).

        With allow_credentials=True, a wildcard makes Starlette reflect any request
        Origin. Public menus behind the same HAProxy host are same-origin and do not
        need '*'. Dev/local may still use '*' (e.g. run.sh LAN testing).
        """
        if not self.is_production:
            return self
        parts = [p.strip() for p in (self.cors_origins or "").split(",") if p.strip()]
        if not parts:
            raise ValueError(
                "Production requires CORS_ORIGINS to list at least one exact front-end "
                "origin (e.g. https://satisfecho.de). See docs/0004-deployment.md."
            )
        if "*" in parts:
            raise ValueError(
                "Production refuses CORS_ORIGINS containing '*'. Set an explicit "
                "allowlist of front-end origin(s) (protocol + host + port), e.g. "
                "https://satisfecho.de. Same-origin public menus do not need a wildcard. "
                "See docs/0004-deployment.md."
            )
        return self

    @model_validator(mode="after")
    def _relax_rate_limits_in_dev(self) -> "Settings":
        """Use higher rate limits when not in production so DEV is less restrictive."""
        if not self.is_production:
            self.rate_limit_global_per_minute = 2000
            self.rate_limit_login_per_15min = 100
            self.rate_limit_register_per_hour = 100
            self.rate_limit_payment_per_minute = 200
            self.rate_limit_public_menu_per_minute = 500
            self.rate_limit_upload_per_hour = 500
            self.rate_limit_admin_per_minute = 500
            self.rate_limit_payment_per_order_per_hour = 100
            self.rate_limit_reservation_delay_per_hour = 200
            self.rate_limit_guest_feedback_per_hour = 200
            self.rate_limit_loyalty_join_per_hour = 200
            self.rate_limit_waiting_list_per_hour = 200
            self.rate_limit_careers_per_hour = 200
            self.rate_limit_careers_code_per_hour = 100
            self.rate_limit_password_reset_per_hour = 100
            self.rate_limit_webauthn_per_15min = 200
        return self

    @property
    def api_docs_enabled(self) -> bool:
        """Public /docs, /redoc, /openapi.json — on in dev; off in production unless ENABLE_API_DOCS."""
        if self.enable_api_docs:
            return True
        return not self.is_production

    @property
    def database_url(self) -> str:
        # SQLModel uses SQLAlchemy under the hood; this uses the psycopg driver (v3).
        # If you prefer psycopg2, change to: postgresql://user:pass@host:port/db
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()
