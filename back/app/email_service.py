"""
Email service for sending transactional emails.
Supports SMTP (Gmail, Proton Mail, etc.) and can be extended for API-based services.
Uses per-tenant SMTP config when set; else global config.env primary SMTP.
When global primary fails and SMTP_FALLBACK_* is set, retries on the fallback host.
"""

import html
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import TYPE_CHECKING, Any, Optional

import aiosmtplib

from .messages import get_message, reservation_transactional_lang
from .reservation_email_template import (
    normalize_confirmation_html_fragment,
    render_confirmation_email,
    render_post_visit_thank_you_email,
    render_reminder_email,
    wrap_html_email,
)
from .settings import settings

if TYPE_CHECKING:
    from .models import Tenant

logger = logging.getLogger(__name__)


def _effective_from_name(tenant: Optional["Tenant"] = None) -> str:
    """
    Effective From name for outbound mail.

    Prefer a saved tenant From name. If unset/blank, use Business Name (tenant.name).
    Fall back to global EMAIL_FROM_NAME when no tenant name is available.
    Does not overwrite a stored email_from_name; only resolves empty cases at send time.
    """
    if tenant is not None:
        saved = (tenant.email_from_name or "").strip()
        if saved:
            return saved
        business = (tenant.name or "").strip()
        if business:
            return business
    return settings.email_from_name


def _uses_tenant_smtp(tenant: Optional["Tenant"] = None) -> bool:
    return bool(tenant and tenant.smtp_user and tenant.smtp_password)


def _effective_smtp_config(tenant: Optional["Tenant"] = None) -> dict[str, Any]:
    """
    Build SMTP config: tenant values when tenant has credentials set, else global.
    From name always prefers tenant identity (saved From name, then Business Name).
    """
    use_tenant = _uses_tenant_smtp(tenant)
    return {
        "host": (tenant.smtp_host or settings.smtp_host) if use_tenant else settings.smtp_host,
        "port": (tenant.smtp_port if tenant and tenant.smtp_port is not None else settings.smtp_port)
        if use_tenant
        else settings.smtp_port,
        "use_tls": (tenant.smtp_use_tls if tenant and tenant.smtp_use_tls is not None else settings.smtp_use_tls)
        if use_tenant
        else settings.smtp_use_tls,
        "user": (tenant.smtp_user or settings.smtp_user) if use_tenant else settings.smtp_user,
        "password": (tenant.smtp_password or settings.smtp_password) if use_tenant else settings.smtp_password,
        "from_email": (tenant.email_from or settings.email_from) if use_tenant else settings.email_from,
        "from_name": _effective_from_name(tenant),
    }


def snapshot_smtp_config(tenant: Optional["Tenant"] = None) -> dict[str, Any]:
    """
    Plain-dict SMTP snapshot safe to use after Session commit/close (#549 / #490).

    Call while the Tenant ORM instance is still attached (or with tenant=None for
    global SMTP). Do not pass a Tenant that was expired then expunged.
    """
    return dict(_effective_smtp_config(tenant))


