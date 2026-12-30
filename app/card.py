"""Today's card: one picture per sign, day and language that people can post (31 Dec 2026, Ali).

A night sky with the sign's real constellation, one line of the day, and three flasks whose level is the score
(app/astro/dayscore.py). Two shapes: "story" 1080x1920 for Instagram / Telegram stories and WhatsApp status, "post"
1080x1080 for chats. The daily text is per sign, so a card is too: nothing about the reader is ever on it.

card_sky.json: the lines and stars of the twelve constellations, from d3-celestial (Olaf Frohn, BSD-3-Clause),
projected as they look in the sky: north up, east to the left."""
from __future__ import annotations

import asyncio
import hashlib
import html
import io
import json
import logging
import random
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import content, db, forecasts, heavy
from .api import current_user
from .astro import dayscore
from .astro.names import SIGN_GLYPH, SIGN_KEYS, sign_name
from .bot.texts import t
from .config import settings
from .langs import LANGS, norm

log = logging.getLogger("card")
router = Router(name="card")
api = APIRouter()
VERSION = 1                              # raise it when the drawing changes: old pictures are then made again
SHAPES = {"story": (1080, 1920), "post": (1080, 1080)}
SKY = json.loads((Path(__file__).parent / "card_sky.json").read_text())
FONTS = Path(__file__).parent / "report" / "fonts"
DIR = Path(tempfile.gettempdir()) / "alchemist-cards"
KEEP_DAYS = 3

INK, DEEP, BRASS, VERD, PARCH, FOG, ROSE = "#131930", "#0b0f22", "#d9b872", "#4fb796", "#f1e9d4", "#a9b1cf", "#ec93a6"
LIQUID = {"love": ("#f3a0b2", "#cf4f70"), "work": ("#ecc877", "#b37a1e"), "energy": ("#6fd3b1", "#23876a")}
LABEL = {"ar": ("الحب", "الشغل", "الطاقة"), "en": ("Love", "Work", "Energy"),
         "ru": ("Любовь", "Работа", "Энергия"), "kk": ("Махаббат", "Жұмыс", "Қуат")}
FOOT = {"ar": "توقعك اليومي على تلغرام", "en": "Your daily horoscope on Telegram",
        "ru": "Твой гороскоп в Telegram", "kk": "Күнделікті болжам Telegram-да"}
DAYS = {"ar": "الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد".split(),
        "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
        "ru": "Понедельник Вторник Среда Четверг Пятница Суббота Воскресенье".split(),
        "kk": "Дүйсенбі Сейсенбі Сәрсенбі Бейсенбі Жұма Сенбі Жексенбі".split()}
MONTHS = {"ar": "كانون الثاني,شباط,آذار,نيسان,أيار,حزيران,تموز,آب,أيلول,تشرين الأول,تشرين الثاني,كانون الأول".split(","),
          "en": "January February March April May June July August September October November December".split(),
          "ru": "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(),
          "kk": "қаңтар ақпан наурыз сәуір мамыр маусым шілде тамыз қыркүйек қазан қараша желтоқсан".split()}


def day_text(day: date, lang: str) -> str:
    w, m = DAYS[lang][day.weekday()], MONTHS[lang][day.month - 1]
    return {"ar": f"{w} {day.day} {m}", "en": f"{w} {day.day} {m}", "ru": f"{w}, {day.day} {m}",
            "kk": f"{day.day} {m}, {w.lower()}"}[lang]


# ───────────── the line ─────────────

_CLOCK = re.compile(r"\d{1,2}[:٫.]\d{2}")
LIMIT = 105


def line_for(data: dict, sign: int, lang: str) -> str:
    """One sentence that stands on its own away from the bot: the sign's advice, else its general line. No clock
    times (the card travels between time zones) and no planet that has stood still for weeks."""
    key = SIGN_KEYS[sign]
    if data.get("format") == "md":
        have = [s for kind in ("advice", "general", "love") for s in forecasts._own(data, key, kind)]
    else:
        from .langs import pick
        have = forecasts.sentences(html.unescape(re.sub(r"<[^>]+>", "", pick(data["signs"].get(key) or {}, lang) or "")))
    have = [re.sub(r"[*_`]+", "", s).strip() for s in have]
    have = [s for s in have if s and not _CLOCK.search(s) and not forecasts.slow_in(s)] or [s for s in have if s and not _CLOCK.search(s)]
    if not have:
        return ""
    s = next((s for s in have if len(s) <= LIMIT), min(have, key=len))
    return s[:-1] if s.endswith(".") and not s.endswith("..") else s


