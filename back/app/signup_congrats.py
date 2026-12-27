"""Platform signup congratulations mail helpers (#658)."""

from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, exists, or_
from sqlmodel import Session, select

from . import models
from .feature_digest import get_or_create_mail_settings, platform_smtp_config
from .language_service import SUPPORTED_LANGUAGES, normalize_language_code
from .newsletter_html import plain_fallback
from .settings import settings

logger = logging.getLogger(__name__)

DEMO_TENANT_ID = 1
DEFAULT_DELAY_DAYS = 2
DEFAULT_CC_EMAIL = "ralf.roeber@amvara.de"
FAILED_RETRY_AFTER = timedelta(hours=1)
MAX_SUBJECT_LEN = 200
MAX_BODY_LEN = 100_000
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PLACEHOLDER_RE = re.compile(r"\{\{\s*(owner_name|restaurant_name|login_url)\s*\}\}")

DEFAULT_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "subject": "Welcome to Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Hello {{owner_name}},</p>"
            "<p>Congratulations on bringing <strong>{{restaurant_name}}</strong> onto Satisfecho. "
            "Two days in is a good moment to settle in and make the floor feel like yours.</p>"
            "<p>A few next steps that help most restaurants:</p>"
            "<ul>"
            "<li>Add your menu items and prices</li>"
            "<li>Set up tables, takeaway, or delivery</li>"
            "<li>Share your guest QR menu</li>"
            "</ul>"
            "<p>You can sign in anytime: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>If you need a hand, open <strong>Need help?</strong> in the staff app. We are glad you are here.</p>"
            "<p>Welcome aboard,<br>The Satisfecho team</p>"
        ),
    },
    "es": {
        "subject": "Bienvenido a Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Hola {{owner_name}},</p>"
            "<p>Enhorabuena por incorporar <strong>{{restaurant_name}}</strong> a Satisfecho. "
            "Tras dos dias, es un buen momento para acomodarse y dejar el local a su gusto.</p>"
            "<p>Pasos que suelen ayudar a la mayoria de restaurantes:</p>"
            "<ul>"
            "<li>Anada los platos y precios de su carta</li>"
            "<li>Configure mesas, para llevar o delivery</li>"
            "<li>Comparta el menu QR con sus clientes</li>"
            "</ul>"
            "<p>Puede iniciar sesion cuando quiera: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>Si necesita ayuda, abra <strong>Need help?</strong> en la app del personal. Nos alegra tenerle con nosotros.</p>"
            "<p>Bienvenido a bordo,<br>El equipo de Satisfecho</p>"
        ),
    },
    "de": {
        "subject": "Willkommen bei Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Hallo {{owner_name}},</p>"
            "<p>herzlichen Glueckwunsch, dass <strong>{{restaurant_name}}</strong> jetzt bei Satisfecho ist. "
            "Nach zwei Tagen ist ein guter Zeitpunkt, sich einzurichten.</p>"
            "<p>Diese naechsten Schritte helfen den meisten Restaurants:</p>"
            "<ul>"
            "<li>Speisekarte und Preise anlegen</li>"
            "<li>Tische, Take-away oder Lieferung einrichten</li>"
            "<li>Das Gaeste-QR-Menue teilen</li>"
            "</ul>"
            "<p>Anmeldung jederzeit: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>Wenn Sie Hilfe brauchen, oeffnen Sie <strong>Need help?</strong> in der Personal-App. Schoen, dass Sie dabei sind.</p>"
            "<p>Willkommen an Bord,<br>Das Satisfecho-Team</p>"
        ),
    },
    "fr": {
        "subject": "Bienvenue sur Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Bonjour {{owner_name}},</p>"
            "<p>Felicitations pour l'arrivee de <strong>{{restaurant_name}}</strong> sur Satisfecho. "
            "Apres deux jours, c'est le bon moment pour prendre vos marques.</p>"
            "<p>Quelques etapes utiles pour la plupart des restaurants:</p>"
            "<ul>"
            "<li>Ajouter les plats et les prix</li>"
            "<li>Configurer les tables, a emporter ou la livraison</li>"
            "<li>Partager le menu QR avec vos clients</li>"
            "</ul>"
            "<p>Connexion a tout moment: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>Besoin d'aide? Ouvrez <strong>Need help?</strong> dans l'application equipe. Nous sommes ravis de vous accueillir.</p>"
            "<p>Bienvenue a bord,<br>L'equipe Satisfecho</p>"
        ),
    },
    "ca": {
        "subject": "Benvingut a Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Hola {{owner_name}},</p>"
            "<p>Enhorabona per incorporar <strong>{{restaurant_name}}</strong> a Satisfecho. "
            "Al cap de dos dies, es un bon moment per posar-vos comodes.</p>"
            "<p>Passos que ajuden la majoria de restaurants:</p>"
            "<ul>"
            "<li>Afegiu els plats i preus de la carta</li>"
            "<li>Configureu taules, per emportar o lliurament</li>"
            "<li>Compartiu el menu QR amb els clients</li>"
            "</ul>"
            "<p>Podeu iniciar sessio quan vulgueu: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>Si necessiteu ajuda, obriu <strong>Need help?</strong> a l'app del personal. Ens alegra tenir-vos aqui.</p>"
            "<p>Benvinguts a bord,<br>L'equip de Satisfecho</p>"
        ),
    },
    "ar": {
        "subject": "مرحبا بك في Satisfecho يا {{restaurant_name}}",
        "body_html": (
            "<p>مرحبا {{owner_name}}،</p>"
            "<p>تهانينا على انضمام <strong>{{restaurant_name}}</strong> إلى Satisfecho. "
            "بعد يومين، هذا وقت مناسب للاستقرار وجعل المكان على ذوقك.</p>"
            "<p>خطوات تساعد معظم المطاعم:</p>"
            "<ul>"
            "<li>أضف أصناف القائمة والأسعار</li>"
            "<li>جهّز الطاولات أو الطلبات الخارجية أو التوصيل</li>"
            "<li>شارك قائمة QR مع الضيوف</li>"
            "</ul>"
            "<p>يمكنك تسجيل الدخول في أي وقت: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>إذا احتجت مساعدة، افتح <strong>Need help?</strong> في تطبيق الموظفين. يسعدنا وجودك معنا.</p>"
            "<p>أهلا بك،<br>فريق Satisfecho</p>"
        ),
    },
    "bg": {
        "subject": "Добре дошли в Satisfecho, {{restaurant_name}}",
        "body_html": (
            "<p>Здравейте {{owner_name}},</p>"
            "<p>Поздравления, че <strong>{{restaurant_name}}</strong> вече е в Satisfecho. "
            "След два дни е добър момент да се настаните.</p>"
            "<p>Стъпки, които помагат на повечето ресторанти:</p>"
            "<ul>"
            "<li>Добавете ястия и цени</li>"
            "<li>Настройте маси, вземане или доставка</li>"
            "<li>Споделете QR менюто с гостите</li>"
            "</ul>"
            "<p>Вход по всяко време: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>Ако имате нужда от помощ, отворете <strong>Need help?</strong> в приложението за персонала. Радваме се, че сте с нас.</p>"
            "<p>Добре дошли на борда,<br>Екипът на Satisfecho</p>"
        ),
    },
    "zh-CN": {
        "subject": "欢迎使用 Satisfecho，{{restaurant_name}}",
        "body_html": (
            "<p>{{owner_name}}，您好：</p>"
            "<p>恭喜 <strong>{{restaurant_name}}</strong> 加入 Satisfecho。"
            "开业两天后，正适合把餐厅设置成自己的样子。</p>"
            "<p>大多数餐厅接下来会做这些事：</p>"
            "<ul>"
            "<li>添加菜品和价格</li>"
            "<li>设置桌台、外带或外卖</li>"
            "<li>向客人分享二维码菜单</li>"
            "</ul>"
            "<p>随时登录：<a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>如需帮助，请在员工应用中打开 <strong>Need help?</strong>。很高兴您加入我们。</p>"
            "<p>欢迎加入，<br>Satisfecho 团队</p>"
        ),
    },
    "hi": {
        "subject": "Satisfecho में आपका स्वागत है, {{restaurant_name}}",
        "body_html": (
            "<p>नमस्ते {{owner_name}},</p>"
            "<p><strong>{{restaurant_name}}</strong> को Satisfecho पर लाने के लिए बधाई। "
            "दो दिन बाद यह समय सेटअप पूरा करने का अच्छा मौका है।</p>"
            "<p>अधिकांश रेस्तरां के लिए ये अगले कदम मददगार होते हैं:</p>"
            "<ul>"
            "<li>मेनू आइटम और कीमतें जोड़ें</li>"
            "<li>टेबल, टेकअवे या डिलीवरी सेट करें</li>"
            "<li>मेहमानों के साथ QR मेनू साझा करें</li>"
            "</ul>"
            "<p>कभी भी साइन इन करें: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>मदद चाहिए तो स्टाफ ऐप में <strong>Need help?</strong> खोलें। हमें खुशी है कि आप यहाँ हैं।</p>"
            "<p>स्वागत है,<br>Satisfecho टीम</p>"
        ),
    },
    "ur": {
        "subject": "Satisfecho میں خوش آمدید، {{restaurant_name}}",
        "body_html": (
            "<p>السلام علیکم {{owner_name}}،</p>"
            "<p><strong>{{restaurant_name}}</strong> کو Satisfecho پر لانے پر مبارکباد۔ "
            "دو دن بعد یہ سیٹ اپ مکمل کرنے کا اچھا وقت ہے۔</p>"
            "<p>زیادہ تر ریستورانز کے لیے یہ اگلے قدم مفید ہوتے ہیں:</p>"
            "<ul>"
            "<li>مینو آئٹمز اور قیمتیں شامل کریں</li>"
            "<li>میزیں، ٹیک اوے یا ڈیلیوری سیٹ کریں</li>"
            "<li>مہمانوں کے ساتھ QR مینو شیئر کریں</li>"
            "</ul>"
            "<p>کسی بھی وقت سائن ان کریں: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>مدد درکار ہو تو اسٹاف ایپ میں <strong>Need help?</strong> کھولیں۔ ہمیں خوشی ہے کہ آپ یہاں ہیں۔</p>"
            "<p>خوش آمدید،<br>Satisfecho ٹیم</p>"
        ),
    },
    "ja": {
        "subject": "Satisfechoへようこそ、{{restaurant_name}}",
        "body_html": (
            "<p>{{owner_name}} 様</p>"
            "<p><strong>{{restaurant_name}}</strong> の Satisfecho 導入、おめでとうございます。"
            "開始から2日たち、お店の準備を整えるよいタイミングです。</p>"
            "<p>多くのレストランで役立つ次のステップです。</p>"
            "<ul>"
            "<li>メニューと価格を追加する</li>"
            "<li>テーブル、テイクアウト、配達を設定する</li>"
            "<li>お客様向け QR メニューを共有する</li>"
            "</ul>"
            "<p>いつでもログインできます: <a href=\"{{login_url}}\">{{login_url}}</a></p>"
            "<p>困ったときはスタッフアプリの <strong>Need help?</strong> を開いてください。ご参加いただきありがとうございます。</p>"
            "<p>ようこそ、<br>Satisfecho チーム</p>"
        ),
    },
}


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def normalize_congrats_locale(raw: str | None) -> str:
    loc = normalize_language_code(raw or "") if raw else None
    if loc and loc in SUPPORTED_LANGUAGES:
        return loc
    return "en"


