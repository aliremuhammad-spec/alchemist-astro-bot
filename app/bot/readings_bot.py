"""Bot side of paid readings: payment, the astrologer's delivery in chat, the archive, the admin's review
and approvals, ratings, and admin commands. See app/readings.py."""
from __future__ import annotations

import logging
from html import escape

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, Message,
                           WebAppInfo)

from .. import db, readings, tg
from ..config import settings

log = logging.getLogger("readings.bot")
router = Router(name="readings")
_capturing: dict[int, int] = {}        # reader's Telegram id -> order id being delivered (in memory)


def _admin(uid: int) -> bool:
    return uid in settings.admin_ids


def _app(path: str) -> WebAppInfo:
    return WebAppInfo(url=f"{settings.public_url}/{path}")


async def _lang(uid: int) -> str:
    return "en" if await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) == "en" else "ar"


async def _archive(bot: Bot, text: str) -> None:
    for a in settings.admin_ids:
        await tg.send(bot, a, text)


# ───────────── invoice / payment ─────────────

async def invoice_link(bot: Bot, o: dict, lang: str) -> str:
    svc = o["service"] if isinstance(o["service"], dict) else __import__("json").loads(o["service"])
    return await bot.create_invoice_link(
        title=svc["title"][:32], description=(svc.get("description") or svc["title"])[:255],
        payload=f"rd:{o['id']}:{o['user_id']}", currency="XTR",
        prices=[LabeledPrice(label=svc["title"][:32], amount=o["stars"])])


async def on_paid(bot: Bot, m: Message) -> bool:
    """Called from the main successful_payment handler for rd: payloads."""
    sp = m.successful_payment
    _, oid, _ = sp.invoice_payload.split(":")
    o = await readings.mark_paid(int(oid), m.from_user.id, sp)
    if not o:
        return True
    lang = o["lang"]
    r = await readings.by_id(o["reader_id"])
    card = readings._jl(r["card"]) or {}
    svc = readings._jl(o["service"])
    hours = card.get("response_hours", 72)
    await m.answer((f"✅ تم الحجز: <b>{escape(svc['title'])}</b> مع {escape(card.get('name', ''))}.\n"
                    f"رح توصلك القراءة هون خلال {hours} ساعة كحد أقصى، وإذا ما وصلت بترجعلك النجوم تلقائياً."
                    if lang == "ar" else
                    f"✅ Booked: <b>{escape(svc['title'])}</b> with {escape(card.get('name', ''))}.\n"
                    f"Your reading will arrive here within {hours} hours; if it doesn't, your Stars are refunded automatically."))
    p = readings._jl(o["profile"])
    info = (f"📥 <b>طلب قراءة جديد #{o['id']}</b>\n{escape(svc['title'])} · {o['stars']}⭐\n"
            f"👤 {escape(m.from_user.first_name or '')} · لغة: {o['lang']}\n"
            f"🗺 {escape(p['name'])}: {p['birth_date']} {p.get('birth_time') or '(الساعة غير معروفة)'} · "
            f"{escape(p.get('city') or '')}، {p.get('country') or ''}\n"
            f"❓ {escape(o['question'] or '—')}\n⏳ آخر موعد للتسليم: {o['due_at']:%Y-%m-%d %H:%M} UTC")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗺 افتح الخارطة", web_app=_app(f"#reader-order={o['id']}"))],
        [InlineKeyboardButton(text="✍️ ابدأ التسليم", callback_data=f"rdcap:{o['id']}")]])
    await tg.send(bot, r["user_id"], info, kb)
    await _archive(bot, "🗄 " + info)
    return True


# ───────────── delivery by the astrologer ─────────────

