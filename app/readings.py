"""Paid readings with astrologers ("readers"): the bot's own astrologer and approved partners.

Readers keep a public card and a list of services. Partners edit them freely, but every change waits as
a draft until the admin approves it. Users book a service in Stars for one of their charts; the
astrologer delivers in the bot chat (text, voice notes, files); every delivered part is stored and
copied to the admin as an archive; a partner's first deliveries are held for the admin's review.
A reader with max_open unfinished orders stops taking bookings until some are delivered, and a paid
order not delivered in time is refunded automatically.

Prices are set in US dollars and charged in Stars at kv stars_per_usd (default: what a developer nets
per Star when withdrawing, about $0.013, so $100 ≈ 7,700 Stars)."""
from __future__ import annotations

import json
import logging
import math
import re
import secrets
from datetime import date, datetime, time, timedelta, timezone

from . import db
from .config import settings

log = logging.getLogger("readings")
TERMS_VERSION = "2026-12-04"
OPEN = ("paid", "review")                       # unfinished orders: count towards max_open
LANGS = ("ar", "en")                           # booking languages offered for now
DELIVERY = ("report", "messages", "voice", "mixed")
DEFAULT_RATE = 77                               # Stars per USD


async def rate() -> int:
    v = await db.kv_get("stars_per_usd", str(DEFAULT_RATE))
    return int(v) if v.isdigit() and 10 <= int(v) <= 500 else DEFAULT_RATE


def to_stars(usd: float, per_usd: int) -> int:
    return max(1, int(math.ceil(float(usd) * per_usd / 10.0)) * 10)     # round up to tens


# ───────────── validation ─────────────

def _s(v, n: int) -> str:
    return re.sub(r"[\x00-\x08\x0b-\x1f]", "", str(v or "")).strip()[:n]


def clean_card(d: dict) -> dict:
    langs = [x for x in (d.get("languages") or []) if x in LANGS][:6]
    hours = int(d.get("response_hours") or 72)
    card = {
        "name": _s(d.get("name"), 60),
        "bio": _s(d.get("bio"), 1200),
        "specialties": [_s(x, 40) for x in (d.get("specialties") or []) if _s(x, 40)][:8],
        "languages": langs or ["ar"],
        "style": _s(d.get("style"), 600),           # how they read: schools, techniques, tone
        "length": _s(d.get("length"), 120),         # typical length of a reading
        "delivery": [x for x in (d.get("delivery") or []) if x in DELIVERY][:4] or ["messages"],
        "response_hours": max(24, min(336, hours)),
    }
    if not card["name"]:
        raise ValueError("name")
    return card


def clean_services(items: list) -> list[dict]:
    out = []
    for it in (items or [])[:12]:
        title = _s(it.get("title"), 80)
        if not title:
            continue
        try:
            usd = round(float(it.get("price_usd")), 2)
        except (TypeError, ValueError):
            raise ValueError("price")
        if not 5 <= usd <= 2000:
            raise ValueError("price")
        out.append({"id": _s(it.get("id"), 12) or secrets.token_hex(4), "title": title,
                    "description": _s(it.get("description"), 600), "price_usd": usd,
                    "delivery": it.get("delivery") if it.get("delivery") in DELIVERY else "messages",
                    "length": _s(it.get("length"), 80), "active": it.get("active", True) is not False})
    return out


# ───────────── readers ─────────────

async def by_user(uid: int):
    return await db.pool().fetchrow("SELECT * FROM readers WHERE user_id=$1", uid)


async def by_id(rid: int):
    return await db.pool().fetchrow("SELECT * FROM readers WHERE id=$1", rid)


COMMISSION = 25     # the bot's share; covers Telegram's affiliate program (up to 20%) when a buyer came through it


async def ensure(uid: int, house: bool = False, commission: int = COMMISSION) -> dict:
    row = await db.pool().fetchrow(
        """INSERT INTO readers(user_id,is_house,commission_pct,review_left) VALUES($1,$2,$3,$4)
           ON CONFLICT (user_id) DO UPDATE SET user_id=EXCLUDED.user_id RETURNING *""",
        uid, house, 0 if house else commission, 0 if house else 3)
    return dict(row)


