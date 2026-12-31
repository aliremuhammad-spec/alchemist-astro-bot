from __future__ import annotations

import re
from html import escape
from datetime import date, time
from zoneinfo import ZoneInfo, available_timezones

from aiogram import Bot
from aiogram.types import BufferedInputFile, InputMediaPhoto
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import db, heavy
from .ratelimit import check, check_ip
from .astro import geo
from .astro.engine import BirthInput, compute, sky_now, sun_sign
from .astro.render import indian_svg, svg_to_png, western_wheel_svg
from .astro.report import vedic_text, western_text
from .auth import tg_user
from .bot.handlers import save_feedback
from .bot.texts import add_channel_link, add_group_link, t
from .config import settings
from .langs import LANGS

router = APIRouter(prefix="/api")
log = __import__("logging").getLogger("api")
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_TZS = available_timezones()


async def current_user(auth: dict = Depends(tg_user)) -> dict:
    u = auth["user"]
    row = await db.upsert_user(u["id"], u.get("first_name"), u.get("username"), u.get("language_code"),
                               auth.get("start_param"))
    from . import activity
    activity.touch(u["id"], "app")
    activity.maybe_flush()
    return dict(row)


def _lang(req_lang: str | None, user: dict) -> str:
    return req_lang if req_lang in LANGS else user["lang"]


# ───────────── session & meta ─────────────

@router.post("/session")
async def session(src: str | None = None, d: str | None = None, user: dict = Depends(current_user)):
    from . import referral
    if src == "daily":                     # opened from the «Open the app» button of a daily horoscope
        from . import activity
        day = activity.parse_day(d)
        if day:
            await activity.daily_opened(user["id"], day)
    if user.get("start_param") and referral.inviter_from(user["start_param"]):
        await referral.attach(user["id"], user["start_param"])
    profiles = await db.pool().fetch("SELECT * FROM profiles WHERE user_id=$1 ORDER BY is_main DESC, id", user["id"])
    daily = await db.pool().fetchrow("SELECT * FROM daily_prefs WHERE user_id=$1", user["id"])
    return {
        "user": {"id": user["id"], "first_name": user["first_name"], "lang": user["lang"], "tz": user["tz"],
                 "ru_ack": user.get("ru_ack_at") is not None,
                 "ru_blocked": user.get("ru_declined_at") is not None and user.get("ru_ack_at") is None,
                 "country": user.get("country"), "ask_country": not user.get("country_asked") and bool(profiles)},
        "premium": await db.is_premium(user["id"]),
        "is_admin": user["id"] in settings.admin_ids,
        "report_credits": await db.pool().fetchval("SELECT report_credits FROM users WHERE id=$1", user["id"]) or 0,
        "founders": await _founders(user["id"]),
        "tier": await _tier(user["id"]),
        "quota": await _quotas(user["id"]),
        "profiles": [_profile_out(p) for p in profiles],
        "daily": _daily_out(daily),
        "sun_sign": await _sun_of_main(profiles),
        "meta": meta(),
        "match": await _match_on(user["id"]),
        "main_quota": await _main_quota(user["id"]),
        "places_on": user["id"] in settings.admin_ids or await _places_public(),
        "transits_on": await _transits_on(user["id"]),
    }


async def _sun_of_main(profiles) -> int | None:
    """The sign of the person's own chart: what "Today" opens on when they never picked a daily sign."""
    main = next((p for p in profiles if p["is_main"]), None)
    return main and await run_in_threadpool(sun_sign, main["birth_date"].year, main["birth_date"].month, main["birth_date"].day)


async def _transits_on(uid: int) -> bool:
    from . import transits
    return transits.ready() and (uid in settings.admin_ids or await transits.is_public())


async def _places_public() -> bool:
    from . import places
    return await places.is_public()


async def _main_quota(uid: int) -> dict:
    from . import mainchart
    return await mainchart.quota(uid)


async def _match_on(uid: int) -> bool:
    from . import match
    return await match.enabled(uid)


async def _founders(uid: int) -> dict:
    from . import founders
    return await founders.status(uid)


