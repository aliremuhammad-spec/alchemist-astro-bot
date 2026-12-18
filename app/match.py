"""«شوف توافقك مع حدا»: a compatibility game played through invite links.

Flow (one-to-one): A picks a kind (friendship / romantic / work) and one of their charts, and shares an
invite card. B opens it, agrees, picks or casts their own chart; the score is computed and the same
result card is sent to both. Group flow: A posts an invite in a group (through ?startgroup=), every
member who joins gets their own match with A, and the summary card is also posted in the group; full
reports are never sent to groups.

Privacy: neither side ever receives the other's birth data, only first names and the result. Cards use
Telegram first names, not chart labels.

Locked for everyone but the admins until kv match_enabled = "1" (/matchgame on)."""
from __future__ import annotations

import html
import json
import logging
import math
import secrets
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.types import (BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice,
                           WebAppInfo)

from . import db, heavy
from .config import settings

log = logging.getLogger("match")
FREE_REPORTS = 5            # full match reports a Premium member can give per 30 days
INVITE_DAYS = 7
GROUP_DAYS = 3

KINDS = {
    "love": {"ar": "توافق عاطفي", "en": "Romantic", "glyph": "♡",
             "w": {"attraction": .35, "communication": .2, "values": .2, "stability": .25}, "fr": .25},
    "friend": {"ar": "توافق صداقة", "en": "Friendship", "glyph": "✦",
               "w": {"communication": .35, "values": .3, "attraction": .2, "stability": .15}, "fr": .2},
    "work": {"ar": "توافق مهني", "en": "Work", "glyph": "◆",
             "w": {"stability": .35, "communication": .3, "values": .25, "attraction": .1}, "fr": .25},
}
DIM_LABEL = {
    "ar": {"attraction": {"love": "الانجذاب", "friend": "الكيمياء", "work": "الحماس المشترك"},
           "communication": "التواصل", "values": "القيم المشتركة",
           "stability": {"love": "الاستقرار", "friend": "الثبات", "work": "الالتزام"}, "harmony": "الانسجام"},
    "en": {"attraction": {"love": "Attraction", "friend": "Chemistry", "work": "Shared drive"},
           "communication": "Communication", "values": "Shared values",
           "stability": {"love": "Stability", "friend": "Steadiness", "work": "Reliability"}, "harmony": "Harmony"},
}
BANDS = {   # (min score, headline) per kind and language
    "love": {"ar": [(85, "انسجام نادر، متل نجمتين بنفس المدار"), (70, "كيمياء قوية وأرض مشتركة واسعة"),
                    (55, "توافق حلو بيكبر بالصبر والتفاهم"), (40, "فروق واضحة، بتنجح إذا في نية"),
                    (0, "طاقتين مختلفتين كتير، بدها جهد وحكمة")],
             "en": [(85, "A rare match, two stars in one orbit"), (70, "Strong chemistry and wide common ground"),
                    (55, "A sweet match that grows with patience"), (40, "Clear differences; works with intent"),
                    (0, "Very different energies; takes effort and wisdom")]},
    "friend": {"ar": [(85, "صحبة من النوع اللي بيدوم عمر"), (70, "صحاب بيفهمو على بعض من نص كلمة"),
                      (55, "صداقة لطيفة فيها مساحة لكل واحد"), (40, "بتتعلمو من اختلافكم أكتر من تشابهكم"),
                      (0, "عالمين مختلفين، بس مين قال الاختلاف ممل؟")],
               "en": [(85, "The kind of friendship that lasts a lifetime"), (70, "Friends who get each other in half a word"),
                      (55, "An easy friendship with room for both"), (40, "You learn more from your differences"),
                      (0, "Two different worlds; who said that's boring?")]},
    "work": {"ar": [(85, "فريق أحلام: رؤية وتنفيذ بنفس الإيقاع"), (70, "شراكة منتجة بتوزيع أدوار واضح"),
                    (55, "شغل مشترك ناجح مع شوية تنظيم"), (40, "أساليب مختلفة، بدها اتفاق واضح عالأدوار"),
                    (0, "إيقاعين مختلفين، الأفضل كل واحد بملفه")],
             "en": [(85, "A dream team: vision and execution in step"), (70, "A productive partnership with clear roles"),
                    (55, "Good teamwork with a bit of structure"), (40, "Different styles; agree on roles early"),
                    (0, "Different rhythms; best on separate tracks")]},
}