async def open_count(rid: int) -> int:
    return await db.pool().fetchval("SELECT count(*) FROM reading_orders WHERE reader_id=$1 AND status = ANY($2::text[])",
                                    rid, list(OPEN))


def _jl(v):
    return json.loads(v) if isinstance(v, str) else (v if v is not None else None)


async def public(row, per_usd: int | None = None) -> dict:
    per_usd = per_usd or await rate()
    card, services = _jl(row["card"]) or {}, _jl(row["services"]) or []
    n = await open_count(row["id"])
    return {"id": row["id"], "house": row["is_house"], "card": card, "has_photo": row["photo"] is not None,
            "available": row["status"] == "active" and n < row["max_open"],
            "services": [{**s, "stars": to_stars(s["price_usd"], per_usd)} for s in services if s.get("active", True)],
            "rating": await _rating(row["id"])}


async def _rating(rid: int) -> dict:
    r = await db.pool().fetchrow("SELECT avg(rating)::float AS a, count(rating) AS n FROM reading_orders WHERE reader_id=$1",
                                 rid)
    return {"avg": round(r["a"], 1) if r["a"] else None, "count": r["n"]}


async def listing(lang: str | None) -> list[dict]:
    rows = await db.pool().fetch("SELECT * FROM readers WHERE status='active' ORDER BY is_house DESC, id")
    per_usd = await rate()
    out = []
    for r in rows:
        card = _jl(r["card"]) or {}
        if lang and lang != "all" and lang not in card.get("languages", []):
            continue
        out.append(await public(r, per_usd))
    return out


async def save_draft(uid: int, card: dict, services: list, is_admin: bool) -> str:
    """Admins (and the house reader) publish at once; partners' edits wait for approval.
    Returns 'published' or 'pending'."""
    r = await by_user(uid)
    if not r:
        raise LookupError("reader")
    card, services = clean_card(card), clean_services(services)
    if is_admin or r["is_house"]:
        await db.pool().execute(
            """UPDATE readers SET card=$2::jsonb, services=$3::jsonb, draft=NULL, draft_status=NULL, draft_note=NULL,
               photo = coalesce(photo_draft, photo), photo_draft=NULL,
               status = CASE WHEN status='draft' THEN 'active' ELSE status END WHERE id=$1""",
            r["id"], json.dumps(card, ensure_ascii=False), json.dumps(services, ensure_ascii=False))
        return "published"
    await db.pool().execute(
        "UPDATE readers SET draft=$2::jsonb, draft_status='pending', draft_note=NULL WHERE id=$1",
        r["id"], json.dumps({"card": card, "services": services}, ensure_ascii=False))
    return "pending"


async def approve(rid: int) -> bool:
    r = await by_id(rid)
    if not r or not r["draft"]:
        return False
    d = _jl(r["draft"])
    await db.pool().execute(
        """UPDATE readers SET card=$2::jsonb, services=$3::jsonb, draft=NULL, draft_status=NULL,
           photo = coalesce(photo_draft, photo), photo_draft=NULL,
           status = CASE WHEN status='draft' THEN 'active' ELSE status END WHERE id=$1""",
        rid, json.dumps(d["card"], ensure_ascii=False), json.dumps(d["services"], ensure_ascii=False))
    return True


async def reject(rid: int, note: str = "") -> bool:
    r = await db.pool().execute("UPDATE readers SET draft_status='rejected', draft_note=$2 WHERE id=$1 AND draft IS NOT NULL",
                                rid, note[:500])
    return r.endswith(" 1")


def diff_text(r) -> str:
    """A short summary of a pending draft for the admin."""
    d = _jl(r["draft"]) or {}
    card, old = d.get("card", {}), _jl(r["card"]) or {}
    lines = [f"🗂 تعديل بطاقة الشريك #{r['id']}: <b>{_e(card.get('name'))}</b>"]
    for k, label in (("bio", "النبذة"), ("style", "الأسلوب"), ("length", "طول القراءة"), ("languages", "اللغات"),
                     ("specialties", "التخصصات"), ("delivery", "شكل التسليم"), ("response_hours", "مدة الرد (ساعة)")):
        if card.get(k) != old.get(k):
            v = ", ".join(card[k]) if isinstance(card.get(k), list) else card.get(k)
            lines.append(f"• {label}: {_e(str(v))[:300]}")
    old_s = {s["id"]: s for s in (_jl(r["services"]) or [])}
    for s in d.get("services", []):
        o = old_s.pop(s["id"], None)
        if o != s:
            tag = "جديدة" if not o else "معدّلة"
            lines.append(f"• خدمة {tag}: <b>{_e(s['title'])}</b> · {s['price_usd']}$ · {_e(s['description'])[:200]}")
    for s in old_s.values():
        lines.append(f"• خدمة محذوفة: {_e(s['title'])}")
    if r["photo_draft"] is not None:
        lines.append("• صورة جديدة")
    return "\n".join(lines)


