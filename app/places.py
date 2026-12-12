"""Astrocartography ("places"): the planet lines of «خارطتي» on a world map, a reading for any city
(the lines that reach it and the chart relocated there), and the best cities for a theme, which a member
can share with friends and groups ("I found my best city, will you travel with me?").

Who sees it: Premium members, for their «خارطتي» only, with a known birth time. Until an admin switches
it on for everyone (dashboard), only admins see it. Western astrology only.

The line texts are private like the other interpretation databases: uploaded from the dashboard into
interp.acg (category acg_line, k1 planet, k2 angle). Without them the screens still work, with names only."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from functools import lru_cache
from html import escape, unescape
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import (BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup,
                           InlineQueryResultArticle, InputTextMessageContent)
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import db, heavy, interp
from .api import _lang, _profile_birth, current_user
from .astro import acg, acgmap, ephem, geo
from .astro.engine import relocated
from .astro.names import PLANETS, SIGN_KEYS, SIGNS
from .astro.render import svg_to_png
from .config import settings
from .ratelimit import check

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/places")

FLAG = "acg_public"
THEMES = acg.THEMES
ANGLE_NAMES = {"ar": {"asc": "الطالع", "dsc": "الغارب", "mc": "وسط السماء", "ic": "قاع السماء"},
               "en": {"asc": "Rising", "dsc": "Setting", "mc": "Midheaven", "ic": "Lower heaven"}}
THEME_NAMES = {"ar": {"overall": "بشكل عام", "love": "للحب", "career": "للشغل والنجاح", "home": "للبيت والاستقرار"},
               "en": {"overall": "overall", "love": "for love", "career": "for career", "home": "for home"}}


# ───────────── who may see it ─────────────

async def is_public() -> bool:
    return await db.kv_get(FLAG, "") == "1"


async def set_public(on: bool) -> None:
    await db.kv_set(FLAG, "1" if on else "")


async def access(uid: int) -> tuple[dict | None, str | None]:
    """(«خارطتي» profile, None) when the user may use it, else (profile or None, reason).
    Reasons, in the order the user meets them: soon, premium, no_main, no_time."""
    admin = uid in settings.admin_ids
    if not ephem.available():          # no ephemeris library in this image: keep the feature hidden
        log.warning("places: no ephemeris library")
        return None, "soon"
    if not admin and not await is_public():
        return None, "soon"
    p = await db.pool().fetchrow("SELECT * FROM profiles WHERE user_id=$1 AND is_main", uid)
    if not admin and not await db.is_premium(uid):
        return (dict(p) if p else None), "premium"
    if not p:
        return None, "no_main"
    if p["birth_time"] is None:
        return dict(p), "no_time"
    return dict(p), None


async def _need(uid: int) -> dict:
    p, why = await access(uid)
    if why:
        raise HTTPException(403, f"places:{why}")
    return p


# ───────────── the sky at birth (cheap; cached per birth moment) ─────────────

def birth_utc(p: dict) -> datetime:
    d, t = p["birth_date"], p["birth_time"]
    return datetime(d.year, d.month, d.day, t.hour, t.minute, tzinfo=ZoneInfo(p["tz"])).astimezone(timezone.utc)


@lru_cache(maxsize=512)
def _sky(utc_iso: str) -> tuple[dict, float]:
    jd = ephem.julian_day_ut(datetime.fromisoformat(utc_iso))
    return ephem.equatorial(jd), ephem.sidereal_deg(jd)


def sky(p: dict) -> tuple[dict, float]:
    return _sky(birth_utc(p).isoformat())


@lru_cache(maxsize=256)
def _lines(utc_iso: str) -> dict:
    eq, gst = _sky(utc_iso)
    return acg.lines(eq, gst)


def lines_for(p: dict) -> dict:
    return _lines(birth_utc(p).isoformat())


# ───────────── texts ─────────────

def _L(lang: str) -> str:
    return "en" if lang == "en" else "ar"


def line_name(planet: str, angle: str, lang: str) -> str:
    lang = _L(lang)
    return f"{PLANETS[planet][1 if lang == 'ar' else 2]} · {ANGLE_NAMES[lang][angle]}"


def _entry(d: dict | None, lang: str) -> dict | None:
    if not d:
        return None
    x = d.get(_L(lang)) or {}
    out = {k: x.get(k) for k in ("title", "summary", "text", "advice") if x.get(k)}
    return out or None


def line_text(planet: str, angle: str, lang: str) -> dict | None:
    return _entry(interp.acg.get("western", "acg_line", planet, angle), lang)


def _line_row(planet: str, angle: str, km: float, lang: str, with_text: bool = True) -> dict:
    row = {"planet": planet, "angle": angle, "km": round(km), "name": line_name(planet, angle, lang)}
    if with_text:
        row["text"] = line_text(planet, angle, lang)
    return row


# ───────────── readings ─────────────

def city_reading(p: dict, city: dict, lang: str) -> dict:
    """What changes for «خارطتي» in one city: the lines within reach, and the chart relocated there."""
    eq, gst = sky(p)
    near = [_line_row(r["planet"], r["angle"], r["km"], lang) for r in acg.near(city["lat"], city["lng"], eq, gst)]
    out = {"city": {"id": city["id"], "name": city["ar"] if _L(lang) == "ar" and city.get("ar") else city["name"],
                    "cc": city.get("cc", ""), "lat": city["lat"], "lng": city["lng"]},
           "near": near, "relocated": None}
    if abs(city["lat"]) >= 66.0:      # houses aren't defined past the polar circles
        return out
    b = _profile_birth(p)
    try:
        home, there = relocated(b, b.lat, b.lng), relocated(b, city["lat"], city["lng"])
    except Exception as e:            # an odd place the house system can't handle: lines only
        log.info("relocation failed: %s", e)
        return out
    L = _L(lang)
    asc = there["asc"]["sign"]
    moved = []
    for k in ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn"):
        a, z = home["points"].get(k), there["points"].get(k)
        if a and z and a["house"] and z["house"] and a["house"] != z["house"]:
            moved.append({"planet": k, "name": PLANETS[k][1 if L == "ar" else 2], "from": a["house"], "to": z["house"],
                          "text": _entry(interp.get("western", "planet_in_house", k, z["house"]), lang)})
    out["relocated"] = {
        "asc": {"sign": asc, "name": SIGNS[L][asc], "home": home["asc"]["sign"],
                "text": _entry(interp.get("western", "ascendant_in_sign", SIGN_KEYS[asc]), lang)},
        "mc": {"sign": there["mc"]["sign"], "name": SIGNS[L][there["mc"]["sign"]], "home": home["mc"]["sign"]},
        "moved": moved,
    }
    return out


def best(p: dict, theme: str, lang: str, n: int = 10) -> list[dict]:
    eq, gst = sky(p)
    rows = acg.best_cities(geo.big_cities(), eq, gst, theme, n=n)
    L = _L(lang)
    return [{"id": c["id"], "cc": c["cc"], "name": c["ar"] if L == "ar" and c.get("ar") else c["name"],
             "lat": c["lat"], "lng": c["lng"], "score": c["score"],
             "lines": [_line_row(x["planet"], x["angle"], x["km"], lang, with_text=False) for x in c["lines"]]}
            for c in rows]


def _find_city(country: str, city_id: int) -> dict:
    c = geo.city_by_id(country[:2], city_id)
    if not c:
        raise HTTPException(404, "city")
    return {**c, "cc": country[:2].upper()}


# ───────────── API ─────────────

@router.get("")
async def overview(lang: str | None = None, user: dict = Depends(current_user)):
    """The map data, or why it's locked (the Mini App shows the matching screen)."""
    p, why = await access(user["id"])
    out = {"locked": why, "public": await is_public(), "texts": interp.acg.ready(),
           "planets": ephem.ACG_PLANETS, "themes": list(THEMES)}
    if why:
        return out
    check(user["id"], "view")
    ln = lines_for(p)
    out.update({"name": p["name"], "home": {"lat": p["lat"], "lng": p["lng"], "city": p["city"]},
                "lines": acgmap.line_paths(ln)})
    return out


