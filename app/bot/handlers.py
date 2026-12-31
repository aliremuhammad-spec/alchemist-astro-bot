from __future__ import annotations

import asyncio
import logging
import re
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (CallbackQuery, ChatMemberUpdated, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message, PreCheckoutQuery, WebAppInfo)

from .. import content, db
from ..config import settings
from ..langs import LANGS, base
from .texts import add_channel_link, add_group_link, t

log = logging.getLogger(__name__)
router = Router()
CHANNEL_PARAM = re.compile(r"^c(d?)(\d{3,20})$")     # c<-chat_id>: a channel post's footer link; cd: its "more" link


def channel_param(chat_id: int, daily: bool = False) -> str:
    return f"c{'d' if daily else ''}{abs(chat_id)}"
_awaiting_suggestion: set[int] = set()
_awaiting_payment_msg: set[int] = set()
_awaiting_paysupport: set[int] = set()


# The language the user picked (in the app or with /language) beats the one their Telegram reports.
# A middleware looks it up once per update; lang_of() falls back to Telegram's code for strangers.
_cur_lang: ContextVar[str | None] = ContextVar("cur_lang", default=None)
_lang_cache: dict[int, tuple[float, str | None]] = {}
LANG_TTL = 120.0


def lang_of(code: str | None) -> str:
    v = _cur_lang.get()
    if v:
        return v
    from ..langs import from_telegram
    return from_telegram(code)


def forget_lang(uid: int) -> None:
    _lang_cache.pop(uid, None)


async def _user_state(uid: int) -> tuple[str | None, bool]:
    """(saved language, refused the Russian notice and has not confirmed since), cached for LANG_TTL."""
    hit = _lang_cache.get(uid)
    now = time.monotonic()
    if hit and now - hit[0] < LANG_TTL:
        return hit[1], hit[2]
    try:
        row = await db.pool().fetchrow(
            "SELECT lang, ru_declined_at IS NOT NULL AND ru_ack_at IS NULL AS blocked FROM users WHERE id=$1", uid)
    except Exception:
        return None, False
    v = row["lang"] if row and row["lang"] in LANGS else None
    blocked = bool(row and row["blocked"])
    if len(_lang_cache) > 20000:
        _lang_cache.clear()
    _lang_cache[uid] = (now, v, blocked)
    return v, blocked


async def saved_lang(uid: int) -> str | None:
    return (await _user_state(uid))[0]


async def _turn_away(event) -> None:
    """Someone who pressed Cancel on the Russian notice: every private message or button brings the notice
    back, so a mistaken Cancel can be undone by confirming. Nothing else runs for them."""
    try:
        if event.message:
            await event.message.answer(t("ru", "ru_gate"), reply_markup=ru_gate_keyboard())
        elif event.callback_query:
            c = event.callback_query
            await c.answer()
            await c.bot.send_message(c.from_user.id, t("ru", "ru_gate"), reply_markup=ru_gate_keyboard())
        elif event.inline_query:
            await event.inline_query.answer([], cache_time=0, is_personal=True)
    except Exception as e:
        log.info("ru turn-away failed: %s", e)


async def lang_middleware(handler, event, data):
    u = data.get("event_from_user")
    lang, blocked = await _user_state(u.id) if u else (None, False)
    if blocked:
        m, c = getattr(event, "message", None), getattr(event, "callback_query", None)
        private = m is not None and m.chat.type == "private" and not m.successful_payment
        gate_btn = c is not None and (c.data or "").startswith(("ruok:", "runo"))
        if private or (c is not None and not gate_btn) or getattr(event, "inline_query", None) is not None:
            await _turn_away(event)
            return None
    token = _cur_lang.set(lang) if u else None
    try:
        return await handler(event, data)
    finally:
        if token is not None:
            _cur_lang.reset(token)


# ───────────── language & the Russian-citizenship notice ─────────────

LANG_NAMES = (("ar", "العربية"), ("en", "English"), ("ru", "Русский"), ("kk", "Қазақша"))


def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=n, callback_data=f"setlang:{c}") for c, n in LANG_NAMES[:2]],
        [InlineKeyboardButton(text=n, callback_data=f"setlang:{c}") for c, n in LANG_NAMES[2:]]])


def ru_gate_keyboard(then: str = "") -> InlineKeyboardMarkup:
    """then: the /start argument to resume after confirming (kept only when it fits in callback data)."""
    then = then if then and len(then) <= 50 else ""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("ru", "ru_gate_yes"), callback_data=f"ruok:{then}", style="success")],
        [InlineKeyboardButton(text=t("ru", "ru_gate_no"), callback_data="runo")]])


async def ru_acked(uid: int) -> bool:
    return bool(await db.pool().fetchval("SELECT ru_ack_at IS NOT NULL FROM users WHERE id=$1", uid))


async def needs_ru_gate(uid: int, lang: str) -> bool:
    return lang == "ru" and not await ru_acked(uid)


async def set_user_lang(uid: int, lang: str) -> None:
    await db.pool().execute("UPDATE users SET lang=$2 WHERE id=$1", uid, lang)
    forget_lang(uid)


@router.message(Command("language", "lang"), F.chat.type == ChatType.PRIVATE)
async def cmd_language(m: Message):
    await m.answer(t(lang_of(m.from_user.language_code), "lang_pick"), reply_markup=lang_keyboard())


@router.callback_query(F.data.startswith("setlang:"))
async def cb_setlang(c: CallbackQuery):
    lang = c.data.split(":", 1)[1]
    if lang not in LANGS:
        return await c.answer()
    await db.upsert_user(c.from_user.id, c.from_user.first_name, c.from_user.username, c.from_user.language_code)
    if await needs_ru_gate(c.from_user.id, lang):
        await c.message.answer(t("ru", "ru_gate"), reply_markup=ru_gate_keyboard())
        return await c.answer()
    await set_user_lang(c.from_user.id, lang)
    await c.message.answer(t(lang, "lang_done"), reply_markup=main_keyboard(lang))
    await c.answer()


@router.callback_query(F.data.startswith("ruok:"))
async def cb_ru_ok(c: CallbackQuery):
    then = c.data.split(":", 1)[1]
    await db.pool().execute(
        "UPDATE users SET ru_ack_at=coalesce(ru_ack_at, now()), ru_declined_at=NULL, lang='ru' WHERE id=$1",
        c.from_user.id)
    forget_lang(c.from_user.id)
    await db.event(c.from_user.id, "ru_ack")
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await c.message.answer(t("ru", "ru_gate_ok"))
    await c.answer()
    await start_flow(c.message, c.from_user, "ru", then or None)


@router.callback_query(F.data == "runo")
async def cb_ru_no(c: CallbackQuery):
    """Cancel on the Russian notice: apologise and stop serving them until they come back and confirm."""
    if await ru_acked(c.from_user.id):
        await c.answer()
        return
    await db.pool().execute("UPDATE users SET ru_declined_at=now(), lang='ru' WHERE id=$1", c.from_user.id)
    forget_lang(c.from_user.id)
    await db.event(c.from_user.id, "ru_declined")
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await c.message.answer(t("ru", "ru_declined"))
    await c.answer()


def app_button(lang: str, path: str = "") -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t(lang, "open_app"), web_app=WebAppInfo(url=f"{settings.public_url}/{path}"))


def month_button(lang: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t(lang, "month_btn"), web_app=WebAppInfo(url=f"{settings.public_url}/#monthly"))


def main_keyboard(lang: str) -> InlineKeyboardMarkup:
    """The four things people come for; the rest waits behind "More" (more_keyboard), in the same message."""
    def b(key: str, tab: str, **kw) -> InlineKeyboardButton:
        return InlineKeyboardButton(text=t(lang, key), web_app=WebAppInfo(url=f"{settings.public_url}/#{tab}"), **kw)
    return InlineKeyboardMarkup(inline_keyboard=[
        [b("kb_today", "daily", style="primary")], [b("kb_chart", "chart"), b("kb_match", "synastry")], [b("reading_btn", "readings")],
        [InlineKeyboardButton(text=t(lang, "kb_more"), callback_data="menu:more")]])


