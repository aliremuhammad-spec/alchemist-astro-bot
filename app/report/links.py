"""Clickable "join us" links printed in the footer of every report page (bot + Telegram channel).

The channel is set by the admin with /setchannel and loaded from kv at startup (reports are built in a
worker thread, so they read this module-level value instead of the database)."""
from __future__ import annotations

from html import escape

from ..config import settings

LINKS = {"channel": ""}

TEXT = {"ar": {"bot": "🔭 افتح بوت الخيميائي", "channel": "📢 انضم لقناتنا على تلغرام"},
        "en": {"bot": "🔭 Open The Alchemist bot", "channel": "📢 Join our Telegram channel"}}


def bot_url() -> str:
    return f"https://t.me/{settings.bot_username}"


def footer_html(lang: str) -> str:
    t = TEXT["en" if lang == "en" else "ar"]
    parts = [f'<a href="{escape(bot_url())}">{t["bot"]}</a>']
    ch = LINKS.get("channel") or ""
    if ch.startswith("https://t.me/"):
        parts.append(f'<a href="{escape(ch)}">{t["channel"]}</a>')
    return '<div class="runfoot">' + '<span class="sep">·</span>'.join(parts) + "</div>"


async def load() -> None:
    from .. import db
    LINKS["channel"] = await db.kv_get("tg_channel", "")