@router.get("/line")
async def line(planet: str, angle: str, lang: str | None = None, user: dict = Depends(current_user)):
    await _need(user["id"])
    if planet not in ephem.ACG_PLANETS or angle not in acg.ANGLES:
        raise HTTPException(404, "line")
    return {"planet": planet, "angle": angle, "name": line_name(planet, angle, _lang(lang, user)),
            "text": line_text(planet, angle, _lang(lang, user))}


@router.get("/city")
async def city(country: str, city_id: int, lang: str | None = None, user: dict = Depends(current_user)):
    p = await _need(user["id"])
    check(user["id"], "view")
    c = _find_city(country, city_id)
    out = await heavy.run(city_reading, p, c, _lang(lang, user))
    await db.event(user["id"], "places_city")
    return out


@router.get("/best")
async def best_cities(theme: str = "overall", lang: str | None = None, user: dict = Depends(current_user)):
    p = await _need(user["id"])
    check(user["id"], "view")
    theme = theme if theme in THEMES else "overall"
    rows = await heavy.run(best, p, theme, _lang(lang, user))
    await db.event(user["id"], "places_best")
    return {"theme": theme, "cities": rows}


class SendIn(BaseModel):
    lang: str | None = None
    theme: str = "overall"
    planets: list[str] = Field(default_factory=list, max_length=10)