def more_keyboard(lang: str) -> InlineKeyboardMarkup:
    rows = [[month_button(lang)],
            [InlineKeyboardButton(text=t(lang, "follow_main", ig=settings.instagram_main),
                                  url=f"https://instagram.com/{settings.instagram_main}")]]
    if settings.instagram_partner:
        rows[-1].append(InlineKeyboardButton(
            text=t(lang, "follow_partner", label=settings.instagram_partner_label),
            url=f"https://instagram.com/{settings.instagram_partner}"))
    rows.append([InlineKeyboardButton(text=t(lang, "add_channel"), url=add_channel_link()),
                 InlineKeyboardButton(text=t(lang, "add_group"), url=add_group_link())])
    rows.append([InlineKeyboardButton(text=t(lang, "suggest_btn"), callback_data="suggest")])
    rows.append([donate_button(lang)])
    rows.append([InlineKeyboardButton(text=t(lang, "kb_back"), callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data.in_({"menu:more", "menu:main"}))
async def cb_menu(c: CallbackQuery):
    """Swap the buttons under the same message."""
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", c.from_user.id) or lang_of(c.from_user.language_code)
    try:
        await c.message.edit_reply_markup(reply_markup=(more_keyboard if c.data == "menu:more" else main_keyboard)(lang))
    except Exception:                                    # tapped twice, or a message too old to edit
        pass
    await c.answer()


def donate_button(lang: str) -> InlineKeyboardButton:
    """The one coloured button in the menu (Telegram's green "success" style)."""
    return InlineKeyboardButton(text=t(lang, "don_btn"), callback_data="donate", style="success")


async def donate_keyboard(lang: str) -> InlineKeyboardMarkup:
    from .. import donate
    rows = [[InlineKeyboardButton(text=f"⭐ {n}", callback_data=f"don:{n}") for n in donate.AMOUNTS[:3]],
            [InlineKeyboardButton(text=f"⭐ {n}", callback_data=f"don:{n}") for n in donate.AMOUNTS[3:]],
            [app_button(lang, "#donate")]]
    gift = await donate.gift_url()
    if gift:
        rows.append([InlineKeyboardButton(text=t(lang, "don_gift"), url=gift)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_donate(m: Message, lang: str) -> None:
    from .. import donate
    gift = await donate.gift_url()
    await m.answer(t(lang, "don_intro") + ("\n\n" + t(lang, "don_gift_note") if gift else ""),
                   reply_markup=await donate_keyboard(lang))


def channel_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "add_channel"), url=add_channel_link())],
        [InlineKeyboardButton(text=t(lang, "add_group"), url=add_group_link())],
        [app_button(lang, "#channels")]])


def is_admin(uid: int) -> bool:
    return uid in settings.admin_ids


# ───────────── backup channel (admin) ─────────────
# Telegram lets a bot delete its own private-chat messages only within 48 h, so to keep the
# "backups deleted after 30 days" promise the files go to a private channel where the bot is an admin.

@router.message(Command("backupchat"), F.chat.type == ChatType.PRIVATE)
async def cmd_backupchat(m: Message, command: CommandObject):
    if not is_admin(m.from_user.id):
        return
    if (command.args or "").strip() == "off":
        await db.kv_set("backup_chat", "")
        return await m.answer("رجعت النسخ الاحتياطية تنبعتلك هون.")
    await db.kv_set("backup_chat_wait", str(m.from_user.id))
    await m.answer("1) اعمل قناة خاصة (Private) للنسخ الاحتياطية.\n"
                   "2) ضيف البوت مشرف فيها مع صلاحية «حذف الرسائل» و«نشر الرسائل».\n"
                   "3) انشر أي رسالة بالقناة واعملها Forward لهون.\n\n"
                   "بعدها النسخ بتروح عالقناة، والأقدم من 30 يوم بتنحذف لحالها. للرجوع: <code>/backupchat off</code>")


@router.message(F.forward_origin, F.chat.type == ChatType.PRIVATE)
async def backupchat_forward(m: Message):
    if not is_admin(m.from_user.id) or await db.kv_get("backup_chat_wait", "") != str(m.from_user.id):
        from aiogram.dispatcher.event.bases import SkipHandler
        raise SkipHandler()
    chat = getattr(m.forward_origin, "chat", None)
    if not chat or chat.type != ChatType.CHANNEL:
        return await m.answer("هاي مو رسالة من قناة. اعمل Forward لرسالة منشورة بالقناة نفسها.")
    try:
        probe = await m.bot.send_message(chat.id, "✅ تجربة: البوت بيقدر ينشر هون.", disable_notification=True)
        await m.bot.delete_message(chat.id, probe.message_id)
    except Exception as e:
        return await m.answer(f"ما قدرت انشر وأحذف بالقناة. تأكد إنو البوت مشرف بصلاحيتي النشر والحذف.\n<code>{escape(str(e))[:200]}</code>")
    await db.kv_set("backup_chat", str(chat.id))
    await db.kv_set("backup_chat_wait", "")
    await m.answer(f"تم ✅ النسخ الاحتياطية رح تنبعت لقناة «{escape(chat.title or '')}» وتنحذف بعد 30 يوم.")


# ───────────── «شوف توافقك مع حدا» (app/match.py) ─────────────

async def match_start(m: Message, lang: str, arg: str) -> None:
    from .. import match
    token, group = arg[1:], arg[0] == "g"
    inv = await match.get_invite(token)
    ar = lang == "ar"
    if not inv or inv["expires_at"] < datetime.now(timezone.utc) or (group and not inv["chat_id"]):
        await m.answer("⌛ هالدعوة خلصت مدتها. فيك تبعت دعوة جديدة من التطبيق." if ar else
                       "⌛ This invite has expired. You can send a new one from the app.",
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, "#match")]]))
        return
    if inv["inviter"] == m.from_user.id:
        await m.answer("هاي دعوتك إنت 🙂 ابعتها للشخص التاني." if ar else "That's your own invite 🙂 send it to the other person.")
        return
    name = escape(inv["inviter_name"] or "")
    note = ""
    if group:
        note = ("\n\n💡 تنبيه لطيف: ملخص التوافق (الاسمين والنسبة) رح ينبعت عالغروب «{}». التقرير الكامل ما بينبعت للغروبات أبداً."
                if ar else "\n\n💡 Heads-up: the summary (both first names and the score) will be posted in «{}». "
                           "Full reports are never sent to groups.").format(escape(inv["chat_title"] or ""))
    text = (match.invite_text(inv["inviter_name"], inv["kind"], lang) if not group else
            (f"💞 <b>{name}</b> حابب يعرف توافقه معك ({match.kind_label(inv['kind'], lang)})." if ar else
             f"💞 <b>{name}</b> would like to see your compatibility ({match.kind_label(inv['kind'], lang)})."))
    kb = [[InlineKeyboardButton(text="✅ موافق، يلا نشوف" if ar else "✅ I agree, let's see",
                                web_app=WebAppInfo(url=f"{settings.public_url}/#match={inv['token']}"))]]
    if not group:
        kb[0].append(InlineKeyboardButton(text="❌ غير موافق" if ar else "❌ No thanks", callback_data=f"mno:{inv['token']}"))
    await m.answer(text + note, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))


@router.message(CommandStart(), F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def group_start(m: Message, command: CommandObject):
    """Arrives through ?startgroup=cg<token>: post the group invite."""
    arg = command.args or ""
    if not arg.startswith("cg"):
        return
    from .. import match
    token = arg[2:]
    if not await match.bind_group(token, m.from_user.id, m.chat.id, m.chat.title):
        return
    inv = await match.get_invite(token)
    lang = match.L(inv["inviter_lang"])
    await m.answer(match.invite_text(inv["inviter_name"], inv["kind"], lang, group=True),
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                       text="🔮 خلينا نشوف" if lang == "ar" else "🔮 Let's see", url=match.links(token)["join"])]]))


@router.callback_query(F.data.startswith("mno:"))
async def cb_match_no(c: CallbackQuery, bot: Bot):
    from .. import match
    ok = await match.decline(bot, c.data[4:], c.from_user.id, c.from_user.first_name)
    ar = (c.from_user.language_code or "ar").startswith("ar") or not c.from_user.language_code
    await c.answer(("تمام، ولا يهمك 🙏" if ar else "No problem 🙏") if ok else "", show_alert=False)


@router.callback_query(F.data.startswith("mrep:"))
async def cb_match_report(c: CallbackQuery, bot: Bot):
    from .. import match
    lang = match.L(await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", c.from_user.id))
    ar = lang == "ar"
    try:
        r = await match.request_report(bot, int(c.data[5:]), c.from_user.id)
    except (LookupError, ValueError):
        return await c.answer("ما لقيت هالتوافق" if ar else "Match not found", show_alert=True)
    except Exception:
        log.exception("match report request failed")
        return await c.answer("صار خطأ، جرّب بعد شوي" if ar else "Something went wrong, try again shortly", show_alert=True)
    if r["status"] == "sent_before":
        return await c.answer("التقرير انطلب من قبل وبيوصل لتنينكم 📄" if ar else "Already requested; it goes to both of you 📄",
                              show_alert=True)
    if r["status"] == "queued":
        await c.answer("📄 عم نجهّز التقرير، رح يوصل إلك وللطرف التاني" if ar else
                       "📄 Preparing the report; it will reach both of you", show_alert=True)
        return
    await c.answer()
    await c.message.answer(
        (f"📄 التقرير الكامل بـ{r['stars']}⭐، وبيوصل إلك وللطرف التاني.\n"
         f"💡 المشتركين المميزين بياخدو {match.FREE_REPORTS} تقارير توافق من هالنوع ببلاش كل شهر.") if ar else
        (f"📄 The full report is {r['stars']}⭐ and goes to both of you.\n"
         f"💡 Premium members get {match.FREE_REPORTS} of these free every month."),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"⭐ ادفع {r['stars']}" if ar else f"⭐ Pay {r['stars']}", url=r["link"])],
            [app_button(lang, "#premium")]]))


