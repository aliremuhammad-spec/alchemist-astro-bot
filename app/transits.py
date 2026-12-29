"""Weekly personal forecast from transits and dashas ("توقعاتي الأسبوعية").

Every user with a «خارطتي» gets it once a week, on the weekday they were born (from the birth date),
at their daily-horoscope time and timezone (08:00 when they have none). Premium members (and admins)
get the full forecast: 3-5 transits with their real dates, the dasha, gochara; the message is short
(title, dates, one-line summary, advice) and the full texts open in the app. Free users get one line
about their strongest transit and a Premium button (13 Dec 2026, Ali).

The texts come from the private timing database (interp.timing, uploaded from the dashboard). The
calculation is app/astro/transits.py. Until an admin switches it on from the dashboard, only admins see
it and only admins can send themselves a test.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from html import escape


def escape_t(s: str) -> str:
    return escape(s, quote=False)
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from fastapi import APIRouter, Depends, HTTPException

from . import db, heavy, interp, tg
from .api import _lang, _profile_birth, current_user
from .astro import ephem
from .astro import transits as calc
from .config import settings
from .langs import base, pick

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/transits")

FLAG = "transits_public"
NATAL_V = 1

MONTHS = {"ar": ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول",
                 "تشرين الأول", "تشرين الثاني", "كانون الأول"],
          "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
TONE = {"supportive": "🟢", "neutral": "🔵", "challenging": "🟠"}
STILL = {"ar": "🕰 مستمر من قبل:", "en": "🕰 Still running:", "ru": "🕰 Продолжается:", "kk": "🕰 Жалғасуда:"}
TX = {
    "ar": {
        "title": "🔭 <b>توقعاتك الأسبوعية</b> · {range}",
        "sub": "<i>من عبور الكواكب على خارطتك {name}، والداشا اللي عم تعيشها.</i>",
        "sub_west": "<i>من عبور الكواكب على خارطتك {name}.</i>",
        "west": "🌍 <b>العبورات</b>", "vedic": "🕉 <b>الفيدي</b>",
        "from_to": "من {a} لـ {b}", "exact": "بيكون بأقوى درجاته يوم {d}", "on": "يوم {d}", "since": "من {d}",
        "until": "مستمرة لحد {d}", "till": "لحد {d}", "starts": "بتبلّش {d}",
        "soft": "التأثير المريح لهالعبور أخف هالمرة، لأن في كوكب تاني بيعاكسه.",
        "no_time": "<i>ساعة ولادتك مش مسجلة، فما حسبنا البيوت والزوايا والداشا. إذا بتعرفها ضيفها لخارطتك.</i>",
        "quiet": "أسبوع هادي بدون عبورات قوية على خارطتك.",
        "more": "📖 التوقعات كاملة", "premium_btn": "✨ اشترك بالمميز",
        "teaser_h": "أقوى عبور بأسبوعك:",
        "teaser_lock": "🔒 التوقعات الكاملة، مع تواريخ كل عبور ونصيحته والداشا اللي عم تعيشها، للمشتركين المميزين.",
        "stopped": "إذا ما بدك توصلك، فيك توقفها من التطبيق.",
    },
    "en": {
        "title": "🔭 <b>Your week ahead</b> · {range}",
        "sub": "<i>From the planets moving over your chart {name}, and the dasha you're living in.</i>",
        "sub_west": "<i>From the planets moving over your chart {name}.</i>",
        "west": "🌍 <b>Transits</b>", "vedic": "🕉 <b>Vedic</b>",
        "from_to": "{a} to {b}", "exact": "strongest on {d}", "on": "on {d}", "since": "from {d}",
        "until": "runs until {d}", "till": "until {d}", "starts": "starts {d}",
        "soft": "This helpful effect is softer this time, because another planet works against it.",
        "no_time": "<i>Your birth time isn't saved, so houses, angles and the dasha are left out. Add it to your chart if you know it.</i>",
        "quiet": "A quiet week with no strong transits to your chart.",
        "more": "📖 Full forecast", "premium_btn": "✨ Go Premium",
        "teaser_h": "Your strongest transit this week:",
        "teaser_lock": "🔒 The full forecast, with each transit's dates and advice and your current dasha, is for Premium members.",
        "stopped": "You can turn these off in the app.",
    },
}


def L(lang: str | None) -> str:
    return "ar" if lang == "ar" else "en"


# ───────────── who gets what ─────────────

# The flag is read once and then kept in memory. dispatch() runs every minute from the scheduler, and
# reading it from the database each time kept Neon awake around the clock (about 6 CU-hours a day).
_public: dict = {"value": None, "read": None}
PUBLIC_REREAD = 6 * 3600


async def is_public() -> bool:
    now = datetime.now(timezone.utc)
    read = _public["read"]
    if _public["value"] is None or read is None or (now - read).total_seconds() > PUBLIC_REREAD:
        _public["value"] = await db.kv_get(FLAG, "") == "1"
        _public["read"] = now
    return _public["value"]


async def set_public(on: bool) -> None:
    await db.kv_set(FLAG, "1" if on else "0")
    _public["value"], _public["read"] = on, datetime.now(timezone.utc)
    invalidate()


def ready() -> bool:
    return ephem.available() and interp.timing.ready()


async def access(uid: int) -> tuple[dict | None, str | None]:
    """(«خارطتي», None) for the full forecast; reasons: soon (off / no data), no_main, premium (teaser)."""
    admin = uid in settings.admin_ids
    if not ready() or (not admin and not await is_public()):
        return None, "soon"
    p = await db.pool().fetchrow("SELECT * FROM profiles WHERE user_id=$1 AND is_main", uid)
    if not p:
        return None, "no_main"
    if not admin and not await db.is_premium(uid):
        return dict(p), "premium"
    return dict(p), None


# ───────────── computing a week ─────────────

def _natal_key(p: dict) -> str:
    return json.dumps([NATAL_V, p["id"], str(p["birth_date"]), str(p["birth_time"]), round(p["lat"], 4),
                       round(p["lng"], 4), p["tz"]])


def _natal_compute(p: dict) -> dict:
    from .astro.engine import compute
    b = _profile_birth(p)
    return calc.natal_from_chart(compute(b), b)


async def natal(p: dict) -> dict:
    """The natal points of «خارطتي», computed once and kept until the chart changes."""
    key = _natal_key(p)
    row = await db.pool().fetchrow("SELECT natal, natal_key FROM weekly_transits WHERE user_id=$1", p["user_id"])
    if row and row["natal_key"] == key and row["natal"]:
        n = row["natal"]
        return n if isinstance(n, dict) else json.loads(n)
    n = await heavy.run(_natal_compute, p)
    await db.pool().execute(
        """INSERT INTO weekly_transits(user_id, natal, natal_key) VALUES($1,$2::jsonb,$3)
           ON CONFLICT (user_id) DO UPDATE SET natal=EXCLUDED.natal, natal_key=EXCLUDED.natal_key""",
        p["user_id"], json.dumps(n), key)
    return n


async def _tz(uid: int, p: dict) -> str:
    """The timezone the user gets the daily horoscope in, else their app timezone, else the birth one."""
    for z in (await db.pool().fetchval(
            "SELECT COALESCE(d.tz, u.tz) FROM users u LEFT JOIN daily_prefs d ON d.user_id=u.id WHERE u.id=$1",
            uid), p.get("tz"), "Asia/Damascus"):
        try:
            if z:
                ZoneInfo(z)
                return z
        except Exception:
            continue
    return "Asia/Damascus"


def _entry(cat: str, k1=None, k2=None, k3=None):
    system = "vedic" if cat.startswith(("dasha", "gochara")) else "western"
    return interp.timing.get(system, cat, k1, k2, k3)


def week_start_for(birth: date, today: date) -> date:
    """The latest day on or before `today` that falls on the birth weekday."""
    return today - timedelta(days=(today.weekday() - birth.weekday()) % 7)


async def build(p: dict, day: date, tz: str, store: bool = True) -> dict:
    n = await natal(p)
    start = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(tz))
    t0 = datetime.now(timezone.utc)
    data = await heavy.run(calc.week, n, start, _entry, interp.timing.reference, await _told(p, day))
    log.info("weekly transits for %s built in %.2fs", p["user_id"], (datetime.now(timezone.utc) - t0).total_seconds())
    data.update(tz=tz, week_start=day.isoformat(), name=p["name"], profile_id=p["id"], natal_key=_natal_key(p))
    if store:
        await db.pool().execute(
            """INSERT INTO transit_reports(user_id, week_start, data) VALUES($1,$2,$3::jsonb)
               ON CONFLICT (user_id, week_start) DO UPDATE SET data=EXCLUDED.data, created_at=now()""",
            p["user_id"], day, json.dumps(data, ensure_ascii=False))
    return data


TOLD_WEEKS = 9


async def _told(p: dict, day: date) -> set[str]:
    """Ids of the western items this chart had in the weeks before `day`."""
    rows = await db.pool().fetch(
        "SELECT data FROM transit_reports WHERE user_id=$1 AND week_start < $2 AND week_start >= $3",
        p["user_id"], day, day - timedelta(weeks=TOLD_WEEKS))
    out: set[str] = set()
    for r in rows:
        d = r["data"] if isinstance(r["data"], dict) else json.loads(r["data"])
        if d.get("natal_key") == _natal_key(p):
            out |= {h["id"] for h in d.get("western") or []}
    return out


def running(data: dict, lang: str) -> str:
    """"Still running: X (until 3 May) · Y (until 8 June)": the slow aspects of earlier weeks, in one line."""
    y = datetime.fromisoformat(data["start"]).astimezone(ZoneInfo(data["tz"])).year
    parts = []
    for h in data.get("running") or []:
        title = (pick(interp.timing.by_id(h["id"]) or {}, lang) or {}).get("title")
        if title:
            parts.append(f"{title} ({TX[base(lang)]['till'].format(d=_d(h.get('end'), data['tz'], lang, y))})")
    return f"{pick(STILL, lang)} " + " · ".join(parts) if parts else ""


async def stored(uid: int, day: date, p: dict) -> dict | None:
    """This week's saved forecast, unless «خارطتي» changed since it was made."""
    row = await db.pool().fetchrow("SELECT data FROM transit_reports WHERE user_id=$1 AND week_start=$2", uid, day)
    if not row:
        return None
    d = row["data"] if isinstance(row["data"], dict) else json.loads(row["data"])
    return d if d.get("natal_key") == _natal_key(p) else None