@router.callback_query(F.data.startswith("rdcap:"))
async def cb_capture(c: CallbackQuery):
    oid = int(c.data[6:])
    o = await readings.order(oid)
    r = await readings.by_user(c.from_user.id)
    if not o or not r or o["reader_id"] != r["id"] or o["status"] != "paid":
        return await c.answer("هالطلب مو متاح للتسليم", show_alert=True)
    _capturing[c.from_user.id] = oid
    n = len(await readings.parts(oid))
    await c.answer()
    await c.message.answer(
        f"✍️ وضع التسليم للطلب #{oid}. ابعتلي القراءة هون: نصوص، فويسات، ملفات PDF أو صور، بالترتيب اللي بدك ياه.\n"
        f"كل شي بتبعته بينحفظ ({n} جزء لهلأ). لما تخلص كبس «✅ سلّم».",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ سلّم", callback_data=f"rddone:{oid}")],
            [InlineKeyboardButton(text="🗑 امسح الأجزاء وابدأ من جديد", callback_data=f"rdclear:{oid}")],
            [InlineKeyboardButton(text="⏸ وقّف وضع التسليم", callback_data="rdstop")]]))


def _capturing_filter(m: Message) -> bool:
    return m.chat.type == ChatType.PRIVATE and m.from_user and m.from_user.id in _capturing and not (
        m.text and m.text.startswith("/"))


@router.message(_capturing_filter)
async def capture_part(m: Message, bot: Bot):
    oid = _capturing[m.from_user.id]
    kind, text, file_id = "text", m.html_text if m.text else (m.caption or None), None
    for k in ("voice", "audio", "document", "video", "video_note"):
        obj = getattr(m, k)
        if obj:
            kind, file_id = k, obj.file_id
            break
    if m.photo:
        kind, file_id = "photo", m.photo[-1].file_id
    if kind == "text" and not m.text:
        return await m.answer("هالنوع ما بينحفظ. ابعت نص أو فويس أو ملف أو صورة.")
    n = await readings.add_part(oid, kind, text, file_id, m.chat.id, m.message_id)
    for a in settings.admin_ids:          # the archive: every part, as it is written
        if a == m.from_user.id:
            continue
        try:
            await bot.copy_message(a, m.chat.id, m.message_id)
        except Exception:
            pass
    await m.reply(f"✔️ انحفظ ({n})", disable_notification=True)


@router.callback_query(F.data == "rdstop")
async def cb_stop(c: CallbackQuery):
    _capturing.pop(c.from_user.id, None)
    await c.answer("وقفنا وضع التسليم. الأجزاء محفوظة.", show_alert=True)


@router.callback_query(F.data.startswith("rdclear:"))
async def cb_clear(c: CallbackQuery):
    oid = int(c.data[8:])
    r = await readings.by_user(c.from_user.id)
    o = await readings.order(oid)
    if not o or not r or o["reader_id"] != r["id"] or o["status"] != "paid":
        return await c.answer()
    await db.pool().execute("DELETE FROM reading_parts WHERE order_id=$1", oid)
    await c.answer("انمسحت الأجزاء. ابعت القراءة من جديد.", show_alert=True)


@router.callback_query(F.data.startswith("rddone:"))
async def cb_done(c: CallbackQuery, bot: Bot):
    oid = int(c.data[7:])
    r = await readings.by_user(c.from_user.id)
    o = await readings.order(oid)
    if not o or not r or o["reader_id"] != r["id"] or o["status"] != "paid":
        return await c.answer("هالطلب مو متاح", show_alert=True)
    ps = await readings.parts(oid)
    if not ps:
        return await c.answer("لسا ما بعتت شي", show_alert=True)
    _capturing.pop(c.from_user.id, None)
    await c.answer()
    if await readings.needs_review(o):
        await readings.set_status(oid, "review", ("paid",))
        await c.message.answer("📨 القراءة راحت للمراجعة عند الإدارة، وبتوصل للمستخدم بعد الموافقة.")
        for a in settings.admin_ids:
            await tg.send(bot, a, f"🔎 مراجعة قراءة #{oid} من {escape((readings._jl(r['card']) or {}).get('name', ''))} "
                                  f"({len(ps)} جزء، النسخ فوق بالأرشيف).",
                          InlineKeyboardMarkup(inline_keyboard=[[
                              InlineKeyboardButton(text="✅ وافق وسلّم", callback_data=f"rdok:{oid}"),
                              InlineKeyboardButton(text="↩️ رجّعها للتعديل", callback_data=f"rdback:{oid}")]]))
        return
    await deliver(bot, oid)
    await c.message.answer("✅ انسلّمت القراءة للمستخدم. شكراً!")


