import pytest

from app.contact_validation import (
    ensure_signup_email_domain_allowed,
    is_reserved_email_domain,
    normalize_email_address,
    normalize_phone_e164,
    normalize_signup_email,
)


def test_normalize_email_accepts_common():
    assert normalize_email_address("  Test@Amvara.DE ") == "Test@amvara.de"


def test_normalize_email_rejects_garbage():
    with pytest.raises(ValueError):
        normalize_email_address("not-an-email")
    with pytest.raises(ValueError):
        normalize_email_address("")


@pytest.mark.parametrize(
    "email",
    [
        "user@example.com",
        "User@Example.NET",
        "a@example.org",
        "x@mail.example.com",
        "a@foo.test",
        "a@bar.invalid",
        "a@baz.localhost",
        "a@qux.example",
    ],
)
def test_reserved_email_domains_detected(email):
    assert is_reserved_email_domain(email) is True
    with pytest.raises(ValueError, match="email_domain_not_allowed"):
        ensure_signup_email_domain_allowed(email)


@pytest.mark.parametrize(
    "email",
    [
        "owner@amvara.de",
        "user@myexample.com",
        "user@example.amvara.de",
        "user@notexample.org",
    ],
)
def test_non_reserved_email_domains_allowed(email):
    assert is_reserved_email_domain(email) is False
    ensure_signup_email_domain_allowed(email)


def test_normalize_signup_email_prefers_reserved_code():
    with pytest.raises(ValueError, match="email_domain_not_allowed"):
        normalize_signup_email("guest@foo.test")
    assert normalize_signup_email("  Ok@Amvara.DE ") == "Ok@amvara.de"


def test_normalize_phone_es_mobile():
    out = normalize_phone_e164("612 345 678", "ES")
    assert out == "+34612345678"


def test_normalize_phone_e164_pass_through():
    assert normalize_phone_e164("+1 415 555 0100", "ES") == "+14155550100"


def test_normalize_phone_rejects_short():
    with pytest.raises(ValueError):
        normalize_phone_e164("123", "ES")
