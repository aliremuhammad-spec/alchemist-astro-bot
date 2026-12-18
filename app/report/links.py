"""Clickable links printed in the footer of every report page: the bot, both Instagram pages and the
Telegram channel.

The channel is set by the admin with /setchannel and loaded from kv at startup (reports are built in a
worker thread, so they read this module-level value instead of the database)."""
from __future__ import annotations

from html import escape

from ..config import settings

LINKS = {"channel": ""}

TEXT = {"ar": {"bot": "🔭 بوت الخيميائي", "channel": "📢 قناتنا على تلغرام", "ig": "📸 الخيميائي على إنستغرام"},
        "en": {"bot": "🔭 The Alchemist bot", "channel": "📢 Our Telegram channel", "ig": "📸 The Alchemist on Instagram"},
        "ru": {"bot": "🔭 Бот Алхимика", "channel": "📢 Наш канал в Telegram", "ig": "📸 Алхимик в Instagram"},
        "kk": {"bot": "🔭 Алхимик боты", "channel": "📢 Telegram арнамыз", "ig": "📸 Алхимик Instagram-да"}}


def bot_url() -> str:
    return f"https://t.me/{settings.bot_username}"


def footer_html(lang: str) -> str:
    t = TEXT.get(lang) or TEXT["en"]
    parts = [f'<a href="{escape(bot_url())}">{t["bot"]}</a>']
    if settings.instagram_main:
        parts.append(f'<a href="https://instagram.com/{escape(settings.instagram_main)}">{t["ig"]}</a>')
    if settings.instagram_partner:
        label = settings.instagram_partner_label if lang == "ar" else "The Emerald Tablet"
        parts.append(f'<a href="https://instagram.com/{escape(settings.instagram_partner)}">📜 {escape(label)}</a>')
    ch = LINKS.get("channel") or ""
    if ch.startswith("https://t.me/"):
        parts.append(f'<a href="{escape(ch)}">{t["channel"]}</a>')
    return '<div class="runfoot">' + '<span class="sep">·</span>'.join(parts) + "</div>"


async def load() -> None:
    from .. import db
    LINKS["channel"] = await db.kv_get("tg_channel", "")