async def _quotas(uid: int) -> dict:
    from . import founders
    return {"natal": await founders.quota(uid, "natal"), "synastry": await founders.quota(uid, "synastry")}


async def _tier(uid: int) -> str | None:
    from . import founders
    return await founders.tier(uid)


def _profile_out(p) -> dict:
    return {"id": p["id"], "name": p["name"], "birth_date": p["birth_date"].isoformat(),
            "birth_time": p["birth_time"].strftime("%H:%M") if p["birth_time"] else None,
            "city": p["city"], "country": p["country"], "indian_style": p["indian_style"], "is_main": p["is_main"]}


def meta() -> dict:
    return {
        "bot": settings.bot_username, "source": settings.source_url,
        "instagram_main": settings.instagram_main,
        "instagram_partner": settings.instagram_partner, "instagram_partner_label": settings.instagram_partner_label,
        "add_channel": add_channel_link(), "add_group": add_group_link(),
        "free_profiles": settings.free_profiles,
        "ads": settings.ads, "chart_ad": settings.chart_ad, "premium_stars": settings.premium_stars,
    }


@router.post("/lang")
async def set_lang(body: dict, user: dict = Depends(current_user)):
    lang = body.get("lang")
    if lang not in LANGS:
        raise HTTPException(400, "lang")
    if user.get("ru_ack_at") is None and (lang == "ru" or user.get("ru_declined_at") is not None):
        raise HTTPException(409, "ru_ack")
    await db.pool().execute("UPDATE users SET lang=$2 WHERE id=$1", user["id"], lang)
    from .bot.handlers import forget_lang
    forget_lang(user["id"])
    return {"ok": True}


@router.post("/ru_ack")
async def ru_ack(user: dict = Depends(current_user)):
    """The user confirmed they are not a citizen of the Russian Federation (shown when picking Russian)."""
    await db.pool().execute("UPDATE users SET ru_ack_at=coalesce(ru_ack_at, now()), ru_declined_at=NULL WHERE id=$1",
                            user["id"])
    from .bot.handlers import forget_lang
    forget_lang(user["id"])
    await db.event(user["id"], "ru_ack")
    return {"ok": True}


@router.post("/ru_decline")
async def ru_decline(user: dict = Depends(current_user)):
    """Cancel on the notice: the app closes and the bot stops serving them until they come back and confirm."""
    if user.get("ru_ack_at") is not None:
        return {"ok": True, "blocked": False}
    await db.pool().execute("UPDATE users SET ru_declined_at=now(), lang='ru' WHERE id=$1", user["id"])
    from .bot.handlers import forget_lang
    forget_lang(user["id"])
    await db.event(user["id"], "ru_declined")
    return {"ok": True, "blocked": True}


@router.post("/me/country")
async def set_country(body: dict, user: dict = Depends(current_user)):
    """Optional country of residence. null (or "") clears it; either way we stop asking."""
    cc = (body.get("country") or "").strip().upper() or None
    if cc is not None and cc not in {c["iso"] for c in geo.countries()}:
        raise HTTPException(400, "country")
    await db.pool().execute("UPDATE users SET country=$2, country_asked=TRUE WHERE id=$1", user["id"], cc)
    return {"ok": True, "country": cc}


@router.post("/me/delete")
async def delete_me(body: dict, user: dict = Depends(current_user)):
    """Erase the caller's data. The app asks for a typed confirmation first."""
    if body.get("confirm") != "DELETE":
        raise HTTPException(400, "confirm")
    if user["id"] in settings.admin_ids:
        raise HTTPException(400, "admins cannot erase themselves here")
    from . import privacy
    return {"ok": True, **await privacy.erase(user["id"])}


# ───────────── geo ─────────────

@router.get("/geo/continents")
async def geo_continents(request: Request, lang: str = "ar"):
    check_ip(request)
    return geo.continents(lang)


@router.get("/geo/countries")
async def geo_countries(request: Request, continent: str):
    check_ip(request)
    if continent.upper() == "ALL":                      # the country-of-residence picker lists every country
        return [{"iso": c["iso"], "name": c["name"]} for c in geo.countries()]
    return geo.countries_in(continent.upper())


