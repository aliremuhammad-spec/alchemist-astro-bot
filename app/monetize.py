"""Rewarded-ad tickets, synastry, divisional charts and the Stars premium subscription."""
from __future__ import annotations

import secrets
from html import escape
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.types import LabeledPrice
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from . import db, heavy, paymethods
from .api import _lang, _load_profile, _profile_birth, current_user
from .astro.engine import compute
from .astro.render import indian_svg, synastry_wheel_svg
from .astro.synastry import compute_synastry, synastry_text
from .astro.vargas import VARGAS, varga_chart
from .config import settings

router = APIRouter(prefix="/api")
log = __import__("logging").getLogger("monetize")
SUB_PERIOD = 30 * 24 * 3600  # Telegram allows exactly 30 days for Star subscriptions
PLACEMENTS = {"synastry", "chart"}


async def premium_price() -> int:
    v = await db.kv_get("premium_stars", str(settings.premium_stars))
    return int(v) if v.isdigit() else settings.premium_stars


# prepaid plans: one payment, no auto-renewal (Telegram Star subscriptions can only be 30 days)
PLANS = {"m6": {"days": 180, "months": 6, "stars": 1600}, "y1": {"days": 365, "months": 12, "stars": 2400}}


REFUND_DAYS = 21    # = Telegram's hold before earned Stars can be withdrawn


def refund_policy(payment) -> tuple[bool, str]:
    """(refundable for a change of mind?, Arabic note for the admin).
    Prepaid plans: within REFUND_DAYS of purchase. Monthly renewals and delivered reports: only if the
    service failed (Telegram's terms require a refund when a purchase isn't delivered as advertised)."""
    payload = payment["payload"] or ""
    delta = datetime.now(timezone.utc) - payment["created_at"]
    age = delta.days
    if payload.startswith(("plan:", "donate:")):        # a donation sent by mistake: same window as a plan
        if delta.total_seconds() < REFUND_DAYS * 86400:     # strictly inside the hold, never after Stars unlock
            return True, f"ضمن مهلة الاسترداد ({age} من {REFUND_DAYS} يوم)"
        return False, f"انتهت مهلة الاسترداد (صرلها {age} يوم). استرد بس إذا في عطل حقيقي"
    return False, "بدون استرداد لتغيير الرأي، بس إذا الخدمة أو التقرير ما وصل أو ما اشتغل"


async def plan_price(plan: str) -> int:
    v = await db.kv_get(f"plan_{plan}_stars", "")
    return int(v) if v.isdigit() else PLANS[plan]["stars"]


async def plans_info() -> list[dict]:
    monthly = await premium_price()
    out = []
    for k, p in PLANS.items():
        stars = await plan_price(k)
        full = monthly * p["months"]
        out.append({"id": k, "days": p["days"], "months": p["months"], "stars": stars,
                    "per_month": round(stars / p["months"]),
                    "save": max(0, round(100 * (full - stars) / full)) if full else 0})
    return out


# ───────────── rewarded ads ─────────────
# The app can't prove an ad was watched, so cheating is made slow, capped and visible: the server times each
# view itself, rewards are capped per account and per network address, and accounts whose rewards look scripted
# stop earning for a while and show up in the admin panel.

ANOMALY_DAYS = 7
ANOMALY_MIN = 8          # rewards an account needs in the window before it is judged
_overall: dict = {}      # cached all-users ad mix, refreshed every 10 minutes


def client_ip(request) -> str | None:
    """The visitor's address as Cloudflare (in front of Render) reports it. X-Forwarded-For is not used: Render
    appends to whatever the client sent, so its first entry can be forged. No header -> no per-address cap."""
    h = getattr(request, "headers", None) or {}
    ip = (h.get("cf-connecting-ip") or h.get("true-client-ip") or "").strip()
    return ip[:64] or None


def _ip_hash(ip: str | None) -> str | None:
    if not ip:
        return None
    import hashlib
    import hmac
    return hmac.new(("ads:" + settings.bot_token).encode(), ip.encode(), hashlib.sha256).hexdigest()[:24]


async def _paused(uid: int) -> bool:
    return bool(await db.pool().fetchval(
        "SELECT 1 FROM ad_flags WHERE user_id=$1 AND paused_until > now()", uid))


