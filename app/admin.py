"""Admin dashboard API (inside the Mini App). Every route checks the caller's Telegram id."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from . import content, db, donate, interp, scheduler
from .api import current_user
from .config import settings

router = APIRouter(prefix="/api/admin")

SEGMENTS = {
    "all": "SELECT id FROM users WHERE NOT blocked",
    "ar": "SELECT id FROM users WHERE NOT blocked AND lang='ar'",
    "en": "SELECT id FROM users WHERE NOT blocked AND lang='en'",
    "ru": "SELECT id FROM users WHERE NOT blocked AND lang='ru'",
    "kk": "SELECT id FROM users WHERE NOT blocked AND lang='kk'",
    "daily": "SELECT u.id FROM users u JOIN daily_prefs d ON d.user_id=u.id WHERE d.subscribed AND NOT u.blocked",
    "premium": """SELECT DISTINCT u.id FROM users u JOIN subscriptions s ON s.user_id=u.id
                  WHERE s.ends_at > now() AND NOT u.blocked""",
    "free": """SELECT id FROM users WHERE NOT blocked AND id NOT IN
               (SELECT user_id FROM subscriptions WHERE ends_at > now())""",
    "inactive7": "SELECT id FROM users WHERE NOT blocked AND last_seen < now() - interval '7 days'",
}


async def admin_user(user: dict = Depends(current_user)) -> dict:
    if user["id"] not in settings.admin_ids:
        raise HTTPException(403, "admins only")
    return user


@router.get("/overview")
async def overview(_: dict = Depends(admin_user)):
    p = db.pool()
    q = p.fetchval
    out = {
        "users": await q("SELECT count(*) FROM users"),
        "new_today": await q("SELECT count(*) FROM users WHERE created_at > now() - interval '1 day'"),
        "active7": await q("SELECT count(*) FROM users WHERE last_seen > now() - interval '7 days'"),
        "blocked": await q("SELECT count(*) FROM users WHERE blocked"),
        "daily_subs": await q("SELECT count(*) FROM daily_prefs WHERE subscribed"),
        "chats": await q("SELECT count(*) FROM broadcast_chats WHERE active"),
        "charts": await db.event_total("chart"),
        "synastry": await db.event_total("synastry"),
        "profiles": await q("SELECT count(*) FROM profiles"),
        "premium": await q("SELECT count(DISTINCT user_id) FROM subscriptions WHERE ends_at > now()"),
        "stars": await q("SELECT coalesce(sum(stars),0) FROM payments WHERE NOT refunded"),
        "feedback": await q("SELECT count(*) FROM feedback"),
        "ad_paused": await q("SELECT count(*) FROM ad_flags WHERE paused_until > now()"),
        "founders": await q("SELECT count(*) FROM founders"),
        "invited": await q("SELECT count(*) FROM referrals"),
        "invited_active": await q("SELECT count(*) FROM referrals WHERE activated_at IS NOT NULL"),
        "reports": await q("SELECT count(*) FROM report_log WHERE kind='natal'"),
        "syn_reports": await q("SELECT count(*) FROM report_log WHERE kind='synastry'"),
    }
    out["donations"] = await donate.totals()
    out["ads"] = [dict(r) for r in await p.fetch(
        """SELECT provider, status, count(*) n FROM ad_events
           WHERE created_at > now() - interval '30 days' AND status <> 'requested'
           GROUP BY provider, status ORDER BY n DESC""")]
    out["ads_requested"] = await q(
        "SELECT count(*) FROM ad_events WHERE status='requested' AND created_at > now() - interval '30 days'")
    series = await p.fetch(
        """SELECT d::date AS day,
             (SELECT count(*) FROM users WHERE created_at >= d AND created_at < d + interval '1 day') AS users,
             (SELECT count(*) FROM events WHERE name='chart' AND created_at >= d AND created_at < d + interval '1 day') AS charts
           FROM generate_series(now()::date - 13, now()::date, interval '1 day') d ORDER BY day""")
    out["series"] = [{"day": r["day"].isoformat(), "users": r["users"], "charts": r["charts"]} for r in series]
    out["countries"] = [dict(r) for r in await p.fetch(
        """SELECT country, count(DISTINCT user_id) n FROM profiles WHERE is_main AND country IS NOT NULL
           GROUP BY country ORDER BY n DESC LIMIT 12""")]
    out["residence"] = [dict(r) for r in await p.fetch(
        "SELECT country, count(*) n FROM users WHERE country IS NOT NULL GROUP BY country ORDER BY n DESC LIMIT 12")]
    out["residence_answered"] = await q("SELECT count(*) FROM users WHERE country IS NOT NULL")
    out["residence_skipped"] = await q("SELECT count(*) FROM users WHERE country IS NULL AND country_asked")
    out["timezones"] = [dict(r) for r in await p.fetch(
        "SELECT tz, count(*) n FROM users WHERE tz IS NOT NULL GROUP BY tz ORDER BY n DESC LIMIT 8")]
    out["langs"] = [dict(r) for r in await p.fetch("SELECT lang, count(*) n FROM users GROUP BY lang ORDER BY n DESC")]
    out["sources"] = [dict(r) for r in await p.fetch(
        """SELECT CASE WHEN start_param ~ '^r[0-9]+$' THEN 'invite' WHEN start_param LIKE '_tgr_%' THEN 'affiliate'
                  ELSE coalesce(start_param,'—') END src, count(*) n FROM users GROUP BY src ORDER BY n DESC LIMIT 8""")]
    return out


@router.get("/ad_flags")
async def ad_flags(_: dict = Depends(admin_user)):
    """Accounts whose ad rewards are paused, and accounts that always claim rewards at the minimum time
    (shown only: a real short ad looks the same, since the app pads every view to the minimum)."""
    p = db.pool()
    flags = await p.fetch(
        """SELECT f.user_id, f.reason, f.detail, f.flagged_at, f.paused_until, u.first_name, u.username
           FROM ad_flags f LEFT JOIN users u ON u.id=f.user_id
           WHERE f.flagged_at > now() - interval '30 days' ORDER BY f.flagged_at DESC LIMIT 50""")
    fast = await p.fetch(
        """SELECT t.user_id, count(*) n, round(avg(t.secs)::numeric, 1) avg_secs, u.first_name, u.username
           FROM ad_tickets t LEFT JOIN users u ON u.id=t.user_id
           WHERE t.completed_at > now() - interval '7 days' AND t.provider <> 'none' AND t.secs IS NOT NULL
           GROUP BY t.user_id, u.first_name, u.username
           HAVING count(*) >= 10 AND max(t.secs) < $1 ORDER BY n DESC LIMIT 20""", settings.ad_min_seconds + 1.5)
    iso = lambda v: v.isoformat() if v else None
    return {"flags": [{**dict(r), "flagged_at": iso(r["flagged_at"]), "paused_until": iso(r["paused_until"]),
                       "active": r["paused_until"] > datetime.now(timezone.utc)} for r in flags],
            "fast": [{**dict(r), "avg_secs": float(r["avg_secs"])} for r in fast]}


class AdClearIn(BaseModel):
    user_id: int


@router.post("/ad_flags/clear")
async def ad_flags_clear(body: AdClearIn, admin: dict = Depends(admin_user)):
    await db.pool().execute("UPDATE ad_flags SET paused_until=now(), cleared_by=$2 WHERE user_id=$1",
                            body.user_id, admin["id"])
    return {"ok": True}


EXPIRING_DAYS = 7
USER_FILTERS = ("all", "premium", "free", "expiring")
USER_SORTS = ("seen", "joined_new", "joined_old")


@router.get("/users")
async def users(q: str = "", filter: str = "all", sort: str = "seen", _: dict = Depends(admin_user)):
    """Users list for the dashboard: search by id, @username or name, filter by plan, sort by
    last seen or by the day they joined. `expiring` = Premium that ends within EXPIRING_DAYS."""
    q = q.strip().lstrip("@")
    filt = filter if filter in USER_FILTERS else "all"
    sort = sort if sort in USER_SORTS else "seen"
    base = """SELECT * FROM (SELECT u.id, u.first_name, u.username, u.lang, u.country, u.blocked, u.created_at, u.last_seen,
                (SELECT max(ends_at) FROM subscriptions s WHERE s.user_id=u.id AND s.ends_at > now()) AS premium_until,
                (SELECT count(*) FROM profiles p WHERE p.user_id=u.id) AS profiles
              FROM users u) x"""
    where, args = [], []
    if q.isdigit():
        args.append(int(q)); where.append(f"x.id=${len(args)}")
    elif q:
        args.append(f"%{q}%"); where.append(f"(x.username ILIKE ${len(args)} OR x.first_name ILIKE ${len(args)})")
    if filt == "premium":
        where.append("x.premium_until IS NOT NULL")
    elif filt == "free":
        where.append("x.premium_until IS NULL")
    elif filt == "expiring":
        where.append(f"x.premium_until < now() + interval '{EXPIRING_DAYS} days'")
    order = {"seen": "x.last_seen DESC", "joined_new": "x.created_at DESC, x.id DESC",
             "joined_old": "x.created_at ASC, x.id ASC"}[sort]
    if filt == "expiring":
        order = "x.premium_until ASC"
    sql = base + (" WHERE " + " AND ".join(where) if where else "") + f" ORDER BY {order} LIMIT 100"
    rows = await db.pool().fetch(sql, *args)
    return [{**dict(r), "created_at": r["created_at"].isoformat(), "last_seen": r["last_seen"].isoformat(),
             "premium_until": r["premium_until"].isoformat() if r["premium_until"] else None} for r in rows]


@router.get("/users/counts")
async def users_counts(_: dict = Depends(admin_user)):
    """How many users each filter would show (all of them, not just the first 100)."""
    r = await db.pool().fetchrow(
        f"""SELECT count(*) AS "all",
              count(*) FILTER (WHERE p IS NOT NULL) AS premium,
              count(*) FILTER (WHERE p IS NULL) AS free,
              count(*) FILTER (WHERE p < now() + interval '{EXPIRING_DAYS} days') AS expiring
            FROM (SELECT (SELECT max(ends_at) FROM subscriptions s WHERE s.user_id=u.id AND s.ends_at > now()) p
                  FROM users u) x""")
    return dict(r)


class GrantIn(BaseModel):
    user_id: int
    days: int = Field(ge=1, le=3650)
    note: str = Field("", max_length=200)


@router.post("/grant")
async def grant(body: GrantIn, request: Request, admin: dict = Depends(admin_user)):
    if not await db.pool().fetchval("SELECT 1 FROM users WHERE id=$1", body.user_id):
        raise HTTPException(404, "user must open the bot first")
    until = datetime.now(timezone.utc) + timedelta(days=body.days)
    await db.pool().execute(
        "INSERT INTO subscriptions(user_id,source,ends_at,granted_by,note) VALUES($1,'manual',$2,$3,$4)",
        body.user_id, until, admin["id"], body.note or None)
    try:
        await request.app.state.bot.send_message(
            body.user_id, f"✨ تم تفعيل الاشتراك المميز لحسابك لمدة {body.days} يوم. افتح التطبيق وجرّب المزايا الجديدة.")
    except Exception:
        pass
    return {"ok": True, "until": until.isoformat()}


@router.post("/revoke")
async def revoke(body: dict, _: dict = Depends(admin_user)):
    uid = int(body.get("user_id", 0))
    await db.pool().execute("UPDATE subscriptions SET ends_at=now() WHERE user_id=$1 AND ends_at > now()", uid)
    return {"ok": True}


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    user_id: int | None = None
    segment: str | None = None


@router.post("/message")
async def message(body: MessageIn, request: Request, admin: dict = Depends(admin_user)):
    bot: Bot = request.app.state.bot
    text = body.text  # sent as HTML: admins may use <b>, <i>, <a>
    if body.user_id:
        try:
            await bot.send_message(body.user_id, text, disable_web_page_preview=True)
        except Exception as e:
            raise HTTPException(400, f"send failed: {e}")
        return {"queued": 1}
    sql = SEGMENTS.get(body.segment or "")
    if not sql:
        raise HTTPException(400, "segment")
    ids = [r["id"] for r in await db.pool().fetch(sql)]
    from . import jobs
    await jobs.start(bot, "broadcast_text", {"text": text, "ids": ids}, report_to=admin["id"])
    return {"queued": len(ids)}


@router.get("/feedback")
async def feedback(_: dict = Depends(admin_user)):
    rows = await db.pool().fetch(
        """SELECT f.id, f.user_id, f.text, f.created_at, u.first_name, u.username FROM feedback f
           LEFT JOIN users u ON u.id=f.user_id ORDER BY f.created_at DESC LIMIT 60""")
    return [{**dict(r), "created_at": r["created_at"].isoformat()} for r in rows]


_chat_info: dict[int, tuple[float, dict]] = {}
CHAT_INFO_TTL = 1800.0


async def _live_info(bot: Bot, chat_id: int, sem: asyncio.Semaphore) -> dict:
    """Member count and public @name straight from Telegram, cached for half an hour."""
    loop = asyncio.get_running_loop()
    hit = _chat_info.get(chat_id)
    if hit and loop.time() - hit[0] < CHAT_INFO_TTL:
        return hit[1]
    info: dict = {"members": None, "username": None}
    async with sem:
        try:
            info["members"] = await asyncio.wait_for(bot.get_chat_member_count(chat_id), 6)
        except Exception:
            pass
        try:
            ch = await asyncio.wait_for(bot.get_chat(chat_id), 6)
            info["username"] = getattr(ch, "username", None)
        except Exception:
            pass
    _chat_info[chat_id] = (loop.time(), info)
    return info


@router.get("/chats")
async def chats(request: Request, _: dict = Depends(admin_user)):
    """Every channel/group the bot posts in: Telegram's member count, how many new users its posts
    brought (users who first opened the bot from that chat's links), and who added the bot."""
    rows = await db.pool().fetch(
        """SELECT c.chat_id, c.title, c.kind, c.active, c.send_time, c.tz, c.lang, c.last_sent, c.created_at,
             c.added_by, u.first_name AS owner, u.username AS owner_username, coalesce(u.blocked, FALSE) AS owner_blocked,
             j.n AS joined, j.n7 AS joined7
           FROM broadcast_chats c LEFT JOIN users u ON u.id=c.added_by
           LEFT JOIN LATERAL (
             SELECT count(*) n, count(*) FILTER (WHERE x.created_at > now() - interval '7 days') n7 FROM users x
             WHERE x.start_param IN ('c' || abs(c.chat_id)::text, 'cd' || abs(c.chat_id)::text)) j ON TRUE
           ORDER BY c.active DESC, j.n DESC, c.created_at DESC""")
    bot: Bot = request.app.state.bot
    sem = asyncio.Semaphore(5)
    live = await asyncio.gather(*[_live_info(bot, r["chat_id"], sem) for r in rows[:80]])
    out = []
    for i, r in enumerate(rows):
        d = {**dict(r), "last_sent": r["last_sent"].isoformat() if r["last_sent"] else None,
             "created_at": r["created_at"].isoformat(), "joined": r["joined"] or 0, "joined7": r["joined7"] or 0}
        d.update(live[i] if i < len(live) else {"members": None, "username": None})
        out.append(d)
    return out


@router.get("/content")
async def content_status(_: dict = Depends(admin_user)):
    days = await db.pool().fetch("SELECT day, fetched_at FROM content_daily ORDER BY day DESC LIMIT 7")
    weeks = await db.pool().fetch("SELECT week_start, fetched_at FROM content_weekly ORDER BY week_start DESC LIMIT 3")
    today = datetime.now(timezone.utc).date()
    return {
        "daily_url": (await db.kv_get("daily_url", settings.daily_url) or settings.daily_url),
        "weekly_url": (await db.kv_get("weekly_url", settings.weekly_url) or settings.weekly_url),
        **{k: await content.feed_url(k) for k in _FEED_KEYS},
        "days_en": [r["day"].isoformat() for r in await db.pool().fetch(
            "SELECT day FROM content_daily_en ORDER BY day DESC LIMIT 7")],
        "premium_stars": int(await db.kv_get("premium_stars", str(settings.premium_stars))),
        "syn_report_stars": int(await db.kv_get("syn_report_stars", "50")),
        "gift_url": await donate.gift_url(),
        "donate_nudge": await donate.nudge_on(),
        "days": [{"day": r["day"].isoformat(), "fetched_at": r["fetched_at"].isoformat()} for r in days],
        "weeks": [{"week_start": r["week_start"].isoformat(), "fetched_at": r["fetched_at"].isoformat()} for r in weeks],
        "has_today": any(r["day"] == today for r in days),
    }


_FEED_KEYS = ("daily_url_en", "weekly_url_en", "daily_url_ru", "weekly_url_ru", "monthly_url_ru",
              "daily_url_kk", "weekly_url_kk", "monthly_url_kk")


class SettingsIn(BaseModel):
    daily_url: str | None = None
    weekly_url: str | None = None
    daily_url_en: str | None = None
    weekly_url_en: str | None = None
    daily_url_ru: str | None = None
    weekly_url_ru: str | None = None
    monthly_url_ru: str | None = None
    daily_url_kk: str | None = None
    weekly_url_kk: str | None = None
    monthly_url_kk: str | None = None
    premium_stars: int | None = Field(None, ge=1, le=10000)
    syn_report_stars: int | None = Field(None, ge=1, le=10000)
    gift_url: str | None = None
    donate_nudge: bool | None = None


@router.post("/settings")
async def save_settings(body: SettingsIn, _: dict = Depends(admin_user)):
    if body.daily_url is not None:
        await db.kv_set("daily_url", body.daily_url.strip())
        scheduler.set_url("daily_url", body.daily_url.strip() or settings.daily_url)
    if body.weekly_url is not None:
        await db.kv_set("weekly_url", body.weekly_url.strip())
        scheduler.set_url("weekly_url", body.weekly_url.strip() or settings.weekly_url)
    for key in _FEED_KEYS:
        val = getattr(body, key)
        if val is not None:
            if val.strip() and not val.strip().startswith("https://"):
                raise HTTPException(400, key)
            await db.kv_set(key, val.strip())
            scheduler.set_url(key, val.strip() or getattr(settings, key))
    if body.premium_stars is not None:
        await db.kv_set("premium_stars", str(body.premium_stars))
    if body.syn_report_stars is not None:
        await db.kv_set("syn_report_stars", str(body.syn_report_stars))
    out = {"ok": True}
    if body.gift_url is not None:
        try:
            out["gift_url"] = donate.clean_gift_url(body.gift_url)
        except ValueError:
            raise HTTPException(400, "gift_url")
        await db.kv_set("gift_url", out["gift_url"])
    if body.donate_nudge is not None:
        await db.kv_set("donate_nudge", "on" if body.donate_nudge else "off")
        out["donate_nudge"] = body.donate_nudge
    return out


@router.post("/fetch")
async def fetch_now(_: dict = Depends(admin_user)):
    out = {}
    for kind, lang, key in content.FEEDS:
        name = kind if lang == "ar" else f"{kind}_{lang}"
        url = await content.feed_url(key)
        if not url:
            out[name] = "no url"
            continue
        try:
            out[name] = f"ok: {await content.fetch_feed(kind, lang, url)}"
        except Exception as e:
            out[name] = f"error: {escape(str(e))[:200]}"
    return out


# ───────────── interpretation database (private, uploaded once) ─────────────

async def _interp_all() -> dict:
    from . import places
    from . import transits
    return {**interp.status(), "compat": interp.compat.status(), "acg": interp.acg.status(),
            "acg_on": await places.is_public(), "timing": interp.timing.status(),
            "transits_on": await transits.is_public()}


@router.get("/interp")
async def interp_status(_: dict = Depends(admin_user)):
    return await _interp_all()


@router.post("/places/public")
async def places_public(body: dict, _: dict = Depends(admin_user)):
    """Astrocartography goes live for members (admins always see it)."""
    from . import places
    await places.set_public(bool(body.get("on")))
    return await _interp_all()


@router.post("/transits/public")
async def transits_public(body: dict, _: dict = Depends(admin_user)):
    """Weekly personal forecasts go live (admins always see theirs)."""
    from . import transits
    await transits.set_public(bool(body.get("on")))
    return await _interp_all()


@router.post("/transits/test")
async def transits_test(request: Request, user: dict = Depends(admin_user)):
    """Send the admin their own weekly forecast now, as if today were their day."""
    from . import transits
    return await transits.send_test(request.app.state.bot, user["id"])


@router.post("/interp/upload")
async def interp_upload(file: UploadFile = File(...), _: dict = Depends(admin_user)):
    raw = await file.read()
    if len(raw) > 40 * 1024 * 1024:
        raise HTTPException(413, "file too large")
    try:
        payload = interp.parse_upload(raw, file.filename or "")
    except Exception as ex:
        raise HTTPException(400, f"cannot read file: {ex}")
    kind = interp.kind_of(payload)
    n = await interp.import_payload(payload)
    return {"ok": True, "imported": n, "kind": kind, **(await _interp_all())}


# ───────────── Stars resellers ("other payment methods") & backup ─────────────

@router.get("/resellers")
async def resellers_get(_: dict = Depends(admin_user)):
    from . import paymethods
    return {"items": await paymethods.load(), "default": paymethods.DEFAULT}


@router.post("/resellers")
async def resellers_set(body: dict, _: dict = Depends(admin_user)):
    from . import paymethods
    return {"items": await paymethods.save(body.get("items") or [])}


@router.post("/backup")
async def backup_now(request: Request, user: dict = Depends(admin_user)):
    from . import backup
    return {"ok": True, "counts": await backup.send(request.app.state.bot, [user["id"]])}
