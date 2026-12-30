from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from . import content, db, forecasts, tg
from .astro.names import SIGN_GLYPH, SIGN_KEYS, sign_name
from .bot.handlers import app_button
from .bot.texts import add_channel_link, t
from .config import settings

log = logging.getLogger(__name__)
_lock = asyncio.Lock()


def _due(send_time: str, tz: str, last_sent) -> tuple[bool, datetime]:
    now = datetime.now(ZoneInfo(tz))
    return (now.strftime("%H:%M") >= send_time and last_sent != now.date()), now


def daily_keyboard(lang: str, day=None, sign: int | None = None) -> InlineKeyboardMarkup:
    """The message is short on purpose: its button opens today's whole reading in the app."""
    # ?src=daily&d=… lets the dashboard count opens from this message (app/activity.py)
    path = (f"?src=daily&d={day.isoformat()}" if day else "") + "#daily"
    more = app_button(lang, path)
    more.text = t(lang, "daily_more")
    from .card import button
    return InlineKeyboardMarkup(inline_keyboard=[
        [more], *([[button(lang, day, sign)]] if day and sign is not None else []),
        [InlineKeyboardButton(text=t(lang, "add_channel"), url=add_channel_link())]])


def split_text(text: str, limit: int = 4000) -> list[str]:
    """Split on paragraph boundaries so each piece fits a Telegram message."""
    out, cur = [], ""
    for para in text.split("\n\n"):
        while len(para) > limit:
            out.append(para[:limit])
            para = para[limit:]
        if cur and len(cur) + len(para) + 2 > limit:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        out.append(cur)
    return out


def user_messages(lang: str, sign: int, day, data: dict, tz: str) -> list[str]:
    body = forecasts.daily_brief_html(data, SIGN_KEYS[sign], lang, tz)
    text = (t(lang, "daily_title", sign=sign_name(sign, lang), glyph=SIGN_GLYPH[sign], date=day.isoformat())
            + f"\n\n{body}\n\n<i>{t(lang, 'daily_tease')}</i>")
    return split_text(text)


def digest_messages(lang: str, day, data: dict, tz: str = "Asia/Damascus", limit: int = 3900,
                    ref_link: str | None = None, chat_id: int | None = None) -> list[str]:
    """chat_id tags the bot links with the channel, so the admin sees how many people each channel brings."""
    parts = [t(lang, "digest_title", date=day.isoformat())]
    ov = forecasts.daily_overview_html(data, lang, tz)
    if ov:
        parts.append(ov)
    for i, key in enumerate(SIGN_KEYS):
        parts.append(f"{SIGN_GLYPH[i]} <b>{sign_name(i, lang)}</b>\n{forecasts.daily_sign_short(data, key, lang, tz)}")
    if data.get("format") == "md":
        more = f"cd{abs(chat_id)}" if chat_id else "daily"
        parts.append(t(lang, "digest_more", link=ref_link or f"https://t.me/{settings.bot_username}?start={more}"))
    foot = f"c{abs(chat_id)}" if chat_id else "channel"
    parts.append(t(lang, "digest_footer", link=f"https://t.me/{settings.bot_username}?start={foot}"))
    msgs, cur = [], ""
    for p in parts:
        if len(cur) + len(p) + 2 > limit and cur:
            msgs.append(cur)
            cur = ""
        cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        msgs.append(cur)
    return msgs


async def _send(bot: Bot, chat_id: int, text: str, kb=None) -> bool | None:
    """True sent, False permanently unreachable, None transient failure (see app/tg.py)."""
    return await tg.send(bot, chat_id, text, kb)


async def _alert_missing(bot: Bot, day, lang: str = "ar") -> None:
    key = f"alert_missing:{day.isoformat()}" + ("" if lang == "ar" else f":{lang}")
    if key in _alerted:
        return
    _alerted.add(key)
    if await db.kv_get(key):
        return
    await db.kv_set(key, "1")
    for a in settings.admin_ids:
        try:
            await bot.send_message(a, f"⚠️ ما في أبراج ليوم {day.isoformat()} بالملف {'الإنكليزي' if lang == 'en' else 'العربي'}. ما بعتت شي لهلأ. "
                                      f"تأكد من ملف GitHub أو استخدم /fetch بعد التحديث.")
        except Exception:
            pass