def L(lang: str | None) -> str:
    return "ar" if lang == "ar" else "en"


async def enabled(uid: int) -> bool:
    return uid in settings.admin_ids or await db.kv_get("match_enabled", "0") == "1"


def kind_label(kind: str, lang: str) -> str:
    return KINDS[kind][L(lang)]


def headline(kind: str, score: int, lang: str) -> str:
    return next(t for m, t in BANDS[kind][L(lang)] if score >= m)


def _label(key: str, kind: str, lang: str) -> str:
    v = DIM_LABEL[L(lang)][key]
    return v[kind] if isinstance(v, dict) else v


# ───────────── scoring ─────────────

def score_from(kind: str, analysis: dict | None, syn_value: float | None) -> tuple[int, list[dict]]:
    """Kind-weighted score (0-100) and the bars shown on the card."""
    k = KINDS[kind]
    if analysis:
        dims = {d["key"]: float(d["score"]) for d in analysis["dimensions"]}
        base = sum(w * dims.get(key, 50) for key, w in k["w"].items())
        base -= k["fr"] * max(0.0, dims.get("friction", 50) - 50)
        score = 0.7 * base + 0.3 * float(analysis["overall"])
        top = sorted(k["w"], key=lambda key: -k["w"][key])[:3]
        bars = [{"key": key, "value": round(dims.get(key, 50))} for key in top]
        bars.append({"key": "harmony", "value": round(100 - dims.get("friction", 50))})
    else:   # interpretation database not loaded: the plain synastry score (out of 20)
        score = (syn_value or 10) / 20 * 100
        bars = []
    return max(3, min(98, round(score))), bars


def compute(birth_a, birth_b, kind: str, names: tuple[str, str]) -> dict:
    """Runs in a worker thread (heavy.run)."""
    from .astro import compat
    from .astro.engine import compute as chart
    from .astro.synastry import compute_synastry
    analysis = None
    if compat.ready():
        analysis = compat.analyse(chart(birth_a), chart(birth_b), names, "ar")
        score, bars = score_from(kind, analysis, None)
    else:
        s = compute_synastry(birth_a, birth_b)
        score, bars = score_from(kind, None, s["score"]["value"])
    return {"score": score, "bars": bars, "overall": analysis["overall"] if analysis else None}


# ───────────── the card ─────────────

