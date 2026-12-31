"""«احجز قراءة شخصية معنا»: a private chat between a user and the bot owner, relayed by the bot.

The Mini App lists the owner's readings; a button opens the bot with ?start=book_<service>. From then on
whatever the user sends (text, voice, photos, files) is copied to the admins, and an admin's reply to
one of those copies is copied back to the user, so neither side needs the other's username. The admin
also gets a direct link to the user's profile, to continue privately outside the bot.

Routing is stored in booking_chats/booking_msgs. Since 2026-12-21 the messages themselves are kept too
(booking_requests, booking_inbox: text or caption, plus Telegram's file id for media) so the owner can read
and answer them in the dashboard's «Bookings» tab and delete them there. A chat closes when the user taps
"end" or after 30 days of silence (it was 72 hours: people who answered later wrote to nobody, 31 Dec 2026);
a reply from the dashboard opens it again. The partner marketplace that once lived here is on the
`readings-marketplace` branch (docs/READINGS_MARKETPLACE.md)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .. import db
from ..config import settings
from .texts import t

log = logging.getLogger("booking")
router = Router(name="booking")
IDLE = timedelta(days=30)
QUIET = timedelta(hours=6)               # after this much silence the next message is acknowledged ("it arrived")
_open: dict[int, datetime] = {}          # user id -> last activity (mirrors booking_chats)
_acked: set[int] = set()                 # people told since the restart that their messages arrive
_last_header: dict[int, int] = {}        # admin id -> user whose header was shown last

# The owner's readings (Arabic only). Prices in US dollars, agreed and paid privately.
SERVICES = {
    "natal": {"title": "قراءة الخارطة الولادية", "price": 100,
              "desc": "قراءة شاملة لخارطتك: الشخصية، المسار، العلاقات، المال والمهنة، والدروس الكبيرة، بالغربي والفيدي."},
    "compat": {"title": "قراءة معمّقة للتوافق", "price": 50,
               "desc": "قراءة توافق بين خارطتين: الانجذاب، التواصل، نقاط القوة والاحتكاك، ومستقبل العلاقة."},
    "year": {"title": "توقعات مخصصة لسنة (عبورات + داشات)", "price": 100,
             "desc": "توقعات سنة كاملة لخارطتك: العبورات المهمة شهر بشهر وفترات الداشا الفيدية، مع أفضل الأوقات وأصعبها."},
}


def services() -> list[dict]:
    return [{"id": k, **v} for k, v in SERVICES.items()]


async def load_open() -> None:
    rows = await db.pool().fetch("SELECT user_id, last_at FROM booking_chats WHERE last_at > now() - $1::interval", IDLE)
    _open.clear()
    _open.update({r["user_id"]: r["last_at"] for r in rows})


def _is_open(uid: int) -> bool:
    last = _open.get(uid)
    if last and datetime.now(timezone.utc) - last > IDLE:
        _open.pop(uid, None)
        return False
    return last is not None


def _end_kb(lang: str, chart: str | None = None) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=t(lang, "bk_chart_btn", name=chart), callback_data="bkchart", style="success")]] if chart else []
    return InlineKeyboardMarkup(inline_keyboard=rows + [[InlineKeyboardButton(text=t(lang, "bk_end"), callback_data="bkend")]])


async def _main_chart(uid: int):
    return await db.pool().fetchrow(
        "SELECT name, birth_date, birth_time, city, country, tz FROM profiles WHERE user_id=$1 AND is_main", uid)


async def _lang_of(uid: int, code: str | None) -> str:
    from .handlers import lang_of
    return await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) or lang_of(code)


async def open_chat(m: Message, lang: str, arg: str) -> None:
    """/start book or book_<service>."""
    uid = m.from_user.id
    key = arg[5:] if arg.startswith("book_") else ""
    svc = SERVICES.get(key)
    pay = key == "premium"                     # "pay another way" for Premium: same inbox, its own topic and text
    topic = t(lang, "bk_premium") if pay else svc["title"] if svc else t(lang, "bk_general")
    await db.pool().execute(
        """INSERT INTO booking_chats(user_id,topic) VALUES($1,$2)
           ON CONFLICT (user_id) DO UPDATE SET topic=EXCLUDED.topic, opened_at=now(), last_at=now()""", uid, topic)
    _open[uid] = datetime.now(timezone.utc)
    try:
        await _request_seen(uid, topic)
        await store(uid, "in", "request", topic)
    except Exception:
        log.exception("booking request not stored")
    from . import handlers                     # leave any other "waiting for your text" mode
    for s in (handlers._awaiting_suggestion, handlers._awaiting_payment_msg, handlers._awaiting_paysupport):
        s.discard(uid)
    if pay:
        from .. import sales
        await sales.track(uid, "pay_direct")
        text = t(lang, "bk_premium_text")
    elif lang == "ar":
        text = (f"💬 <b>صرت بمحادثة مع الخيميائي</b> بخصوص: {escape(topic)}"
                + (f" ({svc['price']}$)" if svc else "") +
                "\n\nاكتب هون شو بدك: سؤالك، وتاريخ ووقت ومكان ولادتك إذا بتحب، أو أي استفسار. فيك تبعت نص أو فويس أو صور، "
                "وكل شي رح يوصل مباشرة. رح نرد عليك هون أو نتواصل معك عالخاص لنتفق على التفاصيل والدفع.\n\n"
                "<i>القراءات محتوى رمزي ترفيهي، وما في إثبات علمي على قطعية المعلومات الواردة فيها.</i>")
    else:
        text = (f"💬 <b>You're now chatting with The Alchemist</b> about: {escape(topic)}"
                + (f" (${svc['price']})" if svc else "") +
                "\n\nWrite what you'd like (readings are in Arabic): your question, and your birth date, time and place if "
                "you wish. Text, voice notes and photos all reach us directly. We'll reply here or contact you privately "
                "to agree on details and payment.\n\n<i>Readings are symbolic entertainment content with no scientific proof.</i>")
    chart = None if pay else await _main_chart(uid)
    await m.answer(text, reply_markup=_end_kb(lang, chart["name"] if chart else None))
    u = m.from_user
    who = f"{escape(u.full_name)}" + (f" (@{escape(u.username)})" if u.username else "") + f" · <code>{uid}</code>"
    kb = [[InlineKeyboardButton(text="💬 راسله عالخاص", url=f"tg://user?id={uid}")]]
    if u.username:
        kb[0].append(InlineKeyboardButton(text=f"@{u.username}", url=f"https://t.me/{u.username}"))
    for a in settings.admin_ids:
        if a == uid:
            continue
        try:
            head = "💳 <b>طلب دفع المميز بطريقة تانية</b>" if pay else f"🔔 <b>طلب قراءة شخصية</b>: {escape(topic)}"
            msg = await m.bot.send_message(a, f"{head}\n👤 {who}\n"
                                              "رد على أي رسالة منه (Reply) وبوصله ردّك من البوت.",
                                           reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
            await _map(a, msg.message_id, uid)
            _last_header[a] = uid
        except Exception as e:
            log.info("booking notice to %s failed: %s", a, e)


async def _map(admin_chat: int, admin_msg: int, uid: int) -> None:
    await db.pool().execute("INSERT INTO booking_msgs(admin_chat,admin_msg,user_id) VALUES($1,$2,$3) ON CONFLICT DO NOTHING",
                            admin_chat, admin_msg, uid)


def _user_filter(m: Message) -> bool:
    return (m.chat.type == ChatType.PRIVATE and m.from_user is not None and m.from_user.id not in settings.admin_ids
            and not (m.text and m.text.startswith("/")) and _is_open(m.from_user.id))


@router.message(_user_filter)
async def from_user(m: Message, bot: Bot):
    uid = m.from_user.id
    before = _open.get(uid)
    _open[uid] = datetime.now(timezone.utc)
    await db.pool().execute("UPDATE booking_chats SET last_at=now() WHERE user_id=$1", uid)
    lang = await _lang_of(uid, m.from_user.language_code)
    if not await _relay(m, bot, uid):
        return await m.answer(t(lang, "bk_failed"))
    # say once that it arrived, and again after a long silence, when nobody remembers the chat is still open
    if uid not in _acked or not before or _open[uid] - before > QUIET:
        _acked.add(uid)
        await m.answer(t(lang, "bk_got"), reply_markup=_end_kb(lang))


async def _relay(m: Message, bot: Bot, uid: int) -> bool:
    """Store the message and copy it to the admins. False = it reached nobody."""
    stored = False
    try:
        await _request_seen(uid, None)
        stored = await store_message(uid, "in", m) is not None
    except Exception:
        log.exception("booking message not stored")
    if not await tg_copy_on():
        await _nudge_admins(bot, m.from_user, stored)
        if stored:
            return True
    sent = 0
    for a in settings.admin_ids:
        try:
            if _last_header.get(a) != uid:          # say who is talking when the speaker changes
                h = await bot.send_message(a, f"💬 من {escape(m.from_user.full_name)} · <code>{uid}</code>")
                await _map(a, h.message_id, uid)
                _last_header[a] = uid
            c = await bot.copy_message(a, m.chat.id, m.message_id)
            await _map(a, c.message_id, uid)
            sent += 1
        except Exception as e:
            log.info("relay to admin %s failed: %s", a, e)
    return bool(sent or stored)


@router.callback_query(F.data == "bkchart")
async def cb_chart(c: CallbackQuery, bot: Bot):
    """One tap sends the birth details of their own chart, so nobody types them again. Only when they tap."""
    uid = c.from_user.id
    lang, p = await _lang_of(uid, c.from_user.language_code), await _main_chart(uid)
    if not p or not _is_open(uid):
        return await c.answer(t(lang, "bk_closed"), show_alert=True)
    when = p["birth_time"].strftime("%H:%M") if p["birth_time"] else "وقت الولادة غير معروف"
    body = f"📎 خارطة {p['name']}: {p['birth_date']:%Y-%m-%d} · {when} · {p['city'] or ''} {p['country'] or ''} ({p['tz']})"
    await store(uid, "in", "text", body)
    await _request_seen(uid, None)
    if await tg_copy_on():
        for a in settings.admin_ids:
            try:
                msg = await bot.send_message(a, f"👤 {escape(c.from_user.full_name)} · <code>{uid}</code>\n{escape(body)}")
                await _map(a, msg.message_id, uid)
                _last_header[a] = uid
            except Exception as e:
                log.info("booking chart to %s failed: %s", a, e)
    else:
        await _nudge_admins(bot, c.from_user, True)
    await c.answer()
    try:
        await c.message.edit_reply_markup(reply_markup=_end_kb(lang))
    except Exception:
        pass
    await c.message.answer(t(lang, "bk_chart_ok", name=escape(p["name"])))


def _admin_reply_filter(m: Message) -> bool:
    return (m.chat.type == ChatType.PRIVATE and m.from_user is not None and m.from_user.id in settings.admin_ids
            and m.reply_to_message is not None and not (m.text and m.text.startswith("/")))


@router.message(_admin_reply_filter)
async def from_admin(m: Message, bot: Bot):
    uid = await db.pool().fetchval("SELECT user_id FROM booking_msgs WHERE admin_chat=$1 AND admin_msg=$2",
                                   m.chat.id, m.reply_to_message.message_id)
    if not uid:
        from aiogram.dispatcher.event.bases import SkipHandler
        raise SkipHandler()                       # an ordinary reply (e.g. /broadcast): not ours
    try:
        sent = await bot.copy_message(uid, m.chat.id, m.message_id)
    except Exception as e:
        return await m.reply(f"⚠️ ما وصلت: {escape(str(e))[:200]}")
    try:
        await store_message(uid, "out", m, src=(uid, getattr(sent, "message_id", None)))
        await _request_seen(uid, None, seen=True)
    except Exception:
        log.exception("booking reply not stored")
    _open[uid] = datetime.now(timezone.utc)       # the user can answer back
    await db.pool().execute(
        """INSERT INTO booking_chats(user_id,topic) VALUES($1,NULL)
           ON CONFLICT (user_id) DO UPDATE SET last_at=now()""", uid)
    await m.reply("✔️ وصلت", disable_notification=True)


@router.callback_query(F.data == "bkend")
async def cb_end(c: CallbackQuery):
    _open.pop(c.from_user.id, None)
    await db.pool().execute("DELETE FROM booking_chats WHERE user_id=$1", c.from_user.id)
    _acked.discard(c.from_user.id)
    await c.answer(t(await _lang_of(c.from_user.id, c.from_user.language_code), "bk_ended"), show_alert=True)
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


@router.message(Command("end"), F.chat.type == ChatType.PRIVATE)
async def cmd_end(m: Message):
    if _is_open(m.from_user.id):
        _open.pop(m.from_user.id, None)
        await db.pool().execute("DELETE FROM booking_chats WHERE user_id=$1", m.from_user.id)
        _acked.discard(m.from_user.id)
        await m.answer(t(await _lang_of(m.from_user.id, m.from_user.language_code), "bk_ended"))


# ───────────── the dashboard's «Bookings» tab ─────────────

_MEDIA = ("photo", "voice", "video", "document", "audio", "video_note", "animation", "sticker")
_nudged: dict[int, float] = {}                   # user id -> when admins were last told "new message" (copy off)
NUDGE_EVERY = 30 * 60
_tg_copy: bool | None = None


async def tg_copy_on() -> bool:
    """Whether each booking message is also copied to the admins' Telegram (on unless switched off)."""
    global _tg_copy
    if _tg_copy is None:
        _tg_copy = (await db.kv_get("booking_tg_copy", "on")) != "off"
    return _tg_copy