async def deliver(bot: Bot, oid: int) -> None:
    o = await readings.order(oid)
    if not await readings.set_status(oid, "delivered", ("paid", "review")):
        return
    r = await readings.by_id(o["reader_id"])
    if o["status"] == "review":
        await db.pool().execute("UPDATE readers SET review_left=GREATEST(review_left-1,0) WHERE id=$1", r["id"])
    lang, uid = o["lang"], o["user_id"]
    card, svc = readings._jl(r["card"]) or {}, readings._jl(o["service"])
    await tg.send(bot, uid, (f"📜 <b>قراءتك وصلت</b>: {escape(svc['title'])} من {escape(card.get('name', ''))}" if lang == "ar"
                             else f"📜 <b>Your reading is here</b>: {escape(svc['title'])} by {escape(card.get('name', ''))}"))
    for p in await readings.parts(oid):
        try:
            await bot.copy_message(uid, p["src_chat"], p["src_msg"])
        except Exception:     # the astrologer deleted the original: resend from what we stored
            try:
                if p["kind"] == "text":
                    await bot.send_message(uid, p["text"])
                else:
                    await getattr(bot, f"send_{p['kind']}")(uid, p["file_id"], caption=p["text"])
            except Exception as e:
                log.warning("reading part %s to %s failed: %s", p["id"], uid, e)
    ask = ("قيّم القراءة 🌟 (تقييمك بيساعد غيرك يختار)\n<i>القراءات محتوى رمزي ترفيهي، والقراءات اللي بيقدمها الشركاء بتعبّر عنهم.</i>"
           if lang == "ar" else
           "Rate your reading 🌟 (it helps others choose)\n<i>Readings are symbolic entertainment content; partners' readings reflect their own views.</i>")
    await tg.send(bot, uid, ask, InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⭐" * n, callback_data=f"rdrate:{oid}:{n}") for n in (1, 2, 3, 4, 5)]]))
    await tg.send(bot, r["user_id"], f"✅ القراءة #{oid} انسلّمت للمستخدم.")


@router.callback_query(F.data.startswith("rdok:"))
async def cb_review_ok(c: CallbackQuery, bot: Bot):
    if not _admin(c.from_user.id):
        return await c.answer()
    await deliver(bot, int(c.data[5:]))
    await c.answer("انسلّمت ✅", show_alert=True)


@router.callback_query(F.data.startswith("rdback:"))
async def cb_review_back(c: CallbackQuery, bot: Bot):
    if not _admin(c.from_user.id):
        return await c.answer()
    oid = int(c.data[7:])
    if not await readings.set_status(oid, "paid", ("review",)):
        return await c.answer("حالتها تغيّرت", show_alert=True)
    await db.pool().execute("DELETE FROM reading_parts WHERE order_id=$1", oid)
    o = await readings.order(oid)
    r = await readings.by_id(o["reader_id"])
    await tg.send(bot, r["user_id"], f"↩️ الإدارة رجّعت القراءة #{oid} للتعديل. راح يوصلك توضيح، وبعدها ابعت النسخة "
                                     "المعدّلة كاملة من جديد.",
                  InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✍️ ابدأ التسليم",
                                                                               callback_data=f"rdcap:{oid}")]]))
    await c.answer("رجّعناها. احكي مع الشريك عن شو بدها تعديل.", show_alert=True)


@router.callback_query(F.data.startswith("rdrate:"))
async def cb_rate(c: CallbackQuery):
    _, oid, n = c.data.split(":")
    r = await db.pool().execute("UPDATE reading_orders SET rating=$3 WHERE id=$1 AND user_id=$2 AND status='delivered'",
                                int(oid), c.from_user.id, max(1, min(5, int(n))))
    await c.answer("شكراً 🙏" if r.endswith(" 1") else "", show_alert=False)
    if r.endswith(" 1"):
        try:
            await c.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass


# ───────────── drafts: approve / reject ─────────────