@router.message(Command("matchgame"), F.chat.type == ChatType.PRIVATE)
async def cmd_matchgame(m: Message, command: CommandObject):
    if not is_admin(m.from_user.id):
        return
    arg = (command.args or "").strip()
    if arg in ("on", "off"):
        await db.kv_set("match_enabled", "1" if arg == "on" else "0")
    state = await db.kv_get("match_enabled", "0") == "1"
    await m.answer(f"لعبة «شوف توافقك مع حدا»: {'مفتوحة للكل ✅' if state else 'مقفلة (للأدمن بس) 🔒'}\n"
                   "للتغيير: <code>/matchgame on</code> أو <code>/matchgame off</code>")


@router.message(Command("setchannel"), F.chat.type == ChatType.PRIVATE)
async def cmd_setchannel(m: Message, command: CommandObject):
    """The Telegram channel linked in every report footer."""
    if not is_admin(m.from_user.id):
        return
    url = (command.args or "").strip()
    if url.startswith("@"):
        url = f"https://t.me/{url[1:]}"
    if url and not url.startswith("https://t.me/"):
        return await m.answer("الاستخدام: <code>/setchannel https://t.me/اسم_القناة</code> أو <code>/setchannel @اسم_القناة</code>")
    await db.kv_set("tg_channel", url)
    from ..report import links
    links.LINKS["channel"] = url
    await m.answer(f"✅ رابط القناة بالتقارير: {escape(url) or 'محذوف'}")


# ───────────── user commands ─────────────

@router.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def start(m: Message, command: CommandObject):
    u = m.from_user
    row = await db.upsert_user(u.id, u.first_name, u.username, u.language_code, command.args)
    lang = row["lang"]
    if await needs_ru_gate(u.id, lang):
        # Russian users first confirm they aren't citizens of the Russian Federation (152-FZ)
        await m.answer(t("ru", "ru_gate"), reply_markup=ru_gate_keyboard(command.args or ""))
        return
    await start_flow(m, u, lang, command.args)


async def start_flow(m: Message, u, lang: str, args: str | None) -> None:
    """What /start does once the user is known; also resumed after the Russian notice.

    A brand-new user gets the first-run tour (app/bot/tour.py) in place of the plain welcome; one who came
    through a link with its own purpose gets that first, then a one-line offer of the tour."""
    from . import tour
    new = await tour.claim(u.id)
    if not await _start_route(m, u, lang, args):
        if new:
            await tour.begin(m.bot, m.chat.id, lang, u.first_name)
        else:
            await m.answer(await welcome_text(lang, u), reply_markup=main_keyboard(lang),
                           disable_web_page_preview=True)
    elif new:
        await tour.offer(m.bot, m.chat.id, lang)


async def _start_route(m: Message, u, lang: str, args: str | None) -> bool:
    """Handle a /start link that has its own purpose. False: nothing special, show the welcome (or the tour)."""
    command = CommandObject(prefix="/", command="start", args=args or None)
    from .. import referral
    chan = CHANNEL_PARAM.match(command.args or "")
    if chan:
        # someone came from a channel's daily post: count it for that channel, then behave like the plain link
        await db.event(u.id, "chat_join", chan[2])
        command = CommandObject(prefix="/", command="start", args="daily" if chan[1] else "channel")
    if command.args and command.args.startswith("bc") and referral.inviter_from(command.args):
        # a friend shared "I found my best city": count it as their invite, then open the map screen
        from ..places import START_TEXT
        if await referral.attach(u.id, command.args):
            await m.answer(await welcome_text(lang, u), reply_markup=main_keyboard(lang),
                           disable_web_page_preview=True)
            await m.answer(t(lang, "ref_gift"))
        await m.answer(START_TEXT[base(lang)],
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, "#places")]]))
        return True
    if command.args and command.args.startswith("dc") and referral.inviter_from(command.args):
        # a friend shared their daily card: count it as their invite, then ask for the newcomer's sign
        from ..card import landing
        gift = await referral.attach(u.id, command.args)
        await landing(m, u.id, lang)
        if gift:
            await m.answer(t(lang, "ref_gift"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang)]]))
        return True
    if referral.inviter_from(command.args) and await referral.attach(u.id, command.args):
        await m.answer(await welcome_text(lang, u), reply_markup=main_keyboard(lang),
                       disable_web_page_preview=True)
        await m.answer(t(lang, "ref_gift"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang)]]))
        return True
    if command.args and (command.args == "book" or command.args.startswith("book_")):
        from .booking import open_chat
        await open_chat(m, lang, command.args)
        return True
    if command.args and command.args[:1] in ("m", "g") and command.args not in ("monthly",) and len(command.args) > 8:
        await match_start(m, lang, command.args)
        return True
    if command.args == "pay":
        await send_pay_methods(m, lang)
        return True
    if command.args == "invite":
        await send_invite(m, lang)
        return True
    if command.args == "donate":
        await send_donate(m, lang)
        return True
    if command.args == "channel":
        await m.answer(t(lang, "channel_info"), reply_markup=channel_keyboard(lang))
        return True
    if command.args in ("inline_daily", "inline_weekly", "inline_place"):
        page = {"inline_daily": "#daily", "inline_weekly": "#weekly", "inline_place": ""}[command.args]
        await m.answer(t(lang, command.args, name=escape(u.first_name or "")),
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, page)]]))
        return True
    if command.args == "monthly":
        await m.answer(t(lang, "month_open"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[month_button(lang)]]))
        return True
    if command.args in ("daily", "weekly"):
        await m.answer(t(lang, f"start_{command.args}"),
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, f"#{command.args}")]]))
        return True
    return False


async def founder_line(lang: str, uid: int) -> str:
    """The founding-member offer while seats are left and the user can claim one, else ""."""
    try:
        from .. import founders
        st = await founders.status(uid)
        if st.get("eligible"):
            return t(lang, "welcome_founder", total=st["total"], left=st["left"])
    except Exception:
        pass
    return ""


async def welcome_text(lang: str, u) -> str:
    """The welcome message, with the founding-member offer while seats are left and the user can claim one."""
    return t(lang, "welcome", name=escape(u.first_name or ""), founder=await founder_line(lang, u.id))


async def send_invite(m: Message, lang: str) -> None:
    from urllib.parse import quote

    from .. import referral
    st = await referral.stats(m.from_user.id)
    share = f"https://t.me/share/url?url={quote(st['link'])}&text={quote(t(lang, 'invite_share_text'))}"
    await m.answer(t(lang, "invite_info", link=st["link"], invited=st["invited"], active=st["active"], days=st["days"]),
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                       [InlineKeyboardButton(text=t(lang, "invite_share"), url=share)], [app_button(lang, "#invite")]]),
                   disable_web_page_preview=True)


@router.message(Command("invite"), F.chat.type == ChatType.PRIVATE)
async def cmd_invite(m: Message):
    row = await db.upsert_user(m.from_user.id, m.from_user.first_name, m.from_user.username, m.from_user.language_code)
    await send_invite(m, row["lang"])


@router.message(Command("app"), F.chat.type == ChatType.PRIVATE)
async def cmd_app(m: Message):
    lang = lang_of(m.from_user.language_code)
    await m.answer("🔭", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang)]]))


@router.message(Command("channel"), F.chat.type == ChatType.PRIVATE)
async def cmd_channel(m: Message):
    lang = lang_of(m.from_user.language_code)
    await m.answer(t(lang, "channel_info"), reply_markup=channel_keyboard(lang))


@router.message(Command("donate"), F.chat.type == ChatType.PRIVATE)
async def cmd_donate(m: Message):
    row = await db.upsert_user(m.from_user.id, m.from_user.first_name, m.from_user.username, m.from_user.language_code)
    await send_donate(m, row["lang"])


@router.callback_query(F.data == "donate")
async def cb_donate(c: CallbackQuery):
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", c.from_user.id) or lang_of(c.from_user.language_code)
    await send_donate(c.message, lang)
    await c.answer()


