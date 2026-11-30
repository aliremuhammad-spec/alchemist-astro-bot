"""Tell every user that a new month's forecast is in (once per month, or on demand by an admin)."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from . import content, db
from .config import settings

log = logging.getLogger("announce")
KEY = "monthly_announced"
_running = False

MONTH_AR = ["كانون الثاني (يناير)", "شباط (فبراير)", "آذار (مارس)", "نيسان (أبريل)", "أيار (مايو)", "حزيران (يونيو)",
            "تموز (يوليو)", "آب (أغسطس)", "أيلول (سبتمبر)", "تشرين الأول (أكتوبر)", "تشرين الثاني (نوفمبر)",
            "كانون الأول (ديسمبر)"]
MONTH_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
            "November", "December"]


def text(lang: str, month: str) -> str:
    y, m = month.split("-")
    if lang == "en":
        return (f"🌙 <b>The {MONTH_EN[int(m) - 1]} {y} forecast is now in the bot!</b>\n"
                "What the month holds for your sign in love, money and work, week by week. "
                "Tap below to read yours 👇")
    return (f"🌙 <b>توقعات شهر {MONTH_AR[int(m) - 1]} {y} صارت على البوت!</b>\n"
            "شو بيحمللك هالشهر بالحب والمال والشغل، أسبوع بأسبوع حسب برجك. "
            "اضغط الزر وشوف برجك 👇")


def button(lang: str) -> InlineKeyboardMarkup:
    label = "🌙 Monthly forecast" if lang == "en" else "🌙 توقعات الشهر"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=label, web_app=WebAppInfo(url=f"{settings.public_url}/#monthly"))]])


async def announce(bot: Bot, month: str | None = None, report_to: int | None = None) -> tuple[int, int]:
    """Send to every user who hasn't blocked the bot (~20 msg/s). Marks the month as announced first,
    so a restart or a second trigger can't send it twice."""
    global _running
    if _running:
        return 0, 0
    _running = True
    try:
        data = await content.monthly_current("ar") or await content.monthly_current("en")
        month = month or (data and data["month"])
        if not month:
            return 0, 0
        await db.kv_set(KEY, month)
        rows = await db.pool().fetch("SELECT id, lang FROM users WHERE NOT blocked ORDER BY id")
        ok = fail = 0
        for r in rows:
            lang = "en" if r["lang"] == "en" else "ar"
            for attempt in (1, 2):
                try:
                    await bot.send_message(r["id"], text(lang, month), reply_markup=button(lang))
                    ok += 1
                    break
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after + 1)
                    if attempt == 2:
                        fail += 1
                except TelegramForbiddenError:
                    fail += 1
                    await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id=$1", r["id"])
                    break
                except Exception as e:
                    log.info("announce to %s failed: %s", r["id"], e)
                    fail += 1
                    break
            await asyncio.sleep(0.05)
        await db.event(None, "monthly_announced", f"{month}:{ok}/{ok + fail}")
        if report_to:
            try:
                await bot.send_message(report_to, f"✅ إشعار توقعات {month}: وصل لـ {ok}، فشل {fail}")
            except Exception:
                pass
        return ok, fail
    finally:
        _running = False


async def maybe_auto(bot: Bot) -> None:
    """Called after feeds are pulled: announce once, when the current month's forecast is in."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        if not 10 <= datetime.now(ZoneInfo("Asia/Damascus")).hour < 21:     # never wake people up
            return
        data = await content.monthly_current("ar")
        if not data or data["month"] != content.this_month():
            return
        if await db.kv_get(KEY, "") == data["month"]:
            return
        admin = next(iter(sorted(settings.admin_ids)), None)
        asyncio.create_task(announce(bot, data["month"], admin))
    except Exception:
        log.exception("monthly auto-announce failed")