async def _overall_mix() -> dict:
    now = datetime.now(timezone.utc)
    if _overall.get("at") and (now - _overall["at"]).total_seconds() < 600:
        return _overall
    rows = await db.pool().fetch(
        f"""SELECT provider, count(*) n FROM ad_tickets
            WHERE completed_at > now() - interval '{ANOMALY_DAYS} days' GROUP BY provider""")
    total = sum(r["n"] for r in rows)
    ads = {r["provider"]: r["n"] for r in rows if r["provider"] != "none"}
    _overall.update(at=now, total=total, ads=ads, ad_total=sum(ads.values()),
                    nofill=(total - sum(ads.values())) / total if total else 0.0)
    return _overall


async def _anomaly(uid: int) -> tuple[str, str] | None:
    """Why this account's past week of rewards looks scripted, or None."""
    rows = await db.pool().fetch(
        f"""SELECT provider, count(*) n FROM ad_tickets WHERE user_id=$1
            AND completed_at > now() - interval '{ANOMALY_DAYS} days' GROUP BY provider""", uid)
    mine = {r["provider"]: r["n"] for r in rows}
    total = sum(mine.values())
    if total < ANOMALY_MIN:
        return None
    o = await _overall_mix()
    ads = {k: v for k, v in mine.items() if k != "none"}
    # 1. every reward from one network that most people don't get their ads from
    if len(ads) == 1 and sum(ads.values()) >= ANOMALY_MIN and o["ad_total"] >= 50:
        (p, n), = ads.items()
        share = o["ads"].get(p, 0) / o["ad_total"]
        if share < 0.5:
            return "one_network", f"{n}×{p} ({round(share * 100)}% overall)"
    # 2. far more "no ad available" rewards than everyone else
    nf = mine.get("none", 0)
    if nf >= 4 and nf / total >= max(0.5, 3 * o["nofill"]):
        return "nofill", f"{nf}/{total} nofill ({round(o['nofill'] * 100)}% overall)"
    return None


async def _flag(uid: int, reason: str, detail: str) -> None:
    await db.pool().execute(
        f"""INSERT INTO ad_flags(user_id,reason,detail,paused_until)
            VALUES($1,$2,$3, now() + interval '{settings.ad_pause_hours} hours')
            ON CONFLICT (user_id) DO UPDATE SET reason=$2, detail=$3, flagged_at=now(),
              paused_until=EXCLUDED.paused_until, cleared_by=NULL""", uid, reason, detail)
    log.warning("ad rewards paused for %s: %s %s", uid, reason, detail)


class AdStart(BaseModel):
    placement: str


@router.post("/ads/start")
async def ad_start(body: AdStart, request: Request, user: dict = Depends(current_user)):
    if body.placement not in PLACEMENTS:
        raise HTTPException(400, "placement")
    uid = user["id"]
    if await _paused(uid):
        raise HTTPException(403, "ad_paused")
    n = await db.pool().fetchval(
        "SELECT count(*) FROM ad_tickets WHERE user_id=$1 AND created_at > now() - interval '1 day'", uid)
    if n >= settings.ad_daily_cap * 2:
        raise HTTPException(429, "daily_limit")
    # one open ticket at a time: a new one voids any earlier ticket that never finished
    await db.pool().execute(
        """UPDATE ad_tickets SET used_at=now(), provider='abandoned'
           WHERE user_id=$1 AND completed_at IS NULL AND used_at IS NULL""", uid)
    tid = secrets.token_urlsafe(16)
    await db.pool().execute("INSERT INTO ad_tickets(id,user_id,placement,ip_hash) VALUES($1,$2,$3,$4)",
                            tid, uid, body.placement, _ip_hash(client_ip(request)))
    await db.pool().execute("INSERT INTO ad_events(user_id,provider,placement,status) VALUES($1,'-',$2,'requested')",
                            uid, body.placement)
    return {"ticket": tid, "min_seconds": settings.ad_min_seconds}


class AdDone(BaseModel):
    ticket: str
    provider: str          # adexium | tads | onclicka | monetag | adsgram | none
    status: str            # completed | skipped | nofill