# ───────────── in-memory schedule ─────────────
# Neon's free compute scales to zero after 5 idle minutes. Polling the database every minute kept it awake
# 24/7 (~180 CU-hours/month against a 100 allowance), so the minute tick now works from memory and only
# touches the database when something is actually due, when settings change, or every few hours.

_sched: dict = {"users": [], "chats": [], "loaded": None, "dirty": True}
_content_cache: dict = {}
_alerted: set[str] = set()
RELOAD_EVERY = 6 * 3600


def invalidate() -> None:
    """Call after a user/channel changes their delivery settings (or «خارطتي»)."""
    _sched["dirty"] = True
    from . import transits
    transits.invalidate()


def forget_content(day=None) -> None:
    if day is None:
        _content_cache.clear()
    else:
        _content_cache.pop(day, None)


async def _reload() -> None:
    users = await db.pool().fetch(
        """SELECT d.user_id, d.send_time, d.tz, d.sign, d.last_sent, u.lang
           FROM daily_prefs d JOIN users u ON u.id=d.user_id WHERE d.subscribed AND NOT u.blocked""")
    chats = await db.pool().fetch("SELECT * FROM broadcast_chats WHERE active")
    _sched["users"] = [dict(r, _prev=r["last_sent"]) for r in users]
    _sched["chats"] = [dict(r, _prev=r["last_sent"]) for r in chats]
    _sched["loaded"] = datetime.now(ZoneInfo("UTC"))
    _sched["dirty"] = False


def _lang(lang: str | None) -> str:
    return lang if lang in ("ar", "ru", "kk") else "en"      # ru/kk fall back to English inside daily_for


async def _content(day, lang: str = "ar"):
    key = (day, _lang(lang))
    if key not in _content_cache:
        _content_cache[key] = await content.daily_fresh(day, key[1])
    return _content_cache[key]


CHUNK = 15            # users claimed and sent together; one chunk per second keeps us under ~30 msg/s


async def _claim(table: str, key: str, ids: list[int], day) -> set[int]:
    """Mark today's send as taken *before* sending, so a restart, a second instance or an error halfway
    through can never send the same forecast twice (at-most-once per day)."""
    rows = await db.pool().fetch(
        f"""UPDATE {table} SET last_sent=$2 WHERE {key} = ANY($1::bigint[])
            AND (last_sent IS NULL OR last_sent < $2) RETURNING {key}""", ids, day)
    return {r[key] for r in rows}


async def _release(table: str, key: str, ids: list[int], day, previous: dict) -> None:
    """A transient failure: give the claim back so the next tick retries."""
    for i in ids:
        await db.pool().execute(f"UPDATE {table} SET last_sent=$3 WHERE {key}=$1 AND last_sent=$2",
                                i, day, previous.get(i))


def _due_rows(rows: list[dict]) -> dict:
    """Group due rows by (local day, lang) so content is looked up once per group."""
    groups: dict = {}
    for r in rows:
        due, now = _due(r["send_time"], r["tz"], r["last_sent"])
        if due:
            groups.setdefault((now.date(), _lang(r["lang"])), []).append(r)
    return groups


async def _send_user(bot: Bot, r: dict, day, data) -> bool | None:
    msgs = user_messages(r["lang"], r["sign"], day, data, r["tz"])
    ok: bool | None = True
    for i, m in enumerate(msgs):
        ok = await _send(bot, r["user_id"], m, daily_keyboard(r["lang"], day, r["sign"]) if i == len(msgs) - 1 else None)
        if not ok:
            break
    return ok