@router.callback_query(F.data.startswith("don:"))
async def cb_donate_amount(c: CallbackQuery, bot: Bot):
    from .. import donate
    v = c.data.split(":", 1)[1]
    if not v.isdigit() or not donate.valid_amount(int(v)):
        return await c.answer()
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", c.from_user.id) or lang_of(c.from_user.language_code)
    link = await donate.invoice_link(bot, c.from_user.id, lang, int(v))
    await c.message.answer(t(lang, "don_pay", n=int(v)),
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                               text=t(lang, "don_pay_btn", n=int(v)), url=link, style="success")]]))
    await c.answer()


@router.message(Command("help"), F.chat.type == ChatType.PRIVATE)
async def cmd_help(m: Message):
    lang = lang_of(m.from_user.language_code)
    await m.answer(t(lang, "help"), reply_markup=main_keyboard(lang))


@router.message(Command("guide"), F.chat.type == ChatType.PRIVATE)
async def cmd_guide(m: Message, bot: Bot):
    """Send the user guide PDF, in the language the person chose in the app (else their Telegram language)."""
    from .. import guide
    saved = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", m.from_user.id)
    lang = saved if saved in LANGS else lang_of(m.from_user.language_code)
    await guide.send(bot, m.chat.id, lang)


@router.message(Command("about"), F.chat.type == ChatType.PRIVATE)
async def cmd_about(m: Message):
    lang = lang_of(m.from_user.language_code)
    await m.answer(t(lang, "about", source=settings.source_url), disable_web_page_preview=True)


@router.message(Command("suggest"), F.chat.type == ChatType.PRIVATE)
async def cmd_suggest(m: Message, command: CommandObject, bot: Bot):
    lang = lang_of(m.from_user.language_code)
    if command.args:
        await save_feedback(bot, m.from_user.id, m.from_user.first_name, m.from_user.username, command.args)
        await m.answer(t(lang, "suggest_thanks"))
        return
    _awaiting_suggestion.add(m.from_user.id)
    await m.answer(t(lang, "suggest_prompt"))


@router.callback_query(F.data == "suggest")
async def cb_suggest(c: CallbackQuery):
    _awaiting_suggestion.add(c.from_user.id)
    await c.message.answer(t(lang_of(c.from_user.language_code), "suggest_prompt"))
    await c.answer()


@router.message(Command("cancel"), F.chat.type == ChatType.PRIVATE)
async def cmd_cancel(m: Message):
    _awaiting_suggestion.discard(m.from_user.id)
    _awaiting_payment_msg.discard(m.from_user.id)
    _awaiting_paysupport.discard(m.from_user.id)
    await m.answer(t(lang_of(m.from_user.language_code), "cancelled"))


async def save_feedback(bot: Bot, uid: int, first_name: str | None, username: str | None, text: str,
                        kind: str = "suggestion") -> None:
    text = text.strip()[:3500]
    stored = f"💳 [طلب دفع] {text}" if kind == "payment" else text
    await db.pool().execute("INSERT INTO feedback(user_id,text) VALUES($1,$2)", uid, stored)
    who = f"@{username}" if username else escape(first_name or "")
    head = "💳 <b>طلب طريقة دفع تانية</b>" if kind == "payment" else "💡 <b>اقتراح جديد</b>"
    msg = (f"{head}\nمن: {who} (<code>{uid}</code>)\n\n{escape(text)}\n\n"
           f"للرد: <code>/reply {uid} </code>نص الرد")
    for admin in settings.admin_ids:
        try:
            await bot.send_message(admin, msg)
        except Exception as e:  # admin hasn't started the bot, etc.
            log.warning("feedback notify failed: %s", e)


# ───────────── admin commands ─────────────

@router.message(Command("stats"), F.chat.type == ChatType.PRIVATE)
async def cmd_stats(m: Message):
    if not is_admin(m.from_user.id):
        return
    p = db.pool()
    users = await p.fetchval("SELECT count(*) FROM users")
    active7 = await p.fetchval("SELECT count(*) FROM users WHERE last_seen > now() - interval '7 days'")
    new1 = await p.fetchval("SELECT count(*) FROM users WHERE created_at > now() - interval '1 day'")
    daily = await p.fetchval("SELECT count(*) FROM daily_prefs WHERE subscribed")
    chats = await p.fetchval("SELECT count(*) FROM broadcast_chats WHERE active")
    charts = await db.event_total("chart")
    profiles = await p.fetchval("SELECT count(*) FROM profiles")
    fb = await p.fetchval("SELECT count(*) FROM feedback")
    prem = await p.fetchval("SELECT count(DISTINCT user_id) FROM subscriptions WHERE ends_at > now()")
    stars = await p.fetchval("SELECT coalesce(sum(stars),0) FROM payments WHERE NOT refunded")
    ads = await p.fetch("""SELECT provider, count(*) n FROM ad_events WHERE status='completed'
                           GROUP BY provider ORDER BY n DESC""")
    syn = await db.event_total("synastry")
    nofill = await p.fetchval("SELECT count(*) FROM ad_events WHERE status='nofill'")
    langs = await p.fetch("SELECT lang, count(*) n FROM users GROUP BY lang ORDER BY n DESC")
    countries = await p.fetch("""SELECT country, count(DISTINCT user_id) n FROM profiles WHERE is_main
                                 GROUP BY country ORDER BY n DESC LIMIT 8""")
    sources = await p.fetch("""SELECT coalesce(start_param,'-') s, count(*) n FROM users
                               GROUP BY s ORDER BY n DESC LIMIT 6""")
    tour = {r["name"]: r["n"] for r in await p.fetch(
        """SELECT name, count(DISTINCT user_id) n FROM events WHERE created_at > now() - interval '30 days'
           AND name IN ('tour_start','tour_offer','tour_sign','tour_done','tour_skip','guide_auto') GROUP BY name""")}
    txt = (f"📊 <b>الإحصائيات</b>\n👥 المستخدمين: {users} (جدد اليوم {new1}، نشطين 7 أيام {active7})\n"
           f"🌅 مشتركين بالأبراج: {daily}\n📢 قنوات/مجموعات: {chats}\n🔭 خرائط محسوبة: {charts} · ملفات محفوظة: {profiles}\n"
           f"💡 اقتراحات: {fb}\n💞 توافقات: {syn}\n⭐ مميزين الآن: {prem} · مجموع النجوم: {stars}\n"
           f"📺 إعلانات مكتملة: " + (", ".join(f"{r['provider']} {r['n']}" for r in ads) or "0")
           + f" · بدون إعلان متاح: {nofill}\n\n🌐 اللغات: " + ", ".join(f"{r['lang']} {r['n']}" for r in langs)
           + "\n📍 دول الولادة: " + (", ".join(f"{r['country']} {r['n']}" for r in countries) or "-")
           + "\n🔗 المصادر: " + ", ".join(f"{r['s']} {r['n']}" for r in sources)
           + f"\n🧭 الجولة (30 يوم): بدأها {tour.get('tour_start', 0)} · اختار برجه {tour.get('tour_sign', 0)}"
           f" · كمّلها {tour.get('tour_done', 0)} · تخطّاها {tour.get('tour_skip', 0)}"
           f" · عرض بعد رابط {tour.get('tour_offer', 0)} · وصله الدليل {tour.get('guide_auto', 0)}")
    await m.answer(txt)


def src_pattern(arg: str) -> tuple[str, str]:
    """/src argument -> (SQL LIKE pattern, label). A trailing * matches every link that starts that way
    (e.g. ad_gr* for one campaign split per placement)."""
    arg = arg.strip()
    if arg.endswith("*"):
        base_ = arg[:-1].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return base_ + "%", arg
    return arg.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_"), arg