# ───────────── words ─────────────

def _d(iso: str | None, tz: str, lang: str, year: int | None = None) -> str:
    if not iso:
        return ""
    t = datetime.fromisoformat(iso).astimezone(ZoneInfo(tz))
    m = MONTHS[base(lang)][t.month - 1]
    s = f"{t.day} {m}" if lang == "ar" else f"{m} {t.day}"
    return s if year == t.year else f"{s} {t.year}"


def _range(data: dict, lang: str) -> str:
    tz = data["tz"]
    a = datetime.fromisoformat(data["start"]).astimezone(ZoneInfo(tz))
    b = datetime.fromisoformat(data["end"]).astimezone(ZoneInfo(tz)) - timedelta(days=1)
    if lang == "ar":
        return f"{a.day}–{b.day} {MONTHS['ar'][b.month - 1]}" if a.month == b.month \
            else f"{a.day} {MONTHS['ar'][a.month - 1]} – {b.day} {MONTHS['ar'][b.month - 1]}"
    return f"{MONTHS['en'][a.month - 1]} {a.day}–{b.day}" if a.month == b.month \
        else f"{MONTHS['en'][a.month - 1]} {a.day} – {MONTHS['en'][b.month - 1]} {b.day}"


def _when(h: dict, data: dict, lang: str) -> str:
    x, tz = TX[base(lang)], data["tz"]
    y = datetime.fromisoformat(data["start"]).astimezone(ZoneInfo(tz)).year
    k = h["kind"]
    if k == "aspect":
        if h["body"] == "moon":
            return x["on"].format(d=_d(h.get("exact"), tz, lang, y))
        s = x["from_to"].format(a=_d(h.get("start"), tz, lang, y), b=_d(h.get("end"), tz, lang, y))
        if h.get("start", "")[:10] == h.get("end", "")[:10]:
            s = x["on"].format(d=_d(h.get("start"), tz, lang, y))
        elif h.get("exact"):
            s += " · " + x["exact"].format(d=_d(h["exact"], tz, lang, y))
        return s
    if k in ("house", "gochara"):
        return x["since"].format(d=_d(h.get("ingress"), tz, lang, y))
    if k == "dasha":
        return x["starts"].format(d=_d(h["start"], tz, lang, y)) if h.get("new") \
            else x["until"].format(d=_d(h["end"], tz, lang, y))
    return ""