async def dispatch_users(bot: Bot) -> None:
    sent = blocked = retry = 0
    t0 = datetime.now(ZoneInfo("UTC"))
    for (day, lang), rows in _due_rows(_sched["users"]).items():
        data = await _content(day, lang)
        if not data:
            await _alert_missing(bot, day, lang)
            continue
        for i in range(0, len(rows), CHUNK):
            chunk = rows[i:i + CHUNK]
            started = asyncio.get_running_loop().time()
            try:
                mine = await _claim("daily_prefs", "user_id", [r["user_id"] for r in chunk], day)
            except Exception:
                log.exception("daily claim failed")
                return
            todo = [r for r in chunk if r["user_id"] in mine]
            for r in chunk:
                r["last_sent"] = day           # claimed by us or someone else: not due again today
            results = await asyncio.gather(*[_send_user(bot, r, day, data) for r in todo], return_exceptions=True)
            back, gone, got = [], [], []
            for r, ok in zip(todo, results):
                if ok is True:
                    sent += 1
                    got.append(r["user_id"])
                elif ok is False:
                    gone.append(r["user_id"])
                else:                                   # None or an exception: try again next tick
                    if isinstance(ok, Exception):
                        log.warning("daily send to %s raised: %s", r["user_id"], ok)
                    back.append(r)
            try:
                from . import activity
                await activity.daily_sent(got, day)
            except Exception:
                log.exception("daily delivery not recorded for the dashboard")
            try:
                if gone:
                    blocked += len(gone)
                    await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id = ANY($1::bigint[])", gone)
                if back:
                    retry += len(back)
                    prev = {r["user_id"]: r.get("_prev") for r in back}
                    await _release("daily_prefs", "user_id", [r["user_id"] for r in back], day, prev)
                    for r in back:
                        r["last_sent"] = r.get("_prev")
            except Exception:
                log.exception("daily bookkeeping failed")
            spent = asyncio.get_running_loop().time() - started
            if spent < 1:
                await asyncio.sleep(1 - spent)
    if sent or blocked or retry:
        secs = (datetime.now(ZoneInfo("UTC")) - t0).total_seconds()
        log.info("daily dispatch: sent=%d blocked=%d retry=%d in %.1fs", sent, blocked, retry, secs)


async def dispatch_chats(bot: Bot) -> None:
    for (day, lang), rows in _due_rows(_sched["chats"]).items():
        data = await _content(day, lang)
        if not data:
            await _alert_missing(bot, day, lang)
            continue
        for r in rows:
            try:
                if not await _claim("broadcast_chats", "chat_id", [r["chat_id"]], day):
                    r["last_sent"] = day
                    continue
                prev = r.get("_prev")
                r["last_sent"] = day
                okall: bool | None = True
                for msg in digest_messages(r["lang"], day, data, r["tz"], ref_link=r.get("ref_link"), chat_id=r["chat_id"]):
                    ok = await _send(bot, r["chat_id"], msg)
                    if ok is False:
                        await db.pool().execute("UPDATE broadcast_chats SET active=FALSE WHERE chat_id=$1",
                                                r["chat_id"])
                        okall = False
                        break
                    if ok is None:
                        okall = None
                        break
                    await asyncio.sleep(0.3)
                if okall is None:
                    await _release("broadcast_chats", "chat_id", [r["chat_id"]], day, {r["chat_id"]: prev})
                    r["last_sent"] = prev
            except Exception:
                log.exception("channel dispatch to %s failed", r.get("chat_id"))


async def tick(bot: Bot) -> None:
    if _lock.locked():
        return
    async with _lock:
        try:
            age = (datetime.now(ZoneInfo("UTC")) - _sched["loaded"]).total_seconds() if _sched["loaded"] else None
            if _sched["dirty"] or age is None or age > RELOAD_EVERY:
                await _reload()
            await dispatch_users(bot)
            await dispatch_chats(bot)
        except Exception:
            log.exception("dispatch failed")
        try:
            from . import transits
            await transits.dispatch(bot)
        except Exception:
            log.exception("weekly transits dispatch failed")


_urls: dict = {}


def set_url(key: str, url: str) -> None:
    """key = settings key: daily_url, weekly_url, daily_url_en, weekly_url_en."""
    _urls[key] = url


async def pull_content() -> None:
    """Fetch the GitHub files; the database is touched only when a file actually changed."""
    for kind, lang, key in content.FEEDS:
        if key not in _urls:
            _urls[key] = await content.feed_url(key)
        try:
            await content.fetch_feed(kind, lang, _urls[key], only_if_changed=True)
        except Exception as e:
            log.warning("%s/%s fetch failed: %s", kind, lang, e)