# ───────────── measuring text ─────────────

@lru_cache(maxsize=None)
def _faces(kind: str, size: int):
    from PIL import ImageFont
    return {part: ImageFont.truetype(str(FONTS / f"{kind}-{part}-700.woff"), size)
            for part in ("ar", "lat", "cyr") if (FONTS / f"{kind}-{part}-700.woff").exists()}


def width(text: str, size: float, kind: str = "plex") -> float:
    """How wide the text is, measured at 100 px. Without raqm the Arabic letters are measured unjoined, which is
    wider than they are drawn: the text then only gets a little smaller than it could be."""
    faces, total = _faces(kind, 100), 0.0
    for run in re.findall(r"[\u0600-\u06ff\s]+|[\u0400-\u04ff\s]+|[^\u0400-\u06ff]+", text):
        part = "ar" if re.search(r"[\u0600-\u06ff]", run) else "cyr" if re.search(r"[\u0400-\u04ff]", run) else "lat"
        total += (faces.get(part) or faces["lat"]).getlength(run)
    return total * size / 100


def wrap(text: str, size: float, room: float, most: int) -> list[str] | None:
    """The most even split in the fewest lines that fit, or None."""
    words = text.split()
    w = [width(x, size) for x in words]
    gap = width("ا ا", size) - width("اا", size) if re.search(r"[\u0600-\u06ff]", text) else width("a a", size) - width("aa", size)
    if max(w, default=0) > room:
        return None
    for n in range(1, most + 1):
        best = None

        def go(i, left, rows):
            nonlocal best
            if left == 0:
                if i == len(words):
                    widest = max(r[1] for r in rows)
                    lone = 200 if len(rows[-1][0]) == 1 and len(rows) > 1 else 0      # no single word on the last line
                    if best is None or widest + lone < best[0]:
                        best = (widest + lone, [" ".join(r[0]) for r in rows])
                return
            total = -gap
            for j in range(i, len(words) - left + 1):
                total += w[j] + gap
                if total > room or (best and total >= best[0]):
                    break
                go(j + 1, left - 1, rows + [(words[i:j + 1], total)])
        go(0, n, [])
        if best:
            return best[1]
    return None


def fit(text: str, room: float, sizes, most: int) -> tuple[list[str], int]:
    for size in sizes:
        rows = wrap(text, size, room, most)
        if rows and len(rows) * size * 1.26 <= most * sizes[0] * 1.02:
            return rows, size
    for extra in range(1, 6):
        rows = wrap(text, sizes[-1], room, most + extra)
        if rows:
            return rows, sizes[-1]
    return [text], sizes[-1]


# ───────────── the drawing ─────────────

def _t(x, y, s, size, fill, anchor, weight=700, fam="plex"):
    ar = bool(re.search(r"[\u0600-\u06ff]", s))
    family = "Reem Kufi" if fam == "kufi" else "IBM Plex Sans Arabic, Noto Sans Arabic, sans-serif" if ar else "IBM Plex Sans, Noto Sans, sans-serif"
    s = html.escape(s)
    return (f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" font-family="{family}" font-weight="{weight}" '
            f'font-size="{size:g}" fill="{fill}">{chr(0x200f) + s + chr(0x200f) if ar else s}</text>')


def _logo(x, y, s):
    return (f'<g transform="translate({x} {y}) scale({s})"><path d="M284 112 V226.2 A158 158 0 1 0 356 226.2 V112" fill="none" '
            f'stroke="{BRASS}" stroke-width="30" stroke-linejoin="round"/><rect x="252" y="92" width="136" height="34" rx="17" fill="{BRASS}"/>'
            f'<path d="M340 298 A88 88 0 1 0 340 462 A70 70 0 1 1 340 298 Z" fill="{PARCH}"/><circle cx="372" cy="374" r="30" fill="{VERD}"/></g>')


