"""
Email service for sending transactional emails.
Supports SMTP (Gmail, Proton Mail, etc.) and can be extended for API-based services.
Uses per-tenant SMTP config when set; falls back to global config.env otherwise.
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


def _effective_smtp_config(tenant: Optional["Tenant"] = None) -> dict[str, Any]:
    """
    Build SMTP config: tenant values when tenant has credentials set, else global.
    From name always prefers tenant identity (saved From name, then Business Name).
    """
    use_tenant = (
        tenant
        and tenant.smtp_user
        and tenant.smtp_password
    )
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
) -> bool:
    """
    Send an email via SMTP.
    Uses tenant SMTP config when tenant has smtp_user/smtp_password set; else global config.
    Pass smtp_cfg for platform-owned mail (feature digest) to bypass tenant SMTP.

    Args:
        to_email: Recipient email address
        subject: Email subject
        html_content: HTML email body
        text_content: Plain text email body (optional)
        from_email: Sender email (overrides config when set)
        from_name: Sender name (overrides config when set)
        tenant: Optional tenant for per-restaurant SMTP (fallback to global when unset)
        smtp_cfg: Optional explicit SMTP dict (platform digest); wins over tenant/global

    Returns:
        True if email sent successfully, False otherwise
    """
    cfg = smtp_cfg if smtp_cfg is not None else _effective_smtp_config(tenant)
    if not cfg["user"] or not cfg["password"]:
        logger.error("SMTP credentials not configured (tenant or global)")
        return False

    from_addr = from_email or cfg["from_email"]
    from_n = from_name or cfg["from_name"]

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{from_n} <{from_addr}>" if from_n else from_addr
    message["To"] = to_email

    if text_content:
        message.attach(MIMEText(text_content, "plain"))
    message.attach(MIMEText(html_content, "html"))

    try:
        port = cfg["port"]
        if port == 587:
            await aiosmtplib.send(
                message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                start_tls=True,
            )
        elif port == 465:
            await aiosmtplib.send(
                message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                use_tls=True,
            )
        else:
            await aiosmtplib.send(
                message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                start_tls=cfg["use_tls"],
            )
        logger.info(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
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


async def test_smtp_connection(tenant: Optional["Tenant"] = None) -> dict:
    """
    Test SMTP connection and authentication.
    Uses tenant SMTP when tenant has credentials; else global config.

    Returns:
        dict with 'success' (bool) and 'message' (str)
    """
    cfg = _effective_smtp_config(tenant)
    if not cfg["user"] or not cfg["password"]:
        return {
            "success": False,
            "message": "SMTP credentials not configured (configure in Settings → Email or in config.env)",
        }

    try:
        test_message = MIMEText("SMTP connection test")
        test_message["From"] = cfg["from_email"]
        test_message["To"] = cfg["user"]
        test_message["Subject"] = "SMTP Test"

        port = cfg["port"]
        if port == 587:
            await aiosmtplib.send(
                test_message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                start_tls=True,
            )
        elif port == 465:
            await aiosmtplib.send(
                test_message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                use_tls=True,
            )
        else:
            await aiosmtplib.send(
                test_message,
                hostname=cfg["host"],
                port=port,
                username=cfg["user"],
                password=cfg["password"],
                start_tls=cfg["use_tls"],
            )

        return {
            "success": True,
            "message": f"Successfully connected and sent test email to {cfg['host']}:{port}",
        }
    except aiosmtplib.SMTPAuthenticationError as e:
        return {
            "success": False,
            "message": f"Authentication failed. For Gmail, use an App Password. Error: {e}",
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Connection failed: {e}",
        }