async def notify_draft(bot: Bot, reader_id: int) -> None:
    r = await readings.by_id(reader_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ وافق وانشر", callback_data=f"rdapp:{reader_id}"),
        InlineKeyboardButton(text="❌ ارفض", callback_data=f"rdrej:{reader_id}")]])
    for a in settings.admin_ids:
        await tg.send(bot, a, readings.diff_text(r)[:3900], kb)


@router.callback_query(F.data.startswith("rdapp:"))
async def cb_approve(c: CallbackQuery, bot: Bot):
    if not _admin(c.from_user.id):
        return await c.answer()
    rid = int(c.data[6:])
    ok = await readings.approve(rid)
    await c.answer("انتشرت ✅" if ok else "ما في تعديل معلّق", show_alert=True)
    if ok:
        r = await readings.by_id(rid)
        await tg.send(bot, r["user_id"], "✅ الإدارة وافقت على تعديلات بطاقتك وخدماتك، وصارت ظاهرة للمستخدمين.")


@router.callback_query(F.data.startswith("rdrej:"))
async def cb_reject(c: CallbackQuery, bot: Bot):
    if not _admin(c.from_user.id):
        return await c.answer()
    rid = int(c.data[6:])
    if await readings.reject(rid):
        r = await readings.by_id(rid)
        await tg.send(bot, r["user_id"], "❌ الإدارة ما وافقت على التعديلات الأخيرة. راح يوصلك توضيح، وفيك تعدّل "
                                         "وتبعتها من جديد من «لوحة الشريك».")
    await c.answer("انرفضت", show_alert=True)


# ───────────── admin commands ─────────────

HELP = ("أوامر الشركاء:\n"
        "<code>/reader_add 123456789 [نسبة%]</code> ← إضافة شريك برقم حسابه\n"
        "<code>/readers</code> ← القائمة والمستحقات\n"
        "<code>/reader 5 max 10</code> ← أقصى عدد طلبات مفتوحة\n"
        "<code>/reader 5 commission 20</code> ← نسبة الخيميائي\n"
        "<code>/reader 5 review 3</code> ← كم قراءة جاية بتمر عالمراجعة\n"
        "<code>/reader 5 pause|activate|hide</code>\n"
        "<code>/payout 5</code> ← تعليم المستحقات كمدفوعة\n"
        "<code>/setrate 77</code> ← كم نجمة لكل دولار")


@router.message(Command("reader_add"), F.chat.type == ChatType.PRIVATE)
async def cmd_reader_add(m: Message, command: CommandObject, bot: Bot):
    if not _admin(m.from_user.id):
        return
    args = (command.args or "").split()
    if not args or not args[0].isdigit():
        return await m.answer(HELP)
    uid = int(args[0])
    pct = int(args[1].rstrip("%")) if len(args) > 1 and args[1].rstrip("%").isdigit() else readings.COMMISSION
    r = await readings.ensure(uid, commission=max(0, min(90, pct)))
    ok = await tg.send(bot, uid, "🔮 أهلاً فيك شريك بالخيميائي! افتح «لوحة الشريك» من التطبيق، وافق على اتفاقية الشراكة، "
                                 "وعبّي بطاقتك وخدماتك. التعديلات بتنتشر بعد موافقة الإدارة.",
                       InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔮 لوحة الشريك",
                                                                                   web_app=_app("#reader"))]]))
    await m.answer(f"✅ الشريك #{r['id']} (نسبة {r['commission_pct']}%). "
                   + ("وصلته رسالة." if ok else "ما قدرت راسله: لازم يفتح البوت ويكبس Start أول."))


@router.message(Command("readers"), F.chat.type == ChatType.PRIVATE)
async def cmd_readers(m: Message):
    if not _admin(m.from_user.id):
        return
    rows = await db.pool().fetch("SELECT * FROM readers ORDER BY id")
    if not rows:
        return await m.answer("ما في شركاء لسا.\n\n" + HELP)
    lines = []
    for r in rows:
        card = readings._jl(r["card"]) or {}
        led = await readings.ledger(r["id"])
        lines.append(f"#{r['id']} <b>{escape(card.get('name') or '—')}</b> · {r['status']}"
                     f"{' · 🏠' if r['is_house'] else ''} · {','.join(card.get('languages', []))}\n"
                     f"   مفتوحة {await readings.open_count(r['id'])}/{r['max_open']} · نسبة {r['commission_pct']}% · "
                     f"مراجعة {r['review_left']} · مستحق {led['due']}⭐ · معلّق {led['held']}⭐"
                     f"{' · ✏️ تعديل معلّق' if r['draft_status'] == 'pending' else ''}")
    await m.answer("\n".join(lines) + "\n\n" + HELP)