@router.message(Command("src"), F.chat.type == ChatType.PRIVATE)
async def cmd_src(m: Message, command: CommandObject):
    """Admin: who came through one /start link (an ad campaign) and what they did since."""
    if not is_admin(m.from_user.id):
        return
    if not command.args:
        await m.answer("استخدم: /src ad_gr1228 أو /src ad_gr* (كل الروابط اللي بتبلّش هيك)")
        return
    pat, label = src_pattern(command.args)
    p = db.pool()
    r = await p.fetchrow(
        """SELECT count(*) n,
                  count(*) FILTER (WHERE u.created_at > now() - interval '1 day') n24,
                  count(*) FILTER (WHERE u.ru_ack_at IS NOT NULL) ack,
                  count(*) FILTER (WHERE u.ru_declined_at IS NOT NULL AND u.ru_ack_at IS NULL) declined,
                  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM profiles pr WHERE pr.user_id=u.id)) charted,
                  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM daily_prefs d WHERE d.user_id=u.id AND d.subscribed)) daily,
                  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.user_id=u.id
                                                 AND s.source='stars')) paid,
                  count(*) FILTER (WHERE u.blocked) blocked,
                  count(*) FILTER (WHERE u.last_seen > u.created_at + interval '1 hour') returned
           FROM users u WHERE u.start_param LIKE $1 ESCAPE '\\'""", pat)
    parts = await p.fetch("""SELECT start_param s, count(*) n FROM users WHERE start_param LIKE $1 ESCAPE '\\'
                             GROUP BY s ORDER BY n DESC LIMIT 12""", pat)
    langs = await p.fetch("""SELECT lang, count(*) n FROM users WHERE start_param LIKE $1 ESCAPE '\\'
                             GROUP BY lang ORDER BY n DESC""", pat)
    txt = (f"🔗 <b>{escape(label)}</b>\n👥 دخلوا البوت: {r['n']} (آخر 24 ساعة {r['n24']})\n"
           f"🇷🇺 وافقوا على تنبيه الروسي: {r['ack']} · ضغطوا إلغاء: {r['declined']}\n"
           f"🔭 عملوا خارطة: {r['charted']} · مشتركين بالأبراج اليومية: {r['daily']}\n"
           f"⭐ دفعوا نجوم: {r['paid']} · رجعوا بعد ساعة أو أكثر: {r['returned']} · حظروا البوت: {r['blocked']}\n"
           "🌐 " + (", ".join(f"{x['lang']} {x['n']}" for x in langs) or "-"))
    if len(parts) > 1:
        txt += "\n\n" + "\n".join(f"• {escape(x['s'])}: {x['n']}" for x in parts)
    await m.answer(txt)


@router.message(Command("reply"), F.chat.type == ChatType.PRIVATE)
async def cmd_reply(m: Message, command: CommandObject, bot: Bot):
    if not is_admin(m.from_user.id) or not command.args:
        return
    uid, _, text = command.args.partition(" ")
    try:
        await bot.send_message(int(uid), f"✉️ <b>رد من فريق الخيميائي</b>\n\n{escape(text)}")
        await db.pool().execute("UPDATE feedback SET replied_at=now(), reply=$2 WHERE user_id=$1 AND replied_at IS NULL",
                                int(uid), text)            # shows as answered in the dashboard
        await m.answer("✅ تم الإرسال")
    except Exception as e:
        await m.answer(f"❌ {e}")


@router.message(Command("broadcast"), F.chat.type == ChatType.PRIVATE)
async def cmd_broadcast(m: Message, command: CommandObject, bot: Bot):
    """Reply to any message with /broadcast [all|ar|en|daily] to copy it to that segment."""
    if not is_admin(m.from_user.id):
        return
    if not m.reply_to_message:
        await m.answer("ردّ على الرسالة اللي بدك تبعتها بـ /broadcast all أو ar أو en أو daily")
        return
    seg = (command.args or "all").strip()
    q = {"all": "SELECT id FROM users WHERE NOT blocked",
         "ar": "SELECT id FROM users WHERE NOT blocked AND lang='ar'",
         "en": "SELECT id FROM users WHERE NOT blocked AND lang='en'",
         "daily": "SELECT u.id FROM users u JOIN daily_prefs d ON d.user_id=u.id WHERE d.subscribed AND NOT u.blocked",
         }.get(seg)
    if not q:
        await m.answer("الشرائح: all, ar, en, daily")
        return
    ids = [r["id"] for r in await db.pool().fetch(q)]
    await m.answer(f"⏳ جاري الإرسال لـ {len(ids)} مستخدم… (إذا انعاد تشغيل الخادم بيكمّل من وين وقف)")
    from .. import jobs
    await jobs.start(bot, "broadcast_copy", {"from_chat": m.chat.id, "message_id": m.reply_to_message.message_id,
                                             "ids": ids}, report_to=m.chat.id)


@router.message(Command("setdaily"), F.chat.type == ChatType.PRIVATE)
async def cmd_setdaily(m: Message, command: CommandObject):
    if not is_admin(m.from_user.id):
        return
    url = (command.args or "").strip()
    await db.kv_set("daily_url", url)
    from .. import scheduler as _sch
    _sch.set_url("daily_url", url)
    try:
        n = await content.fetch_daily(url)
        await m.answer(f"✅ تم حفظ الرابط وسحب {n} يوم")
    except Exception as e:
        await m.answer(f"⚠️ تم حفظ الرابط، بس السحب فشل: {e}")


@router.message(Command("dailytest"), F.chat.type == ChatType.PRIVATE)
async def cmd_dailytest(m: Message, command: CommandObject, bot: Bot):
    """Admin: today's short message and the reminders, as people get them. /dailytest ru for another language."""
    if not is_admin(m.from_user.id):
        return
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from .. import dailynudge, scheduler as _sch
    uid = m.from_user.id
    row = await db.pool().fetchrow("SELECT u.lang, d.sign, d.tz FROM users u LEFT JOIN daily_prefs d ON d.user_id=u.id WHERE u.id=$1", uid)
    lang = command.args if command.args in LANGS else (row["lang"] if row else "ar")
    sign, tz = (row["sign"] or 0, row["tz"]) if row else (0, None)
    tz = tz or settings.default_tz
    day = datetime.now(ZoneInfo(tz)).date()
    data = await content.daily_fresh(day, lang)
    if data:
        for msg in _sch.user_messages(lang, sign, day, data, tz):
            await m.answer(msg, reply_markup=_sch.daily_keyboard(lang, day, sign))
    else:
        await m.answer("⚠️ ما في أبراج لليوم بهاللغة.")
    for n in range(dailynudge.VARIANTS):
        await dailynudge.send_one(bot, uid, lang, n, sign if n < 2 else None, None, tz)


@router.message(Command("fetch"), F.chat.type == ChatType.PRIVATE)
async def cmd_fetch(m: Message):
    """Pull both forecast files now (after editing them on GitHub)."""
    if not is_admin(m.from_user.id):
        return
    lines = []
    for kind, lang, key in content.FEEDS:
        label = content.FEED_LABELS[(kind, lang)]
        url = await content.feed_url(key)
        if not url:                     # ru/kk files are optional
            continue
        try:
            lines.append(f"✅ {label}: {await content.fetch_feed(kind, lang, url)}")
        except Exception as e:
            lines.append(f"❌ {label}: {escape(str(e))[:200]}")
    await m.answer("\n".join(lines))


