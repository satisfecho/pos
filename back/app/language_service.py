"""
Language service for normalizing language codes and managing translations.
"""

from __future__ import annotations

from fastapi import Query, Request

SUPPORTED_LANGUAGES = [
    "en",  # English
    "es",  # Spanish
    "ar",  # Arabic (RTL)
    "ca",  # Catalan
    "de",  # German
    "fr",  # French
    "bg",  # Bulgarian
    "zh-CN",  # Chinese Simplified
    "hi",  # Hindi
    "ur",  # Urdu (RTL)
    "ja",  # Japanese
]


def normalize_language_code(lang: str) -> str | None:
    """
    Normalize language codes from various formats to supported ones.

    Examples:
    - 'zh', 'zh-Hans', 'zh_CN' -> 'zh-CN'
    - 'es-MX', 'es_ES' -> 'es'
    - 'en-US', 'en' -> 'en'

    Returns None if language is not supported.
    """
    if not lang:
        return None

    # Convert to lowercase and replace underscores with hyphens
    normalized = lang.lower().replace("_", "-")

    # Handle Chinese variants
    if normalized.startswith("zh"):
        return "zh-CN"

    # Extract base language (everything before first hyphen)
    base_lang = normalized.split("-")[0]

    # Check if base language is supported
    if base_lang in SUPPORTED_LANGUAGES:
        return base_lang

    # Check for exact matches with region codes
    if normalized in SUPPORTED_LANGUAGES:
        return normalized

    return None


def get_supported_languages() -> list[str]:
    """Return list of supported language codes."""
    return SUPPORTED_LANGUAGES.copy()


def get_requested_language(
    request: Request,
    lang: str | None = Query(None, description="Language code (e.g. en, es, zh-CN)"),
    accept_language_query: str | None = Query(
        None,
        alias="accept-language",
        description="Legacy: same format as Accept-Language, passed as a query param",
    ),
) -> str:
    """
    Determine the requested language: ?lang=, then HTTP Accept-Language, then ?accept-language=.
    Returns normalized language code or 'en' as fallback.
    """

    def _first_supported_from_accept_language(value: str) -> str | None:
        for part in value.split(","):
            lang_part = part.strip().split(";")[0].strip()
            if not lang_part:
                continue
            normalized = normalize_language_code(lang_part)
            if normalized:
                return normalized
        return None

    if lang:
        normalized = normalize_language_code(lang)
        if normalized:
            return normalized

    header = request.headers.get("accept-language")
    if header:
        parsed = _first_supported_from_accept_language(header)
        if parsed:
            return parsed

    if accept_language_query:
        parsed = _first_supported_from_accept_language(accept_language_query)
        if parsed:
            return parsed

    return "en"