@router.message(Command("reader"), F.chat.type == ChatType.PRIVATE)
async def cmd_reader(m: Message, command: CommandObject):
    if not _admin(m.from_user.id):
        return
    a = (command.args or "").split()
    if len(a) < 2 or not a[0].isdigit():
        return await m.answer(HELP)
    rid, what = int(a[0]), a[1]
    p = db.pool()
    if what in ("pause", "activate", "hide"):
        st = {"pause": "paused", "activate": "active", "hide": "hidden"}[what]
        await p.execute("UPDATE readers SET status=$2 WHERE id=$1", rid, st)
    elif what in ("max", "commission", "review") and len(a) > 2 and a[2].isdigit():
        col = {"max": "max_open", "commission": "commission_pct", "review": "review_left"}[what]
        await p.execute(f"UPDATE readers SET {col}=$2 WHERE id=$1", rid, max(0, min(100, int(a[2]))))
    else:
        return await m.answer(HELP)
    await m.answer("✅ تم")


@router.message(Command("payout"), F.chat.type == ChatType.PRIVATE)
async def cmd_payout(m: Message, command: CommandObject, bot: Bot):
    if not _admin(m.from_user.id):
        return
    a = (command.args or "").strip()
    if not a.isdigit():
        return await m.answer(HELP)
    led = await readings.ledger(int(a))
    n = await readings.mark_payout(int(a))
    await m.answer(f"✅ تعلّمت {n} قراءة كمدفوعة ({led['due']}⭐ صافي، حوالي {led['due'] * led['usd_per_star']:.0f}$).")
    r = await readings.by_id(int(a))
    if n:
        await tg.send(bot, r["user_id"], f"💸 انصرفت مستحقاتك: {led['due']}⭐ صافي عن {n} قراءة. التفاصيل بـ«لوحة الشريك».")


@router.message(Command("setrate"), F.chat.type == ChatType.PRIVATE)
async def cmd_setrate(m: Message, command: CommandObject):
    if not _admin(m.from_user.id):
        return
    v = (command.args or "").strip()
    if not v.isdigit() or not 10 <= int(v) <= 500:
        return await m.answer(f"الحالي: {await readings.rate()} نجمة لكل دولار.\nالاستخدام: <code>/setrate 77</code>")
    await db.kv_set("stars_per_usd", v)
    await m.answer(f"✅ صار كل 1$ = {v} نجمة (100$ = {readings.to_stars(100, int(v))}⭐)")


# ───────────── overdue orders: automatic refund ─────────────

async def refund_overdue(bot: Bot) -> None:
    for o in await readings.overdue():
        try:
            await bot.refund_star_payment(user_id=o["user_id"], telegram_payment_charge_id=o["charge_id"])
        except Exception as e:
            log.warning("auto refund %s failed: %s", o["id"], e)
            continue
        await db.pool().execute("UPDATE reading_orders SET status='refunded' WHERE id=$1", o["id"])
        await db.pool().execute("UPDATE payments SET refunded=TRUE WHERE charge_id=$1", o["charge_id"])
        lang = o["lang"]
        await tg.send(bot, o["user_id"], ("😔 القراءة ما وصلت بالوقت المحدد، فرجّعنالك النجوم كاملة. فيك تحجز من جديد بأي وقت."
                                          if lang == "ar" else
                                          "😔 Your reading wasn't delivered in time, so your Stars were refunded in full."))
        r = await readings.by_id(o["reader_id"])
        _capturing.pop(r["user_id"], None)
        await tg.send(bot, r["user_id"], f"⌛ الطلب #{o['id']} تجاوز المهلة وانرجعت النجوم للمستخدم تلقائياً.")
        await _archive(bot, f"⌛ استرداد تلقائي للطلب #{o['id']} (تأخر التسليم).")