def card_svg(names: tuple[str, str], kind: str, score: int, bars: list[dict], lang: str) -> str:
    """1080×1080 result card: names, a score ring, a headline and up to four bars."""
    ar = L(lang) == "ar"
    e = lambda s: html.escape(str(s))     # noqa: E731
    a, b = (n[:16] for n in names)
    font = "IBM Plex Sans Arabic, Noto Sans Arabic, DejaVu Sans, sans-serif"
    ink, ink2, line, brass, verd, parch, fog = "#131930", "#1b2344", "#2c3763", "#c9a45c", "#4fb796", "#ece4cf", "#9ba3c2"
    cx, cy, r = 540, 455, 170
    circ = 2 * math.pi * r
    stars = "".join(f'<circle cx="{(i * 397) % 1080}" cy="{(i * 211) % 1080}" r="{1 + i % 3 * .6}" fill="{parch}" '
                    f'opacity="{.08 + (i % 5) * .04}"/>' for i in range(1, 70))
    title = f'{KINDS[kind]["glyph"]}  {kind_label(kind, lang)}'
    rows = []
    y0 = 760
    for i, bar in enumerate(bars[:4]):
        y = y0 + i * 62
        w = 520 * bar["value"] / 100
        label = _label(bar["key"], kind, lang)
        if ar:
            rows.append(f'<text x="960" y="{y + 9}" text-anchor="end" font-size="30" fill="{parch}">{e(label)}</text>'
                        f'<rect x="200" y="{y - 8}" width="520" height="22" rx="11" fill="{line}"/>'
                        f'<rect x="{720 - w:.0f}" y="{y - 8}" width="{w:.0f}" height="22" rx="11" fill="url(#bar)"/>'
                        f'<text x="120" y="{y + 9}" font-size="28" fill="{brass}" font-weight="600">{bar["value"]}%</text>')
        else:
            rows.append(f'<text x="120" y="{y + 9}" font-size="30" fill="{parch}">{e(label)}</text>'
                        f'<rect x="360" y="{y - 8}" width="520" height="22" rx="11" fill="{line}"/>'
                        f'<rect x="360" y="{y - 8}" width="{w:.0f}" height="22" rx="11" fill="url(#bar)"/>'
                        f'<text x="960" y="{y + 9}" text-anchor="end" font-size="28" fill="{brass}" font-weight="600">{bar["value"]}%</text>')
    head_y = 700 if bars else 760
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080" font-family="{font}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{brass}"/><stop offset="1" stop-color="{verd}"/></linearGradient>
<linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="{verd}"/><stop offset="1" stop-color="{brass}"/></linearGradient>
<radialGradient id="bg" cx=".5" cy=".38" r=".75"><stop offset="0" stop-color="{ink2}"/><stop offset="1" stop-color="{ink}"/></radialGradient></defs>
<rect width="1080" height="1080" fill="url(#bg)"/>{stars}
<rect x="28" y="28" width="1024" height="1024" rx="36" fill="none" stroke="{brass}" stroke-opacity=".45" stroke-width="2"/>
<text x="540" y="104" text-anchor="middle" font-size="30" fill="{brass}" letter-spacing="1">{e(title)}</text>
<text x="540" y="184" text-anchor="middle" font-size="58" font-weight="700" fill="{parch}">{e(a)}  ✦  {e(b)}</text>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{line}" stroke-width="30"/>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#g)" stroke-width="30" stroke-linecap="round"
 stroke-dasharray="{circ * score / 100:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>