def _stars(sign: int, box: tuple[float, float, float, float], left: bool) -> str:
    """The constellation as large as the box allows, against the side away from the name."""
    c = SKY[sign]
    x0, y0, w, h = box
    cw, ch = max(s[0] for s in c["stars"]), max(s[1] for s in c["stars"])
    k = min(w / cw, h / ch)
    ox = x0 + (min(24, (w - cw * k) / 2) if left else (w - cw * k) - min(24, (w - cw * k) / 2))
    oy = y0 + (h - ch * k) / 2
    at = [(ox + s[0] * k, oy + s[1] * k) for s in c["stars"]]
    top = min(range(len(at)), key=lambda i: c["stars"][i][2])
    out = [f'<polyline points="{" ".join(f"{at[i][0]:.1f},{at[i][1]:.1f}" for i in l)}" fill="none" stroke="{BRASS}" '
           f'stroke-width="2.5" stroke-opacity=".8" stroke-linejoin="round"/>' for l in c["lines"]]
    for i, (x, y) in enumerate(at):
        r = max(3.6, 3.6 + (4.4 - c["stars"][i][2]) * 2.7)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 3.2:.1f}" fill="url(#{"ga" if i == top else "gl"})"/>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 3.2:.1f}" fill="#1a2346"/>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{ROSE if i == top else PARCH}"/>')
    return "".join(out)


def _flask(i: int, area: str, cx: float, top: float, cy: float, score: int, label: str) -> tuple[str, str]:
    r, nk, (hi, lo) = 118, 30, LIQUID[area]
    a = (r * r - nk * nk) ** .5
    body = f"M{cx - nk} {top} V{cy - a:.1f} A{r} {r} 0 1 0 {cx + nk} {cy - a:.1f} V{top}"
    lv = cy + r - 2 * r * score / 10
    wave = f"M{cx - r - 10} {lv:.1f} q32 -13 64 0 t64 0 t64 0 t64 0 V{cy + r + 10} H{cx - r - 10} Z"
    # the number stands in the liquid from 6 up, and above it below that: never cut by the surface
    num = _t(cx, max(cy + 60, lv + 98), str(score), 112, INK, "middle", 700, "kufi") if score >= 6 else \
        _t(cx, lv - 30, str(score), 96, PARCH, "middle", 700, "kufi")
    defs = (f'<clipPath id="k{i}"><path d="{body} Z"/></clipPath>'
            f'<linearGradient id="q{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{hi}"/><stop offset="1" stop-color="{lo}"/></linearGradient>'
            f'<radialGradient id="h{i}"><stop offset=".45" stop-color="{hi}" stop-opacity=".34"/><stop offset="1" stop-color="{hi}" stop-opacity="0"/></radialGradient>')
    bubbles = "".join(f'<circle cx="{cx + x}" cy="{cy + y}" r="{q}" fill="#fff" opacity=".35"/>'
                      for x, y, q in ((52, 66, 9), (72, 34, 5), (-66, 56, 6), (-48, 82, 4)) if cy + y - q > lv + 14)
    return defs, (f'<circle cx="{cx}" cy="{cy + 14}" r="188" fill="url(#h{i})"/><path d="{body} Z" fill="{DEEP}" opacity=".55"/>'
                  f'<g clip-path="url(#k{i})"><path d="{wave}" fill="url(#q{i})"/>{bubbles}</g>{num}'
                  f'<path d="{body}" fill="none" stroke="url(#br)" stroke-width="8" stroke-linejoin="round"/>'
                  f'<rect x="{cx - 48}" y="{top - 14}" width="96" height="20" rx="10" fill="{BRASS}"/>{_t(cx, cy + 178, label, 40, PARCH, "middle")}')


def card_svg(day: date, sign: int, lang: str, shape: str, line: str, score: dict[str, int]) -> str:
    lang, story = norm(lang), shape == "story"
    W, H = SHAPES[shape]
    ar = lang == "ar"
    side, edge = ("end", 1008) if ar else ("start", 72)
    # Stories: Instagram covers about 250 px at the top and 330 at the bottom, so only sky is there.
    y = dict(name=392, stars=(296, 540), text=(872, 1006), top=1096, cy=1312, foot=1574) if story else \
        dict(name=178, stars=(56, 430), text=(284, 486), top=550, cy=764, foot=1036)
    name, kufi = sign_name(sign, lang), lang in ("ar", "en")
    size = 124
    while width(name, size, "kufi" if kufi else "plex") > (520 if story else 440) and size > 60:
        size -= 4
    out, defs = [], []
    rnd = random.Random(sign * 31 + 8)
    out.append(f'<rect width="{W}" height="{H}" fill="url(#n)"/>')
    for _ in range(420 if story else 230):
        out.append(f'<circle cx="{rnd.random() * W:.0f}" cy="{rnd.random() * H:.0f}" r="{rnd.choice((.9, .9, 1.2, 1.8))}" '
                   f'fill="{PARCH}" opacity="{rnd.uniform(.15, .6):.2f}"/>')
    name_w = width(name, size, "kufi" if kufi else "plex")
    rows, ts = fit(line, 936 if story else 530, (86, 80, 74, 68, 62, 56) if story else (72, 66, 60, 54, 48, 43), 2 if story else 3)
    wide = SKY[sign]["stars"]
    aspect = max(s[0] for s in wide) / max(max(s[1] for s in wide), .01)
    room = (936 - name_w - 40) if story else 340
    lead = ts * 1.27
    t0, t1 = y["text"]
    base = t1 - (len(rows) - 1) * lead if story else (t0 + t1) / 2 - (len(rows) - 1) * lead / 2 + ts * .3
    top, height = y["stars"]
    if story and aspect > 1.25:                      # a wide constellation goes under the name and may use the whole width
        top, room = 510, 936 if aspect > 1.9 else 760
    elif story:
        room = max(room, 420) if name_w < 480 else 420
    if story:                                        # and always ends above the words
        height = min(height, base - ts - 34 - top)
    out.append(_stars(sign, (72 if ar else 1008 - room, top, room, height), ar))
    out.append(_t(edge, y["name"], name, size, PARCH, side, 700, "kufi" if kufi else "plex"))
    out.append(_t(edge, y["name"] + 70, day_text(day, lang), 34, BRASS, side, 500))
    for i, row in enumerate(rows):
        out.append(_t(edge, base + i * lead, row, ts, PARCH, side))
    for i, area in enumerate(dayscore.AREAS):
        d, b = _flask(i, area, (868 - i * 328) if ar else (212 + i * 328), y["top"], y["cy"], score[area], LABEL[lang][i])
        defs.append(d)
        out.append(b)
    out += [_logo(72, y["foot"] - 46, .105), _t(146, y["foot"], f"@{settings.bot_username}", 30, PARCH, "start", 600),
            _t(1008, y["foot"], FOOT[lang], 26, FOG, "end", 500)]
    glow = lambda i, c, o: f'<radialGradient id="{i}"><stop offset="0" stop-color="{c}" stop-opacity="{o}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'      # noqa: E731
    defs += [f'<radialGradient id="n" cx="{.3 if ar else .7}" cy=".26" r=".85"><stop offset="0" stop-color="#26346a"/><stop offset=".5" stop-color="{INK}"/>'
             f'<stop offset="1" stop-color="{DEEP}"/></radialGradient>', glow("gl", PARCH, .5), glow("ga", ROSE, .75),
             f'<linearGradient id="br" gradientUnits="userSpaceOnUse" x1="0" y1="{y["top"] - 10}" x2="0" y2="{y["cy"] + 126}">'
             f'<stop offset="0" stop-color="#ecd19a"/><stop offset="1" stop-color="#b8924a"/></linearGradient>']
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>{"".join(defs)}</defs>'
            f'{"".join(out)}</svg>')


