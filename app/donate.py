"""Support the bot: a Stars donation that unlocks nothing, from the bot (/donate) or the Mini App.

Telegram does not let anyone send a gift to a bot, so a gift goes to an account or channel the admin
names (kv "gift_url", a t.me link); the gift button stays hidden while it is empty."""
from __future__ import annotations

import re

from aiogram import Bot
from aiogram.types import LabeledPrice
from fastapi import APIRouter, Depends, HTTPException, Request

from . import db
from .api import current_user

router = APIRouter(prefix="/api")

AMOUNTS = (50, 100, 250, 500, 1000)
MIN_STARS, MAX_STARS = 1, 10000          # Telegram's limit for one Stars invoice
PREFIX = "donate:"
GIFT_RE = re.compile(r"^https://t\.me/[A-Za-z0-9_]{4,64}/?$")


def payload(uid: int) -> str:
    return f"{PREFIX}{uid}"


def valid_amount(n) -> bool:
    return isinstance(n, int) and not isinstance(n, bool) and MIN_STARS <= n <= MAX_STARS


def is_donation(p: str | None) -> bool:
    return (p or "").startswith(PREFIX)


async def gift_url() -> str:
    v = (await db.kv_get("gift_url", "") or "").strip()
    return v if GIFT_RE.match(v) else ""


def clean_gift_url(v: str) -> str:
    """'' clears it; a bare @name or t.me/name becomes https://t.me/name; anything else is refused."""
    v = (v or "").strip()
    if not v:
        return ""
    v = re.sub(r"^@", "https://t.me/", v)
    v = re.sub(r"^(https?://)?(www\.)?t(elegram)?\.me/", "https://t.me/", v)
    if not GIFT_RE.match(v):
        raise ValueError("gift_url")
    return v.rstrip("/")


async def invoice_link(bot: Bot, uid: int, lang: str, stars: int) -> str:
    from .bot.texts import t
    return await bot.create_invoice_link(
        title=t(lang, "don_title"), description=t(lang, "don_desc"),
        payload=payload(uid), currency="XTR",
        prices=[LabeledPrice(label=t(lang, "don_title"), amount=stars)])


async def record(uid: int, sp) -> bool:
    """Store the donation once (Telegram may deliver the update twice). True when it is new."""
    r = await db.pool().execute(
        """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
           VALUES($1,$2,$3,$4,FALSE,FALSE,NULL) ON CONFLICT(charge_id) DO NOTHING""",
        uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload)
    return not r.endswith(" 0")


async def totals(days: int | None = None) -> dict:
    where = "payload LIKE 'donate:%' AND NOT refunded" + (f" AND created_at > now() - interval '{int(days)} days'" if days else "")
    row = await db.pool().fetchrow(
        f"SELECT count(*) n, count(DISTINCT user_id) people, coalesce(sum(stars),0) stars FROM payments WHERE {where}")
    return dict(row)


@router.get("/donate")
async def donate_info(_: dict = Depends(current_user)):
    return {"amounts": list(AMOUNTS), "min": MIN_STARS, "max": MAX_STARS, "gift_url": await gift_url()}


@router.post("/donate/invoice")
async def donate_invoice(request: Request, body: dict | None = None, user: dict = Depends(current_user)):
    stars = (body or {}).get("stars")
    if not valid_amount(stars):
        raise HTTPException(400, "stars")
    return {"link": await invoice_link(request.app.state.bot, user["id"], user["lang"], stars)}


# ───────────── the "would you like to support the bot?" reminder ─────────────
# At most once every NUDGE_DAYS per person, enforced in the database (a claim before sending), so a
# restart, a second instance or a retry can never send it twice inside the window.

NUDGE_DAYS = 15
NUDGE_BATCH = 300                 # per run; the six-hourly job spreads a big audience over the day
NUDGE_HOURS = range(10, 21)       # local time, so nobody is woken up


async def nudge_on() -> bool:
    return (await db.kv_get("donate_nudge", "on")) != "off"


def _local_hour_ok(tz: str | None, now=None) -> bool:
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    from .config import settings
    now = now or datetime.now(timezone.utc)
    try:
        z = ZoneInfo(tz or settings.default_tz)
    except Exception:
        z = ZoneInfo(settings.default_tz)
    return now.astimezone(z).hour in NUDGE_HOURS


async def nudge_candidates(limit: int = 2000) -> list:
    """Active, not new, not reminded in the last 15 days, and no donation in the last 15 days."""
    return await db.pool().fetch(
        f"""SELECT u.id, u.lang, u.tz FROM users u
            WHERE NOT u.blocked
              AND u.last_seen > now() - interval '30 days'
              AND u.created_at < now() - interval '3 days'
              AND (u.donate_nudged_at IS NULL OR u.donate_nudged_at < now() - interval '{NUDGE_DAYS} days')
              AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.user_id=u.id AND p.payload LIKE 'donate:%'
                              AND p.created_at > now() - interval '{NUDGE_DAYS} days')
            ORDER BY u.donate_nudged_at NULLS FIRST, u.last_seen DESC LIMIT $1""", limit)


async def claim_nudge(ids: list[int]) -> list[int]:
    rows = await db.pool().fetch(
        f"""UPDATE users SET donate_nudged_at=now() WHERE id = ANY($1::bigint[])
              AND (donate_nudged_at IS NULL OR donate_nudged_at < now() - interval '{NUDGE_DAYS} days')
            RETURNING id""", ids)
    return [r["id"] for r in rows]


async def send_nudges(bot: Bot) -> int:
    import asyncio
    import logging
    from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
    from .bot.handlers import donate_keyboard
    from .bot.texts import t
    if not await nudge_on():
        return 0
    rows = [r for r in await nudge_candidates() if _local_hour_ok(r["tz"])][:NUDGE_BATCH]
    if not rows:
        return 0
    lang_of = {r["id"]: r["lang"] for r in rows}
    sent = 0
    for uid in await claim_nudge(list(lang_of)):
        lang = lang_of[uid]
        for _ in range(2):
            try:
                await bot.send_message(uid, t(lang, "don_nudge"), reply_markup=await donate_keyboard(lang))
                sent += 1
                break
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after + 1)
            except TelegramForbiddenError:
                await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id=$1", uid)
                break
            except Exception as e:
                logging.getLogger(__name__).warning("donate nudge to %s failed: %s", uid, e)
                break
        await asyncio.sleep(0.05)
    if sent:
        await db.event(None, "donate_nudge", str(sent))
    return sent