def _e(s) -> str:
    import html
    return html.escape(str(s or ""))


# ───────────── orders ─────────────

def _snapshot(p) -> dict:
    return {"name": p["name"], "birth_date": p["birth_date"].isoformat(),
            "birth_time": p["birth_time"].strftime("%H:%M") if p["birth_time"] else None,
            "city": p["city"], "country": p["country"], "lat": p["lat"], "lng": p["lng"], "tz": p["tz"]}


def snapshot_birth(s: dict):
    """The birth input for a profile snapshot (for the reader's chart view)."""
    from .api import _profile_birth
    row = dict(s)
    row["birth_date"] = date.fromisoformat(s["birth_date"])
    row["birth_time"] = time.fromisoformat(s["birth_time"]) if s.get("birth_time") else None
    return _profile_birth(row)


async def create_order(uid: int, reader_id: int, service_id: str, profile_id: int, question: str, lang: str) -> dict:
    r = await by_id(reader_id)
    if not r or r["status"] != "active":
        raise LookupError("reader")
    if r["user_id"] == uid:
        raise PermissionError("self")
    if await open_count(r["id"]) >= r["max_open"]:
        raise OverflowError("busy")
    svc = next((s for s in (_jl(r["services"]) or []) if s["id"] == service_id and s.get("active", True)), None)
    if not svc:
        raise LookupError("service")
    p = await db.pool().fetchrow("SELECT * FROM profiles WHERE id=$1 AND user_id=$2", profile_id, uid)
    if not p:
        raise LookupError("profile")
    stars = to_stars(svc["price_usd"], await rate())
    row = await db.pool().fetchrow(
        """INSERT INTO reading_orders(user_id,reader_id,service,profile,question,lang,stars,commission_pct,terms_version)
           VALUES($1,$2,$3::jsonb,$4::jsonb,$5,$6,$7,$8,$9) RETURNING *""",
        uid, r["id"], json.dumps(svc, ensure_ascii=False), json.dumps(_snapshot(p), ensure_ascii=False),
        _s(question, 1500), "en" if lang == "en" else "ar", stars, r["commission_pct"], TERMS_VERSION)
    await db.event(uid, "reading_order")
    return dict(row)


async def can_pay(order_id: int, uid: int, amount: int) -> bool:
    o = await db.pool().fetchrow("SELECT * FROM reading_orders WHERE id=$1", order_id)
    if not o or o["user_id"] != uid or o["status"] != "awaiting_payment" or o["stars"] != amount:
        return False
    r = await by_id(o["reader_id"])
    return r["status"] == "active" and await open_count(r["id"]) < r["max_open"]