def render(svg: str) -> bytes | None:
    """SVG -> JPEG (a third of the PNG's weight; Telegram asks for JPEG in inline results)."""
    from PIL import Image

    from .astro.render import svg_to_png
    png = svg_to_png(svg, 1080)
    if not png:
        return None
    buf = io.BytesIO()
    Image.open(io.BytesIO(png)).convert("RGB").save(buf, "JPEG", quality=90, subsampling=0)
    return buf.getvalue()


# ───────────── making and keeping them ─────────────

_specs: dict[tuple, dict] = {}
_locks: dict[Path, asyncio.Lock] = {}


async def spec(day: date, sign: int, lang: str) -> dict | None:
    """What goes on the card, or None when the day's reading is not in: an old day's words are never used."""
    lang = norm(lang)
    data = await content.daily_fresh(day, lang)
    line = line_for(data, sign, lang) if data else ""
    if not line:
        return None
    key = (day, sign, lang, line)
    if key not in _specs:
        score = await asyncio.to_thread(dayscore.scores, day, sign)
        if len(_specs) > 300:
            _specs.clear()
        sig = hashlib.sha1(f"{VERSION}|{day}|{sign}|{lang}|{line}|{sorted(score.items())}".encode()).hexdigest()[:10]
        _specs[key] = {"day": day, "sign": sign, "lang": lang, "line": line, "scores": score, "sig": sig}
    return _specs[key]