def items(data: dict, lang: str) -> list[dict]:
    """Everything to show, in order, with its texts in `lang`. Entries missing from the database
    (a newer upload dropped them) are skipped. Entry texts follow the ru/kk -> en fallback."""
    out = []
    for group in ("western", "dasha", "gochara"):
        for h in data.get(group) or []:
            e = interp.timing.by_id(h["id"])
            if not e:
                continue
            tx = pick(e, lang) or {}
            out.append({"id": h["id"], "group": "western" if group == "western" else "vedic", "kind": h["kind"],
                        "tone": e.get("tone") or "neutral", "title": tx.get("title") or "",
                        "summary": tx.get("summary") or "", "text": tx.get("text") or "",
                        "advice": tx.get("advice") or "", "when": _when(h, data, lang),
                        "note": TX[base(lang)]["soft"] if h.get("softened") else ""})
    return out


def _item_html(it: dict) -> str:
    s = f"{TONE.get(it['tone'], '🔵')} <b>{escape_t(it['title'])}</b>"
    if it["when"]:
        s += f"\n📅 {escape_t(it['when'])}"
    if it["summary"]:
        s += f"\n{escape_t(it['summary'])}"
    if it["note"]:
        s += f"\n<i>{escape_t(it['note'])}</i>"
    if it["advice"]:
        s += f"\n💡 {escape_t(it['advice'])}"
    return s