async def mark_paid(order_id: int, uid: int, sp) -> dict | None:
    """successful_payment. Idempotent; returns the order the first time only."""
    p = db.pool()
    async with p.acquire() as c, c.transaction():
        r = await c.execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES($1,$2,$3,$4,FALSE,FALSE,NULL) ON CONFLICT(charge_id) DO NOTHING""",
            uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload)
        if r.endswith(" 0"):
            return None
        row = await c.fetchrow(
            """UPDATE reading_orders o SET status='paid', charge_id=$2,
                   due_at = now() + make_interval(hours => coalesce((r.card->>'response_hours')::int, 72))
               FROM readers r WHERE o.id=$1 AND r.id=o.reader_id AND o.status='awaiting_payment' RETURNING o.*""",
            order_id, sp.telegram_payment_charge_id)
    return dict(row) if row else None


async def order(order_id: int):
    return await db.pool().fetchrow("SELECT * FROM reading_orders WHERE id=$1", order_id)


async def add_part(order_id: int, kind: str, text: str | None, file_id: str | None, chat: int, msg: int) -> int:
    await db.pool().execute(
        "INSERT INTO reading_parts(order_id,kind,text,file_id,src_chat,src_msg) VALUES($1,$2,$3,$4,$5,$6)",
        order_id, kind, text, file_id, chat, msg)
    return await db.pool().fetchval("SELECT count(*) FROM reading_parts WHERE order_id=$1", order_id)


async def parts(order_id: int):
    return await db.pool().fetch("SELECT * FROM reading_parts WHERE order_id=$1 ORDER BY id", order_id)


async def needs_review(o) -> bool:
    r = await by_id(o["reader_id"])
    return not r["is_house"] and r["review_left"] > 0


async def set_status(order_id: int, status: str, frm: tuple[str, ...]) -> bool:
    extra = ", delivered_at=now()" if status == "delivered" else ""
    r = await db.pool().execute(f"UPDATE reading_orders SET status=$2{extra} WHERE id=$1 AND status = ANY($3::text[])",
                                order_id, status, list(frm))
    return r.endswith(" 1")


async def overdue() -> list[dict]:
    rows = await db.pool().fetch("SELECT * FROM reading_orders WHERE status='paid' AND due_at < now()")
    return [dict(r) for r in rows]


async def ledger(rid: int) -> dict:
    rows = await db.pool().fetch(
        """SELECT id, stars, commission_pct, status, payout, created_at, delivered_at, service->>'title' AS title
           FROM reading_orders WHERE reader_id=$1 AND status IN ('paid','review','delivered') ORDER BY id DESC LIMIT 200""", rid)
    hold = datetime.now(timezone.utc) - timedelta(days=21)
    items, due, held, paid = [], 0, 0, 0
    for r in rows:
        net = r["stars"] * (100 - r["commission_pct"]) // 100
        if r["payout"] == "paid":
            state = "paid"
            paid += net
        elif r["status"] == "delivered" and r["created_at"] < hold:
            state = "due"
            due += net
        else:
            state = "held"
            held += net
        items.append({"id": r["id"], "title": r["title"], "stars": r["stars"], "net": net, "state": state,
                      "commission_pct": r["commission_pct"], "date": r["created_at"].date().isoformat()})
    return {"items": items, "due": due, "held": held, "paid": paid, "usd_per_star": round(1 / await rate(), 4)}


async def mark_payout(rid: int) -> int:
    r = await db.pool().execute(
        """UPDATE reading_orders SET payout='paid', payout_at=now() WHERE reader_id=$1 AND payout='held'
           AND status='delivered' AND created_at < now() - interval '21 days'""", rid)
    return int(r.split()[-1])


# ───────────── the house reader (the bot owner) ─────────────

HOUSE_SERVICES = [
    {"id": "natal", "title": "قراءة الخارطة الولادية", "price_usd": 100, "delivery": "report", "length": "",
     "description": "قراءة شاملة لخارطتك: الشخصية، المسار، العلاقات، المال والمهنة، والدروس الكبيرة، بالغربي والفيدي."},
    {"id": "compat", "title": "قراءة معمّقة للتوافق", "price_usd": 50, "delivery": "report", "length": "",
     "description": "قراءة توافق بين خارطتين: الانجذاب، التواصل، نقاط القوة والاحتكاك، ومستقبل العلاقة."},
    {"id": "year", "title": "توقعات مخصصة لسنة (عبورات + داشات)", "price_usd": 100, "delivery": "report", "length": "",
     "description": "توقعات سنة كاملة لخارطتك: العبورات المهمة شهر بشهر وفترات الداشا الفيدية، مع أفضل الأوقات وأصعبها."},
]


async def seed_house() -> None:
    """Make sure the bot owner is listed as the house astrologer (Arabic only), once."""
    if not settings.admin_ids:
        return
    uid = sorted(settings.admin_ids)[0]
    if await by_user(uid):
        return
    await ensure(uid, house=True)
    card = {"name": "الخيميائي", "bio": "فلكي الخيميائي. قراءات بالعربي تجمع الفلك الغربي والفيدي.",
            "languages": ["ar"], "specialties": ["غربي", "فيدي", "توافق", "توقعات سنوية"],
            "style": "", "length": "", "delivery": ["report"], "response_hours": 120}
    await save_draft(uid, card, HOUSE_SERVICES, is_admin=True)