def url(s: dict, shape: str, dl: bool = False) -> str:
    """The picture's public address: date, sign and language only, never who asked for it."""
    return (f"{settings.public_url}/card/{s['day'].isoformat()}/{SIGN_KEYS[s['sign']]}-{s['lang']}-{shape}.jpg?v={s['sig']}"
            + ("&dl=1" if dl else ""))


async def picture(s: dict, shape: str) -> Path | None:
    """The JPEG on disk; drawn once, whoever asks first."""
    path = DIR / f"{s['day']}-{s['sign']}-{s['lang']}-{shape}-{s['sig']}.jpg"
    if path.exists():
        return path
    async with _locks.setdefault(path, asyncio.Lock()):
        if not path.exists():
            raw = await heavy.run(lambda: render(card_svg(s["day"], s["sign"], s["lang"], shape, s["line"], s["scores"])))
            if not raw:
                log.error("card not drawn (rsvg-convert missing?)")
                return None
            DIR.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(raw)
            tmp.replace(path)
    _locks.pop(path, None)
    return path


def prune(today: date) -> None:
    old = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for f in DIR.glob("*.*") if DIR.exists() else ():
        if f.name[:10] < old:
            f.unlink(missing_ok=True)


async def warm(pause: float = 15.0) -> int:
    """Draw today's (and, once its file is in, tomorrow's) story cards for the signs and languages people are subscribed
    to, one at a time with a rest between them, so that nobody waits for the first drawing on the 0.1 CPU instance."""
    today = datetime.now(ZoneInfo(settings.default_tz)).date()
    prune(today)
    rows = await db.pool().fetch("""SELECT DISTINCT d.sign, u.lang FROM daily_prefs d JOIN users u ON u.id=d.user_id
                                    WHERE d.subscribed AND NOT u.blocked""")
    n = 0
    for day in (today, today + timedelta(days=1)):
        for r in rows:
            s = await spec(day, r["sign"], r["lang"])
            if s and not (DIR / f"{s['day']}-{s['sign']}-{s['lang']}-story-{s['sig']}.jpg").exists():
                n += bool(await picture(s, "story"))
                await asyncio.sleep(pause)
    return n


# ───────────── telegram ─────────────

def link(uid: int) -> str:
    """Counts as the sharer's invite (app/referral.py), with the same gift and the same monthly cap."""
    return f"https://t.me/{settings.bot_username}?start=dc{uid}"


def caption(s: dict, uid: int, lang: str) -> str:
    return t(lang, "card_cap", glyph=SIGN_GLYPH[s["sign"]], sign=sign_name(s["sign"], lang), date=day_text(s["day"], norm(lang)), link=link(uid))


def button(lang: str, day: date, sign: int) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t(lang, "card_btn"), callback_data=f"card:{day.isoformat()}:{sign}")


def get_yours(uid: int, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "card_get"), url=link(uid))]])


async def file_id(s: dict, shape: str) -> str | None:
    return await db.pool().fetchval("SELECT file_id FROM card_files WHERE sig=$1 AND shape=$2", s["sig"], shape)


async def send(bot: Bot, uid: int, lang: str, s: dict) -> bool:
    """The story-shaped card in the chat. Drawn and uploaded once; after that Telegram's own copy is sent."""
    from aiogram.types import FSInputFile
    from .bot.handlers import app_button
    story = app_button(lang, f"?src=card&s={s['sign']}#daily")
    story.text = t(lang, "card_story")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "card_send"), switch_inline_query="card")], [story]])
    known = await file_id(s, "story")
    if known:
        try:
            await bot.send_photo(uid, known, caption=caption(s, uid, lang), reply_markup=kb)
            return True
        except Exception as e:
            log.info("card: Telegram's copy refused (%s), uploading again", e)
    path = await picture(s, "story")
    if not path:
        return False
    m = await bot.send_photo(uid, FSInputFile(path, "card.jpg"), caption=caption(s, uid, lang), reply_markup=kb)
    if m and m.photo:
        await db.pool().execute("""INSERT INTO card_files(sig,shape,day,file_id) VALUES($1,$2,$3,$4)
                                   ON CONFLICT(sig,shape) DO UPDATE SET file_id=EXCLUDED.file_id""", s["sig"], "story", s["day"], m.photo[-1].file_id)
    return True