@router.message(Command("grant"), F.chat.type == ChatType.PRIVATE)
async def cmd_grant(m: Message, command: CommandObject):
    """/grant <user_id> <days> [note] — manual premium (for users without Stars)."""
    if not is_admin(m.from_user.id):
        return
    parts = (command.args or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await m.answer("الاستخدام: /grant user_id days [ملاحظة]\nللتجربة: /trial user_id 7 أو 10")
        return
    uid, days = int(parts[0]), int(parts[1])
    exists = await db.pool().fetchval("SELECT 1 FROM users WHERE id=$1", uid)
    if not exists:
        await m.answer("❌ المستخدم لازم يكون فاتح البوت مرة على الأقل")
        return
    await db.pool().execute(
        "INSERT INTO subscriptions(user_id,source,ends_at,granted_by,note) VALUES($1,'manual',$2,$3,$4)",
        uid, datetime.now(timezone.utc) + timedelta(days=days), m.from_user.id, parts[2] if len(parts) > 2 else None)
    await m.answer(f"✅ تمت ترقية {uid} لمدة {days} يوم")


@router.message(Command("trial"), F.chat.type == ChatType.PRIVATE)
async def cmd_trial(m: Message, command: CommandObject, bot: Bot):
    """/trial <user_id> [7|10] [note] — a free Premium trial given by hand (default 7 days)."""
    if not is_admin(m.from_user.id):
        return
    from .. import sales
    parts = (command.args or "").split(maxsplit=1)
    rest = parts[1].split(maxsplit=1) if len(parts) > 1 else []
    if rest and rest[0].isdigit():
        days, note = int(rest[0]), rest[1] if len(rest) > 1 else None
    else:                                  # no number of days: 7, and anything after the id is the note
        days, note = sales.TRIAL_OPTIONS[0], parts[1] if len(parts) > 1 else None
    if not parts or not parts[0].isdigit() or days not in sales.TRIAL_OPTIONS:
        await m.answer("الاستخدام: /trial user_id 7 أو /trial user_id 10 [ملاحظة]\nبدون رقم أيام = 7 أيام")
        return
    uid = int(parts[0])
    if not await db.pool().fetchval("SELECT 1 FROM users WHERE id=$1", uid):
        await m.answer("❌ المستخدم لازم يكون فاتح البوت مرة على الأقل")
        return
    until, sent = await sales.gift_trial(uid, days, m.from_user.id, note, bot)
    await m.answer(f"🎁 تفعّلت تجربة المميز لـ {uid} لمدة {days} أيام، لحد {until:%Y-%m-%d}.\n"
                   + ("وصلته رسالة بلغته." if sent else "⚠️ ما قدرت أبعتله رسالة (يمكن حاظر البوت)، بس التجربة مفعّلة."))


# ───────────── Stars payments ─────────────

@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    ok = q.currency == "XTR" and q.invoice_payload in (f"premium:{q.from_user.id}", f"synrep:{q.from_user.id}",
                                                      f"natrep:{q.from_user.id}", f"plan:m6:{q.from_user.id}",
                                                      f"plan:y1:{q.from_user.id}")
    if not ok and q.invoice_payload.startswith("mrep:") and q.currency == "XTR":
        from .. import match
        parts = q.invoice_payload.split(":")
        ok = (len(parts) == 3 and parts[2] == str(q.from_user.id) and q.total_amount == await match.price()
              and not await db.pool().fetchval("SELECT report_at FROM matches WHERE id=$1", int(parts[1])))
    if not ok and q.currency == "XTR" and q.invoice_payload == f"donate:{q.from_user.id}":
        from .. import donate
        ok = donate.valid_amount(q.total_amount)
    if ok and q.invoice_payload.startswith(("natrep:", "synrep:")):   # an old link must not be paid at an old price
        from .. import founders
        kind = "natal" if q.invoice_payload.startswith("natrep:") else "synastry"
        ok = q.total_amount == (await founders.quota(q.from_user.id, kind))["price"]
    if ok and q.invoice_payload.startswith("premium:"):  # the monthly price can be personal (founder / offer)
        from .. import sales
        ok = q.total_amount == (await sales.monthly_price(q.from_user.id))["stars"]
    if ok and q.invoice_payload.startswith("plan:"):     # an old invoice must not be paid after a price change
        from ..monetize import plan_price
        ok = q.total_amount == await plan_price(q.invoice_payload.split(":")[1])
    await q.answer(ok=ok, error_message=None if ok else "Invalid invoice")


@router.message(F.successful_payment)
async def paid(m: Message):
    from ..monetize import record_payment
    lang = lang_of(m.from_user.language_code)
    if m.successful_payment.invoice_payload.startswith("mrep:"):
        from .. import match
        if await match.paid_report(m.bot, m.from_user.id, m.successful_payment):
            await m.answer(t(lang, "pay_report_ok"))
            for a in settings.admin_ids:
                try:
                    await m.bot.send_message(a, f"⭐ دفعة {m.successful_payment.total_amount} نجمة (تقرير لعبة التوافق) من "
                                                f"{escape(m.from_user.full_name)} (<code>{m.from_user.id}</code>)")
                except Exception:
                    pass
        return
    if m.successful_payment.invoice_payload.startswith("donate:"):
        from .. import donate
        if await donate.record(m.from_user.id, m.successful_payment):
            ulang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", m.from_user.id) or lang
            await m.answer(t(ulang, "don_thanks", n=m.successful_payment.total_amount))
            for a in settings.admin_ids:
                try:
                    await m.bot.send_message(a, f"💚 تبرع {m.successful_payment.total_amount} نجمة من "
                                                f"{escape(m.from_user.full_name)} (<code>{m.from_user.id}</code>)")
                except Exception:
                    pass
        return
    if m.successful_payment.invoice_payload.startswith(("synrep:", "natrep:")):
        from ..monetize import record_report_payment
        await record_report_payment(m.from_user.id, m.successful_payment)
        syn = m.successful_payment.invoice_payload.startswith("synrep:")
        what_ar, what_en = ("«📄 تقرير التوافق»", "“📄 Compatibility report”") if syn else ("«📄 تقرير فلكي»", "“📄 Astrological report”")
        await m.answer(f"✅ تم الدفع. ارجع للتطبيق واضغط {what_ar} مرة تانية." if lang == "ar"
                       else f"✅ Paid. Go back to the app and tap {what_en} again.",
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, "#synastry" if syn else "")]]))
        for a in settings.admin_ids:
            try:
                await m.bot.send_message(a, f"⭐ دفعة {m.successful_payment.total_amount} نجمة ({'تقرير توافق' if syn else 'تقرير فلكي'}) من "
                                            f"{escape(m.from_user.full_name)} (<code>{m.from_user.id}</code>)")
            except Exception:
                pass
        return
    if m.successful_payment.invoice_payload.startswith("plan:"):
        from ..monetize import record_plan_payment
        r = await record_plan_payment(m.bot, m.from_user.id, m.successful_payment)
        months = 6 if r["plan"] == "m6" else 12
        until = r["until"].strftime("%Y-%m-%d") if r["until"] else ""
        if lang == "ar":
            txt = (f"✨ <b>تم تفعيل المميز لـ{'6 أشهر' if months == 6 else 'سنة كاملة'}!</b> شكراً لدعمك."
                   + (f"\nاشتراكك فعّال لحد <b>{until}</b>." if until else "")
                   + ("\nووقّفنا التجديد الشهري التلقائي حتى ما تندفع مرتين." if r["stopped_renewal"] else ""))
        else:
            txt = (f"✨ <b>Premium is active for {'6 months' if months == 6 else 'a full year'}!</b> Thanks for your support."
                   + (f"\nActive until <b>{until}</b>." if until else "")
                   + ("\nWe stopped your monthly auto-renewal so you aren't charged twice." if r["stopped_renewal"] else ""))
        await m.answer(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, "#premium")]]))
        for a in settings.admin_ids:
            try:
                await m.bot.send_message(a, f"⭐ دفعة {m.successful_payment.total_amount} نجمة (باقة {months} شهر) من "
                                            f"{escape(m.from_user.full_name)} (<code>{m.from_user.id}</code>)")
            except Exception:
                pass
        return
    await record_payment(m.from_user.id, m.successful_payment)
    first = not m.successful_payment.is_recurring or m.successful_payment.is_first_recurring
    if first:
        await m.answer(t(lang, "prem_active"),
                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[app_button(lang, "#premium")]]))
    for a in settings.admin_ids:
        try:
            await m.bot.send_message(a, f"⭐ دفعة {m.successful_payment.total_amount} نجمة من "
                                        f"{escape(m.from_user.full_name)} (<code>{m.from_user.id}</code>)"
                                        + (" · تجديد" if not first else ""))
        except Exception:
            pass


@router.message(Command("setprice"), F.chat.type == ChatType.PRIVATE)
async def cmd_setprice(m: Message, command: CommandObject):
    if not is_admin(m.from_user.id):
        return
    args = (command.args or "").split()
    plan = args[1] if len(args) > 1 else ""
    v = args[0] if args else ""
    keys = {"natal": "natal_report_stars", "syn": "syn_report_stars",
            "natal_guest": "natal_report_stars_guest", "syn_guest": "syn_report_stars_guest"}
    if plan in keys and v.isdigit() and 1 <= int(v) <= 10000:
        await db.kv_set(keys[plan], v)
        return await m.answer(f"✅ سعر التقرير ({plan}) الجديد {v} نجمة")
    sales_keys = {"founder": ("founder_offer_stars", "سعر المؤسسين الشهري", 1, 10000),
                  "offer": ("offer_stars", "سعر العرض بعد انتهاء المجاني", 1, 10000),
                  "offer_hours": ("offer_hours", "مدة العرض بالساعات", 1, 720),
                  "trial": ("trial_days", "أيام التجربة للمستخدمين الجدد (0 = بلا تجربة)", 0, 60)}
    if plan in sales_keys and v.isdigit() and sales_keys[plan][2] <= int(v) <= sales_keys[plan][3]:
        key, label, _, _ = sales_keys[plan]
        await db.kv_set(key, v)
        return await m.answer(f"✅ {label}: {v}")
    if plan == "usd" and v.replace(".", "", 1).isdigit() and 0 < float(v) < 1:
        await db.kv_set("usd_per_star", v)
        return await m.answer(f"✅ سعر النجمة التقريبي اللي بيبيّن للمستخدم: ${v}")
    if plan in ("m6", "y1") and v.isdigit() and 1 <= int(v) <= 100000:
        await db.kv_set(f"plan_{plan}_stars", v)
        await m.answer(f"✅ سعر باقة {'الست أشهر' if plan == 'm6' else 'السنة'} الجديد {v} نجمة")
        return
    if not v.isdigit() or not 1 <= int(v) <= 10000 or plan:
        await m.answer("الاستخدام:\n/setprice 300 ← الاشتراك الشهري\n/setprice 1600 m6 ← باقة 6 أشهر\n/setprice 2400 y1 ← باقة سنة\n"
                       "/setprice 50 natal ← تقرير فلكي إضافي للمشترك\n/setprice 100 natal_guest ← تقرير فلكي لغير المشترك\n"
                       "/setprice 50 syn ← تقرير توافق للمشترك\n/setprice 100 syn_guest ← تقرير توافق لغير المشترك\n"
                       "/setprice 150 founder ← سعر المؤسسين الشهري\n/setprice 200 offer ← سعر العرض بعد انتهاء المجاني\n"
                       "/setprice 72 offer_hours ← مدة العرض بالساعات\n/setprice 7 trial ← أيام تجربة الجدد (0 يوقفها)\n"
                       "/setprice 0.015 usd ← سعر النجمة التقريبي بالدولار")
        return
    await db.kv_set("premium_stars", v)
    await m.answer(f"✅ سعر الاشتراك الجديد {v} نجمة (للاشتراكات الجديدة فقط)")