@router.post("/ads/complete")
async def ad_complete(body: AdDone, user: dict = Depends(current_user)):
    uid = user["id"]
    t = await db.pool().fetchrow("SELECT * FROM ad_tickets WHERE id=$1 AND user_id=$2", body.ticket, uid)
    if not t or t["completed_at"] or t["used_at"]:
        raise HTTPException(400, "ticket")
    provider = body.provider[:20]
    status = body.status[:20]
    secs = (datetime.now(timezone.utc) - t["created_at"]).total_seconds()

    async def record(st: str) -> None:
        await db.pool().execute("INSERT INTO ad_events(user_id,provider,placement,status) VALUES($1,$2,$3,$4)",
                                uid, provider, t["placement"], st)

    async def close() -> None:
        await db.pool().execute("UPDATE ad_tickets SET used_at=now() WHERE id=$1", body.ticket)

    if secs > settings.ad_ticket_ttl:
        await record("expired"); await close()
        raise HTTPException(400, "ticket_expired")
    if status == "completed" and secs < settings.ad_min_seconds:
        await record("rejected_fast")
        raise HTTPException(400, "too_fast")
    if status not in ("completed", "nofill"):
        await record(status); await close()
        return {"granted": False}
    if await _paused(uid):
        await record("paused"); await close()
        raise HTTPException(403, "ad_paused")
    granted_today = await db.pool().fetchval(
        "SELECT count(*) FROM ad_tickets WHERE user_id=$1 AND completed_at > now() - interval '1 day'", uid)
    if granted_today >= settings.ad_daily_cap:
        await record("capped"); await close()
        raise HTTPException(429, "daily_limit")
    if t["ip_hash"]:
        by_ip = await db.pool().fetchval(
            "SELECT count(*) FROM ad_tickets WHERE ip_hash=$1 AND completed_at > now() - interval '1 day'", t["ip_hash"])
        if by_ip >= settings.ad_ip_daily_cap:
            await record("capped_ip"); await close()
            raise HTTPException(429, "daily_limit")
    if status == "nofill":
        used = await db.pool().fetchval(
            """SELECT count(*) FROM ad_tickets WHERE user_id=$1 AND provider='none'
               AND completed_at > now() - interval '1 day'""", uid)
        if used >= settings.nofill_daily_cap:
            await record("nofill_capped"); await close()
            raise HTTPException(429, "nofill_limit")
        provider = "none"
    why = await _anomaly(uid)
    if why:
        await _flag(uid, *why)
        await record("paused"); await close()
        raise HTTPException(403, "ad_paused")
    await record(status)
    await db.pool().execute("UPDATE ad_tickets SET completed_at=now(), provider=$2, secs=$3 WHERE id=$1",
                            body.ticket, provider, secs)
    return {"granted": True}


async def _consume_ticket(uid: int, ticket: str | None) -> None:
    if uid in settings.admin_ids or await db.is_premium(uid):
        return  # premium users never see ads
    if not ticket:
        raise HTTPException(402, "ad_required")
    r = await db.pool().execute(
        """UPDATE ad_tickets SET used_at=now() WHERE id=$1 AND user_id=$2 AND placement='synastry'
           AND completed_at IS NOT NULL AND used_at IS NULL""", ticket, uid)
    if r.endswith(" 0"):
        raise HTTPException(402, "ad_required")


# ───────────── synastry ─────────────

class SynIn(BaseModel):
    a: int
    b: int
    ticket: str | None = None
    theme: str = "dark"
    lang: str | None = None