@router.callback_query(F.data.startswith("card:"))
async def cb(c: CallbackQuery, bot: Bot):
    from .bot.handlers import lang_of
    from .ratelimit import check
    uid = c.from_user.id
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) or lang_of(c.from_user.language_code)
    try:
        _, d, sign = c.data.split(":")
        day, sign = date.fromisoformat(d), int(sign) % 12
        s = await spec(day, sign, lang) if datetime.now(timezone.utc).date() - day < timedelta(days=KEEP_DAYS) else None
    except ValueError:
        s = None
    if not s:
        return await c.answer(t(lang, "card_none"), show_alert=True)
    try:
        check(uid, "card")
    except HTTPException:
        return await c.answer(t(lang, "card_wait"), show_alert=True)
    await c.answer()
    try:
        await bot.send_chat_action(uid, "upload_photo")
    except Exception:
        pass
    if await send(bot, uid, lang, s):
        await db.event(uid, "card_view", "bot")


async def _mine(uid: int, tz: str | None = None, sign: int | None = None, lang: str | None = None) -> tuple[dict | None, str]:
    """Today's card of this person: their daily sign, else their chart's sun sign."""
    from .bot.inline import known_user
    row = await db.pool().fetchrow("SELECT lang, tz FROM users WHERE id=$1", uid)
    lang = lang or (row["lang"] if row else "ar")
    if sign is None:
        key, tz2 = await known_user(uid)
        sign, tz = (SIGN_KEYS.index(key) if key else None), tz or tz2
    if sign is None:
        return None, lang
    try:
        now = datetime.now(ZoneInfo(tz or (row and row["tz"]) or settings.default_tz))
    except Exception:
        now = datetime.now(ZoneInfo(settings.default_tz))
    return await spec(now.date(), sign, lang), lang


async def inline_card(uid: int, sign: int | None = None, tz: str | None = None, lang: str | None = None):
    """The card as an inline photo, with "Get mine" under it. Telegram's own copy when there is one."""
    from aiogram.types import InlineQueryResultCachedPhoto, InlineQueryResultPhoto
    s, lang = await _mine(uid, tz, sign, lang)
    if not s:
        return None
    rid, cap, kb = f"card:{s['sig']}", caption(s, uid, lang), get_yours(uid, lang)
    known = await file_id(s, "story")
    if known:
        return InlineQueryResultCachedPhoto(id=rid, photo_file_id=known, title=t(lang, "card_btn"), caption=cap, parse_mode="HTML", reply_markup=kb)
    if not settings.public_url or not await picture(s, "story"):
        return None
    w, h = SHAPES["story"]
    return InlineQueryResultPhoto(id=rid, photo_url=url(s, "story"), thumbnail_url=url(s, "story"), photo_width=w, photo_height=h,
                                  title=t(lang, "card_btn"), caption=cap, parse_mode="HTML", reply_markup=kb)