@router.get("/geo/cities")
async def geo_cities(request: Request, country: str, q: str = ""):
    check_ip(request)
    return await run_in_threadpool(geo.search_cities, country[:2], q[:60])   # a cold country file is ~1 MB of JSON


# ───────────── charts ─────────────

class ChartIn(BaseModel):
    name: str = Field("", max_length=60)
    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=1800, le=2100)
    hour: int = Field(0, ge=0, le=23)
    minute: int = Field(0, ge=0, le=59)
    time_known: bool = True
    country: str = Field(min_length=2, max_length=2)
    city_id: int
    indian_style: str = "north"
    theme: str = "dark"
    lang: str | None = None
    save: bool = True
    is_mine: bool | None = None   # "this is my own chart"; None = only if the user has no "My chart" yet


def _birth(name, d: date, tm: time | None, city: dict, country: str) -> BirthInput:
    return BirthInput(name=name, year=d.year, month=d.month, day=d.day,
                      hour=tm.hour if tm else 12, minute=tm.minute if tm else 0, time_known=tm is not None,
                      lat=city["lat"], lng=city["lng"], tz=city["tz"],
                      city=city.get("ar") or city["name"], country=country)


def _chart_out(chart: dict, style: str, lang: str, theme: str) -> dict:
    theme = "light" if theme == "light" else "dark"
    out = {k: v for k, v in chart.items() if k != "_subjects"}
    wsvg = re.sub(r"^\s*<\?xml[^>]*>\s*", "", western_wheel_svg(chart, theme))
    out["svg"] = {"western": wsvg, "indian": indian_svg(chart, style, lang, theme)}
    out["text"] = {"western": western_text(chart, lang), "vedic": vedic_text(chart, lang)}
    return out


@router.post("/chart")
async def chart(body: ChartIn, user: dict = Depends(current_user)):
    from .ratelimit import check
    check(user["id"], "chart")
    lang = _lang(body.lang, user)
    if body.save and user.get("ru_ack_at") is None and ("ru" in (user["lang"], lang) or user.get("ru_declined_at")):
        raise HTTPException(403, "ru_ack")   # no birth data from Russian-language users before the notice
    try:
        d = date(body.year, body.month, body.day)
    except ValueError:
        raise HTTPException(400, "invalid date")
    city = geo.city_by_id(body.country, body.city_id)
    if not city:
        raise HTTPException(400, "unknown city")
    tm = time(body.hour, body.minute) if body.time_known else None
    style = "south" if body.indian_style == "south" else "north"
    b = _birth(body.name.strip(), d, tm, city, body.country.upper())
    c = await heavy.run(compute, b)
    profile_id = None
    main_locked = None
    if body.save:
        n = await db.pool().fetchval("SELECT count(*) FROM profiles WHERE user_id=$1", user["id"])
        limit_hit = (n >= settings.free_profiles and user["id"] not in settings.admin_ids
                     and not await db.is_premium(user["id"]))
        if not limit_hit:
            has_main = await db.pool().fetchval("SELECT 1 FROM profiles WHERE user_id=$1 AND is_main", user["id"])
            mine = body.is_mine if body.is_mine is not None else not has_main
            profile_id = await db.pool().fetchval(
                """INSERT INTO profiles(user_id,name,birth_date,birth_time,city_id,city,country,lat,lng,tz,
                     indian_style,is_main) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,FALSE) RETURNING id""",
                user["id"], b.name or (user["first_name"] or "—"), d, tm, body.city_id, b.city, b.country,
                b.lat, b.lng, b.tz, style)
            if mine:
                from . import mainchart
                try:
                    await set_main(user["id"], profile_id)
                except mainchart.MainLimit as e:   # the chart is saved; it just can't become "My chart" yet
                    main_locked = e.next_at or ""
    await db.event(user["id"], "chart")
    trial = 0
    if profile_id and n == 0:                  # the first saved chart starts the new-user trial (app/sales.py)
        from . import sales
        try:
            trial = await sales.start_trial(user["id"])
        except Exception:
            log.exception("trial start failed")
    out = await heavy.run(_chart_out, c, style, lang, body.theme)
    out["trial_days"] = trial
    out["profile_id"] = profile_id
    out["profile_limit_hit"] = body.save and profile_id is None
    out["main_locked"] = main_locked
    out["sun_sign"] = c["western"]["points"]["sun"]["sign"]
    return out