def _map_png(p: dict, lang: str, theme: str, planets: list[str]) -> tuple[bytes | None, list[dict]]:
    top = best(p, theme, lang, n=5)
    only = {x for x in planets if x in ephem.ACG_PLANETS} or None
    pins = [{"lat": c["lat"], "lng": c["lng"], "label": c["name"]} for c in top[:3]]
    title = (f"خريطة أماكن {p['name']}" if _L(lang) == "ar" else f"{p['name']}'s astrocartography map")
    return svg_to_png(acgmap.map_svg(lines_for(p), "dark", pins, title, only), 1600), top


@router.post("/send")
async def send(body: SendIn, request: Request, user: dict = Depends(current_user)):
    """The map (as an image) and the best cities, to the user's own chat with the bot."""
    p = await _need(user["id"])
    check(user["id"], "send")
    lang = _lang(body.lang, user)
    theme = body.theme if body.theme in THEMES else "overall"
    png, top = await heavy.run(_map_png, p, lang, theme, body.planets)
    bot: Bot = request.app.state.bot
    L = _L(lang)
    head = (f"🌍 <b>أفضل المدن {THEME_NAMES[L][theme]}</b>" if L == "ar" else f"🌍 <b>Best cities {THEME_NAMES[L][theme]}</b>")
    sep = "، " if L == "ar" else ", "
    rows = [f"{i}. {escape(c['name'])} ({escape(c['cc'])}): " + sep.join(escape(x["name"]) for x in c["lines"])
            for i, c in enumerate(top, 1)]
    text = head + "\n" + "\n".join(rows) if rows else head
    if png:
        await bot.send_photo(user["id"], BufferedInputFile(png, "places.png"), caption=text[:1000])
    else:
        await bot.send_message(user["id"], text)
    await db.event(user["id"], "places_sent")
    return {"ok": True}


# ───────────── sharing "my best city" ─────────────

def share_link(uid: int) -> str:
    return f"https://t.me/{settings.bot_username}?start=bc{uid}"


def share_text(city_name: str, lang: str) -> str:
    if _L(lang) == "ar":
        return f"✈️ أنا عرفت أفضل مدينة إلي، تسافر معي؟\n🌍 <b>{escape(city_name)}</b>"
    return f"✈️ I found my best city. Will you travel with me?\n🌍 <b>{escape(city_name)}</b>"


def share_kb(uid: int, lang: str) -> InlineKeyboardMarkup:
    label = "🌍 اعرف أفضل مدينة إلك" if _L(lang) == "ar" else "🌍 Find your best city"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, url=share_link(uid))]])


class ShareIn(BaseModel):
    country: str = Field(min_length=2, max_length=2)
    city_id: int
    lang: str | None = None


@router.post("/share")
async def share(body: ShareIn, request: Request, user: dict = Depends(current_user)):
    """A ready-made message for Telegram.WebApp.shareMessage: the user picks a contact or a group.
    Only the city's name goes out; nothing about the birth chart."""
    await _need(user["id"])
    check(user["id"], "light")
    lang = _lang(body.lang, user)
    c = _find_city(body.country, body.city_id)
    name = c["ar"] if _L(lang) == "ar" and c.get("ar") else c["name"]
    text = share_text(name, lang)
    bot: Bot = request.app.state.bot
    prepared = None
    try:
        res = await bot.save_prepared_inline_message(
            user_id=user["id"],
            result=InlineQueryResultArticle(
                id=f"bc{user['id']}{body.city_id}"[:64], title=("أفضل مدينة إلي" if _L(lang) == "ar" else "My best city"),
                input_message_content=InputTextMessageContent(message_text=text, parse_mode="HTML"),
                reply_markup=share_kb(user["id"], lang)),
            allow_user_chats=True, allow_bot_chats=False, allow_group_chats=True, allow_channel_chats=False)
        prepared = res.id
    except Exception as e:      # older clients / API hiccup: the app falls back to a share link
        log.info("prepared share failed: %s", e)
    await db.event(user["id"], "places_share")
    plain = unescape(text.replace("<b>", "").replace("</b>", ""))
    return {"prepared_id": prepared, "link": share_link(user["id"]), "text": plain}


# ───────────── the friend who taps the shared button ─────────────

START_TEXT = {
    "ar": ("🌍 <b>وين أفضل مدينة إلك بالعالم؟</b>\n"
           "خريطة الأماكن الفلكية بتوريك وين كواكب خارطتك بتكون أقوى: للحب، للشغل، وللاستقرار. "
           "افتح التطبيق وشوف أفضل المدن إلك."),
    "en": ("🌍 <b>Where in the world is your best city?</b>\n"
           "The astrocartography map shows where your chart's planets are strongest: for love, career and home. "
           "Open the app to see your best cities."),
}
