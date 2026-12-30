"""Admin dashboard API (inside the Mini App). Every route checks the caller's Telegram id."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from . import content, dailynudge, db, donate, interp, scheduler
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
    from . import card, sales
    out["cards"] = await card.totals()
    out["funnel"] = await sales.funnel(30)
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
        """SELECT CASE WHEN start_param ~ '^r[0-9]+$' THEN 'invite' WHEN start_param ~ '^dc[0-9]+$' THEN 'card' WHEN start_param LIKE '_tgr_%' THEN 'affiliate'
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
USER_SORTS = ("seen", "joined_new", "joined_old", "active")


@router.get("/users")
async def users(q: str = "", filter: str = "all", sort: str = "seen", _: dict = Depends(admin_user)):
    """Users list for the dashboard: search by id, @username or name, filter by plan, sort by
    last seen or by the day they joined. `expiring` = Premium that ends within EXPIRING_DAYS."""
    q = q.strip().lstrip("@")
    filt = filter if filter in USER_FILTERS else "all"
    sort = sort if sort in USER_SORTS else "seen"
    base = """SELECT * FROM (SELECT u.id, u.first_name, u.username, u.lang, u.country, u.blocked, u.created_at, u.last_seen,
                (SELECT max(ends_at) FROM subscriptions s WHERE s.user_id=u.id AND s.ends_at > now()) AS premium_until,
                (SELECT count(*) FROM profiles p WHERE p.user_id=u.id) AS profiles,
                (SELECT coalesce(sum(seconds),0) FROM user_days a
                   WHERE a.user_id=u.id AND a.day > current_date - 30) AS secs30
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
             "joined_old": "x.created_at ASC, x.id ASC", "active": "x.secs30 DESC, x.last_seen DESC"}[sort]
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
    trial: bool = False             # a 7 / 10 day trial: kept as source 'trial', with its own message


@router.post("/grant")
async def grant(body: GrantIn, request: Request, admin: dict = Depends(admin_user)):
    if not await db.pool().fetchval("SELECT 1 FROM users WHERE id=$1", body.user_id):
        raise HTTPException(404, "user must open the bot first")
    if body.trial:
        from . import sales
        if body.days not in sales.TRIAL_OPTIONS:
            raise HTTPException(400, "trial is 7 or 10 days")
        until, sent = await sales.gift_trial(body.user_id, body.days, admin["id"], body.note, request.app.state.bot)
        return {"ok": True, "until": until.isoformat(), "notified": sent}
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
async def feedback(show: str = "all", _: dict = Depends(admin_user)):
    """show: all | open (not answered yet) | replied."""
    where = {"open": "WHERE f.replied_at IS NULL", "replied": "WHERE f.replied_at IS NOT NULL"}.get(show, "")
    rows = await db.pool().fetch(
        f"""SELECT f.id, f.user_id, f.text, f.created_at, f.replied_at, f.reply, u.first_name, u.username
            FROM feedback f LEFT JOIN users u ON u.id=f.user_id {where} ORDER BY f.created_at DESC LIMIT 100""")
    counts = await db.pool().fetchrow(
        """SELECT count(*) AS "all", count(*) FILTER (WHERE replied_at IS NULL) AS open,
                  count(*) FILTER (WHERE replied_at IS NOT NULL) AS replied FROM feedback""")
    iso = lambda v: v.isoformat() if v else None
    return {"items": [{**dict(r), "created_at": iso(r["created_at"]), "replied_at": iso(r["replied_at"])} for r in rows],
            "counts": dict(counts)}


class FeedbackReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=3500)


@router.post("/feedback/{fid:int}/reply")
async def feedback_reply(fid: int, body: FeedbackReplyIn, request: Request, _: dict = Depends(admin_user)):
    """Answer a suggestion from the dashboard: the user gets it from the bot, and it is marked answered."""
    row = await db.pool().fetchrow("SELECT f.user_id, u.lang FROM feedback f LEFT JOIN users u ON u.id=f.user_id "
                                   "WHERE f.id=$1", fid)
    if not row or not row["user_id"]:
        raise HTTPException(404, "feedback")
    head = "✉️ <b>رد من فريق الخيميائي على اقتراحك</b>" if (row["lang"] or "ar") == "ar" else \
        "✉️ <b>A reply from The Alchemist team to your suggestion</b>"
    try:
        await request.app.state.bot.send_message(row["user_id"], f"{head}\n\n{escape(body.text)}")
    except Exception as e:
        raise HTTPException(400, f"send failed: {e}")
    await db.pool().execute("UPDATE feedback SET replied_at=now(), reply=$2 WHERE id=$1", fid, body.text)
    return {"ok": True}


@router.post("/feedback/{fid:int}/replied")
async def feedback_mark(fid: int, body: dict, _: dict = Depends(admin_user)):
    """Mark by hand (answered elsewhere) or unmark."""
    on = bool(body.get("on", True))
    await db.pool().execute("UPDATE feedback SET replied_at=CASE WHEN $2 THEN coalesce(replied_at, now()) END "
                            "WHERE id=$1", fid, on)
    return {"ok": True}


@router.delete("/feedback/{fid:int}")
async def feedback_delete(fid: int, _: dict = Depends(admin_user)):
    r = await db.pool().execute("DELETE FROM feedback WHERE id=$1", fid)
    return {"deleted": int(r.split()[-1])}


@router.post("/feedback/delete_replied")
async def feedback_delete_replied(_: dict = Depends(admin_user)):
    r = await db.pool().execute("DELETE FROM feedback WHERE replied_at IS NOT NULL")
    return {"deleted": int(r.split()[-1])}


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
        "daily_nudge": await dailynudge.on(),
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
    daily_nudge: bool | None = None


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
    if body.daily_nudge is not None:
        await db.kv_set("daily_nudge", "on" if body.daily_nudge else "off")
        out["daily_nudge"] = body.daily_nudge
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


@router.post("/backup/content")
async def backup_content(request: Request, user: dict = Depends(admin_user)):
    """Send the interpretation databases (no user data) to the admin who pressed the button, and only to them."""
    from . import backup
    sent = await backup.send_content(request.app.state.bot, user["id"])
    if not sent:
        raise HTTPException(404, "no databases loaded")
    return {"ok": True, "sent": sent}


# ───────────── one user's file: what they do in the bot ─────────────

def _source(sp: str | None) -> dict:
    """Where they first came from, from the /start or startapp parameter."""
    import re
    if not sp:
        return {"kind": "direct", "raw": None}
    from .referral import inviter_from
    ref = inviter_from(sp)
    if ref:
        return {"kind": "invite" if sp.startswith("r") else "card" if sp.startswith("dc") else "best_city", "raw": sp, "ref": ref}
    if sp.startswith("_tgr_"):
        return {"kind": "affiliate", "raw": sp}
    m = re.fullmatch(r"cd?([0-9]+)", sp)
    if m:
        return {"kind": "channel", "raw": sp, "chat": m.group(1)}
    if sp == "book" or sp.startswith("book_"):
        return {"kind": "booking", "raw": sp}
    if re.fullmatch(r"m[A-Za-z0-9]{6,32}", sp):
        return {"kind": "match", "raw": sp}
    return {"kind": "other", "raw": sp}


@router.get("/users/{uid:int}")
async def user_detail(uid: int, _: dict = Depends(admin_user)):
    """Everything the dashboard can say about one person: account, plan, charts, daily horoscope,
    estimated time in the bot (from app/activity.py), features used and recent actions."""
    from fastapi.concurrency import run_in_threadpool
    from . import activity
    activity.maybe_flush()
    p = db.pool()
    u = await p.fetchrow("SELECT * FROM users WHERE id=$1", uid)
    if not u:
        raise HTTPException(404, "user")
    iso = lambda v: v.isoformat() if v else None
    src = _source(u["start_param"])
    if src["kind"] == "channel":
        src["title"] = await p.fetchval("SELECT title FROM broadcast_chats WHERE abs(chat_id)::text=$1", src["chat"])
    if src.get("ref"):
        src["by"] = await p.fetchval("SELECT coalesce(first_name,'') || coalesce(' @'||username,'') FROM users "
                                     "WHERE id=$1", src["ref"])
    inviter = await p.fetchrow("""SELECT r.inviter_id, u.first_name, u.username FROM referrals r
                                  LEFT JOIN users u ON u.id=r.inviter_id WHERE r.invitee_id=$1""", uid)
    main = await p.fetchrow("SELECT birth_date, country, city FROM profiles WHERE user_id=$1 AND is_main", uid)
    sun = None
    if main:
        try:
            d = main["birth_date"]
            sun = await run_in_threadpool(_sun_sign, d.year, d.month, d.day)
        except Exception:
            sun = None
    daily = await p.fetchrow("SELECT subscribed, send_time, tz, sign, last_sent FROM daily_prefs WHERE user_id=$1", uid)
    act = await p.fetchrow(
        """SELECT count(*) FILTER (WHERE sessions > 0) AS days, coalesce(sum(sessions),0) AS sessions,
                  coalesce(sum(seconds),0) AS seconds, coalesce(sum(app_actions),0) AS app,
                  coalesce(sum(bot_actions),0) AS bot,
                  count(*) FILTER (WHERE daily_sent) AS daily_sent,
                  count(*) FILTER (WHERE daily_sent AND daily_opens > 0) AS daily_opened,
                  coalesce(sum(daily_opens),0) AS daily_opens
           FROM user_days WHERE user_id=$1 AND day > current_date - 30""", uid)
    total = await p.fetchrow("SELECT coalesce(sum(seconds),0) AS seconds, min(day) AS since FROM user_days "
                             "WHERE user_id=$1", uid)
    series = await p.fetch(
        """SELECT d::date AS day, coalesce(a.seconds,0) AS seconds, coalesce(a.daily_sent,FALSE) AS sent,
                  coalesce(a.daily_opens,0) AS opens
           FROM generate_series(current_date - 13, current_date, interval '1 day') d
           LEFT JOIN user_days a ON a.user_id=$1 AND a.day=d::date ORDER BY d""", uid)
    features = await p.fetch("""SELECT name, count(*) n, max(created_at) last FROM events WHERE user_id=$1
                                GROUP BY name ORDER BY n DESC""", uid)
    recent = await p.fetch("SELECT name, meta, created_at FROM events WHERE user_id=$1 ORDER BY id DESC LIMIT 25", uid)
    q = p.fetchval
    counts = {
        "profiles": await q("SELECT count(*) FROM profiles WHERE user_id=$1", uid),
        "reports": await q("SELECT count(*) FROM report_log WHERE user_id=$1 AND kind='natal'", uid),
        "syn_reports": await q("SELECT count(*) FROM report_log WHERE user_id=$1 AND kind='synastry'", uid),
        "matches": await q("SELECT count(*) FROM matches WHERE a_uid=$1 OR b_uid=$1", uid),
        "invited": await q("SELECT count(*) FROM referrals WHERE inviter_id=$1", uid),
        "invited_active": await q("SELECT count(*) FROM referrals WHERE inviter_id=$1 AND activated_at IS NOT NULL", uid),
        "ads": await q("SELECT count(*) FROM ad_tickets WHERE user_id=$1 AND completed_at IS NOT NULL", uid),
        "feedback": await q("SELECT count(*) FROM feedback WHERE user_id=$1", uid),
        "booking_msgs": await q("SELECT count(*) FROM booking_inbox WHERE user_id=$1 AND dir='in'", uid),
        "relocations": await q("SELECT count(*) FROM relocations WHERE user_id=$1", uid),
        "stars": await q("SELECT coalesce(sum(stars),0) FROM payments WHERE user_id=$1 AND NOT refunded", uid),
        "payments": await q("SELECT count(*) FROM payments WHERE user_id=$1 AND NOT refunded", uid),
    }
    subs = await p.fetch("""SELECT source, starts_at, ends_at, note FROM subscriptions WHERE user_id=$1
                            ORDER BY starts_at DESC LIMIT 10""", uid)
    weekly = await p.fetchrow("SELECT enabled, last_sent FROM weekly_transits WHERE user_id=$1", uid)
    return {
        "user": {"id": u["id"], "first_name": u["first_name"], "username": u["username"], "lang": u["lang"],
                 "country": u["country"], "tz": u["tz"], "blocked": u["blocked"], "created_at": iso(u["created_at"]),
                 "last_seen": iso(u["last_seen"]), "report_credits": u["report_credits"]},
        "source": src,
        "invited_by": dict(inviter) if inviter else None,
        "founder": await q("SELECT number FROM founders WHERE user_id=$1", uid),
        "premium_until": iso(await q("SELECT max(ends_at) FROM subscriptions WHERE user_id=$1 AND ends_at > now()", uid)),
        "subscriptions": [{**dict(r), "starts_at": iso(r["starts_at"]), "ends_at": iso(r["ends_at"])} for r in subs],
        "main": {"sun": sun, "country": main["country"], "city": main["city"]} if main else None,
        "daily": {**dict(daily), "last_sent": iso(daily["last_sent"])} if daily else None,
        "weekly": {"enabled": weekly["enabled"], "last_sent": iso(weekly["last_sent"])} if weekly else None,
        "activity": {**dict(act), "total_seconds": total["seconds"], "since": iso(total["since"]),
                     "series": [{"day": r["day"].isoformat(), "seconds": r["seconds"], "sent": r["sent"],
                                 "opens": r["opens"]} for r in series]},
        "features": [{"name": r["name"], "n": r["n"], "last": iso(r["last"])} for r in features],
        "recent": [{"name": r["name"], "meta": r["meta"], "at": iso(r["created_at"])} for r in recent],
        "counts": counts,
    }


def _sun_sign(y: int, m: int, d: int) -> int:
    from .astro.engine import sun_sign
    return sun_sign(y, m, d)


# ───────────── bookings: personal-reading requests and their messages ─────────────

@router.get("/bookings")
async def bookings(admin: dict = Depends(admin_user)):
    from .bot import booking
    rows = await db.pool().fetch(
        """SELECT r.user_id, r.topic, r.first_at, r.last_at, r.seen_at, u.first_name, u.username, u.lang,
             (SELECT count(*) FROM booking_inbox b WHERE b.user_id=r.user_id) AS msgs,
             (SELECT count(*) FROM booking_inbox b WHERE b.user_id=r.user_id AND b.dir='in'
                AND (r.seen_at IS NULL OR b.created_at > r.seen_at)) AS unread,
             (SELECT b.body FROM booking_inbox b WHERE b.user_id=r.user_id AND b.kind <> 'request' AND b.body IS NOT NULL
                ORDER BY b.created_at DESC LIMIT 1) AS preview,
             EXISTS (SELECT 1 FROM booking_chats c WHERE c.user_id=r.user_id
                     AND c.last_at > now() - interval '72 hours') AS open
           FROM booking_requests r JOIN users u ON u.id=r.user_id ORDER BY r.last_at DESC LIMIT 200""")
    old = await db.pool().fetchval(
        """SELECT count(*) FROM booking_msgs m JOIN users u ON u.id=m.user_id
           WHERE m.admin_chat = ANY($1::bigint[]) AND m.created_at < coalesce(
             (SELECT value FROM kv WHERE key='booking_inbox_since')::timestamptz, now())
             AND m.admin_msg > coalesce((SELECT value::bigint FROM kv
                                         WHERE key='booking_import_done:' || m.admin_chat::text), 0)
             AND NOT EXISTS (SELECT 1 FROM booking_inbox b WHERE b.src_chat=m.admin_chat AND b.src_msg=m.admin_msg)""",
        [admin["id"]])
    iso = lambda v: v.isoformat() if v else None
    return {"items": [{**dict(r), "first_at": iso(r["first_at"]), "last_at": iso(r["last_at"]),
                       "seen_at": iso(r["seen_at"])} for r in rows],
            "tg_copy": await booking.tg_copy_on(), "old_left": old}


@router.get("/bookings/{uid:int}")
async def booking_thread(uid: int, _: dict = Depends(admin_user)):
    req = await db.pool().fetchrow(
        """SELECT r.user_id, r.topic, r.first_at, u.first_name, u.username, u.lang FROM booking_requests r
           JOIN users u ON u.id=r.user_id WHERE r.user_id=$1""", uid)
    if not req:
        raise HTTPException(404, "booking")
    msgs = await db.pool().fetch(
        """SELECT id, dir, kind, body, file_name, file_id IS NOT NULL AS has_file, src_msg IS NOT NULL AS can_copy,
                  created_at FROM booking_inbox WHERE user_id=$1 ORDER BY created_at, id""", uid)
    await db.pool().execute("UPDATE booking_requests SET seen_at=now() WHERE user_id=$1", uid)
    return {**dict(req), "first_at": req["first_at"].isoformat(),
            "messages": [{**dict(m), "created_at": m["created_at"].isoformat()} for m in msgs]}


class BookingReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/bookings/{uid:int}/reply")
async def booking_reply(uid: int, body: BookingReplyIn, request: Request, _: dict = Depends(admin_user)):
    from .bot import booking
    if not await db.pool().fetchval("SELECT 1 FROM users WHERE id=$1", uid):
        raise HTTPException(404, "user")
    try:
        mid = await booking.reply_from_dashboard(request.app.state.bot, uid, body.text)
    except TelegramForbiddenError:
        raise HTTPException(400, "send failed: the user blocked the bot")
    except Exception as e:
        raise HTTPException(400, f"send failed: {e}")
    return {"ok": True, "id": mid}


@router.get("/bookings/file/{mid:int}")
async def booking_file(mid: int, request: Request, _: dict = Depends(admin_user)):
    """A photo, voice note or file from a booking chat, fetched from Telegram on demand (never stored here)."""
    from fastapi.responses import Response
    row = await db.pool().fetchrow("SELECT kind, file_id, file_name FROM booking_inbox WHERE id=$1", mid)
    if not row or not row["file_id"]:
        raise HTTPException(404, "file")
    bot: Bot = request.app.state.bot
    try:
        f = await bot.get_file(row["file_id"])
        buf = await bot.download_file(f.file_path)
    except Exception as e:
        raise HTTPException(400, f"file unavailable: {str(e)[:120]}")
    data = buf.read() if hasattr(buf, "read") else bytes(buf)
    path = (f.file_path or "").lower()
    ctype = ("image/jpeg" if row["kind"] == "photo" else
             "audio/ogg" if row["kind"] == "voice" or path.endswith(".oga") else
             "video/mp4" if row["kind"] in ("video", "video_note") or path.endswith(".mp4") else
             "image/webp" if path.endswith(".webp") else "application/octet-stream")
    return Response(data, media_type=ctype, headers={"Cache-Control": "private, max-age=600"})


@router.post("/bookings/msg/{mid:int}/to_telegram")
async def booking_to_telegram(mid: int, request: Request, admin: dict = Depends(admin_user)):
    """Copy the original message into the admin's own chat with the bot (handy for voice notes)."""
    row = await db.pool().fetchrow("SELECT src_chat, src_msg FROM booking_inbox WHERE id=$1", mid)
    if not row or not row["src_msg"]:
        raise HTTPException(404, "message")
    try:
        await request.app.state.bot.copy_message(admin["id"], row["src_chat"], row["src_msg"])
    except Exception as e:
        raise HTTPException(400, f"send failed: {str(e)[:150]}")
    return {"ok": True}