async def _load_profile(pid: int, uid: int) -> dict:
    p = await db.pool().fetchrow("SELECT * FROM profiles WHERE id=$1 AND user_id=$2", pid, uid)
    if not p:
        raise HTTPException(404, "profile")
    return dict(p)


def _profile_birth(p: dict) -> BirthInput:
    city = {"lat": p["lat"], "lng": p["lng"], "tz": p["tz"], "name": p["city"], "ar": p["city"]}
    return _birth(p["name"], p["birth_date"], p["birth_time"], city, p["country"])


@router.get("/profiles/{pid}/chart")
async def profile_chart(pid: int, style: str | None = None, theme: str = "dark", lang: str | None = None,
                        user: dict = Depends(current_user)):
    from .ratelimit import check
    check(user["id"], "view")
    p = await _load_profile(pid, user["id"])
    style = style if style in ("north", "south") else p["indian_style"]
    c = await heavy.run(compute, _profile_birth(p))
    out = await heavy.run(_chart_out, c, style, _lang(lang, user), theme)
    out["profile_id"] = pid
    return out


@router.delete("/profiles/{pid}")
async def delete_profile(pid: int, user: dict = Depends(current_user)):
    was_main = await db.pool().fetchval(
        "DELETE FROM profiles WHERE id=$1 AND user_id=$2 RETURNING is_main", pid, user["id"])
    if was_main:  # "My chart" passes to the oldest remaining chart, so personal features keep working
        from . import mainchart
        nxt = await db.pool().fetchval("SELECT id FROM profiles WHERE user_id=$1 ORDER BY id LIMIT 1", user["id"])
        if nxt:
            try:   # the hand-over counts as a change; with none left the user simply has no "My chart" for now
                await set_main(user["id"], nxt, count_always=True)
            except mainchart.MainLimit:
                pass
    return {"ok": True}


async def set_main(uid: int, pid: int, *, count_always: bool = False) -> bool:
    """Make one profile "My chart" and re-point everything that follows it (daily sign, later transits).
    Limited to mainchart.LIMIT changes per 30 days (raises mainchart.MainLimit). True if it changed."""
    from . import mainchart
    try:
        bd = await mainchart.change(uid, pid, count_always=count_always)
    except LookupError:
        raise HTTPException(404, "profile")
    if bd is None:
        return False
    sign = await run_in_threadpool(sun_sign, bd.year, bd.month, bd.day)
    r = await db.pool().execute("UPDATE daily_prefs SET sign=$2 WHERE user_id=$1 AND follow_main", uid, sign)
    if not r.endswith(" 0"):
        from . import scheduler
        scheduler.invalidate()
    return True


@router.post("/profiles/{pid}/main")
async def make_main(pid: int, user: dict = Depends(current_user)):
    from . import mainchart
    try:
        changed = await set_main(user["id"], pid)
    except mainchart.MainLimit as e:
        raise HTTPException(409, "main_limit:" + (e.next_at or ""))
    if changed:
        await db.event(user["id"], "main_chart_set")
    return {"ok": True, "main_quota": await mainchart.quota(user["id"])}