async def set_tg_copy(on: bool) -> None:
    global _tg_copy
    await db.kv_set("booking_tg_copy", "on" if on else "off")
    _tg_copy = on


def describe(m) -> tuple[str, str | None, str | None, str | None]:
    """(kind, text, file_id, file_name) of a Telegram message."""
    body = getattr(m, "text", None) or getattr(m, "caption", None)
    for kind in _MEDIA:
        v = getattr(m, kind, None)
        if v:
            if kind == "photo":
                v = v[-1]                         # the largest size
            if kind == "animation":
                kind = "video"
            return kind, body, getattr(v, "file_id", None), getattr(v, "file_name", None)
    if getattr(m, "text", None):
        return "text", body, None, None
    return "other", body, None, None


async def store(uid: int, direction: str, kind: str, body: str | None, file_id: str | None = None,
                file_name: str | None = None, src: tuple[int, int | None] | None = None,
                at: datetime | None = None) -> int | None:
    src_chat, src_msg = src if src else (None, None)
    return await db.pool().fetchval(
        """INSERT INTO booking_inbox(user_id, dir, kind, body, file_id, file_name, src_chat, src_msg, created_at)
           VALUES($1,$2,$3,$4,$5,$6,$7,$8,coalesce($9, now()))
           ON CONFLICT (src_chat, src_msg) WHERE src_msg IS NOT NULL DO NOTHING RETURNING id""",
        uid, direction, kind, (body or None) and body[:4000], file_id, (file_name or None) and file_name[:200],
        src_chat, src_msg, at)


