"""The four languages and how a missing translation falls back.

ar and en hold everything. ru and kk cover the app, the bot messages and the policy pages; any text that
exists only in ar/en (horoscope files, reports, and interpretation entries until they are translated)
falls back along CHAIN, so a reader never gets an empty string: kk -> ru -> en, ru -> en."""
from __future__ import annotations

LANGS = ("ar", "en", "ru", "kk")
CHAIN = {"ar": ("ar", "en"), "en": ("en", "ar"), "ru": ("ru", "en", "ar"), "kk": ("kk", "ru", "en", "ar")}


def norm(lang: str | None) -> str:
    return lang if lang in LANGS else "ar"


def base(lang: str | None) -> str:
    """The language for content that exists only in Arabic and English."""
    return "ar" if norm(lang) == "ar" else "en"


def from_telegram(code: str | None) -> str:
    """Telegram's language_code -> our language. Unknown codes read English; no code reads Arabic."""
    if not code:
        return "ar"
    code = code.lower()
    for l in ("ar", "ru", "kk"):
        if code.startswith(l):
            return l
    return "en"


def pick(d: dict | None, lang: str | None, default=None):
    """First non-empty value along the fallback chain."""
    if not d:
        return default
    for l in CHAIN[norm(lang)]:
        v = d.get(l)
        if v:
            return v
    return default
