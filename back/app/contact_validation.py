"""Normalize and validate contact fields (email, phone) for registration and reservations."""

from email_validator import EmailNotValidError, validate_email
from phonenumbers import NumberParseException, PhoneNumberFormat, format_number, is_valid_number, parse

MAX_DELAY_NOTICE_CHARS = 500

# RFC 2606 / special-use domains that never receive real mail (signup hygiene #567).
_RESERVED_EMAIL_DOMAINS = frozenset(
    {
        "example.com",
        "example.net",
        "example.org",
    }
)
_RESERVED_EMAIL_TLDS = frozenset(
    {
        "example",
        "invalid",
        "test",
        "localhost",
    }
)


def normalize_email_address(raw: str) -> str:
    """
    Validate and normalize email (RFC-like). Raises ValueError if invalid.
    Does not perform MX lookup (avoids flaky DNS in some environments).
    """
    if not raw or not isinstance(raw, str):
        raise ValueError("empty email")
    s = raw.strip()
    if not s:
        raise ValueError("empty email")
    try:
        return validate_email(s, check_deliverability=False).normalized
    except EmailNotValidError as e:
        raise ValueError("invalid email") from e


def is_reserved_email_domain(email: str) -> bool:
    """
    True when the email's domain is a reserved documentation / special-use name.
    Matches whole domain labels only (e.g. blocks example.com, not myexample.com).
    """
    if not email or "@" not in email:
        return False
    domain = email.rsplit("@", 1)[-1].strip().lower().rstrip(".")
    if not domain:
        return False
    if domain in _RESERVED_EMAIL_DOMAINS:
        return True
    for reserved in _RESERVED_EMAIL_DOMAINS:
        if domain.endswith("." + reserved):
            return True
    tld = domain.rsplit(".", 1)[-1]
    return tld in _RESERVED_EMAIL_TLDS


def ensure_signup_email_domain_allowed(email: str) -> None:
    """
    Raise ValueError('email_domain_not_allowed') when domain cannot receive mail
    (RFC 2606 / special-use). Call after normalize_email_address on public signup.
    """
    if is_reserved_email_domain(email):
        raise ValueError("email_domain_not_allowed")


def normalize_signup_email(raw: str) -> str:
    """
    Normalize email for public self-serve signup.
    Raises ValueError('email_domain_not_allowed') for reserved domains (checked
    before format validation so special-use TLDs like .test get a clear code),
    or ValueError for otherwise invalid addresses.
    """
    s = raw.strip() if isinstance(raw, str) else ""
    if s and "@" in s and is_reserved_email_domain(s):
        raise ValueError("email_domain_not_allowed")
    email = normalize_email_address(raw)
    ensure_signup_email_domain_allowed(email)
    return email


def normalize_phone_e164(raw: str, default_region: str) -> str:
    """
    Parse and validate phone; return E.164 (e.g. +34912345678).
    default_region: ISO 3166-1 alpha-2 (e.g. ES) for numbers without country code.
    """
    if not raw or not isinstance(raw, str):
        raise ValueError("empty phone")
    s = raw.strip()
    if not s:
        raise ValueError("empty phone")
    region = (default_region or "ES").upper()[:2]
    try:
        num = parse(s, region)
    except NumberParseException as e:
        raise ValueError("invalid phone") from e
    if not is_valid_number(num):
        raise ValueError("invalid phone")
    return format_number(num, PhoneNumberFormat.E164)