@router.post("/synastry")
async def synastry(body: SynIn, user: dict = Depends(current_user)):
    from .ratelimit import check
    check(user["id"], "synastry")
    if body.a == body.b:
        raise HTTPException(400, "same_profile")
    pa = await _load_profile(body.a, user["id"])
    pb = await _load_profile(body.b, user["id"])
    await _consume_ticket(user["id"], body.ticket)
    lang = _lang(body.lang, user)
    ba, bb = _profile_birth(pa), _profile_birth(pb)
    s = await heavy.run(compute_synastry, ba, bb)
    svg = await heavy.run(synastry_wheel_svg, s["_data"], "light" if body.theme == "light" else "dark")
    await db.event(user["id"], "synastry")
    out = {"names": s["names"], "score": s["score"], "aspects": s["aspects"][:30],
           "text": synastry_text(s, lang), "svg": svg.split("?>", 1)[-1], "a": body.a, "b": body.b}
    from .astro import compat
    member = await _is_member(user["id"])
    if compat.ready():
        r = await heavy.run(_compat_analysis, ba, bb, [pa["name"], pb["name"]], lang, await footer_ctx())
        if member:
            out["compat"] = _slim(r)
        else:
            out["compat_teaser"] = {
                "overall": r["overall"], "band": (r["overall_entry"] or {}).get("title"),
                "summary": (r["overall_entry"] or {}).get("summary"),
                "dimensions": [{"key": d["key"], "level": d["level"]} for d in r["dimensions"]]}
    if member:
        if not compat.ready():
            from .astro.synastry_detail import detail
            d = await heavy.run(detail, ba, bb, s)
            d.pop("_charts", None)
            out["detail"] = d
        out["report_quota"] = await synastry_quota(user["id"])
    else:
        out["locked"] = True
        out["report_quota"] = await synastry_quota(user["id"])     # a single report can still be bought
    return out


def _slim(r: dict) -> dict:
    """The app shows the strongest items; the PDF keeps everything."""
    r = dict(r)
    r["aspects"] = r["aspects"][:12]
    r["composite"] = {"asc": r["composite"]["asc"],
                      "planets": [{k: v for k, v in p.items() if k != "house_entry"} for p in r["composite"]["planets"][:7]]}
    return r


def _compat_analysis(ba, bb, names, lang, fctx):
    from .astro import compat
    from .astro.engine import compute as _compute
    return compat.analyse(_compute(ba), _compute(bb), tuple(names), lang, footer_ctx=fctx)


async def footer_ctx() -> dict:
    """Placeholders of the compatibility database's mandatory footer."""
    booking = await db.kv_get("booking_command", "")
    return {"booking": booking or None, "instagram": f"@{settings.instagram_main}" if settings.instagram_main else None}


async def _is_member(uid: int) -> bool:
    return uid in settings.admin_ids or await db.is_premium(uid)


async def synastry_quota(uid: int) -> dict:
    from . import founders
    q = await founders.quota(uid, "synastry")
    return {**q, "used": q["used"], "limit": q["limit"]}


async def syn_report_price() -> int:
    v = await db.kv_get("syn_report_stars", "50")
    return int(v) if v.isdigit() else 50


# ───────────── premium: divisional charts ─────────────

@router.get("/vargas")
async def vargas_list(lang: str = "ar"):
    return [{"n": n, "name": v[0], "ar": v[1], "about": v[2]} for n, v in VARGAS.items()]


@router.get("/profiles/{pid}/varga/{n}")
async def profile_varga(pid: int, n: int, style: str = "north", theme: str = "dark", lang: str | None = None,
                        user: dict = Depends(current_user)):
    from .ratelimit import check
    check(user["id"], "view")
    if n not in VARGAS:
        raise HTTPException(400, "varga")
    if n not in (1, 9) and not await db.is_premium(user["id"]):  # D9 is a free taste
        raise HTTPException(402, "premium_required")
    p = await _load_profile(pid, user["id"])
    c = await heavy.run(compute, _profile_birth(p))
    vc = varga_chart(c, n)
    svg = indian_svg(c, "south" if style == "south" else "north", _lang(lang, user),
                     "light" if theme == "light" else "dark", vc)
    return {"n": n, "svg": svg, "lagna": vc["lagna"], "points": vc["points"]}


# ───────────── premium: Stars subscription ─────────────

@router.get("/premium")
async def premium_info(user: dict = Depends(current_user)):
    row = await db.pool().fetchrow(
        "SELECT source, ends_at FROM subscriptions WHERE user_id=$1 AND ends_at > now() ORDER BY ends_at DESC LIMIT 1",
        user["id"])
    return {"active": bool(row), "until": row["ends_at"].isoformat() if row else None,
            "source": row["source"] if row else None, "stars": await premium_price(),
            "plans": await plans_info(),
            "recurring": bool(await db.pool().fetchval(
                """SELECT 1 FROM payments p JOIN subscriptions s ON s.charge_id=p.charge_id
                   WHERE p.user_id=$1 AND p.recurring AND NOT p.refunded AND s.ends_at > now() LIMIT 1""", user["id"])),
            "resellers": paymethods.localized(await paymethods.load(), user["lang"])}