<circle cx="{cx}" cy="{cy}" r="{r - 44}" fill="none" stroke="{brass}" stroke-opacity=".25" stroke-width="1.5" stroke-dasharray="3 9"/>
<text x="{cx}" y="{cy + 30}" text-anchor="middle" font-size="112" font-weight="700" fill="{parch}">{score}%</text>
<text x="{cx}" y="{cy + 78}" text-anchor="middle" font-size="26" fill="{fog}">{e("درجة التوافق" if ar else "compatibility")}</text>
<text x="540" y="{head_y}" text-anchor="middle" font-size="34" font-weight="600" fill="{brass}">{e(headline(kind, score, lang))}</text>
{"".join(rows)}
<text x="540" y="1030" text-anchor="middle" font-size="24" fill="{fog}">@{e(settings.bot_username)}  ·  {e("جرّب توافقك أنت كمان" if ar else "try yours too")}</text>
</svg>'''


def card_png(names, kind, score, bars, lang) -> bytes | None:
    from .astro.render import svg_to_png
    return svg_to_png(card_svg(names, kind, score, bars, lang), 1080)


# ───────────── invites ─────────────

async def create_invite(uid: int, profile_id: int, kind: str, group: bool = False) -> str:
    if kind not in KINDS:
        raise ValueError("kind")
    owner = await db.pool().fetchval("SELECT user_id FROM profiles WHERE id=$1", profile_id)
    if owner != uid:
        raise PermissionError("profile")
    token = secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")
    days = GROUP_DAYS if group else INVITE_DAYS
    await db.pool().execute(
        """INSERT INTO match_invites(token,inviter,profile_id,kind,is_group,expires_at)
           VALUES($1,$2,$3,$4,$5, now() + make_interval(days => $6))""", token, uid, profile_id, kind, group, days)
    await db.event(uid, "match_invite_group" if group else "match_invite")
    return token


async def recently_started_group(uid: int) -> bool:
    """True if this user opened a group invite in the last 15 minutes (the bot is being added for the game)."""
    return bool(await db.pool().fetchval(
        """SELECT 1 FROM match_invites WHERE inviter=$1 AND is_group AND created_at > now() - interval '15 minutes'
           LIMIT 1""", uid))


async def get_invite(token: str):
    if not token or len(token) > 32:
        return None
    return await db.pool().fetchrow(
        """SELECT i.*, u.first_name AS inviter_name, u.lang AS inviter_lang FROM match_invites i
           JOIN users u ON u.id=i.inviter WHERE i.token=$1""", token)


def links(token: str) -> dict:
    bot = settings.bot_username
    return {"accept": f"https://t.me/{bot}?start=m{token}", "group": f"https://t.me/{bot}?startgroup=cg{token}",
            "join": f"https://t.me/{bot}?start=g{token}"}


def invite_text(inviter: str, kind: str, lang: str, group: bool = False) -> str:
    n = html.escape(inviter or "")
    if L(lang) == "en":
        return (f"💞 <b>{n}</b> would like to see how compatible you are ({kind_label(kind, 'en')}).\n"
                "Do you agree? Your birth details stay private; only the result is shared." if not group else
                f"💞 <b>{n}</b> wants to know their compatibility with the members of this group "
                f"({kind_label(kind, 'en')}). Tap below to join in!")
    return (f"💞 <b>{n}</b> حابب يعرف توافقه معك ({kind_label(kind, 'ar')}).\n"
            "موافق؟ بيانات ولادتك بتضل خاصة، والنتيجة بس اللي بتنشارك." if not group else
            f"💞 <b>{n}</b> حابب يعرف توافقه مع أعضاء الغروب ({kind_label(kind, 'ar')}). كبسة وحدة وبتعرف!")


def invite_kb(token: str, lang: str) -> InlineKeyboardMarkup:
    ar = L(lang) == "ar"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ موافق" if ar else "✅ I agree", url=links(token)["accept"]),
        InlineKeyboardButton(text="❌ غير موافق" if ar else "❌ No thanks", callback_data=f"mno:{token}")]])


async def prepared_share(bot: Bot, uid: int, token: str, inviter: str, kind: str, lang: str) -> str | None:
    """A ready-made message for Telegram.WebApp.shareMessage (the user picks who to send it to)."""
    from aiogram.types import InlineQueryResultArticle, InputTextMessageContent
    try:
        res = await bot.save_prepared_inline_message(
            user_id=uid,
            result=InlineQueryResultArticle(
                id=f"m{token}"[:64], title=kind_label(kind, lang),
                input_message_content=InputTextMessageContent(message_text=invite_text(inviter, kind, lang), parse_mode="HTML"),
                reply_markup=invite_kb(token, lang)),
            allow_user_chats=True, allow_bot_chats=False, allow_group_chats=False, allow_channel_chats=False)
        return res.id
    except Exception as e:  # older clients / API hiccup: the app falls back to a share link
        log.info("prepared message failed: %s", e)
        return None


async def bind_group(token: str, uid: int, chat_id: int, title: str | None) -> bool:
    r = await db.pool().execute(
        """UPDATE match_invites SET chat_id=$3, chat_title=$4
           WHERE token=$1 AND inviter=$2 AND is_group AND expires_at > now()""", token, uid, chat_id, title)
    return r.endswith(" 1")


# ───────────── accepting ─────────────

def result_kb(match_id: int, lang: str) -> InlineKeyboardMarkup:
    ar = L(lang) == "ar"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 اطلب تقرير التوافق الكامل" if ar else "📄 Full compatibility report",
                              callback_data=f"mrep:{match_id}")],
        [InlineKeyboardButton(text="🔁 جرّب مع شخص آخر" if ar else "🔁 Try with someone else",
                              web_app=WebAppInfo(url=f"{settings.public_url}/#match"))]])


def group_kb(token: str, inviter: str, lang: str) -> InlineKeyboardMarkup:
    ar = L(lang) == "ar"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=(f"🔮 شوف توافقك مع {inviter}" if ar else f"🔮 See your match with {inviter}")[:60],
        url=links(token)["join"])]])


async def accept(bot: Bot, token: str, uid: int, first_name: str, profile_id: int) -> dict:
    inv = await get_invite(token)
    if not inv or inv["expires_at"] < datetime.now(timezone.utc):
        raise LookupError("expired")
    if inv["inviter"] == uid:
        raise PermissionError("self")
    if inv["is_group"] and not inv["chat_id"]:
        raise LookupError("expired")
    p = db.pool()
    done = await p.fetchrow("SELECT * FROM matches WHERE token=$1 AND b_uid=$2", token, uid)
    if done:
        return _out(done, inv["inviter_name"], first_name, await _lang(uid))
    from .api import _profile_birth
    pa = await p.fetchrow("SELECT * FROM profiles WHERE id=$1", inv["profile_id"])
    pb = await p.fetchrow("SELECT * FROM profiles WHERE id=$1 AND user_id=$2", profile_id, uid)
    if not pa or not pb:
        raise LookupError("profile")
    names = (inv["inviter_name"] or "؟", first_name or "؟")
    res = await heavy.run(compute, _profile_birth(dict(pa)), _profile_birth(dict(pb)), inv["kind"], names)
    row = await p.fetchrow(
        """INSERT INTO matches(token,kind,a_uid,a_profile,b_uid,b_profile,chat_id,score,data)
           VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb)
           ON CONFLICT (token,b_uid) DO UPDATE SET token=EXCLUDED.token RETURNING *""",
        token, inv["kind"], inv["inviter"], inv["profile_id"], uid, profile_id, inv["chat_id"], res["score"],
        json.dumps({"bars": res["bars"], "names": list(names)}, ensure_ascii=False))
    await db.event(uid, "match_done")
    await _deliver(bot, dict(row), inv)
    return _out(row, names[0], names[1], await _lang(uid))


async def _lang(uid: int) -> str:
    return L(await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid))


async def _report_lang(uid: int) -> str:
    """Reports are built in all four languages, unlike this module's ar/en texts."""
    from .langs import LANGS
    lg = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid)
    return lg if lg in LANGS else "en"


def _out(row, a_name: str, b_name: str, lang: str) -> dict:
    data = row["data"] if isinstance(row["data"], dict) else json.loads(row["data"])
    return {"id": row["id"], "kind": row["kind"], "score": row["score"], "names": data.get("names") or [a_name, b_name],
            "bars": [{**b, "label": _label(b["key"], row["kind"], lang)} for b in data.get("bars", [])],
            "headline": headline(row["kind"], row["score"], lang), "kind_label": kind_label(row["kind"], lang)}


def _caption(names, kind, score, lang, other: str) -> str:
    ar = L(lang) == "ar"
    o = html.escape(other)
    return ((f"💞 <b>{o}</b> وافق، وهي نتيجة توافقكم ({kind_label(kind, 'ar')}): <b>{score}%</b>\n{headline(kind, score, 'ar')}")
            if ar else
            (f"💞 <b>{o}</b> agreed. Your {kind_label(kind, 'en').lower()} compatibility: <b>{score}%</b>\n"
             f"{headline(kind, score, 'en')}"))


async def _deliver(bot: Bot, row: dict, inv) -> None:
    data = row["data"] if isinstance(row["data"], dict) else json.loads(row["data"])
    names, kind, score, bars = tuple(data["names"]), row["kind"], row["score"], data["bars"]
    cards: dict[str, bytes | None] = {}

    async def card(lang):
        if lang not in cards:
            cards[lang] = await heavy.run(card_png, names, kind, score, bars, lang)
        return cards[lang]

    from . import tg
    for uid, other in ((row["a_uid"], names[1]), (row["b_uid"], names[0])):
        lang = await _lang(uid)
        png = await card(lang)
        cap = _caption(names, kind, score, lang, other)
        try:
            if png:
                await bot.send_photo(uid, BufferedInputFile(png, "match.png"), caption=cap, reply_markup=result_kb(row["id"], lang))
            else:
                await tg.send(bot, uid, cap, result_kb(row["id"], lang))
        except Exception as e:
            log.info("match card to %s failed: %s", uid, e)
    if row.get("chat_id"):
        lang = L(inv["inviter_lang"])
        png = await card(lang)
        cap = (f"💞 {html.escape(names[0])} ✦ {html.escape(names[1])}: <b>{score}%</b> · {kind_label(kind, lang)}\n"
               f"{headline(kind, score, lang)}")
        try:
            if png:
                await bot.send_photo(row["chat_id"], BufferedInputFile(png, "match.png"), caption=cap,
                                     reply_markup=group_kb(row["token"], names[0], lang))
            else:
                await bot.send_message(row["chat_id"], cap, reply_markup=group_kb(row["token"], names[0], lang))
        except Exception as e:   # the bot was removed from the group, etc.
            log.info("group card to %s failed: %s", row["chat_id"], e)


async def decline(bot: Bot, token: str, uid: int, first_name: str) -> bool:
    inv = await get_invite(token)
    if not inv or inv["inviter"] == uid or inv["is_group"]:
        return False
    key = f"match_no:{token}:{uid}"
    if await db.kv_get(key):
        return True
    await db.kv_set(key, "1")
    lang = L(inv["inviter_lang"])
    n = html.escape(first_name or "")
    from . import tg
    await tg.send(bot, inv["inviter"], (f"🙏 {n} فضّل ما يشارك بالتوافق هالمرة. جرّب مع حدا تاني!" if lang == "ar" else
                                        f"🙏 {n} preferred not to take part this time. Try someone else!"))
    return True


# ───────────── the full report ─────────────

async def price() -> int:
    v = await db.kv_get("match_report_stars", "50")
    return int(v) if v.isdigit() else 50


async def _free_left(uid: int) -> int:
    if uid in settings.admin_ids:
        return 99
    if not await db.is_premium(uid):
        return 0
    used = await db.pool().fetchval(
        """SELECT count(*) FROM report_log WHERE user_id=$1 AND kind='match' AND paid_with='premium'
           AND created_at > now() - interval '30 days'""", uid)
    return max(0, FREE_REPORTS - used)


async def request_report(bot: Bot, match_id: int, uid: int) -> dict:
    """Free if the requester (or else the other person) is Premium with match reports left this month;
    otherwise a Stars invoice for the requester. Either way both people get the report."""
    row = await db.pool().fetchrow("SELECT * FROM matches WHERE id=$1", match_id)
    if not row or uid not in (row["a_uid"], row["b_uid"]):
        raise LookupError("match")
    if row["report_at"]:
        return {"status": "sent_before"}
    other = row["b_uid"] if uid == row["a_uid"] else row["a_uid"]
    payer = uid if await _free_left(uid) > 0 else other if await _free_left(other) > 0 else None
    if payer is None:
        lang = await _lang(uid)
        stars = await price()
        link = await bot.create_invoice_link(
            title="تقرير التوافق الكامل" if lang == "ar" else "Full compatibility report",
            description=("تقرير توافق PDF مفصّل بيوصل إلك وللطرف التاني." if lang == "ar"
                         else "A detailed compatibility PDF, sent to both of you."),
            payload=f"mrep:{match_id}:{uid}", currency="XTR", prices=[LabeledPrice(label="Report", amount=stars)])
        return {"status": "invoice", "link": link, "stars": stars}
    await queue_report(bot, dict(row), paid_with="premium", payer=payer)
    return {"status": "queued", "payer": payer}


async def queue_report(bot: Bot, row: dict, paid_with: str, payer: int) -> None:
    """Build the report once per language and send it to both people (never to a group)."""
    claimed = await db.pool().fetchval("UPDATE matches SET report_at=now() WHERE id=$1 AND report_at IS NULL RETURNING id",
                                       row["id"])
    if not claimed:
        return
    from . import reports
    from .api import _profile_birth
    from .monetize import _compat_analysis, footer_ctx
    from .astro import compat
    from .astro.synastry import compute_synastry
    from .report.synastry_report import build_compat_pdf, build_synastry_pdf
    from .astro.synastry_detail import detail
    p = db.pool()
    data = row["data"] if isinstance(row["data"], dict) else json.loads(row["data"])
    names = list(data["names"])
    pa = await p.fetchrow("SELECT * FROM profiles WHERE id=$1", row["a_profile"])
    pb = await p.fetchrow("SELECT * FROM profiles WHERE id=$1", row["b_profile"])
    if not pa or not pb:
        await p.execute("UPDATE matches SET report_at=NULL WHERE id=$1", row["id"])
        raise LookupError("profile")
    ba, bb = _profile_birth(dict(pa)), _profile_birth(dict(pb))
    fctx = await footer_ctx()
    people = {row["a_uid"]: await _report_lang(row["a_uid"]), row["b_uid"]: await _report_lang(row["b_uid"])}
    by_lang: dict[str, list[int]] = {}
    for u, lg in people.items():
        by_lang.setdefault(lg, []).append(u)
    safe = "_".join("".join(ch for ch in n if ch.isalnum()) or "x" for n in names)
    first = True
    for lang, uids in by_lang.items():
        n0, n1 = html.escape(names[0]), html.escape(names[1])
        cap = {"ar": f"💞 تقرير التوافق الكامل: <b>{n0}</b> و<b>{n1}</b>\nمن الخيميائي 🜍",
               "ru": f"💞 Полный отчёт о совместимости: <b>{n0}</b> и <b>{n1}</b>\nот Алхимика 🜍",
               "kk": f"💞 Толық үйлесімділік есебі: <b>{n0}</b> және <b>{n1}</b>\nАлхимиктен 🜍"}.get(
            lang, f"💞 Full compatibility report: <b>{n0}</b> &amp; <b>{n1}</b>\nfrom The Alchemist 🜍")

        def build(lang=lang, cap=cap):
            s = compute_synastry(ba, bb)
            pdf = (build_compat_pdf(_compat_analysis(ba, bb, names, lang, fctx), s, lang) if compat.ready()
                   else build_synastry_pdf(names, s, detail(ba, bb, s), lang))
            built["pdf"] = pdf
            return pdf, f"Alchemist_compatibility_{safe}.pdf", cap

        built: dict = {}
        rest = uids[1:]
        log_it = first

        async def done(rest=rest, built=built, log_it=log_it, cap=cap):
            for u in rest:     # same language: send the same file
                try:
                    await bot.send_document(u, BufferedInputFile(built["pdf"], f"Alchemist_compatibility_{safe}.pdf"),
                                            caption=cap)
                except Exception as e:
                    log.info("match report copy to %s failed: %s", u, e)
            if log_it:
                await p.execute("INSERT INTO report_log(user_id,kind,paid_with) VALUES($1,'match',$2)", payer, paid_with)
                await db.event(payer, "match_report")
        try:
            await reports.enqueue(reports.Job(uids[0], "synastry", lang, build, done))
        except RuntimeError:   # that person already has a report being built: try the other order
            log.info("match report for %s queued later", uids[0])
            await reports.enqueue(reports.Job(uids[-1], "synastry", lang, build, done))
        first = False


async def paid_report(bot: Bot, uid: int, sp) -> bool:
    """successful_payment for payload mrep:<match_id>:<uid>."""
    _, mid, _ = sp.invoice_payload.split(":")
    r = await db.pool().execute(
        """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
           VALUES($1,$2,$3,$4,FALSE,FALSE,NULL) ON CONFLICT(charge_id) DO NOTHING""",
        uid, sp.total_amount, sp.telegram_payment_charge_id, sp.invoice_payload)
    if r.endswith(" 0"):
        return False
    row = await db.pool().fetchrow("SELECT * FROM matches WHERE id=$1", int(mid))
    if row:
        await queue_report(bot, dict(row), paid_with="stars", payer=uid)
    return True