@router.message(Command("refund"), F.chat.type == ChatType.PRIVATE)
async def cmd_refund(m: Message, command: CommandObject, bot: Bot):
    """/refund <user_id> [force] — refunds that user's latest Stars payment and ends the premium it bought.
    Outside the refund policy it needs "force" (a real fault)."""
    args = (command.args or "").split()
    if not is_admin(m.from_user.id) or not args or not args[0].isdigit():
        await m.answer("الاستخدام: /refund user_id\n(وزيد force إذا الدفعة برا مهلة الاسترداد وفي عطل حقيقي)") \
            if is_admin(m.from_user.id) else None
        return
    uid = int(args[0])
    row = await db.pool().fetchrow(
        "SELECT * FROM payments WHERE user_id=$1 AND NOT refunded ORDER BY created_at DESC LIMIT 1", uid)
    if not row:
        await m.answer("ما في دفعة قابلة للاسترداد")
        return
    from ..monetize import refund_policy
    ok, note = refund_policy(row)
    if not ok and "force" not in args[1:]:
        await m.answer(f"⚠️ {note}.\nإذا في عطل حقيقي وبدك تسترد: <code>/refund {uid} force</code>")
        return
    pid = row["id"]
    try:
        await m.answer(await do_refund(bot, pid))
    except Exception as e:
        await m.answer(f"❌ {escape(str(e))[:300]}")


# ───────────── monthly forecast ─────────────

@router.message(Command("month"), F.chat.type == ChatType.PRIVATE)
async def cmd_month(m: Message):
    lang = lang_of(m.from_user.language_code)
    await m.answer(t(lang, "month_open"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[month_button(lang)]]))


@router.message(Command("announcemonth"), F.chat.type == ChatType.PRIVATE)
async def cmd_announce_month(m: Message, bot: Bot):
    """Admin: tell every user that this month's forecast is in (once per month; add 'force' to resend)."""
    if not is_admin(m.from_user.id):
        return
    from .. import announce, content
    data = await content.monthly_current("ar") or await content.monthly_current("en")
    if not data:
        await m.answer("ما في توقعات شهرية محمّلة. جرّب /fetch")
        return
    done = await db.kv_get(announce.KEY, "")
    if done == data["month"] and "force" not in (m.text or ""):
        await m.answer(f"إشعار {data['month']} انبعت من قبل. لتعيده: <code>/announcemonth force</code>")
        return
    n = await db.pool().fetchval("SELECT count(*) FROM users WHERE NOT blocked")
    await m.answer(f"⏳ عم ابعت إشعار توقعات {data['month']} لـ {n} مستخدم…")
    await announce.announce(bot, data["month"], m.chat.id)


# ───────────── other payment methods (Stars resellers) ─────────────

async def send_pay_methods(m: Message, lang: str) -> None:
    from .. import paymethods
    items = paymethods.localized(await paymethods.load(), lang)
    head = {"sy": t(lang, "pm_sy"), "intl": t(lang, "pm_intl")}
    blocks = []
    for region in ("sy", "intl"):
        rows = [f"• <a href=\"{escape(i['url'])}\">{escape(i['name'])}</a>{' ✅' if i['official'] else ''}\n   {escape(i['note'])}"
                for i in items if i["region"] == region]
        if rows:
            blocks.append(f"<b>{head[region]}</b>\n" + "\n".join(rows))
    others = [i for i in items if i["region"] not in head]
    if others:
        blocks.append("\n".join(f"• <a href=\"{escape(i['url'])}\">{escape(i['name'])}</a>\n   {escape(i['note'])}" for i in others))
    kb = [[InlineKeyboardButton(text=("🇸🇾 " if i["region"] == "sy" else "🌍 ") + i["name"], url=i["url"])] for i in items]
    kb.append([InlineKeyboardButton(text=t(lang, "pay_contact"), callback_data="paywrite")])
    kb.append([app_button(lang, "#premium")])
    await m.answer(t(lang, "pay_prompt", list="\n\n".join(blocks)),
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), disable_web_page_preview=True)


@router.message(Command("pay"), F.chat.type == ChatType.PRIVATE)
async def cmd_pay(m: Message):
    await send_pay_methods(m, lang_of(m.from_user.language_code))


@router.callback_query(F.data == "paywrite")
async def cb_paywrite(c: CallbackQuery):
    _awaiting_payment_msg.add(c.from_user.id)
    _awaiting_suggestion.discard(c.from_user.id)
    _awaiting_paysupport.discard(c.from_user.id)
    await c.message.answer(t(lang_of(c.from_user.language_code), "pay_write"))
    await c.answer()


# ───────────── /paysupport (required by Telegram's Stars terms) ─────────────

def _what(lang: str, payload: str | None) -> str:
    kind = (payload or "premium:").split(":", 1)[0]
    if kind == "plan":
        six = (payload or "").startswith("plan:m6")
        return t(lang, "what_plan6" if six else "what_plan12")
    return t(lang, f"what_{kind}") if kind in ("premium", "natrep", "synrep", "donate") else kind


async def _payments_list(uid: int, lang: str, limit: int = 5) -> tuple[list, str]:
    rows = await db.pool().fetch(
        "SELECT * FROM payments WHERE user_id=$1 ORDER BY created_at DESC LIMIT $2", uid, limit)
    if not rows:
        return rows, t(lang, "ps_none")
    return rows, "\n".join(t(lang, "ps_row", date=r["created_at"].strftime("%Y-%m-%d"), stars=r["stars"],
                                what=_what(lang, r["payload"]),
                                ref=t(lang, "ps_refunded") if r["refunded"] else "") for r in rows)


@router.message(Command("paysupport"), F.chat.type == ChatType.PRIVATE)
async def cmd_paysupport(m: Message):
    lang = lang_of(m.from_user.language_code)
    await db.upsert_user(m.from_user.id, m.from_user.first_name, m.from_user.username, m.from_user.language_code)
    _, lst = await _payments_list(m.from_user.id, lang)
    _awaiting_paysupport.add(m.from_user.id)
    _awaiting_suggestion.discard(m.from_user.id)
    _awaiting_payment_msg.discard(m.from_user.id)
    await m.answer(t(lang, "ps_intro", list=lst))


async def send_paysupport(bot: Bot, u, text: str) -> None:
    text = text.strip()[:3500]
    await db.pool().execute("INSERT INTO feedback(user_id,text) VALUES($1,$2)", u.id, f"🧾 [دعم دفع] {text}")
    rows, lst = await _payments_list(u.id, "ar", 8)
    prem = await db.pool().fetchval(
        "SELECT max(ends_at) FROM subscriptions WHERE user_id=$1 AND ends_at > now()", u.id)
    who = f"@{u.username}" if u.username else escape(u.first_name or "")
    msg = (f"🧾 <b>طلب دعم دفع</b>\nمن: {who} (<code>{u.id}</code>)\n"
           f"↩️ = ضمن مهلة الاسترداد · ⚠️ = بس إذا في عطل\n"
           f"المميز فعّال لـ: {prem.strftime('%Y-%m-%d') if prem else 'لا'}\n\n<b>الدفعات:</b>\n{lst}\n\n"
           f"<b>الرسالة:</b>\n{escape(text)}\n\nللرد: <code>/reply {u.id} </code>نص الرد")
    from ..monetize import refund_policy
    kb = [[InlineKeyboardButton(text=f"{'↩️' if refund_policy(r)[0] else '⚠️'} استرداد {r['stars']}⭐ · "
                                     f"{_what('ar', r['payload'])} · {r['created_at']:%m-%d}",
                                callback_data=f"rf:{r['id']}")] for r in rows if not r["refunded"]][:4]
    for admin in settings.admin_ids:
        try:
            await bot.send_message(admin, msg, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb) if kb else None)
        except Exception as e:
            log.warning("paysupport notify failed: %s", e)


