"""The reminder for people who are not subscribed to the daily horoscope: every 5 or 6 days, with a button that
subscribes them on the spot (29 Dec 2026, Ali). Somebody with a saved chart needs one tap; somebody without one taps
their sign, which is also one tap. "Don't remind me" stops it for good.

Claimed in the database before sending, like the donation reminder, so a restart can never send it twice."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from . import content, db, forecasts, tg
from .astro.names import SIGN_GLYPH, SIGN_KEYS, sign_name
from .bot.texts import t
from .config import settings
from .donate import _local_hour_ok

log = logging.getLogger(__name__)
router = Router()

EVERY = "make_interval(days => 5 + (u.id % 2)::int)"
BATCH = 150                       # per run, four runs a day: a big audience is spread over the day
VARIANTS = 3
LANG_TZ = {"ru": "Europe/Moscow", "kk": "Asia/Almaty"}


async def on() -> bool:
    return (await db.kv_get("daily_nudge", "on")) != "off"


async def started() -> bool:
    """The first reminders go out a day after this was first deployed, so the admin can read them (/dailytest) and
    switch them off in the dashboard before anybody gets one."""
    v = await db.kv_get("daily_nudge_from", "")
    if not v:
        v = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        await db.kv_set("daily_nudge_from", v)
    return datetime.now(timezone.utc) >= datetime.fromisoformat(v)


async def candidates(limit: int = 2000) -> list:
    """Reachable, here for two days or more, not subscribed, not told in the last 5-6 days, did not say stop, and
    did not get the donation reminder today. A Russian reader who has not confirmed the notice is left alone."""
    return await db.pool().fetch(
        f"""SELECT u.id, u.lang, COALESCE(u.tz, p.tz) AS tz, u.daily_nudges AS n, p.birth_date, o.sign
            FROM users u LEFT JOIN profiles p ON p.user_id=u.id AND p.is_main
            LEFT JOIN daily_prefs o ON o.user_id=u.id              -- the sign they had before they turned it off
            WHERE NOT u.blocked AND NOT u.daily_nudge_off
              AND u.created_at < now() - interval '2 days'
              AND (u.daily_nudged_at IS NULL OR u.daily_nudged_at < now() - {EVERY})
              AND (u.donate_nudged_at IS NULL OR u.donate_nudged_at < now() - interval '20 hours')
              AND (u.ru_ack_at IS NOT NULL OR (u.lang <> 'ru' AND u.ru_declined_at IS NULL))
              AND NOT EXISTS (SELECT 1 FROM daily_prefs d WHERE d.user_id=u.id AND d.subscribed)
            ORDER BY u.daily_nudged_at NULLS FIRST, u.last_seen DESC LIMIT $1""", limit)


async def claim(uid: int) -> bool:
    return bool(await db.pool().fetchval(
        f"""UPDATE users u SET daily_nudged_at=now(), daily_nudges=daily_nudges+1
            WHERE u.id=$1 AND (u.daily_nudged_at IS NULL OR u.daily_nudged_at < now() - {EVERY}) RETURNING u.id""", uid))


def _sun(bd) -> int:
    from .astro.engine import sun_sign
    return sun_sign(bd.year, bd.month, bd.day)


def _off(lang: str) -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(text=t(lang, "dn_off_btn"), callback_data="dn:off")]


def signs_keyboard(lang: str) -> InlineKeyboardMarkup:
    b = [InlineKeyboardButton(text=f"{SIGN_GLYPH[i]} {sign_name(i, lang)}", callback_data=f"dn:s:{i}") for i in range(12)]
    return InlineKeyboardMarkup(inline_keyboard=[b[i:i + 3] for i in range(0, 12, 3)] + [_off(lang)])


def keyboard(lang: str, sign: int | None) -> InlineKeyboardMarkup:
    if sign is None:
        return signs_keyboard(lang)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "dn_btn"), callback_data="dn:on", style="success")], _off(lang)])


async def _taste(sign: int, lang: str, tz: str) -> str:
    """One line of today's reading for their sign, or "" when the day is not in yet."""
    try:
        data = await content.daily_fresh(datetime.now(ZoneInfo(tz)).date(), lang)
        line = forecasts.daily_brief_html(data, SIGN_KEYS[sign], lang, tz).split("\n")[0] if data else ""
    except Exception as e:
        log.info("daily reminder: no line: %s", e)
        line = ""
    return t(lang, "dn_taste", glyph=SIGN_GLYPH[sign], sign=sign_name(sign, lang), line=line.split(" ", 1)[-1]) if line else ""