@router.delete("/bookings/msg/{mid:int}")
async def booking_msg_delete(mid: int, _: dict = Depends(admin_user)):
    r = await db.pool().execute("DELETE FROM booking_inbox WHERE id=$1", mid)
    return {"deleted": int(r.split()[-1])}


@router.delete("/bookings/{uid:int}")
async def booking_delete(uid: int, _: dict = Depends(admin_user)):
    """Delete the whole conversation from the dashboard (an open chat keeps working in Telegram)."""
    async with db.pool().acquire() as c, c.transaction():
        n = await c.execute("DELETE FROM booking_inbox WHERE user_id=$1", uid)
        await c.execute("DELETE FROM booking_requests WHERE user_id=$1", uid)
    return {"deleted": int(n.split()[-1])}


@router.post("/bookings/settings")
async def booking_settings(body: dict, _: dict = Depends(admin_user)):
    from .bot import booking
    if "tg_copy" in body:
        await booking.set_tg_copy(bool(body["tg_copy"]))
    return {"tg_copy": await booking.tg_copy_on()}


@router.post("/bookings/import_old")
async def booking_import_old(request: Request, admin: dict = Depends(admin_user)):
    """Pull the text and media of requests that came before messages were kept (runs in the background)."""
    import asyncio
    from .bot import booking
    st = booking.import_state.get(admin["id"])
    if st and st.get("running"):
        return st
    task = asyncio.get_running_loop().create_task(booking.import_old(request.app.state.bot, admin["id"]))
    request.app.state.__dict__.setdefault("bg_tasks", set()).add(task)
    await asyncio.sleep(0.2)
    return booking.import_state.get(admin["id"]) or {"running": True, "total": 0, "done": 0, "added": 0}


@router.get("/bookings/import_old")
async def booking_import_status(admin: dict = Depends(admin_user)):
    from .bot import booking
    return booking.import_state.get(admin["id"]) or {"running": False}