async def store_message(uid: int, direction: str, m, src: tuple[int, int | None] | None = None,
                        at: datetime | None = None) -> int | None:
    kind, body, file_id, name = describe(m)
    return await store(uid, direction, kind, body, file_id, name, src or (m.chat.id, m.message_id), at)


async def _request_seen(uid: int, topic: str | None, seen: bool = False) -> None:
    """Keep the person's row in the Bookings tab: a new topic replaces the old, last_at moves on."""
    await db.pool().execute(
        """INSERT INTO booking_requests(user_id, topic, seen_at) VALUES($1,$2,CASE WHEN $3 THEN now() END)
           ON CONFLICT (user_id) DO UPDATE SET topic=coalesce(EXCLUDED.topic, booking_requests.topic),
             last_at=now(), seen_at=CASE WHEN $3 THEN now() ELSE booking_requests.seen_at END""", uid, topic, seen)


async def _nudge_admins(bot: Bot, u, stored: bool) -> None:
    """Copies to Telegram are off: at most one short "new message in the dashboard" every half hour."""
    import time
    now = time.time()
    if stored and now - _nudged.get(u.id, 0) < NUDGE_EVERY:
        return
    _nudged[u.id] = now
    for a in settings.admin_ids:
        try:
            await bot.send_message(a, f"📥 رسالة جديدة من {escape(u.full_name)} بتبويب «الحجوزات» بالداشبورد.",
                                   disable_notification=False)
        except Exception as e:
            log.info("booking nudge to %s failed: %s", a, e)