def tenant_congrats_locale(tenant: models.Tenant | None) -> str:
    raw = getattr(tenant, "default_language", None) if tenant is not None else None
    return normalize_congrats_locale(raw)


def default_template(locale: str) -> dict[str, str]:
    loc = normalize_congrats_locale(locale)
    return dict(DEFAULT_TEMPLATES.get(loc) or DEFAULT_TEMPLATES["en"])


def all_default_locales() -> list[str]:
    return list(SUPPORTED_LANGUAGES)


def login_url() -> str:
    base = (settings.public_app_base_url or "").strip().rstrip("/")
    if not base:
        return "/login"
    return f"{base}/login"


def parse_cc_email(raw: str | None) -> str | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    if not _EMAIL_RE.match(cleaned):
        return None
    return cleaned[:320]


def get_or_create_settings(session: Session) -> models.PlatformSignupCongratsSettings:
    row = session.get(models.PlatformSignupCongratsSettings, 1)
    if row is not None:
        return row
    delay = DEFAULT_DELAY_DAYS
    row = models.PlatformSignupCongratsSettings(
        id=1,
        enabled=True,
        delay_days=delay,
        cc_email=DEFAULT_CC_EMAIL,
        eligible_from=now_utc() - timedelta(days=delay),
        updated_at=now_utc(),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def settings_public(row: models.PlatformSignupCongratsSettings) -> dict[str, Any]:
    delay = int(row.delay_days or DEFAULT_DELAY_DAYS)
    if delay < 0:
        delay = DEFAULT_DELAY_DAYS
    return {
        "enabled": bool(row.enabled),
        "delay_days": delay,
        "cc_email": (row.cc_email or "").strip() or None,
        "eligible_from": row.eligible_from.isoformat() if row.eligible_from else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "supported_locales": all_default_locales(),
    }


def get_template(session: Session, locale: str) -> dict[str, str]:
    loc = normalize_congrats_locale(locale)
    row = session.get(models.PlatformSignupCongratsTemplate, loc)
    defaults = default_template(loc)
    if row is None:
        return {
            "locale": loc,
            "subject": defaults["subject"],
            "body_html": defaults["body_html"],
            "is_default": True,
        }
    subject = (row.subject or "").strip() or defaults["subject"]
    body = (row.body_html or "").strip() or defaults["body_html"]
    return {
        "locale": loc,
        "subject": subject,
        "body_html": body,
        "is_default": False,
    }


def list_templates(session: Session) -> list[dict[str, Any]]:
    return [get_template(session, loc) for loc in all_default_locales()]


def save_template(
    session: Session, locale: str, subject: str, body_html: str
) -> dict[str, Any]:
    loc = normalize_congrats_locale(locale)
    subj = (subject or "").strip()[:MAX_SUBJECT_LEN]
    body = (body_html or "").strip()[:MAX_BODY_LEN]
    if not subj or not body:
        raise ValueError("subject_and_body_required")
    row = session.get(models.PlatformSignupCongratsTemplate, loc)
    now = now_utc()
    if row is None:
        row = models.PlatformSignupCongratsTemplate(
            locale=loc, subject=subj, body_html=body, updated_at=now
        )
    else:
        row.subject = subj
        row.body_html = body
        row.updated_at = now
    session.add(row)
    session.commit()
    return get_template(session, loc)


def reset_template(session: Session, locale: str) -> dict[str, Any]:
    loc = normalize_congrats_locale(locale)
    row = session.get(models.PlatformSignupCongratsTemplate, loc)
    if row is not None:
        session.delete(row)
        session.commit()
    return get_template(session, loc)


def owner_for_tenant(session: Session, tenant_id: int) -> models.User | None:
    return session.exec(
        select(models.User).where(
            models.User.tenant_id == tenant_id,
            models.User.role == models.UserRole.owner,
        )
    ).first()


def usable_owner_email(owner: models.User | None) -> str | None:
    if owner is None:
        return None
    email = (owner.email or "").strip()
    if not email or "@" not in email:
        return None
    return email


def owner_display_name(owner: models.User | None, tenant: models.Tenant | None) -> str:
    name = ((owner.full_name if owner else None) or "").strip()
    if name:
        return name
    if owner and (owner.email or "").strip():
        return owner.email.strip().split("@", 1)[0]
    return ((tenant.name if tenant else None) or "there").strip() or "there"


def tenant_is_due(
    tenant: models.Tenant,
    *,
    settings_row: models.PlatformSignupCongratsSettings,
    now: datetime | None = None,
) -> bool:
    if tenant.id is None or int(tenant.id) == DEMO_TENANT_ID:
        return False
    if getattr(tenant, "soft_deleted_at", None):
        return False
    created = _aware(tenant.created_at)
    if created is None:
        return False
    current = now or now_utc()
    delay = max(0, int(settings_row.delay_days or DEFAULT_DELAY_DAYS))
    if created > current - timedelta(days=delay):
        return False
    eligible = _aware(settings_row.eligible_from)
    if eligible is not None and created < eligible:
        return False
    return True


def apply_placeholders(template: str, values: dict[str, str], *, escape: bool) -> str:
    def _repl(match: re.Match[str]) -> str:
        key = match.group(1)
        raw = values.get(key, "")
        return html.escape(raw, quote=True) if escape else raw

    return _PLACEHOLDER_RE.sub(_repl, template or "")


def render_congrats_email(
    *,
    locale: str,
    subject_tpl: str,
    body_tpl: str,
    owner_name: str,
    restaurant_name: str,
    login_href: str,
) -> tuple[str, str, str]:
    loc = normalize_congrats_locale(locale)
    values_html = {
        "owner_name": owner_name,
        "restaurant_name": restaurant_name,
        "login_url": login_href,
    }
    subject = apply_placeholders(subject_tpl, values_html, escape=False).strip()
    inner = apply_placeholders(body_tpl, values_html, escape=True)
    direction = "rtl" if loc in ("ar", "ur") else "ltr"
    html_doc = f"""<!DOCTYPE html>
<html lang="{html.escape(loc)}" dir="{direction}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f4f4f5;font-family:Arial,Helvetica,sans-serif;color:#1a1a1a;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4f4f5;">
    <tr><td align="center" style="padding:24px 12px;">
      <table role="presentation" width="100%" style="max-width:600px;background:#ffffff;border-radius:8px;">
        <tr><td style="padding:20px 24px 8px;font-size:18px;font-weight:700;border-bottom:1px solid #eee;">Satisfecho</td></tr>
        <tr><td style="padding:20px 24px 28px;font-size:16px;line-height:1.55;">{inner}</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
    text = plain_fallback(inner, None)
    return subject[:MAX_SUBJECT_LEN], html_doc, text


def _congrats_log_row(
    session: Session, tenant_id: int
) -> models.PlatformSignupCongratsLog | None:
    return session.exec(
        select(models.PlatformSignupCongratsLog).where(
            models.PlatformSignupCongratsLog.tenant_id == tenant_id
        )
    ).first()


def already_sent(session: Session, tenant_id: int) -> bool:
    row = _congrats_log_row(session, tenant_id)
    return bool(row and row.status == "sent")


def last_attempt_failed(session: Session, tenant_id: int) -> bool:
    row = _congrats_log_row(session, tenant_id)
    return bool(row and row.status == "failed")


def log_blocks_due(
    row: models.PlatformSignupCongratsLog | None,
    *,
    now: datetime | None = None,
) -> bool:
    """True when the send log must not be selected as due on this tick."""
    if row is None:
        return False
    if row.status == "sent":
        return True
    if row.status != "failed":
        return False
    current = now or now_utc()
    updated = _aware(row.updated_at) or current
    return current < updated + FAILED_RETRY_AFTER


def list_due_tenant_ids(session: Session, *, limit: int = 40) -> list[int]:
    settings_row = get_or_create_settings(session)
    if not bool(settings_row.enabled):
        return []
    now = now_utc()
    delay = max(0, int(settings_row.delay_days or DEFAULT_DELAY_DAYS))
    cutoff = now - timedelta(days=delay)
    eligible = _aware(settings_row.eligible_from) or cutoff
    cap = max(1, min(int(limit), 200))
    retry_after = now - FAILED_RETRY_AFTER
    # Skip handled / ineligible rows in SQL so LIMIT applies to due tenants only (#678).
    blocked_log = exists(
        select(models.PlatformSignupCongratsLog.id).where(
            models.PlatformSignupCongratsLog.tenant_id == models.Tenant.id,
            or_(
                models.PlatformSignupCongratsLog.status == "sent",
                and_(
                    models.PlatformSignupCongratsLog.status == "failed",
                    models.PlatformSignupCongratsLog.updated_at > retry_after,
                ),
            ),
        )
    )
    eligible_owner = exists(
        select(models.User.id).where(
            models.User.tenant_id == models.Tenant.id,
            models.User.role == models.UserRole.owner,
            models.User.email_verified.is_(True),  # type: ignore[union-attr]
            models.User.email.contains("@"),
        )
    )
    due: list[int] = []
    offset = 0
    while len(due) < cap:
        tenants = session.exec(
            select(models.Tenant)
            .where(
                models.Tenant.id != DEMO_TENANT_ID,
                models.Tenant.created_at <= cutoff,
                models.Tenant.created_at >= eligible,
                models.Tenant.soft_deleted_at.is_(None),  # type: ignore[union-attr]
                ~blocked_log,
                eligible_owner,
            )
            .order_by(models.Tenant.created_at, models.Tenant.id)
            .offset(offset)
            .limit(cap)
        ).all()
        if not tenants:
            break
        for tenant in tenants:
            if tenant.id is None:
                continue
            tid = int(tenant.id)
            if log_blocks_due(_congrats_log_row(session, tid), now=now):
                continue
            owner = owner_for_tenant(session, tid)
            if owner is None or not bool(getattr(owner, "email_verified", False)):
                continue
            if not usable_owner_email(owner):
                continue
            due.append(tid)
            if len(due) >= cap:
                return due
        if len(tenants) < cap:
            break
        offset += len(tenants)
    return due


def claim_log_row(
    session: Session, tenant_id: int, locale: str
) -> models.PlatformSignupCongratsLog | None:
    existing = session.exec(
        select(models.PlatformSignupCongratsLog).where(
            models.PlatformSignupCongratsLog.tenant_id == tenant_id
        )
    ).first()
    now = now_utc()
    if existing is not None:
        if existing.status == "sent":
            return None
        existing.locale = locale
        existing.status = "pending"
        existing.error_message = None
        existing.updated_at = now
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing
    row = models.PlatformSignupCongratsLog(
        tenant_id=tenant_id,
        locale=locale,
        status="pending",
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    try:
        session.commit()
    except Exception:
        session.rollback()
        return None
    session.refresh(row)
    return row


def mark_log_result(
    session: Session,
    tenant_id: int,
    *,
    ok: bool,
    error_message: str | None = None,
) -> None:
    row = session.exec(
        select(models.PlatformSignupCongratsLog).where(
            models.PlatformSignupCongratsLog.tenant_id == tenant_id
        )
    ).first()
    if row is None or row.status == "sent":
        return
    now = now_utc()
    if ok:
        row.status = "sent"
        row.sent_at = now
        row.error_message = None
    else:
        row.status = "failed"
        row.error_message = (error_message or "SMTP send failed")[:500]
    row.updated_at = now
    session.add(row)
    session.commit()


def recent_log(session: Session, *, limit: int = 20) -> list[dict[str, Any]]:
    rows = session.exec(
        select(models.PlatformSignupCongratsLog)
        .order_by(models.PlatformSignupCongratsLog.id.desc())  # type: ignore[union-attr]
        .limit(max(1, min(limit, 100)))
    ).all()
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "id": row.id,
                "tenant_id": row.tenant_id,
                "locale": row.locale,
                "status": row.status,
                "error_message": row.error_message,
                "sent_at": row.sent_at.isoformat() if row.sent_at else None,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )
    return out


def prepare_send_payload(session: Session, tenant_id: int) -> dict[str, Any] | None:
    settings_row = get_or_create_settings(session)
    if not bool(settings_row.enabled):
        return None
    tenant = session.get(models.Tenant, tenant_id)
    if tenant is None or not tenant_is_due(tenant, settings_row=settings_row):
        return None
    owner = owner_for_tenant(session, tenant_id)
    if owner is None or not bool(getattr(owner, "email_verified", False)):
        return None
    to_email = usable_owner_email(owner)
    if not to_email:
        return None
    if log_blocks_due(_congrats_log_row(session, tenant_id)):
        return None
    locale = tenant_congrats_locale(tenant)
    tpl = get_template(session, locale)
    # If the requested locale had no saved template, get_template already falls back
    # to that locale's built-in default. Missing/unsupported tenant language -> English.
    if locale not in SUPPORTED_LANGUAGES:
        locale = "en"
        tpl = get_template(session, "en")
    subject, html_doc, text = render_congrats_email(
        locale=locale,
        subject_tpl=tpl["subject"],
        body_tpl=tpl["body_html"],
        owner_name=owner_display_name(owner, tenant),
        restaurant_name=(tenant.name or "").strip() or "your restaurant",
        login_href=login_url(),
    )
    cc = parse_cc_email(settings_row.cc_email)
    # Touch mail settings so platform SMTP row exists.
    get_or_create_mail_settings(session)
    smtp_cfg = platform_smtp_config(session)
    return {
        "tenant_id": tenant_id,
        "locale": locale,
        "to_email": to_email,
        "cc_email": cc,
        "subject": subject,
        "html": html_doc,
        "text": text,
        "smtp_cfg": smtp_cfg,
    }
