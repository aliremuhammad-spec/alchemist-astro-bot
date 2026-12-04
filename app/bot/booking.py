"""«احجز قراءة شخصية معنا»: a private chat between a user and the bot owner, relayed by the bot.

The Mini App lists the owner's readings; a button opens the bot with ?start=book_<service>. From then on
whatever the user sends (text, voice, photos, files) is copied to the admins, and an admin's reply to
one of those copies is copied back to the user, so neither side needs the other's username. The admin
also gets a direct link to the user's profile, to continue privately outside the bot.

Only routing is stored (booking_chats, booking_msgs), never message contents. A chat closes when the
user taps "end" or after 72 hours of silence. The partner marketplace that once lived here is on the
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

log = logging.getLogger("booking")
router = Router(name="booking")
IDLE = timedelta(hours=72)
_open: dict[int, datetime] = {}          # user id -> last activity (mirrors booking_chats)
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
    t = _open.get(uid)
    if t and datetime.now(timezone.utc) - t > IDLE:
        _open.pop(uid, None)
        return False
    return t is not None


def _end_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text="✖️ إنهاء المحادثة" if lang == "ar" else "✖️ End chat", callback_data="bkend")]])


async def open_chat(m: Message, lang: str, arg: str) -> None:
    """/start book or book_<service>."""
    uid = m.from_user.id
    key = arg[5:] if arg.startswith("book_") else ""
    svc = SERVICES.get(key)
    topic = svc["title"] if svc else ("استفسار عام" if lang == "ar" else "General question")
    await db.pool().execute(
        """INSERT INTO booking_chats(user_id,topic) VALUES($1,$2)
           ON CONFLICT (user_id) DO UPDATE SET topic=EXCLUDED.topic, opened_at=now(), last_at=now()""", uid, topic)
    _open[uid] = datetime.now(timezone.utc)
    from . import handlers                     # leave any other "waiting for your text" mode
    for s in (handlers._awaiting_suggestion, handlers._awaiting_payment_msg, handlers._awaiting_paysupport):
        s.discard(uid)
    if lang == "ar":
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
    await m.answer(text, reply_markup=_end_kb(lang))
    u = m.from_user
    who = f"{escape(u.full_name)}" + (f" (@{escape(u.username)})" if u.username else "") + f" · <code>{uid}</code>"
    kb = [[InlineKeyboardButton(text="💬 راسله عالخاص", url=f"tg://user?id={uid}")]]
    if u.username:
        kb[0].append(InlineKeyboardButton(text=f"@{u.username}", url=f"https://t.me/{u.username}"))
    for a in settings.admin_ids:
        if a == uid:
            continue
        try:
            msg = await m.bot.send_message(a, f"🔔 <b>طلب قراءة شخصية</b>: {escape(topic)}\n👤 {who}\n"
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
    _open[uid] = datetime.now(timezone.utc)
    await db.pool().execute("UPDATE booking_chats SET last_at=now() WHERE user_id=$1", uid)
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
    if not sent:
        await m.answer("ما قدرنا نوصّل رسالتك هلأ، جرّب بعد شوي." if (m.from_user.language_code or "").startswith("ar")
                       else "We couldn't deliver your message right now; please try again shortly.")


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
        await bot.copy_message(uid, m.chat.id, m.message_id)
    except Exception as e:
        return await m.reply(f"⚠️ ما وصلت: {escape(str(e))[:200]}")
    _open[uid] = datetime.now(timezone.utc)       # the user can answer back
    await db.pool().execute(
        """INSERT INTO booking_chats(user_id,topic) VALUES($1,NULL)
           ON CONFLICT (user_id) DO UPDATE SET last_at=now()""", uid)
    await m.reply("✔️ وصلت", disable_notification=True)


@router.callback_query(F.data == "bkend")
async def cb_end(c: CallbackQuery):
    _open.pop(c.from_user.id, None)
    await db.pool().execute("DELETE FROM booking_chats WHERE user_id=$1", c.from_user.id)
    ar = (c.from_user.language_code or "ar").startswith("ar")
    await c.answer("انتهت المحادثة. فيك ترجع تفتحها بأي وقت من «احجز قراءة»." if ar else
                   "Chat ended. You can reopen it any time from «Book a reading».", show_alert=True)
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


@router.message(Command("end"), F.chat.type == ChatType.PRIVATE)
async def cmd_end(m: Message):
    if _is_open(m.from_user.id):
        _open.pop(m.from_user.id, None)
        await db.pool().execute("DELETE FROM booking_chats WHERE user_id=$1", m.from_user.id)
        await m.answer("انتهت المحادثة ✅")