async def run_referrals(bot: Bot) -> None:
    from . import referral
    try:
        await referral.check_activations(bot)
    except Exception:
        log.exception("referral check failed")


async def run_reminders(bot: Bot) -> None:
    from . import sales
    try:
        await sales.lifecycle(bot)
    except Exception:
        log.exception("expiry reminders failed")


async def run_donate_nudges(bot: Bot) -> None:
    from . import donate
    try:
        await donate.send_nudges(bot)
    except Exception:
        log.exception("donate reminders failed")


async def run_daily_nudges(bot: Bot) -> None:
    from . import dailynudge
    try:
        await dailynudge.send_nudges(bot)
    except Exception:
        log.exception("daily horoscope reminders failed")


async def warm_cards() -> None:
    from . import card
    try:
        n = await card.warm()
        if n:
            log.info("%d daily cards drawn ahead", n)
    except Exception:
        log.exception("daily cards not drawn ahead")


async def six_hourly(bot: Bot) -> None:
    """Referral activations, expiry reminders and the donation reminder together, so the database
    wakes once, not three times. Four runs a day always land at least twice inside the 10:00-21:00
    local window the donation reminder uses."""
    await run_referrals(bot)
    await run_reminders(bot)
    await run_donate_nudges(bot)
    await run_daily_nudges(bot)        # after the donation one: nobody gets both on one day
    try:
        from .bot import tour
        await tour.catch_up(bot)       # guides whose ten-minute timer was lost to a restart
    except Exception:
        log.exception("tour guide catch-up failed")


async def nightly(bot: Bot) -> None:
    from . import backup
    await backup.nightly(bot)
    try:
        n = await db.roll_up_events(90)
        if n:
            log.info("rolled up %d old events", n)
    except Exception:
        log.exception("event roll-up failed")
    try:
        await db.pool().execute(
            "UPDATE ad_tickets SET ip_hash=NULL WHERE ip_hash IS NOT NULL AND created_at < now() - interval '8 days'")
    except Exception:
        log.exception("ad ip cleanup failed")
    try:                                   # promised in docs/PRIVACY.md: activity 180 days, booking chats 12 months
        from . import activity
        await activity.flush()
        await activity.prune()
        await db.pool().execute("DELETE FROM booking_inbox WHERE created_at < now() - interval '12 months'")
        await db.pool().execute(
            "DELETE FROM booking_requests r WHERE last_at < now() - interval '12 months' "
            "AND NOT EXISTS (SELECT 1 FROM booking_inbox b WHERE b.user_id=r.user_id)")
    except Exception:
        log.exception("activity / booking cleanup failed")


async def keepalive() -> None:
    """Render free instances sleep after 15 idle minutes; an inbound hit every 13 keeps us up."""
    if not settings.public_url:
        return
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            await c.get(f"{settings.public_url}/health")
    except Exception as e:
        log.info("keepalive failed: %s", e)


def start(bot: Bot) -> AsyncIOScheduler:
    s = AsyncIOScheduler(timezone="UTC")
    s.add_job(tick, "interval", minutes=1, args=[bot], id="tick", max_instances=1, coalesce=True)
    s.add_job(pull_content, "interval", minutes=30, id="pull", next_run_time=datetime.now(ZoneInfo("UTC")))
    s.add_job(warm_cards, "interval", minutes=30, id="cards", max_instances=1, coalesce=True,
              next_run_time=datetime.now(ZoneInfo("UTC")) + timedelta(minutes=2))
    s.add_job(six_hourly, "interval", hours=6, args=[bot], id="six_hourly",
              next_run_time=datetime.now(ZoneInfo("UTC")) + timedelta(minutes=10))
    from . import announce
    s.add_job(announce.maybe_auto, "interval", minutes=30, args=[bot], id="monthly_announce",
              next_run_time=datetime.now(ZoneInfo("UTC")) + timedelta(minutes=5))
    s.add_job(nightly, "cron", hour=3, minute=7, timezone=ZoneInfo("Asia/Damascus"), args=[bot],
              id="backup", misfire_grace_time=3 * 3600, coalesce=True)
    s.add_job(keepalive, "interval", minutes=settings.keepalive_minutes, id="keepalive")
    s.start()
    return s