@router.post("/profiles/{pid}/send")
async def send_profile(pid: int, request: Request, body: dict | None = None, user: dict = Depends(current_user)):
    """Send chart images + full text to the user's private chat with the bot."""
    check(user["id"], "send")
    bot: Bot = request.app.state.bot
    p = await _load_profile(pid, user["id"])
    lang = _lang((body or {}).get("lang"), user)
    style = (body or {}).get("style") or p["indian_style"]
    c = await heavy.run(compute, _profile_birth(p))
    wpng = await heavy.run(svg_to_png, western_wheel_svg(c, "dark"), 1100)
    ipng = await heavy.run(svg_to_png, indian_svg(c, style, lang, "dark"), 900)
    caption = t(lang, "chart_caption", name=escape(p["name"]))
    if wpng and ipng:
        await bot.send_media_group(user["id"], [
            InputMediaPhoto(media=BufferedInputFile(wpng, "western.png"), caption=caption),
            InputMediaPhoto(media=BufferedInputFile(ipng, "vedic.png"))])
    await bot.send_message(user["id"], western_text(c, lang))
    await bot.send_message(user["id"], vedic_text(c, lang))
    await db.event(user["id"], "chart_sent")
    return {"ok": True}


# ───────────── daily horoscope ─────────────

def _daily_out(row) -> dict | None:
    if not row:
        return None
    return {"subscribed": row["subscribed"], "send_time": row["send_time"], "tz": row["tz"], "sign": row["sign"],
            "follow_main": row["follow_main"]}


class DailyIn(BaseModel):
    subscribed: bool = True
    send_time: str = "08:00"
    tz: str
    sign: int | None = Field(None, ge=0, le=11)


@router.post("/daily")
async def set_daily(body: DailyIn, user: dict = Depends(current_user)):
    if not HHMM.match(body.send_time):
        raise HTTPException(400, "send_time must be HH:MM")
    if body.tz not in _TZS:
        raise HTTPException(400, "unknown timezone")
    sign = body.sign
    follow = sign is None
    if sign is None:
        main = await db.pool().fetchrow(
            "SELECT birth_date FROM profiles WHERE user_id=$1 ORDER BY is_main DESC, id LIMIT 1", user["id"])
        if not main:
            raise HTTPException(400, "choose a sign")
        bd = main["birth_date"]
        sign = await run_in_threadpool(sun_sign, bd.year, bd.month, bd.day)
    await db.pool().execute(
        """INSERT INTO daily_prefs(user_id,subscribed,send_time,tz,sign,follow_main) VALUES($1,$2,$3,$4,$5,$6)
           ON CONFLICT(user_id) DO UPDATE SET subscribed=$2, send_time=$3, tz=$4, sign=$5, follow_main=$6""",
        user["id"], body.subscribed, body.send_time, body.tz, sign, follow)
    await db.pool().execute("UPDATE users SET tz=$2 WHERE id=$1", user["id"], body.tz)
    await db.event(user["id"], "daily_on" if body.subscribed else "daily_off")
    row = await db.pool().fetchrow("SELECT * FROM daily_prefs WHERE user_id=$1", user["id"])
    from . import scheduler
    scheduler.invalidate()
    return _daily_out(row)


# ───────────── channels / groups ─────────────

@router.get("/channels")
async def my_channels(user: dict = Depends(current_user)):
    rows = await db.pool().fetch(
        "SELECT chat_id,title,kind,active,send_time,tz,lang,ref_link FROM broadcast_chats WHERE added_by=$1 ORDER BY created_at",
        user["id"])
    return [dict(r) for r in rows]


class ChannelIn(BaseModel):
    send_time: str
    tz: str
    lang: str = "ar"
    active: bool = True
    ref_link: str | None = None


def clean_ref_link(link: str | None) -> str | None:
    """Accept only this bot's Telegram affiliate links: t.me/<bot>?start=_tgr_XXXX."""
    link = (link or "").strip()
    if not link:
        return None
    m = re.match(r"^(?:https?://)?t\.me/([A-Za-z0-9_]+)\?start=(_tgr_[A-Za-z0-9_-]{4,64})$", link)
    if not m or m[1].lower() != settings.bot_username.lower():
        raise HTTPException(400, "bad_ref_link")
    return f"https://t.me/{settings.bot_username}?start={m[2]}"