@router.post("/premium/invoice")
async def premium_invoice(request: Request, body: dict | None = None, user: dict = Depends(current_user)):
    bot: Bot = request.app.state.bot
    lang = user["lang"]
    plan = (body or {}).get("plan") or "m1"
    if plan in PLANS:
        p = PLANS[plan]
        ar_len = "6 أشهر" if p["months"] == 6 else "سنة كاملة"
        en_len = "6 months" if p["months"] == 6 else "1 year"
        link = await bot.create_invoice_link(
            title=f"الخيميائي المميز · {ar_len}" if lang == "ar" else f"Alchemist Premium · {en_len}",
            description=(f"المميز لمدة {ar_len} بدفعة وحدة وبدون تجديد تلقائي: الخرائط الفرعية D2–D60، التوافق بلا إعلانات، "
                         "تقارير شهرية، وكل المزايا المميزة القادمة. بتنضاف لاشتراكك الحالي إذا عندك. "
                         f"قابلة للاسترداد خلال {REFUND_DAYS} يوم من الشراء عبر /paysupport."
                         if lang == "ar" else
                         f"Premium for {en_len}, one payment, no auto-renewal: divisional charts D2–D60, ad-free synastry, "
                         "monthly reports and all upcoming premium features. Added on top of any current subscription. "
                         f"Refundable within {REFUND_DAYS} days of purchase via /paysupport."),
            payload=f"plan:{plan}:{user['id']}",
            currency="XTR",
            prices=[LabeledPrice(label=f"Premium {en_len}", amount=await plan_price(plan))],
        )
        return {"link": link}
    if plan != "m1":
        raise HTTPException(400, "plan")
    link = await bot.create_invoice_link(
        title="الخيميائي المميز" if lang == "ar" else "Alchemist Premium",
        description=("اشتراك شهري: الخرائط الفرعية D2–D60، التوافق بلا إعلانات، ملفات غير محدودة، والمزايا المميزة القادمة."
                     if lang == "ar" else
                     "Monthly: divisional charts D2–D60, ad-free synastry, unlimited profiles, and upcoming premium features."),
        payload=f"premium:{user['id']}",
        currency="XTR",
        prices=[LabeledPrice(label="Premium", amount=await premium_price())],
        subscription_period=SUB_PERIOD,
    )
    return {"link": link}