async def message(lang: str, n: int, sign: int | None, tz: str) -> str:
    parts = [t(lang, f"dn_{n % VARIANTS + 1}")]
    if sign is not None:
        parts.append(await _taste(sign, lang, tz))
    else:
        parts.append(t(lang, "dn_pick"))
    return "\n\n".join(p for p in parts if p)


def _tz(tz: str | None, lang: str) -> str:
    for z in (tz, LANG_TZ.get(lang), settings.default_tz):
        try:
            if z:
                ZoneInfo(z)
                return z
        except Exception:
            continue
    return "UTC"


async def send_one(bot: Bot, uid: int, lang: str, n: int, sign: int | None, birth_date, tz: str | None) -> bool | None:
    if sign is None and birth_date:
        sign = await asyncio.to_thread(_sun, birth_date)
    return await tg.send(bot, uid, await message(lang, n, sign, _tz(tz, lang)), keyboard(lang, sign))


async def send_nudges(bot: Bot) -> int:
    if not await started() or not await on():
        return 0
    rows = [r for r in await candidates() if _local_hour_ok(_tz(r["tz"], r["lang"]))][:BATCH]
    sent = 0
    for r in rows:
        if not await claim(r["id"]):
            continue
        ok = await send_one(bot, r["id"], r["lang"], r["n"], r["sign"], r["birth_date"], r["tz"])
        if ok is False:
            await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id=$1", r["id"])
        sent += ok is True
        await asyncio.sleep(0.05)
    if sent:
        await db.event(None, "daily_nudge", str(sent))
    return sent


# ───────────── the buttons ─────────────

async def subscribe(uid: int, lang: str, sign: int | None = None) -> dict | None:
    """Turn the daily horoscope on. Time and zone chosen earlier are kept. None = no chart and no sign yet."""
    pool = db.pool()
    main = await pool.fetchrow("SELECT birth_date, tz FROM profiles WHERE user_id=$1 AND is_main", uid)
    old = await pool.fetchrow("SELECT sign, follow_main FROM daily_prefs WHERE user_id=$1", uid)
    follow = False
    if sign is None and old:            # subscribed before: back to what they had
        sign, follow = old["sign"], old["follow_main"]
    elif sign is None and main:
        sign, follow = await asyncio.to_thread(_sun, main["birth_date"]), True
    if sign is None:
        return None
    tz = _tz(await pool.fetchval("SELECT tz FROM users WHERE id=$1", uid) or (main and main["tz"]), lang)
    row = await pool.fetchrow(
        """INSERT INTO daily_prefs(user_id,subscribed,send_time,tz,sign,follow_main) VALUES($1,TRUE,'08:00',$2,$3,$4)
           ON CONFLICT(user_id) DO UPDATE SET subscribed=TRUE, sign=EXCLUDED.sign, follow_main=EXCLUDED.follow_main
           RETURNING send_time, tz, sign""", uid, tz, sign, follow)
    await pool.execute("UPDATE users SET tz=COALESCE(tz,$2) WHERE id=$1", uid, row["tz"])
    await db.event(uid, "daily_on", "reminder")
    from . import scheduler
    scheduler.invalidate()
    return dict(row)


async def _strip(c: CallbackQuery, kb=None) -> None:
    try:
        await c.message.edit_reply_markup(reply_markup=kb)
    except Exception as e:
        log.info("daily reminder buttons: %s", e)


@router.callback_query(F.data.startswith("dn:"))
async def cb(c: CallbackQuery):
    from .bot.handlers import app_button, lang_of
    uid, (_, act, *arg) = c.from_user.id, c.data.split(":")
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) or lang_of(c.from_user.language_code)
    if act == "off":
        await db.pool().execute("UPDATE users SET daily_nudge_off=TRUE WHERE id=$1", uid)
        await c.answer()
        await _strip(c)
        return await c.message.answer(t(lang, "dn_off_ok"))
    sign = int(arg[0]) if act == "s" and arg and arg[0].isdigit() and int(arg[0]) < 12 else None
    row = await subscribe(uid, lang, sign)
    await c.answer()
    if row is None:                     # the chart was deleted since the reminder: ask for the sign
        return await _strip(c, signs_keyboard(lang))
    await _strip(c)
    btn = app_button(lang, "#daily")
    btn.text = t(lang, "dn_set")
    await c.message.answer(t(lang, "dn_ok", glyph=SIGN_GLYPH[row["sign"]], sign=sign_name(row["sign"], lang), time=row["send_time"],
                             tz=escape(row["tz"])), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn]]))