@router.post("/channels/{chat_id}")
async def update_channel(chat_id: int, body: ChannelIn, user: dict = Depends(current_user)):
    if not HHMM.match(body.send_time) or body.tz not in _TZS or body.lang not in ("ar", "en"):
        raise HTTPException(400, "invalid settings")
    ref = clean_ref_link(body.ref_link)
    r = await db.pool().execute(
        """UPDATE broadcast_chats SET send_time=$3, tz=$4, lang=$5, active=$6, ref_link=$7,
             last_sent = CASE WHEN send_time <> $3 THEN NULL ELSE last_sent END
           WHERE chat_id=$1 AND added_by=$2""",
        chat_id, user["id"], body.send_time, body.tz, body.lang, body.active, ref)
    if r.endswith(" 0"):
        raise HTTPException(404, "chat")
    from . import scheduler
    scheduler.invalidate()
    return {"ok": True}


# ───────────── user guide ─────────────

@router.post("/guide")
async def send_guide(request: Request, body: dict | None = None, user: dict = Depends(current_user)):
    """Send the user guide PDF to the user's chat with the bot, in the language they read the app in."""
    check(user["id"], "guide")
    from . import guide
    await guide.send(request.app.state.bot, user["id"], _lang((body or {}).get("lang"), user))
    await db.event(user["id"], "guide_sent")
    return {"ok": True}


# ───────────── feedback ─────────────

class FeedbackIn(BaseModel):
    text: str = Field(min_length=3, max_length=3500)


@router.post("/feedback")
async def feedback(body: FeedbackIn, request: Request, user: dict = Depends(current_user)):
    check(user["id"], "feedback")
    await save_feedback(request.app.state.bot, user["id"], user["first_name"], user["username"], body.text)
    return {"ok": True}


@router.get("/sky")
async def sky(request: Request):
    check_ip(request)
    return await run_in_threadpool(sky_now)


@router.get("/timezones")
async def timezones():
    return sorted(z for z in _TZS if "/" in z and not z.startswith(("Etc/", "SystemV/", "posix/", "right/")))


def tz_ok(tz: str) -> bool:
    try:
        ZoneInfo(tz)
        return True
    except Exception:
        return False


@router.get("/monthly")
async def monthly(sign: int | None = None, lang: str | None = None, user: dict = Depends(current_user)):
    """This month's forecast for one sign (default: the user's own sign from their settings or main chart)."""
    from . import content
    from .astro.names import SIGN_KEYS
    lg = _lang(lang, user)
    data = await content.monthly_current(lg) or await content.monthly_current("en" if lg == "ar" else "ar")
    mine = None
    from .bot.inline import known_user
    k, _ = await known_user(user["id"])
    if k:
        mine = SIGN_KEYS.index(k)
    if sign is None or not 0 <= sign <= 11:
        sign = mine if mine is not None else 0
    if not data:
        return {"available": False, "sign": sign, "mine": mine}
    return {"available": True, "sign": sign, "mine": mine, "month": data["month"], "title": data["title"],
            "period": data["period"], "notes": data["notes"], "overview": data["overview"],
            "reading": data["signs"][SIGN_KEYS[sign]]}