async def record_payment(uid: int, sp) -> None:
    """Called from the bot's successful_payment handler (first payment and every renewal).
    Idempotent: Telegram may deliver the same update twice."""
    expires = getattr(sp, "subscription_expiration_date", None)
    if isinstance(expires, int):
        expires = datetime.fromtimestamp(expires, timezone.utc)
    if expires is None:
        from datetime import timedelta
        expires = datetime.now(timezone.utc) + timedelta(seconds=SUB_PERIOD)
    async with db.pool().acquire() as c, c.transaction():
        await c.execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(charge_id) DO NOTHING""",
            uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload,
            getattr(sp, "is_recurring", None), getattr(sp, "is_first_recurring", None), expires)
        await c.execute(
            """INSERT INTO subscriptions(user_id,source,ends_at,charge_id) VALUES($1,'stars',$2,$3)
               ON CONFLICT (charge_id) WHERE charge_id IS NOT NULL DO NOTHING""",
            uid, expires, sp.telegram_payment_charge_id)


async def record_plan_payment(bot: Bot, uid: int, sp) -> dict:
    """Prepaid plan: add its days after the current premium end, and stop a monthly auto-renewal so
    the user is not charged twice."""
    from datetime import timedelta
    plan = sp.invoice_payload.split(":")[1]
    days = PLANS[plan]["days"]
    p = db.pool()
    async with p.acquire() as c, c.transaction():
        await c.execute("SELECT pg_advisory_xact_lock(7101, $1::int)", uid % 2_000_000_000)   # one stacking at a time
        await c.execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES($1,$2,$3,$4,FALSE,FALSE,NULL) ON CONFLICT(charge_id) DO NOTHING""",
            uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload)
        if await c.fetchval("SELECT 1 FROM subscriptions WHERE charge_id=$1", sp.telegram_payment_charge_id):
            return {"plan": plan, "until": None, "stopped_renewal": False}     # duplicate update
        now = datetime.now(timezone.utc)
        current = await c.fetchval("SELECT max(ends_at) FROM subscriptions WHERE user_id=$1 AND ends_at > now()", uid)
        start = max(now, current) if current else now
        until = start + timedelta(days=days)
        await c.execute("INSERT INTO subscriptions(user_id,source,starts_at,ends_at,charge_id,note) VALUES($1,'stars',$2,$3,$4,$5)",
                        uid, start, until, sp.telegram_payment_charge_id, f"plan {plan}")
    stopped = False
    rows = await p.fetch(
        """SELECT p.charge_id FROM payments p JOIN subscriptions s ON s.charge_id=p.charge_id
           WHERE p.user_id=$1 AND p.recurring AND NOT p.refunded AND s.ends_at > now() ORDER BY p.created_at DESC""", uid)
    for r in rows:
        try:
            await bot.edit_user_star_subscription(user_id=uid, telegram_payment_charge_id=r["charge_id"], is_canceled=True)
            stopped = True
            break
        except Exception as e:  # already cancelled, or not the subscription's charge id
            log.info("cancel renewal %s: %s", r["charge_id"], e)
    return {"plan": plan, "until": until, "stopped_renewal": stopped}


# ───────────── PDF report (premium) ─────────────



def _place(p: dict, lang: str, country_name: str | None) -> tuple[str, str]:
    """City and country written in the report's language (not the language the profile was saved in)."""
    from .astro import geo
    row = geo.city_by_id(p["country"], p["city_id"]) if p.get("city_id") else None
    city = ((row.get("ar") if lang == "ar" else None) or row["name"]) if row else p["city"]
    cn = (country_name or "").strip()
    if not cn or len(cn) > 60 or any(ch in cn for ch in "<>{}"):
        cn = next((x["name"] for x in geo.countries() if x["iso"] == p["country"]), p["country"]) if lang != "ar" else p["country"]
    return city, cn


@router.post("/profiles/{pid}/report")
async def profile_report(pid: int, request: Request, body: dict | None = None, user: dict = Depends(current_user)):
    """Queue the astrological report; the worker builds it and sends it to the user's chat."""
    from . import founders, interp, reports
    from .report.builder import build_pdf

    uid = user["id"]
    try:
        paid_with = await founders.decide(uid, "natal")
    except PermissionError as e:
        raise HTTPException(402, str(e))
    if not interp.ready():
        raise HTTPException(503, "report_unavailable")
    if reports.busy(uid):
        raise HTTPException(429, "report_in_progress")
    p = await _load_profile(pid, uid)
    lang = _lang((body or {}).get("lang"), user)
    style = (body or {}).get("style") or p["indian_style"]
    birth, place = _profile_birth(p), _place(p, lang, (body or {}).get("country_name"))
    safe = "".join(ch for ch in p["name"] if ch.isalnum() or ch in " _-").strip().replace(" ", "_") or "chart"
    n = escape(p["name"])
    caption = {"ar": f"📄 التقرير الفلكي لخارطة <b>{n}</b>\nمن الخيميائي 🜍",
               "ru": f"📄 Астрологический отчёт: <b>{n}</b>\nот Алхимика 🜍",
               "kk": f"📄 Астрологиялық есеп: <b>{n}</b>\nАлхимиктен 🜍"}.get(
        lang, f"📄 Astrological report: <b>{n}</b>\nfrom The Alchemist 🜍")

    def build():
        c = compute(birth)
        c["meta"]["city"], c["meta"]["country"] = place
        return build_pdf(c, lang, style), f"Alchemist_astrological_report_{safe}.pdf", caption

    async def done():
        if paid_with == "credit":
            await db.pool().execute("UPDATE users SET report_credits=greatest(report_credits-1,0) WHERE id=$1", uid)
        await db.pool().execute("INSERT INTO report_log(user_id,kind,paid_with) VALUES($1,'natal',$2)", uid, paid_with)
        await db.event(uid, "report_sent")

    pos = await reports.enqueue(reports.Job(uid, "natal", lang, build, done))
    return {"queued": True, "position": pos, "paid_with": paid_with, "quota": await founders.quota(uid, "natal")}