async def do_refund(bot: Bot, payment_id: int) -> str:
    p = db.pool()
    # Claim the refund first, so two quick taps (or two admins) can't run it twice.
    row = await p.fetchrow("UPDATE payments SET refunded=TRUE WHERE id=$1 AND NOT refunded RETURNING *", payment_id)
    if not row:
        exists = await p.fetchval("SELECT 1 FROM payments WHERE id=$1", payment_id)
        return "هالدفعة مسترَدة من قبل" if exists else "ما لقيت الدفعة"
    try:
        await bot.refund_star_payment(user_id=row["user_id"], telegram_payment_charge_id=row["charge_id"])
    except Exception:
        await p.execute("UPDATE payments SET refunded=FALSE WHERE id=$1", row["id"])
        raise
    payload = row["payload"] or ""
    async with p.acquire() as c, c.transaction():
        if payload.startswith("natrep:"):
            await c.execute("UPDATE users SET report_credits=GREATEST(report_credits-1,0) WHERE id=$1", row["user_id"])
        elif payload.startswith("synrep:"):
            await c.execute("UPDATE users SET syn_report_credits=GREATEST(syn_report_credits-1,0) WHERE id=$1", row["user_id"])
        elif payload.startswith("donate:"):
            pass                                  # a donation bought nothing, so nothing to take back
        else:   # premium: end the period this payment bought and pull later periods back
            from ..monetize import revoke_period
            await revoke_period(c, row["user_id"], row["charge_id"])
    if row["recurring"]:
        try:   # a refunded monthly payment must not renew again
            await bot.edit_user_star_subscription(user_id=row["user_id"], telegram_payment_charge_id=row["charge_id"],
                                                  is_canceled=True)
        except Exception as e:
            log.info("cancel renewal after refund %s: %s", row["charge_id"], e)
    lang = await p.fetchval("SELECT lang FROM users WHERE id=$1", row["user_id"]) or "ar"
    try:
        await bot.send_message(row["user_id"], t(lang, "ps_refund_done", stars=row["stars"]))
    except Exception:
        pass
    return f"✅ استُرد {row['stars']} نجمة للمستخدم {row['user_id']} ({_what('ar', payload)})"


@router.callback_query(F.data.startswith("rf:"))
async def cb_refund_ask(c: CallbackQuery):
    if not is_admin(c.from_user.id):
        return await c.answer()
    pid = c.data.split(":", 1)[1]
    from ..monetize import refund_policy
    row = await db.pool().fetchrow("SELECT * FROM payments WHERE id=$1", int(pid))
    ok, note = refund_policy(row) if row else (True, "")
    await c.message.answer(f"{'' if ok else '⚠️ '}<b>{note}</b>\n\n"
                           f"متأكد بدك تسترد الدفعة #{pid}؟ الاسترداد نهائي، والمميز أو التقرير اللي اشتراه بينلغى.",
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                               InlineKeyboardButton(text="↩️ إي، استرد", callback_data=f"rfok:{pid}"),
                               InlineKeyboardButton(text="لا", callback_data="rfno")]]))
    await c.answer()


@router.callback_query(F.data.startswith("rfok:") | (F.data == "rfno"))
async def cb_refund_do(c: CallbackQuery, bot: Bot):
    if not is_admin(c.from_user.id):
        return await c.answer()
    if c.data == "rfno":
        await c.message.edit_text("تم الإلغاء.")
        return await c.answer()
    try:
        out = await do_refund(bot, int(c.data.split(":", 1)[1]))
    except Exception as e:
        out = f"❌ {escape(str(e))[:300]}"
    await c.message.edit_text(out)
    await c.answer()


# ───────────── privacy & delete my data ─────────────

def privacy_url() -> str:
    return f"{settings.public_url}/privacy" if settings.public_url else "/privacy"


@router.message(Command("privacy"), F.chat.type == ChatType.PRIVATE)
async def cmd_privacy(m: Message):
    await m.answer(t(lang_of(m.from_user.language_code), "privacy", url=privacy_url()))


@router.message(Command("deletemydata"), F.chat.type == ChatType.PRIVATE)
async def cmd_deletemydata(m: Message):
    from .. import privacy
    lang = lang_of(m.from_user.language_code)
    if is_admin(m.from_user.id):
        return await m.answer(t(lang, "del_admin"))
    s = await privacy.summary(m.from_user.id)
    await m.answer(t(lang, "del_confirm", n=s["profiles"], prem=t(lang, "del_prem") if s["premium"] else "",
                     url=privacy_url()),
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                       [InlineKeyboardButton(text=t(lang, "del_yes"), callback_data="erase:yes")],
                       [InlineKeyboardButton(text=t(lang, "del_no"), callback_data="erase:no")]]),
                   disable_web_page_preview=True)


@router.callback_query(F.data.startswith("erase:"))
async def cb_erase(c: CallbackQuery):
    from .. import privacy
    lang = lang_of(c.from_user.language_code)
    if c.data == "erase:no" or is_admin(c.from_user.id):
        await c.message.edit_text(t(lang, "cancelled"))
        return await c.answer()
    await privacy.erase(c.from_user.id)
    for s in (_awaiting_suggestion, _awaiting_payment_msg, _awaiting_paysupport):
        s.discard(c.from_user.id)
    await c.message.edit_text(t(lang, "del_done"))
    await c.answer()


# ───────────── suggestion text capture (must stay after commands) ─────────────

@router.message(F.chat.type == ChatType.PRIVATE, F.text, ~F.text.startswith("/"))
async def any_text(m: Message, bot: Bot):
    if m.from_user.id in _awaiting_paysupport:
        _awaiting_paysupport.discard(m.from_user.id)
        await send_paysupport(bot, m.from_user, m.text)
        await m.answer(t(lang_of(m.from_user.language_code), "ps_thanks"))
        return
    if m.from_user.id in _awaiting_payment_msg:
        _awaiting_payment_msg.discard(m.from_user.id)
        await save_feedback(bot, m.from_user.id, m.from_user.first_name, m.from_user.username, m.text, kind="payment")
        await m.answer(t(lang_of(m.from_user.language_code), "pay_thanks"))
        return
    if m.from_user.id in _awaiting_suggestion:
        _awaiting_suggestion.discard(m.from_user.id)
        await save_feedback(bot, m.from_user.id, m.from_user.first_name, m.from_user.username, m.text)
        await m.answer(t(lang_of(m.from_user.language_code), "suggest_thanks"))
        return
    lang = lang_of(m.from_user.language_code)
    await m.answer(t(lang, "help"), reply_markup=main_keyboard(lang))


# ───────────── channels & groups ─────────────

@router.my_chat_member()
async def on_my_chat_member(ev: ChatMemberUpdated, bot: Bot):
    chat = ev.chat
    if chat.type == ChatType.PRIVATE:
        if ev.new_chat_member.status == ChatMemberStatus.KICKED:
            await db.pool().execute("UPDATE users SET blocked=TRUE WHERE id=$1", chat.id)
        return
    status = ev.new_chat_member.status
    adder = ev.from_user
    if status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
        await db.pool().execute("UPDATE broadcast_chats SET active=FALSE WHERE chat_id=$1", chat.id)
        from .. import scheduler as _sch
        _sch.invalidate()
        return
    can_post = status == ChatMemberStatus.ADMINISTRATOR and (
        chat.type != ChatType.CHANNEL or getattr(ev.new_chat_member, "can_post_messages", False))
    if chat.type != ChatType.CHANNEL and status == ChatMemberStatus.MEMBER:
        can_post = True
    lang = lang_of(adder.language_code) if adder else "ar"
    if not can_post:
        if adder:
            try:
                await bot.send_message(adder.id, t(lang, "chat_need_admin"))
            except Exception:
                pass
        return
    if adder and chat.type != ChatType.CHANNEL:
        # added for the compatibility game (?startgroup=cg…): don't also subscribe the group to daily posts
        from .. import match
        if await match.recently_started_group(adder.id):
            return
    tz = None
    if adder:
        tz = await db.pool().fetchval("SELECT tz FROM daily_prefs WHERE user_id=$1", adder.id)
    tz = tz or settings.default_tz
    row = await db.pool().fetchrow(
        """INSERT INTO broadcast_chats(chat_id,title,kind,added_by,tz,lang,active)
           VALUES($1,$2,$3,$4,$5,$6,TRUE)
           ON CONFLICT(chat_id) DO UPDATE SET title=EXCLUDED.title, active=TRUE,
             added_by=coalesce(EXCLUDED.added_by, broadcast_chats.added_by)
           RETURNING *""", chat.id, chat.title, chat.type, adder.id if adder else None, tz, lang)
    await db.event(adder.id if adder else None, "chat_added")
    from .. import scheduler as _sch
    _sch.invalidate()
    try:
        await bot.send_message(chat.id, t(lang, "chat_added_post", time=row["send_time"]))
    except Exception as e:
        log.warning("cannot post in %s: %s", chat.id, e)
    if adder:
        try:
            await bot.send_message(adder.id, t(lang, "chat_added_dm", title=escape(chat.title or ""),
                                               time=row["send_time"], tz=row["tz"]))
        except Exception:
            pass