@router.get("/daily/today")
async def daily_today(tz: str = "Asia/Damascus", sign: int | None = None, lang: str | None = None,
                      user: dict = Depends(current_user)):
    """Today's reading for one sign, with every clock time converted to the reader's zone."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from . import card, content, forecasts
    from .astro import dayscore
    from .astro.names import SIGN_KEYS
    tz = tz if tz in _TZS else "Asia/Damascus"
    lg = _lang(lang, user)
    if sign is None or not 0 <= sign <= 11:
        pref = await db.pool().fetchval("SELECT sign FROM daily_prefs WHERE user_id=$1", user["id"])
        sign = pref if pref is not None else 0
    day = datetime.now(ZoneInfo(tz)).date()
    data = await content.daily_fresh(day, lg)
    scores = await run_in_threadpool(dayscore.scores, day, sign)        # from the sky, so they are there before the text is
    if not data:
        return {"day": day.isoformat(), "available": False, "sign": sign, "scores": scores}
    body = forecasts.daily_sign_html(data, SIGN_KEYS[sign], lg, tz)
    return {"day": day.isoformat(), "available": True, "sign": sign, "tz": tz,
            "html": body.replace("\n", "<br>"), "scores": scores, "line": card.line_for(data, sign, lg),
            "parts": forecasts.daily_sign_parts(data, SIGN_KEYS[sign], lg, tz),
            "overview": forecasts.daily_overview_html(data, lg, tz).replace("\n", "<br>")}


# ───────────── «شوف توافقك مع حدا» ─────────────

class MatchInviteIn(BaseModel):
    kind: str = Field(pattern="^(love|friend|work)$")
    profile_id: int
    group: bool = False


class MatchAcceptIn(BaseModel):
    token: str = Field(max_length=32)
    profile_id: int


@router.post("/match/invite")
async def match_invite(body: MatchInviteIn, request: Request, user: dict = Depends(current_user)):
    from . import match
    if not await match.enabled(user["id"]):
        raise HTTPException(403, "match_locked")
    check(user["id"], "light")
    try:
        token = await match.create_invite(user["id"], body.profile_id, body.kind, body.group)
    except PermissionError:
        raise HTTPException(404, "profile")
    lang = user["lang"]
    name = user["first_name"] or ""
    prepared = None if body.group else await match.prepared_share(request.app.state.bot, user["id"], token, name,
                                                                  body.kind, lang)
    share = (f"💞 {name} حابب يعرف توافقه معك ({match.kind_label(body.kind, 'ar')}). موافق؟ افتح الرابط:" if lang == "ar"
             else f"💞 {name} would like to see how compatible you are ({match.kind_label(body.kind, 'en')}). Open the link:")
    return {"token": token, "links": match.links(token), "prepared_id": prepared, "share_text": share}


@router.get("/match/invite/{token}")
async def match_invite_info(token: str, user: dict = Depends(current_user)):
    from datetime import datetime, timezone
    from . import match
    inv = await match.get_invite(token)
    if not inv:
        raise HTTPException(404, "invite")
    done = await db.pool().fetchrow("SELECT * FROM matches WHERE token=$1 AND b_uid=$2", token, user["id"])
    lang = user["lang"]
    return {"inviter": inv["inviter_name"], "kind": inv["kind"], "kind_label": match.kind_label(inv["kind"], lang),
            "group": inv["is_group"], "chat_title": inv["chat_title"], "mine": inv["inviter"] == user["id"],
            "expired": inv["expires_at"] < datetime.now(timezone.utc) or (inv["is_group"] and not inv["chat_id"]),
            "result": match._out(done, inv["inviter_name"], user["first_name"], match.L(lang)) if done else None}


@router.post("/match/accept")
async def match_accept(body: MatchAcceptIn, request: Request, user: dict = Depends(current_user)):
    from . import match
    check(user["id"], "synastry")
    try:
        return await match.accept(request.app.state.bot, body.token, user["id"], user["first_name"], body.profile_id)
    except PermissionError:
        raise HTTPException(400, "self")
    except LookupError as e:
        raise HTTPException(404, str(e))


@router.post("/match/decline")
async def match_decline(body: dict, request: Request, user: dict = Depends(current_user)):
    from . import match
    await match.decline(request.app.state.bot, str(body.get("token", ""))[:32], user["id"], user["first_name"])
    return {"ok": True}


@router.post("/match/{mid}/report")
async def match_report(mid: int, request: Request, user: dict = Depends(current_user)):
    from . import match
    check(user["id"], "light")
    try:
        return await match.request_report(request.app.state.bot, mid, user["id"])
    except LookupError:
        raise HTTPException(404, "match")


@router.get("/booking/services")
async def booking_services(user: dict = Depends(current_user)):
    """The owner's personal readings, booked through a chat with the bot owner (app/bot/booking.py)."""
    from .bot.booking import services
    return {"services": services(), "bot": settings.bot_username}


# ───────────── sales funnel: which locked screen a user saw (app/sales.py) ─────────────

class TrackIn(BaseModel):
    place: str = Field(..., max_length=20)


@router.post("/track/paywall")
async def track_paywall(body: TrackIn, user: dict = Depends(current_user)):
    from . import sales
    if body.place in sales.PLACES:
        await sales.track(user["id"], "paywall_view", body.place)
    return {"ok": True}