@router.post("/report/invoice")
async def natal_report_invoice(request: Request, user: dict = Depends(current_user)):
    """One astrological report bought on its own: members after their monthly allowance, or anyone
    without a subscription (at the higher single-report price)."""
    from . import founders
    q = await founders.quota(user["id"], "natal")
    bot: Bot = request.app.state.bot
    ar = user["lang"] == "ar"
    link = await bot.create_invoice_link(
        title=("تقرير فلكي إضافي" if ar else "Extra astrological report") if q["tier"] else
              ("تقرير فلكي PDF" if ar else "Astrological PDF report"),
        description=("تقرير فلكي PDF مفصّل (غربي + فيدي) لخارطة من اختيارك." if ar
                     else "One detailed astrological PDF report (Western + Vedic) for a chart of your choice."),
        payload=f"natrep:{user['id']}", currency="XTR", prices=[LabeledPrice(label="Report", amount=q["price"])])
    return {"link": link, "stars": q["price"]}


# ───────────── weekly electional picks (premium) ─────────────

@router.get("/weekly")
async def weekly(tz: str = "Asia/Damascus", lang: str | None = None, user: dict = Depends(current_user)):
    from zoneinfo import available_timezones

    from . import content, forecasts
    lg = _lang(lang, user)
    data = await content.weekly_current(lg)
    if not data:
        return {"available": False}
    head = {"available": True, "week_start": data["week_start"], "week_end": data.get("week_end")}
    # the general weekly picks are free for everyone; a personal, chart-based version will be the paid one
    tz = tz if tz in available_timezones() else "Asia/Damascus"
    await db.event(user["id"], "weekly_view")
    return {**head, "locked": False, **forecasts.weekly_view(data, tz, lg)}



# ───────────── compatibility report (premium: 30/month free, then paid; free users: no) ─────────────

class SynReportIn(BaseModel):
    a: int
    b: int
    lang: str | None = None




@router.post("/synastry/report")
async def synastry_report(body: SynReportIn, request: Request, user: dict = Depends(current_user)):
    from . import founders, reports
    from .astro import compat
    from .astro.synastry_detail import detail
    from .report.synastry_report import build_compat_pdf, build_synastry_pdf

    uid = user["id"]
    if body.a == body.b:
        raise HTTPException(400, "same_profile")
    try:
        paid_with = await founders.decide(uid, "synastry")
    except PermissionError as e:
        raise HTTPException(402, str(e))
    if reports.busy(uid):
        raise HTTPException(429, "report_in_progress")
    pa = await _load_profile(body.a, uid)
    pb = await _load_profile(body.b, uid)
    lang = _lang(body.lang, user)
    ba, bb, names = _profile_birth(pa), _profile_birth(pb), [pa["name"], pb["name"]]
    fctx = await footer_ctx()
    safe = "_".join("".join(ch for ch in n if ch.isalnum()) or "x" for n in names)
    n0, n1 = escape(names[0]), escape(names[1])
    cap = {"ar": f"💞 تقرير التوافق الفلكي: <b>{n0}</b> و<b>{n1}</b>\nمن الخيميائي 🜍",
           "ru": f"💞 Отчёт о совместимости: <b>{n0}</b> и <b>{n1}</b>\nот Алхимика 🜍",
           "kk": f"💞 Үйлесімділік есебі: <b>{n0}</b> және <b>{n1}</b>\nАлхимиктен 🜍"}.get(
        lang, f"💞 Compatibility report: <b>{n0}</b> &amp; <b>{n1}</b>\nfrom The Alchemist 🜍")

    def build():
        s = compute_synastry(ba, bb)
        if compat.ready():
            pdf = build_compat_pdf(_compat_analysis(ba, bb, names, lang, fctx), s, lang)
        else:
            pdf = build_synastry_pdf(names, s, detail(ba, bb, s), lang)
        return pdf, f"Alchemist_compatibility_{safe}.pdf", cap

    async def done():
        if paid_with == "credit":
            await db.pool().execute("UPDATE users SET syn_report_credits=greatest(syn_report_credits-1,0) WHERE id=$1", uid)
        await db.pool().execute("INSERT INTO report_log(user_id,kind,paid_with) VALUES($1,'synastry',$2)", uid, paid_with)
        await db.event(uid, "syn_report_sent")

    pos = await reports.enqueue(reports.Job(uid, "synastry", lang, build, done))
    q = await synastry_quota(uid)
    if paid_with == "premium":
        q["used"] += 1
        q["left"] = max(0, q["left"] - 1)
    elif paid_with == "credit":
        q["credits"] = max(0, q["credits"] - 1)
    return {"queued": True, "position": pos, "quota": q}