def message(data: dict, lang: str, member: bool) -> str:
    x = TX[base(lang)]
    its = items(data, lang)
    head = x["title"].format(range=_range(data, lang))
    name = f"«{escape_t(data.get('name') or '')}»"
    if not member:
        top = next((i for i in its if i["group"] == "western"), None) or (its[0] if its else None)
        body = f"{x['teaser_h']} <b>{escape_t(top['title'])}</b>\n{escape_t(top['summary'])}" if top else x["quiet"]
        return f"{head}\n\n{body}\n\n{x['teaser_lock']}"
    west = [i for i in its if i["group"] == "western"]
    ved = [i for i in its if i["group"] == "vedic"]
    parts = [head, (x["sub"] if ved else x["sub_west"]).format(name=name)]
    parts.append(x["west"] + "\n\n" + ("\n\n".join(_item_html(i) for i in west) if west else x["quiet"]))
    if (line := running(data, lang)):
        parts.append(f"<i>{escape_t(line)}</i>")
    if ved:
        parts.append(x["vedic"] + "\n\n" + "\n\n".join(_item_html(i) for i in ved))
    if not data.get("time_known"):
        parts.append(x["no_time"])
    disc = pick(interp.timing.meta.get("disclaimer") or {}, lang)
    parts.append(f"<i>{escape_t(disc)}</i>" if disc else "")
    return "\n\n".join(p for p in parts if p)


