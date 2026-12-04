"""Tell every user that a new month's forecast is in (once per month, or on demand by an admin)."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from . import content, db
from .config import settings

log = logging.getLogger("announce")
KEY = "monthly_announced"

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


_announced: str | None = None       # in memory, so the half-hourly check doesn't wake the database


async def announce(bot: Bot, month: str | None = None, report_to: int | None = None) -> int | None:
    """Queue the announcement as a restart-safe job (app/jobs.py). The month is marked as announced
    first, so a second trigger can't send it twice."""
    global _announced
    data = await content.monthly_current("ar") or await content.monthly_current("en")
    month = month or (data and data["month"])
    if not month:
        return None
    await db.kv_set(KEY, month)
    _announced = month
    from . import jobs
    return await jobs.start(bot, "announce", {"month": month}, report_to=report_to)


async def maybe_auto(bot: Bot) -> None:
    """Called every 30 min: announce once, when the current month's forecast is in."""
    global _announced
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        if not 10 <= datetime.now(ZoneInfo("Asia/Damascus")).hour < 21:     # never wake people up
            return
        if _announced == content.this_month():
            return
        data = await content.monthly_current("ar")
        if not data or data["month"] != content.this_month():
            return
        if _announced is None:
            _announced = await db.kv_get(KEY, "") or ""
        if _announced == data["month"]:
            return
        admin = next(iter(sorted(settings.admin_ids)), None)
        await announce(bot, data["month"], admin)
    except Exception:
        log.exception("monthly auto-announce failed")