@router.post("/synastry/report/invoice")
async def synastry_report_invoice(request: Request, user: dict = Depends(current_user)):
    bot: Bot = request.app.state.bot
    ar = user["lang"] == "ar"
    price = (await synastry_quota(user["id"]))["price"]
    link = await bot.create_invoice_link(
        title="تقرير توافق PDF" if ar else "Compatibility PDF report",
        description=("تقرير توافق فلكي مفصّل (غربي + فيدي) بين خارطتين من اختيارك." if ar
                     else "One detailed compatibility report (Western + Vedic) for two charts of your choice."),
        payload=f"synrep:{user['id']}", currency="XTR",
        prices=[LabeledPrice(label="Report", amount=price)])
    return {"link": link, "stars": price}


async def record_report_payment(uid: int, sp) -> None:
    async with db.pool().acquire() as c, c.transaction():
        r = await c.execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES($1,$2,$3,$4,FALSE,FALSE,NULL) ON CONFLICT(charge_id) DO NOTHING""",
            uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload)
        if not r.endswith(" 0"):
            col = "report_credits" if sp.invoice_payload.startswith("natrep:") else "syn_report_credits"
            await c.execute(f"UPDATE users SET {col}={col}+1 WHERE id=$1", uid)


async def revoke_period(conn, uid: int, charge_id: str) -> None:
    """End the premium period a refunded payment bought, and pull every period stacked after it
    back by the time that was taken away, so a refund never leaves paid days behind."""
    row = await conn.fetchrow("SELECT id, starts_at, ends_at FROM subscriptions WHERE charge_id=$1", charge_id)
    if not row:
        return
    now = datetime.now(timezone.utc)
    if row["ends_at"] <= now:
        return
    cut_from = max(now, row["starts_at"])
    removed = row["ends_at"] - cut_from
    await conn.execute("UPDATE subscriptions SET ends_at=$2 WHERE id=$1", row["id"], cut_from)
    await conn.execute(
        """UPDATE subscriptions SET starts_at = GREATEST(starts_at - $3::interval, $4::timestamptz),
                                    ends_at = GREATEST(ends_at - $3::interval, $4::timestamptz)
           WHERE user_id=$1 AND id<>$2 AND starts_at >= $5::timestamptz""",
        uid, row["id"], removed, cut_from, row["ends_at"] - timedelta(seconds=5))


# ───────────── invites ─────────────

@router.get("/invite")
async def invite(user: dict = Depends(current_user)):
    from . import referral
    return await referral.stats(user["id"])


# ───────────── founding members ─────────────

@router.get("/founders")
async def founders_status(user: dict = Depends(current_user)):
    from . import founders
    return await founders.status(user["id"])


@router.post("/founders/claim")
async def founders_claim(request: Request, user: dict = Depends(current_user)):
    from . import founders
    try:
        r = await founders.claim(user["id"], request.app.state.bot)
    except PermissionError as e:
        raise HTTPException(409, str(e))
    return {**r, **(await founders.status(user["id"]))}


@router.get("/quota")
async def quotas(user: dict = Depends(current_user)):
    from . import founders
    return {"natal": await founders.quota(user["id"], "natal"), "synastry": await founders.quota(user["id"], "synastry")}