async def landing(m: Message, uid: int, lang: str) -> None:
    """Somebody tapped the link of a friend's card: their own sign is one tap away."""
    from .bot.handlers import app_button
    from .dailynudge import signs_keyboard
    if await db.pool().fetchval("SELECT subscribed FROM daily_prefs WHERE user_id=$1", uid):
        s, _ = await _mine(uid, lang=lang)
        kb = [[button(lang, s["day"], s["sign"])]] if s else [[app_button(lang, "#daily")]]
        return await m.answer(t(lang, "card_join_sub"), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await m.answer(t(lang, "card_join"), reply_markup=InlineKeyboardMarkup(inline_keyboard=signs_keyboard(lang).inline_keyboard[:-1]))


# ───────────── the app and the public picture ─────────────

_seen: set[tuple[int, date]] = set()


@api.get("/api/card/today")
async def card_today(sign: int, tz: str | None = None, lang: str | None = None, user: dict = Depends(current_user)):
    s, lang = await _mine(user["id"], tz, sign % 12, lang if lang in LANGS else user["lang"])
    if not s:
        return {"available": False}
    if (user["id"], s["day"]) not in _seen:              # one per person per day
        if len(_seen) > 20000:
            _seen.clear()
        _seen.add((user["id"], s["day"]))
        await db.event(user["id"], "card_view", "app")
    return {"available": True, "sign": s["sign"], "day": s["day"].isoformat(), "scores": s["scores"], "line": s["line"],
            "story": url(s, "story"), "post": url(s, "post"), "file": f"alchemist-{SIGN_KEYS[s['sign']]}-{s['day']}.jpg",
            "link": link(user["id"]), "text": html.unescape(re.sub(r"<[^>]+>", "", caption(s, user["id"], lang)))}


class ShareIn(BaseModel):
    sign: int = Field(ge=0, le=11)
    how: Literal["chat", "story", "save"]
    tz: str | None = None
    lang: str | None = None


@api.post("/api/card/share")
async def card_share(body: ShareIn, request: Request, user: dict = Depends(current_user)):
    """how=chat: a ready-made photo message for Telegram.WebApp.shareMessage. story / save happen on the phone: only counted."""
    from .ratelimit import check
    check(user["id"], "light")
    prepared = None
    if body.how == "chat":
        res = await inline_card(user["id"], body.sign, body.tz, body.lang if body.lang in LANGS else user["lang"])
        try:
            prepared = res and (await request.app.state.bot.save_prepared_inline_message(
                user_id=user["id"], result=res, allow_user_chats=True, allow_bot_chats=False,
                allow_group_chats=True, allow_channel_chats=True)).id
        except Exception as e:                           # older clients / API hiccup: the app falls back to a share link
            log.info("prepared card failed: %s", e)
    await db.event(user["id"], "card_share", body.how)
    return {"prepared_id": prepared}


_NAME = re.compile(rf"({'|'.join(SIGN_KEYS)})-({'|'.join(LANGS)})-(story|post)\.jpg")


@api.api_route("/card/{day}/{name}", methods=["GET", "HEAD"])
async def card_file(day: date, name: str, request: Request, v: str = "", dl: int = 0):
    """The picture itself, open to everyone: Telegram fetches it for messages and stories. Only days around today,
    so the address cannot be used to make the server draw without end."""
    from .ratelimit import check_ip
    check_ip(request)
    m = _NAME.fullmatch(name)
    if not m or not -KEEP_DAYS <= (day - datetime.now(timezone.utc).date()).days <= 1:
        raise HTTPException(404)
    s = await spec(day, SIGN_KEYS.index(m[1]), m[2])
    path = await picture(s, m[3]) if s else None
    if not path:
        raise HTTPException(404)
    h = {"Cache-Control": "public, max-age=86400" if v == s["sig"] else "public, max-age=300", "Access-Control-Allow-Origin": "*"}
    if dl:
        h["Content-Disposition"] = f'attachment; filename="alchemist-{m[1]}-{day}.jpg"'
    return FileResponse(path, media_type="image/jpeg", headers=h)


async def totals(days: int = 30) -> dict:
    """For the dashboard: cards opened and shared, who came through one, and how many of them stayed for the daily horoscope."""
    q, since = db.pool().fetchval, f"now() - interval '{int(days)} days'"
    return {"days": days,
            "views": await q(f"SELECT count(DISTINCT (user_id, created_at::date)) FROM events WHERE name='card_view' AND created_at > {since}"),
            "shares": await q(f"SELECT count(*) FROM events WHERE name='card_share' AND created_at > {since}"),
            "how": {r["meta"]: r["n"] for r in await db.pool().fetch(
                f"SELECT coalesce(meta,'') meta, count(*) n FROM events WHERE name='card_share' AND created_at > {since} GROUP BY 1")},
            "joined": await q(f"SELECT count(*) FROM users WHERE start_param ~ '^dc[0-9]+$' AND created_at > {since}"),
            "subscribed": await q(f"""SELECT count(*) FROM users u JOIN daily_prefs d ON d.user_id=u.id AND d.subscribed
                                      WHERE u.start_param ~ '^dc[0-9]+$' AND u.created_at > {since}""")}