async def reply_from_dashboard(bot: Bot, uid: int, text: str) -> int | None:
    """Send the owner's answer to the user (as the bot) and reopen the chat so they can write back."""
    lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) or "ar"
    sent = await bot.send_message(uid, escape(text), reply_markup=_end_kb(lang), disable_web_page_preview=True)
    _open[uid] = datetime.now(timezone.utc)
    await db.pool().execute(
        """INSERT INTO booking_chats(user_id,topic) VALUES($1,NULL)
           ON CONFLICT (user_id) DO UPDATE SET last_at=now()""", uid)
    await _request_seen(uid, None, seen=True)
    return await store(uid, "out", "text", text, src=(uid, getattr(sent, "message_id", None)))


# Older requests: until 2026-12-21 only the copies in the admin's own chat existed. A forward of each copy
# back into that same chat returns its content; the forward is deleted at once. Headers are skipped.
_HEADER = ("💬 من ", "🔔 ")
import_state: dict[int, dict] = {}               # admin id -> progress of a running import


async def import_old(bot: Bot, admin_id: int) -> dict:
    import asyncio
    since = await db.kv_get("booking_inbox_since", "")
    done_key = f"booking_import_done:{admin_id}"          # highest copy already looked at (headers included)
    done_upto = int(await db.kv_get(done_key, "0") or 0)
    rows = await db.pool().fetch(
        """SELECT m.admin_msg, m.user_id, m.created_at FROM booking_msgs m JOIN users u ON u.id=m.user_id
           WHERE m.admin_chat=$1 AND ($2 = '' OR m.created_at < $2::timestamptz) AND m.admin_msg > $3
             AND NOT EXISTS (SELECT 1 FROM booking_inbox b WHERE b.src_chat=$1 AND b.src_msg=m.admin_msg)
           ORDER BY m.admin_msg""", admin_id, since, done_upto)
    st = import_state[admin_id] = {"total": len(rows), "done": 0, "added": 0, "missing": 0, "running": True}
    try:
        for r in rows:
            try:
                f = await bot.forward_message(admin_id, admin_id, r["admin_msg"], disable_notification=True)
            except Exception:
                st["missing"] += 1                # deleted from the chat, or too old to reach
                f = None
            if f is not None:
                try:
                    await bot.delete_message(admin_id, f.message_id)
                except Exception:
                    pass
                kind, body, file_id, name = describe(f)
                origin = getattr(f, "forward_origin", None)
                at = getattr(origin, "date", None) or r["created_at"]
                if body and body.startswith("🔔 "):
                    topic = body.split("\n", 1)[0].split(":", 1)[-1].strip() or None
                    await store(r["user_id"], "in", "request", topic, src=(admin_id, r["admin_msg"]), at=at)
                    if topic:
                        await db.pool().execute(
                            "UPDATE booking_requests SET topic=coalesce(topic,$2) WHERE user_id=$1", r["user_id"], topic)
                    st["added"] += 1
                elif not (kind == "text" and body and body.startswith(_HEADER)):
                    if await store(r["user_id"], "in", kind, body, file_id, name, (admin_id, r["admin_msg"]), at):
                        st["added"] += 1
            st["done"] += 1
            done_upto = r["admin_msg"]
            if st["done"] % 20 == 0:
                await db.kv_set(done_key, str(done_upto))
            await asyncio.sleep(1.1)              # Telegram: about one message a second in one chat
    finally:
        st["running"] = False
        try:
            await db.kv_set(done_key, str(done_upto))
        except Exception:
            log.exception("booking import progress not saved")
    return st