def _global_smtp_fallback_config(from_name: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Second global SMTP host from SMTP_FALLBACK_*; None when not fully configured."""
    host = (settings.smtp_fallback_host or "").strip()
    user = (settings.smtp_fallback_user or "").strip()
    password = settings.smtp_fallback_password or ""
    if not host or not user or not password:
        return None
    from_email = (settings.email_fallback_from or "").strip() or user
    return {
        "host": host,
        "port": settings.smtp_fallback_port,
        "use_tls": settings.smtp_fallback_use_tls,
        "user": user,
        "password": password,
        "from_email": from_email,
        "from_name": from_name if from_name is not None else settings.email_from_name,
    }


def _smtp_cfg_identity(cfg: dict[str, Any]) -> tuple[str, int, str]:
    host = str(cfg.get("host") or "").strip().lower()
    try:
        port = int(cfg.get("port") or 0)
    except (TypeError, ValueError):
        port = 0
    user = str(cfg.get("user") or "").strip().lower()
    return host, port, user


def _smtp_cfg_ready(cfg: Optional[dict[str, Any]]) -> bool:
    return bool(cfg and cfg.get("user") and cfg.get("password") and cfg.get("host"))


def platform_mail_fallback_chain(
    primary_cfg: dict[str, Any], *, from_name: Optional[str] = None
) -> list[dict[str, Any]]:
    """
    After platform SMTP fails: global primary (when different), then SMTP_FALLBACK_*.

    Tenant SMTP snapshots must not use this chain.
    """
    seen = {_smtp_cfg_identity(primary_cfg)}
    out: list[dict[str, Any]] = []
    global_cfg = _effective_smtp_config(None)
    if _smtp_cfg_ready(global_cfg):
        key = _smtp_cfg_identity(global_cfg)
        if key not in seen:
            seen.add(key)
            out.append(global_cfg)
    fb = _global_smtp_fallback_config(from_name=from_name)
    if fb is not None:
        key = _smtp_cfg_identity(fb)
        if key not in seen:
            out.append(fb)
    return out


async def _aiosmtp_send(message: MIMEMultipart | MIMEText, cfg: dict[str, Any]) -> None:
    """Send one message with aiosmtplib using port conventions (587 STARTTLS, 465 SSL)."""
    port = int(cfg["port"])
    kwargs: dict[str, Any] = {
        "hostname": cfg["host"],
        "port": port,
        "username": cfg["user"],
        "password": cfg["password"],
    }
    if port == 587:
        kwargs["start_tls"] = True
    elif port == 465:
        kwargs["use_tls"] = True
    else:
        kwargs["start_tls"] = bool(cfg.get("use_tls"))
    await aiosmtplib.send(message, **kwargs)


def smtp_credentials_configured(tenant: Optional["Tenant"] = None) -> bool:
    """True when tenant or global SMTP has user and password (email can be attempted)."""
    cfg = _effective_smtp_config(tenant)
    return bool(cfg.get("user") and cfg.get("password"))


def reminder_send_failure_message(
    attempted_email: bool,
    email_sent: bool,
    attempted_whatsapp: bool,
    whatsapp_sent: bool,
    tenant: Optional["Tenant"] = None,
) -> str:
    """
    User-facing explanation when no reminder channel succeeded (staff UI / HTTP detail).
    Does not include secrets or raw SMTP errors.
    """
    parts: list[str] = []
    if attempted_email and not email_sent:
        if not smtp_credentials_configured(tenant):
            parts.append(
                "Email is not configured: add SMTP credentials in Settings (Email) or server configuration."
            )
        else:
            parts.append(
                "Email could not be sent. Check SMTP settings, network connectivity, and server logs."
            )
    if attempted_whatsapp and not whatsapp_sent:
        parts.append(
            "WhatsApp reminder could not be sent. Check the phone number, Twilio settings, and server logs."
        )
    if not parts:
        return "Reminder could not be sent."
    return " ".join(parts)


async def send_email(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: Optional[str] = None,
    from_email: Optional[str] = None,
    from_name: Optional[str] = None,
    tenant: Optional["Tenant"] = None,
    smtp_cfg: Optional[dict[str, Any]] = None,
    cc_emails: Optional[list[str] | str] = None,
    platform_fallback: bool = False,
) -> bool:
    """
    Send an email via SMTP.
    Uses tenant SMTP config when tenant has smtp_user/smtp_password set; else global config.
    Pass smtp_cfg for platform-owned mail (feature digest) to bypass tenant SMTP.
    Pass platform_fallback=True so platform mail can retry global SMTP then SMTP_FALLBACK_*.

    Args:
        to_email: Recipient email address
        subject: Email subject
        html_content: HTML email body
        text_content: Plain text email body (optional)
        from_email: Sender email (overrides config when set)
        from_name: Sender name (overrides config when set)
        tenant: Optional tenant for per-restaurant SMTP (fallback to global when unset)
        smtp_cfg: Optional explicit SMTP dict (platform digest); wins over tenant/global
        cc_emails: Optional CC address or list of addresses
        platform_fallback: When True, retry global SMTP then SMTP_FALLBACK_* after smtp_cfg fails

    Returns:
        True if email sent successfully, False otherwise
    """
    use_tenant = _uses_tenant_smtp(tenant) if smtp_cfg is None else False
    cfg = smtp_cfg if smtp_cfg is not None else _effective_smtp_config(tenant)
    if not cfg["user"] or not cfg["password"]:
        logger.error("SMTP credentials not configured (tenant or global)")
        return False

    from_addr = from_email or cfg["from_email"]
    from_n = from_name or cfg["from_name"]
    to_norm = (to_email or "").strip().lower()
    cc_list: list[str] = []
    if isinstance(cc_emails, str):
        raw_cc = [cc_emails]
    else:
        raw_cc = list(cc_emails or [])
    seen_cc: set[str] = set()
    for addr in raw_cc:
        cleaned = (addr or "").strip()
        key = cleaned.lower()
        if not cleaned or "@" not in cleaned or key == to_norm or key in seen_cc:
            continue
        seen_cc.add(key)
        cc_list.append(cleaned)

    def _build_message(from_addr_eff: str, from_n_eff: str) -> MIMEMultipart:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{from_n_eff} <{from_addr_eff}>" if from_n_eff else from_addr_eff
        msg["To"] = to_email
        if cc_list:
            msg["Cc"] = ", ".join(cc_list)
        if text_content:
            msg.attach(MIMEText(text_content, "plain"))
        msg.attach(MIMEText(html_content, "html"))
        return msg

    try:
        await _aiosmtp_send(_build_message(from_addr, from_n), cfg)
        logger.info("Email sent successfully to %s via %s:%s", to_email, cfg["host"], cfg["port"])
        return True
    except Exception as e:
        logger.error("Failed to send email to %s via %s:%s: %s", to_email, cfg["host"], cfg["port"], e)
        fallbacks: list[dict[str, Any]] = []
        if platform_fallback:
            fallbacks = platform_mail_fallback_chain(cfg, from_name=from_n)
        elif smtp_cfg is None and not use_tenant:
            # Global primary only: retry on SMTP_FALLBACK_* (not tenant SMTP).
            fb = _global_smtp_fallback_config(from_name=from_n)
            if fb:
                fallbacks = [fb]
        if not fallbacks:
            return False
        for fb in fallbacks:
            fb_from = from_email or fb["from_email"]
            try:
                await _aiosmtp_send(_build_message(fb_from, from_n), fb)
                logger.info(
                    "Email sent successfully to %s via fallback %s:%s",
                    to_email,
                    fb["host"],
                    fb["port"],
                )
                return True
            except Exception as e2:
                logger.error(
                    "Fallback SMTP also failed for %s via %s:%s: %s",
                    to_email,
                    fb["host"],
                    fb["port"],
                    e2,
                )
        return False


async def send_verification_email(
    to_email: str,
    verification_token: str,
    verification_url: str,
    tenant: Optional["Tenant"] = None,
) -> bool:
    """Send email verification email. Uses tenant or global SMTP."""
    subject = "Verify your email address"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .button {{ display: inline-block; padding: 12px 24px; background-color: #007bff; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
            .code {{ font-size: 24px; font-weight: bold; letter-spacing: 4px; text-align: center; padding: 20px; background-color: #f5f5f5; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Verify your email address</h1>
            <p>Thank you for registering with POS2 System. Please verify your email address by clicking the button below:</p>
            <p style="text-align: center;">
                <a href="{verification_url}" class="button">Verify Email</a>
            </p>
            <p>Or copy and paste this link into your browser:</p>
            <p style="word-break: break-all; color: #666;">{verification_url}</p>
            <p>If you didn't create an account, you can safely ignore this email.</p>
            <hr>
            <p style="color: #666; font-size: 12px;">This is an automated message, please do not reply.</p>
        </div>
    </body>
    </html>
    """

    text_content = f"""
    Verify your email address

    Thank you for registering with POS2 System. Please verify your email address by visiting:

    {verification_url}

    If you didn't create an account, you can safely ignore this email.
    """

    return await send_email(to_email, subject, html_content, text_content, tenant=tenant)


async def send_password_reset_email(
    to_email: str,
    reset_url: str,
    tenant: Optional["Tenant"] = None,
    lang: str = "en",
) -> bool:
    """
    Send password reset link. Uses tenant SMTP when configured; else global.

    `lang` should match the language the user had when requesting reset (same source as
    `get_message` for the API), so the email matches the on-screen confirmation.
    """
    subject = get_message("email_password_reset_subject", lang)
    heading = get_message("email_password_reset_heading", lang)
    intro = get_message("email_password_reset_intro", lang)
    button = get_message("email_password_reset_button", lang)
    copy_link = get_message("email_password_reset_copy_link", lang)
    disclaimer = get_message("email_password_reset_disclaimer", lang)
    automated = get_message("email_password_reset_automated_footer", lang)
    safe_url = html.escape(reset_url, quote=True)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .button {{ display: inline-block; padding: 12px 24px; background-color: #007bff; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(intro)}</p>
            <p style="text-align: center;">
                <a href="{safe_url}" class="button">{html.escape(button)}</a>
            </p>
            <p>{html.escape(copy_link)}</p>
            <p style="word-break: break-all; color: #666;">{safe_url}</p>
            <p>{html.escape(disclaimer)}</p>
            <hr>
            <p style="color: #666; font-size: 12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{intro}

{reset_url}

{disclaimer}
"""
    return await send_email(to_email, subject, html_content, text_content, tenant=tenant)


async def send_customer_verification_email(
    to_email: str,
    verify_url: str,
    lang: str = "en",
) -> bool:
    """Send end-user customer email verification link (global SMTP)."""
    subject = get_message("email_customer_verify_subject", lang)
    heading = get_message("email_customer_verify_heading", lang)
    intro = get_message("email_customer_verify_intro", lang)
    button = get_message("email_customer_verify_button", lang)
    copy_link = get_message("email_customer_verify_copy_link", lang)
    disclaimer = get_message("email_customer_verify_disclaimer", lang)
    automated = get_message("email_customer_verify_automated_footer", lang)
    safe_url = html.escape(verify_url, quote=True)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .button {{ display: inline-block; padding: 12px 24px; background-color: #007bff; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(intro)}</p>
            <p style="text-align: center;">
                <a href="{safe_url}" class="button">{html.escape(button)}</a>
            </p>
            <p>{html.escape(copy_link)}</p>
            <p style="word-break: break-all; color: #666;">{safe_url}</p>
            <p>{html.escape(disclaimer)}</p>
            <hr>
            <p style="color: #666; font-size: 12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{intro}

{verify_url}

{disclaimer}
"""
    return await send_email(to_email, subject, html_content, text_content)


async def send_careers_verification_email(
    to_email: str,
    code: str,
    *,
    tenant: Optional["Tenant"] = None,
    lang: str = "en",
) -> bool:
    """Send careers apply 6-digit confirmation code (tenant SMTP when configured)."""
    subject = get_message("email_careers_verify_subject", lang)
    heading = get_message("email_careers_verify_heading", lang)
    venue = (tenant.name if tenant else "") or "Restaurant"
    intro = get_message("email_careers_verify_intro", lang, restaurant_name=venue)
    code_label = get_message("email_careers_verify_code_label", lang)
    disclaimer = get_message("email_careers_verify_disclaimer", lang)
    automated = get_message("email_careers_verify_automated_footer", lang)
    safe_code = html.escape(code)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .code {{ font-size: 32px; letter-spacing: 0.35em; font-weight: bold; text-align: center; margin: 24px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(intro)}</p>
            <p>{html.escape(code_label)}</p>
            <p class="code">{safe_code}</p>
            <p>{html.escape(disclaimer)}</p>
            <hr>
            <p style="color: #666; font-size: 12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{intro}

{code_label}: {code}

{disclaimer}
"""
    return await send_email(to_email, subject, html_content, text_content, tenant=tenant)


async def send_owner_signup_verification_email(
    to_email: str,
    code: str,
    lang: str = "en",
) -> bool:
    """Send restaurant owner signup 6-digit verification code (global SMTP)."""
    subject = get_message("email_owner_signup_verify_subject", lang)
    heading = get_message("email_owner_signup_verify_heading", lang)
    intro = get_message("email_owner_signup_verify_intro", lang)
    code_label = get_message("email_owner_signup_verify_code_label", lang)
    digest_notice = get_message("email_owner_signup_verify_digest_notice", lang)
    disclaimer = get_message("email_owner_signup_verify_disclaimer", lang)
    automated = get_message("email_owner_signup_verify_automated_footer", lang)
    safe_code = html.escape(code)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .code {{ font-size: 32px; letter-spacing: 0.35em; font-weight: bold; text-align: center; margin: 24px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(intro)}</p>
            <p>{html.escape(code_label)}</p>
            <p class="code">{safe_code}</p>
            <p>{html.escape(digest_notice)}</p>
            <p>{html.escape(disclaimer)}</p>
            <hr>
            <p style="color: #666; font-size: 12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{intro}

{code_label}: {code}

{digest_notice}

{disclaimer}
"""
    return await send_email(to_email, subject, html_content, text_content)


async def send_platform_owner_signup_notify(
    to_email: str,
    *,
    owner_email: str,
    tenant_id: int | None,
    tenant_name: str,
    lang: str = "en",
) -> bool:
    """Notify platform operator that a restaurant owner completed email verification."""
    subject = get_message("email_platform_owner_signup_subject", lang)
    heading = get_message("email_platform_owner_signup_heading", lang)
    body = get_message(
        "email_platform_owner_signup_body",
        lang,
        owner_email=owner_email,
        tenant_id=tenant_id if tenant_id is not None else "-",
        tenant_name=tenant_name or "-",
    )
    automated = get_message("email_platform_owner_signup_automated_footer", lang)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body>
        <div style="max-width:600px;margin:0 auto;padding:20px;font-family:Arial,sans-serif;color:#333;">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(body)}</p>
            <hr>
            <p style="color:#666;font-size:12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{body}
"""
    return await send_email(to_email, subject, html_content, text_content)


async def send_inactive_tenant_warning_email(
    to_email: str,
    *,
    tenant_name: str,
    grace_days: int,
    lang: str = "en",
) -> bool:
    """Warn owner that inactive tenant data will be removed after grace_days."""
    subject = get_message("email_inactive_tenant_warning_subject", lang, tenant_name=tenant_name)
    heading = get_message("email_inactive_tenant_warning_heading", lang)
    body = get_message(
        "email_inactive_tenant_warning_body",
        lang,
        tenant_name=tenant_name,
        grace_days=grace_days,
    )
    automated = get_message("email_inactive_tenant_warning_automated_footer", lang)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body>
        <div style="max-width:600px;margin:0 auto;padding:20px;font-family:Arial,sans-serif;color:#333;">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(body)}</p>
            <hr>
            <p style="color:#666;font-size:12px;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"""{heading}

{body}
"""
    return await send_email(to_email, subject, html_content, text_content)


async def send_reservation_confirmation(
    to_email: str,
    customer_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    tenant: "Tenant",
    view_url: Optional[str] = None,
    smtp_tenant: Optional["Tenant"] = None,
    reservation: Optional[object] = None,
) -> bool:
    """
    Send reservation confirmation using per-tenant templates (or built-in defaults).

    `tenant` is used for placeholder values and templates. `smtp_tenant` selects SMTP
    credentials (when tenant uses global SMTP, pass None to use global config).
    Optional `reservation` supplies a per-booking locale when the model stores one.
    """
    mail_tenant = smtp_tenant if smtp_tenant is not None else tenant
    lang = reservation_transactional_lang(tenant, reservation)
    subject, text_content, html_inner = render_confirmation_email(
        tenant,
        customer_name,
        reservation_date,
        reservation_time,
        party_size,
        view_url,
        lang=lang,
    )
    html_content = wrap_html_email(
        normalize_confirmation_html_fragment(html_inner),
        tenant=tenant,
        public_app_base_url=settings.public_app_base_url,
        lang=lang,
    )
    return await send_email(to_email, subject, html_content, text_content, tenant=mail_tenant)


async def send_reservation_reminder(
    to_email: str,
    customer_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    tenant_name: str,
    view_url: Optional[str] = None,
    tenant: Optional["Tenant"] = None,
    reservation: Optional[object] = None,
) -> bool:
    """Send a reminder email for an upcoming reservation. Helps reduce no-shows."""
    lang = reservation_transactional_lang(tenant, reservation)
    subject, text_content, html_content = render_reminder_email(
        customer_name=customer_name,
        reservation_date=reservation_date,
        reservation_time=reservation_time,
        party_size=party_size,
        tenant_name=tenant_name,
        view_url=view_url,
        tenant=tenant,
        public_app_base_url=settings.public_app_base_url,
        lang=lang,
    )
    return await send_email(to_email, subject, html_content, text_content, tenant=tenant)


async def send_waiting_list_ready(
    to_email: str,
    customer_name: str,
    party_size: int,
    tenant_name: str,
    tenant: Optional["Tenant"] = None,
    lang: str = "en",
) -> bool:
    """Notify a waiting-list guest that a table is ready (#551)."""
    subject = get_message(
        "email_waiting_list_ready_subject", lang, restaurant_name=tenant_name
    )
    heading = get_message("email_waiting_list_ready_heading", lang)
    greeting = get_message(
        "email_waiting_list_ready_greeting", lang, customer_name=customer_name
    )
    body = get_message(
        "email_waiting_list_ready_body",
        lang,
        party_size=party_size,
        restaurant_name=tenant_name,
    )
    automated = get_message("email_waiting_list_ready_automated_footer", lang)
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body>
        <div style="max-width:600px;margin:0 auto;padding:20px;font-family:Arial,sans-serif;color:#333;">
            <h1>{html.escape(heading)}</h1>
            <p>{html.escape(greeting)}</p>
            <p>{html.escape(body)}</p>
            <hr>
            <p style="font-size:12px;color:#666;">{html.escape(automated)}</p>
        </div>
    </body>
    </html>
    """
    text_content = f"{greeting}\n\n{body}\n\n{automated}"
    return await send_email(to_email, subject, html_content, text_content, tenant=tenant)


async def send_post_visit_thank_you(
    to_email: str,
    customer_name: str,
    tenant: "Tenant",
    feedback_url: str,
    google_review_url: Optional[str] = None,
    smtp_tenant: Optional["Tenant"] = None,
    reservation: Optional[object] = None,
) -> bool:
    """Send post-visit thank-you with feedback link and optional Google review CTA (#462)."""
    mail_tenant = smtp_tenant if smtp_tenant is not None else tenant
    lang = reservation_transactional_lang(tenant, reservation)
    subject, text_content, html_content = render_post_visit_thank_you_email(
        customer_name=customer_name,
        tenant_name=tenant.name or "",
        feedback_url=feedback_url,
        google_review_url=google_review_url,
        tenant=tenant,
        public_app_base_url=settings.public_app_base_url,
        lang=lang,
    )
    return await send_email(to_email, subject, html_content, text_content, tenant=mail_tenant)


async def send_reservation_confirmation_preview(
    to_email: str,
    tenant: "Tenant",
    *,
    draft_subject: Optional[str] = None,
    draft_body: Optional[str] = None,
    smtp_tenant: Optional["Tenant"] = None,
) -> bool:
    """
    Send one sample reservation confirmation using the real layout and placeholders.

    Sample guest data fills {{placeholders}}. Optional draft_subject / draft_body override
    saved templates in memory only (not written to the DB). Subject is prefixed with [TEST].
    """
    from datetime import date, timedelta

    from .reservation_email_template import MAX_BODY_LEN, MAX_SUBJECT_LEN

    mail_tenant = smtp_tenant if smtp_tenant is not None else tenant
    orig_subject = tenant.reservation_confirmation_email_subject
    orig_body = tenant.reservation_confirmation_email_body
    try:
        if draft_subject is not None:
            s = draft_subject.strip()
            tenant.reservation_confirmation_email_subject = s[:MAX_SUBJECT_LEN] if s else None
        if draft_body is not None:
            s = draft_body.strip()
            tenant.reservation_confirmation_email_body = s[:MAX_BODY_LEN] if s else None

        sample_date = (date.today() + timedelta(days=7)).isoformat()
        sample_time = "19:30"
        sample_name = "Alex Sample"
        sample_party = 4
        view_url = None
        base = (settings.public_app_base_url or "").strip().rstrip("/")
        if base:
            view_url = f"{base}/reservation?token=preview-sample"

        lang = reservation_transactional_lang(tenant, None)
        subject, text_content, html_inner = render_confirmation_email(
            tenant,
            sample_name,
            sample_date,
            sample_time,
            sample_party,
            view_url,
            lang=lang,
        )
        if not subject.upper().startswith("[TEST]"):
            subject = f"[TEST] {subject}"
        html_content = wrap_html_email(
            normalize_confirmation_html_fragment(html_inner),
            tenant=tenant,
            public_app_base_url=settings.public_app_base_url,
            lang=lang,
        )
        return await send_email(to_email, subject, html_content, text_content, tenant=mail_tenant)
    finally:
        tenant.reservation_confirmation_email_subject = orig_subject
        tenant.reservation_confirmation_email_body = orig_body


async def _test_one_smtp(cfg: dict[str, Any], label: str) -> dict[str, Any]:
    """Probe one SMTP config; return success/message (no secrets)."""
    if not cfg.get("user") or not cfg.get("password"):
        return {
            "success": False,
            "message": f"{label}: SMTP credentials not configured",
            "host": cfg.get("host"),
            "port": cfg.get("port"),
        }
    try:
        test_message = MIMEText("SMTP connection test")
        test_message["From"] = cfg["from_email"]
        test_message["To"] = cfg["user"]
        test_message["Subject"] = "SMTP Test"
        await _aiosmtp_send(test_message, cfg)
        return {
            "success": True,
            "message": f"Successfully connected and sent test email to {cfg['host']}:{cfg['port']} ({label})",
            "host": cfg["host"],
            "port": cfg["port"],
            "via": label,
        }
    except aiosmtplib.SMTPAuthenticationError as e:
        return {
            "success": False,
            "message": f"{label} authentication failed ({cfg['host']}:{cfg['port']}): {e}",
            "host": cfg["host"],
            "port": cfg["port"],
            "via": label,
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"{label} connection failed ({cfg['host']}:{cfg['port']}): {e}",
            "host": cfg["host"],
            "port": cfg["port"],
            "via": label,
        }


async def test_smtp_connection(tenant: Optional["Tenant"] = None) -> dict:
    """
    Test SMTP connection and authentication.
    Uses tenant SMTP when tenant has credentials; else global primary.
    When global primary fails and SMTP_FALLBACK_* is set, tries the fallback host.

    Returns:
        dict with 'success' (bool) and 'message' (str)
    """
    cfg = _effective_smtp_config(tenant)
    if not cfg["user"] or not cfg["password"]:
        return {
            "success": False,
            "message": "SMTP credentials not configured (configure in Settings → Email or in config.env)",
        }

    primary = await _test_one_smtp(cfg, "primary")
    if primary["success"]:
        return primary

    if _uses_tenant_smtp(tenant):
        return primary

    fb = _global_smtp_fallback_config(from_name=cfg.get("from_name"))
    if not fb:
        return primary

    fallback = await _test_one_smtp(fb, "fallback")
    if fallback["success"]:
        fallback["message"] = (
            f"Primary failed ({primary['message']}); fallback OK: {fallback['message']}"
        )
        fallback["primary_error"] = primary["message"]
        return fallback

    return {
        "success": False,
        "message": f"Primary failed: {primary['message']}. Fallback failed: {fallback['message']}",
        "primary_error": primary["message"],
        "fallback_error": fallback["message"],
    }
