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
