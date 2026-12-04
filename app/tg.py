"""Sending helpers shared by the daily dispatch, broadcasts and announcements.

A failed send is one of three things:
  True  – delivered
  False – the chat is permanently unreachable (blocked us, deleted, kicked, no rights)
  None  – something transient or our own fault: try again later, never unsubscribe anyone for it

A formatting error ("can't parse entities") is our fault, so the message is re-sent as plain text
and the admins are told once a day; the user is never marked as blocked for it.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
from datetime import date

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from .config import settings

log = logging.getLogger(__name__)

# Bad requests that mean "this chat will never accept our messages".
_PERMANENT = ("chat not found", "user is deactivated", "bot was blocked", "bot was kicked",
              "have no rights", "not enough rights", "need administrator rights", "chat_write_forbidden",
              "peer_id_invalid", "group chat was upgraded", "chat is deactivated", "channel_private")
_PARSE = ("can't parse entities", "unsupported start tag", "can't find end", "unclosed", "entity")
_TAG = re.compile(r"<[^>]+>")
_parse_alerted: set[str] = set()


def is_permanent(e: Exception) -> bool:
    if isinstance(e, TelegramForbiddenError):
        return True
    if isinstance(e, TelegramBadRequest):
        msg = str(e).lower()
        return any(k in msg for k in _PERMANENT)
    return False


def is_parse_error(e: Exception) -> bool:
    return isinstance(e, TelegramBadRequest) and any(k in str(e).lower() for k in _PARSE)


def plain(text: str) -> str:
    return html.unescape(_TAG.sub("", text))


async def _alert_parse(bot: Bot, chat_id: int, e: Exception) -> None:
    key = date.today().isoformat()
    if key in _parse_alerted:
        return
    _parse_alerted.add(key)
    for a in settings.admin_ids:
        try:
            await bot.send_message(a, "⚠️ رسالة فيها خطأ تنسيق ما قبلها تلغرام، فانبعتت كنص عادي. "
                                      f"غالباً في رمز تنسيق ناقص بملف المحتوى.\n<code>{html.escape(str(e))[:300]}</code>")
        except Exception:
            pass


async def send(bot: Bot, chat_id: int, text: str, kb=None, *, retry_after_wait: bool = True) -> bool | None:
    """Send one message. See the module doc for the meaning of the result."""
    try:
        await bot.send_message(chat_id, text, reply_markup=kb, disable_web_page_preview=True)
        return True
    except TelegramRetryAfter as e:
        if retry_after_wait:
            await asyncio.sleep(e.retry_after + 1)
        return None
    except Exception as e:  # noqa: BLE001
        if is_parse_error(e):
            log.warning("parse error to %s, resending as plain text: %s", chat_id, e)
            await _alert_parse(bot, chat_id, e)
            try:
                await bot.send_message(chat_id, plain(text), reply_markup=kb, parse_mode=None,
                                       disable_web_page_preview=True)
                return True
            except Exception as e2:  # noqa: BLE001
                return False if is_permanent(e2) else None
        if is_permanent(e):
            log.info("unreachable %s: %s", chat_id, e)
            return False
        log.warning("send %s failed: %s", chat_id, e)
        return None