def keyboard(lang: str, member: bool) -> InlineKeyboardMarkup:
    x = TX[base(lang)]
    url = f"{settings.public_url}/#" + ("mytransits" if member else "premium")
    rows = [[InlineKeyboardButton(text=x["more"] if member else x["premium_btn"], web_app=WebAppInfo(url=url))]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def split(text: str, limit: int = 3900) -> list[str]:
    out, cur = [], ""
    for para in text.split("\n\n"):
        if cur and len(cur) + len(para) + 2 > limit:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para[:limit]
    return out + ([cur] if cur else [])


async def send(bot: Bot, uid: int, data: dict, lang: str, member: bool) -> bool | None:
    msgs = split(message(data, lang, member))
    ok: bool | None = True
    for i, m in enumerate(msgs):
        ok = await tg.send(bot, uid, m, keyboard(lang, member) if i == len(msgs) - 1 else None)
        if not ok:
            break
    return ok


# ───────────── weekly delivery (in-memory, like the daily horoscope) ─────────────

_state: dict = {"rows": [], "loaded": None, "dirty": True}
RELOAD_EVERY = 6 * 3600


def invalidate() -> None:
    _state["dirty"] = True


async def _reload() -> None:
    rows = await db.pool().fetch(
        """SELECT u.id AS user_id, u.lang, p.birth_date, COALESCE(d.send_time, '08:00') AS send_time,
                  COALESCE(d.tz, u.tz, p.tz) AS tz, w.last_sent
           FROM users u JOIN profiles p ON p.user_id=u.id AND p.is_main
           LEFT JOIN daily_prefs d ON d.user_id=u.id
           LEFT JOIN weekly_transits w ON w.user_id=u.id
           WHERE NOT u.blocked AND COALESCE(w.enabled, TRUE)""")
    _state["rows"] = [dict(r) for r in rows]
    _state["loaded"] = datetime.now(timezone.utc)
    _state["dirty"] = False


def _due(r: dict, now_utc: datetime) -> date | None:
    try:
        now = now_utc.astimezone(ZoneInfo(r["tz"] or "Asia/Damascus"))
    except Exception:
        now = now_utc.astimezone(ZoneInfo("Asia/Damascus"))
    today = now.date()
    if today.weekday() != r["birth_date"].weekday() or now.strftime("%H:%M") < r["send_time"]:
        return None
    if r["last_sent"] is not None and r["last_sent"] >= today:
        return None
    return today


async def _claim(uid: int, day: date) -> bool:
    return bool(await db.pool().fetchval(
        """INSERT INTO weekly_transits(user_id, last_sent) VALUES($1,$2)
           ON CONFLICT (user_id) DO UPDATE SET last_sent=EXCLUDED.last_sent
           WHERE weekly_transits.last_sent IS NULL OR weekly_transits.last_sent < EXCLUDED.last_sent
           RETURNING user_id""", uid, day))


async def deliver(bot: Bot, uid: int, day: date, lang: str) -> bool | None:
    """Build and send one user's week. None = try again later."""
    p, why = await access(uid)
    if why in ("soon", "no_main"):
        return True                                   # nothing to send; the claim stands for today
    data = await build(p, day, await _tz(uid, p))
    ok = await send(bot, uid, data, lang, why is None)
    if ok:
        await db.event(uid, "transits_sent", "member" if why is None else "free")
    return ok


async def dispatch(bot: Bot) -> None:
    if not ready() or not await is_public():
        return
    age = (datetime.now(timezone.utc) - _state["loaded"]).total_seconds() if _state["loaded"] else None
    if _state["dirty"] or age is None or age > RELOAD_EVERY:
        await _reload()
    now = datetime.now(timezone.utc)
    for r in _state["rows"]:
        day = _due(r, now)
        if not day:
            continue
        prev = r["last_sent"]
        r["last_sent"] = day
        try:
            if not await _claim(r["user_id"], day):
                continue
            ok = await deliver(bot, r["user_id"], day, r["lang"])
        except Exception:
            log.exception("weekly transits for %s failed", r["user_id"])
            ok = None
        if ok is False:
            await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id=$1", r["user_id"])
        elif ok is None and r.get("_fails", 0) < 2:          # give it two more tries today, not forever
            r["_fails"] = r.get("_fails", 0) + 1
            await db.pool().execute("UPDATE weekly_transits SET last_sent=$2 WHERE user_id=$1", r["user_id"], prev)
            r["last_sent"] = prev


# ───────────── the app ─────────────

@router.get("/me")
async def me(lang: str | None = None, user: dict = Depends(current_user)):
    lang = L(_lang(lang, user))
    p, why = await access(user["id"])
    enabled = await db.pool().fetchval("SELECT enabled FROM weekly_transits WHERE user_id=$1", user["id"])
    out = {"state": why or "ok", "enabled": enabled is not False}
    if why in ("soon", "no_main"):
        return out
    tz = await _tz(user["id"], p)
    day = week_start_for(p["birth_date"], datetime.now(ZoneInfo(tz)).date())
    data = await stored(user["id"], day, p) or await build(p, day, tz)
    its = items(data, lang)
    out.update(week_start=data["week_start"], range=_range(data, lang), name=p["name"],
               time_known=data.get("time_known", True), weekday=p["birth_date"].weekday())
    if why == "premium":
        top = next((i for i in its if i["group"] == "western"), None)
        out["teaser"] = {k: top[k] for k in ("title", "summary", "tone")} if top else None
        # the rest of the week by name only: what each one says is the paid part
        out["locked"] = [{"title": i["title"], "tone": i["tone"], "when": i.get("when")} for i in its if i is not top][:12]
        return out
    out["items"] = its
    out["running"] = running(data, lang)
    out["disclaimer"] = pick(interp.timing.meta.get("disclaimer") or {}, lang)
    return out


@router.post("/toggle")
async def toggle(body: dict, user: dict = Depends(current_user)):
    on = bool(body.get("on"))
    await db.pool().execute(
        """INSERT INTO weekly_transits(user_id, enabled) VALUES($1,$2)
           ON CONFLICT (user_id) DO UPDATE SET enabled=EXCLUDED.enabled""", user["id"], on)
    invalidate()
    return {"enabled": on}


async def send_test(bot: Bot, uid: int) -> dict:
    """Admin: build this week as if today were the send day, and send it now."""
    p = await db.pool().fetchrow("SELECT * FROM profiles WHERE user_id=$1 AND is_main", uid)
    if not p:
        raise HTTPException(400, "transits:no_main")
    if not ready():
        raise HTTPException(400, "transits:no_data")
    p = dict(p)
    lang = L(await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid))
    tz = await _tz(uid, p)
    day = datetime.now(ZoneInfo(tz)).date()
    data = await build(p, day, tz, store=False)
    ok = await send(bot, uid, data, lang, True)
    return {"ok": bool(ok), "items": len(items(data, lang))}
