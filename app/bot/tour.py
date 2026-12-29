"""The first-run tour: what a brand-new user sees the first time they press Start.

Ad visitors decide in seconds whether to stay, so the first message asks for their sign and the next one
answers with today's horoscope for it, before anything else. Then one message on the chart, one on the rest
of the bot, and the user guide PDF in their language.

Who counts as new: users.onboard_pending is TRUE only on rows created after this column existed (see
db.upsert_user), and claim() flips it once, so the tour runs once per person and never for people who were
already here. A Russian-language newcomer first answers the 152-FZ notice; the tour starts after they confirm.

The guide goes out once per person (users.guide_sent_at): when they finish or skip the tour, or, if they
walk away halfway, about ten minutes after the tour started (an in-memory timer per person, so the Neon
database isn't polled; catch_up() in the six-hourly job covers timers lost to a restart).
"""
from __future__ import annotations

import logging
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from .. import db
from ..config import settings
from ..langs import LANGS

log = logging.getLogger(__name__)
router = Router()

CATCH_UP_MINUTES = 10       # guide for someone who left the tour halfway
CATCH_UP_DAYS = 2           # ...but not for a tour that started long ago (a restart after downtime)

TX = {
    "ar": {
        "hello": "✨ أهلاً {name}، أنا <b>بوت الخيميائي للفلك</b>.\n\n"
                 "بحسبلك خارطتك الفلكية الحقيقية من تاريخ ووقت ومكان ولادتك، وبقلّك شو مخبّيلك اليوم.\n\n"
                 "خليني فرجيك بنص دقيقة شو فيني أعملك. أول شي: <b>شو برجك؟</b> 👇",
        "skip_btn": "⏭ تخطّى الجولة",
        "lang_btn": "🌐 تغيير اللغة",
        "today": "{glyph} <b>{sign} اليوم</b>\n{text}",
        "no_daily": "{glyph} <b>{sign}</b>\nأبراج اليوم بتنزل كل يوم الصبح، وفيك تخليها توصلك هون بالساعة اللي بتختارها.",
        "chart": "☝️ هاد برجك الشمسي بس، وهو قطعة وحدة من خارطتك. بالتطبيق بتطلع خارطتك كاملة: "
                 "الطالع والقمر وكل الكواكب، بالنظام الغربي والفيدي. كل اللي بدك ياه تاريخ ووقت ومكان ولادتك.",
        "chart_btn": "🔭 احسب خارطتي",
        "next_btn": "التالي ⬅️",
        "more": "<b>وهاد كمان بتلاقيه عندي:</b>\n\n"
                "💞 <b>التوافق:</b> ابعت رابط لأي حدا وشوفوا نسبة توافقكن وتحليل العلاقة.\n"
                "🌍 <b>الأماكن:</b> شوف أي مدن بالعالم بتناسب خارطتك أكتر.\n"
                "🌅 <b>برجك كل يوم:</b> بيوصلك هون بالساعة اللي بتختارها، ومعه توقعات الشهر.\n"
                "📢 <b>لقناتك أو مجموعتك:</b> البوت بينشر الأبراج كل يوم لحاله.\n"
                "✍️ <b>بأي محادثة:</b> اكتب @{bot} وبرجك وابعته لأصحابك.",
        "done": "🎉 <b>هيك خلصت الجولة!</b>\n\n"
                "بعتلك تحت <b>دليل الاستخدام</b> كامل بالصور، احفظه وارجعله وقت ما بدك، أو اكتب /guide.\n\n"
                "{founder}كل شي بتلاقيه من الأزرار تحت 👇",
        "skipped": "تمام 👍 كل شي بتلاقيه من الأزرار تحت، وبعتلك دليل الاستخدام إذا حبيت ترجعله.\n\n{founder}",
        "offer": "👋 أول مرة عندنا؟ خد جولة سريعة بنص دقيقة لتعرف شو فيني أعملك.",
        "offer_btn": "🧭 ابدأ الجولة",
        "later_btn": "لاحقاً",
    },
    "en": {
        "hello": "✨ Hi {name}, I'm <b>The Alchemist Astro bot</b>.\n\n"
                 "I cast your real birth chart from your date, time and place of birth, and tell you what today holds for you.\n\n"
                 "Let me show you what I can do in half a minute. First: <b>what's your sign?</b> 👇",
        "skip_btn": "⏭ Skip the tour",
        "lang_btn": "🌐 Change language",
        "today": "{glyph} <b>{sign} today</b>\n{text}",
        "no_daily": "{glyph} <b>{sign}</b>\nThe daily horoscope comes out every morning, and you can get it here at a time that suits you.",
        "chart": "☝️ That's only your Sun sign, one piece of your chart. In the app you'll see your whole chart: "
                 "the Ascendant, the Moon and every planet, in Western and Vedic. All it needs is your date, time and place of birth.",
        "chart_btn": "🔭 Cast my chart",
        "next_btn": "Next ➡️",
        "more": "<b>Here's what else I can do:</b>\n\n"
                "💞 <b>Compatibility:</b> send a link to anyone and see your score and a reading of the relationship.\n"
                "🌍 <b>Places:</b> see which cities in the world suit your chart best.\n"
                "🌅 <b>Your sign every day:</b> it arrives here at the time you pick, along with the monthly forecast.\n"
                "📢 <b>For your channel or group:</b> the bot posts the horoscopes every day by itself.\n"
                "✍️ <b>In any chat:</b> type @{bot} and your sign to send it to friends.",
        "done": "🎉 <b>That's the tour!</b>\n\n"
                "Below is the <b>user guide</b> with pictures. Keep it and come back any time, or type /guide.\n\n"
                "{founder}Everything else is in the buttons below 👇",
        "skipped": "Sure 👍 Everything is in the buttons below, and here's the user guide in case you want it later.\n\n{founder}",
        "offer": "👋 First time here? Take a quick half-minute tour to see what I can do.",
        "offer_btn": "🧭 Start the tour",
        "later_btn": "Later",
    },
    "ru": {
        "hello": "✨ Привет, {name}! Я <b>The Alchemist Astro bot</b>.\n\n"
                 "Я строю твою настоящую натальную карту по дате, времени и месту рождения и подсказываю, что ждёт тебя сегодня.\n\n"
                 "За полминуты покажу, что я умею. Для начала: <b>какой у тебя знак?</b> 👇",
        "skip_btn": "⏭ Пропустить тур",
        "lang_btn": "🌐 Сменить язык",
        "today": "{glyph} <b>{sign} сегодня</b>\n{text}",
        "no_daily": "{glyph} <b>{sign}</b>\nГороскоп на день выходит каждое утро, и его можно получать здесь в удобное тебе время.",
        "chart": "☝️ Это только твой солнечный знак, одна часть карты. В приложении ты увидишь всю карту: "
                 "асцендент, Луну и все планеты, в западной и ведической системах. Нужны только дата, время и место рождения.",
        "chart_btn": "🔭 Построить мою карту",
        "next_btn": "Далее ➡️",
        "more": "<b>А ещё у меня есть:</b>\n\n"
                "💞 <b>Совместимость:</b> отправь ссылку кому угодно и узнайте свой балл совместимости и разбор отношений.\n"
                "🌍 <b>Места:</b> посмотри, какие города мира лучше всего подходят твоей карте.\n"
                "🌅 <b>Гороскоп каждый день:</b> приходит сюда в удобное время, плюс прогноз на месяц.\n"
                "📢 <b>Для канала или группы:</b> бот сам публикует гороскопы каждый день.\n"
                "✍️ <b>В любом чате:</b> набери @{bot} и свой знак, чтобы отправить гороскоп друзьям.",
        "done": "🎉 <b>Вот и весь тур!</b>\n\n"
                "Ниже я отправил <b>руководство пользователя</b> с картинками. Сохрани его и возвращайся когда угодно, или набери /guide.\n\n"
                "{founder}Всё остальное в кнопках ниже 👇",
        "skipped": "Хорошо 👍 Всё есть в кнопках ниже, а руководство пользователя отправляю на случай, если захочешь вернуться.\n\n{founder}",
        "offer": "👋 Ты здесь впервые? Пройди короткий тур за полминуты и узнай, что я умею.",
        "offer_btn": "🧭 Начать тур",
        "later_btn": "Позже",
    },
    "kk": {
        "hello": "✨ Сәлеметсіз бе, {name}! Мен — <b>The Alchemist Astro боты</b>.\n\n"
                 "Туған күніңіз, уақытыңыз және жеріңіз бойынша нағыз туу картаңызды құрып, бүгін Сізді не күтіп тұрғанын айтамын.\n\n"
                 "Жарты минутта не істей алатынымды көрсетейін. Алдымен: <b>зодиак белгіңіз қандай?</b> 👇",
        "skip_btn": "⏭ Турды өткізу",
        "lang_btn": "🌐 Тілді өзгерту",
        "today": "{glyph} <b>{sign}: бүгінгі жұлдызнама</b>\n{text}",
        "no_daily": "{glyph} <b>{sign}</b>\nКүнделікті жұлдызнама әр таңертең шығады, оны осында өзіңізге ыңғайлы уақытта алып отыра аласыз.",
        "chart": "☝️ Бұл тек Күн белгіңіз, картаңыздың бір бөлігі ғана. Қолданбада толық картаңызды көресіз: "
                 "асцендент, Ай және барлық планеталар, батыстық және ведалық жүйелерде. Тек туған күніңіз, уақытыңыз және жеріңіз керек.",
        "chart_btn": "🔭 Картамды құру",
        "next_btn": "Келесі ➡️",
        "more": "<b>Менде тағы бар:</b>\n\n"
                "💞 <b>Үйлесімділік:</b> кез келген адамға сілтеме жіберіп, үйлесімділік ұпайыңыз бен қарым-қатынас талдауын көріңіз.\n"
                "🌍 <b>Орындар:</b> әлемнің қай қалалары картаңызға көбірек сәйкес келетінін көріңіз.\n"
                "🌅 <b>Күн сайынғы жұлдызнама:</b> осында өзіңізге ыңғайлы уақытта келеді, айлық болжаммен бірге.\n"
                "📢 <b>Арнаңыз не тобыңыз үшін:</b> бот күнделікті жұлдызнаманы өзі жариялайды.\n"
                "✍️ <b>Кез келген чатта:</b> достарыңызға жіберу үшін @{bot} деп және белгіңізді жазыңыз.",
        "done": "🎉 <b>Тур аяқталды!</b>\n\n"
                "Төменде суреттері бар <b>пайдаланушы нұсқаулығын</b> жібердім. Оны сақтап, қалаған кезде қайта ашыңыз немесе /guide деп жазыңыз.\n\n"
                "{founder}Қалғаны төмендегі түймелерде 👇",
        "skipped": "Жақсы 👍 Барлығы төмендегі түймелерде, ал пайдаланушы нұсқаулығын қажет болса қайта қарау үшін жіберемін.\n\n{founder}",
        "offer": "👋 Мұнда алғаш рет келдіңіз бе? Не істей алатынымды білу үшін жарты минуттық қысқа турдан өтіңіз.",
        "offer_btn": "🧭 Турды бастау",
        "later_btn": "Кейінірек",
    },
}


def tx(lang: str, key: str, **kw) -> str:
    return TX[lang if lang in TX else "en"][key].format(bot=settings.bot_username, **kw)


# ───────────── who is new ─────────────

async def claim(uid: int) -> bool:
    """True once for a brand-new user (and marks when their tour started); False for everyone else."""
    return bool(await db.pool().fetchval(
        "UPDATE users SET onboard_pending=FALSE, tour_at=now() WHERE id=$1 AND onboard_pending RETURNING id", uid))


async def send_guide_once(bot, uid: int, lang: str) -> bool:
    """The guide PDF in their language, at most once per person. A failed send gives the claim back."""
    from .. import guide
    got = await db.pool().fetchval(
        """UPDATE users SET guide_sent_at=now() WHERE id=$1 AND guide_sent_at IS NULL
             AND NOT (ru_declined_at IS NOT NULL AND ru_ack_at IS NULL) RETURNING id""", uid)   # not to someone turned away
    if not got:
        return False
    try:
        await guide.send(bot, uid, lang)
    except Exception as e:
        await db.pool().execute("UPDATE users SET guide_sent_at=NULL WHERE id=$1", uid)
        log.info("guide to %s failed: %s", uid, e)
        return False
    await db.event(uid, "guide_auto", lang)
    return True


_timers: set[int] = set()


def guide_later(bot, uid: int, lang: str) -> None:
    """Send the guide CATCH_UP_MINUTES from now unless the tour has sent it by then."""
    import asyncio

    from ..jobs import spawn
    if uid in _timers:
        return
    _timers.add(uid)

    async def _later():
        try:
            await asyncio.sleep(CATCH_UP_MINUTES * 60)
            await send_guide_once(bot, uid, lang)
        finally:
            _timers.discard(uid)
    spawn(_later())


async def catch_up(bot) -> int:
    """Scheduler: the guide for newcomers who started the tour (or got the offer) and left before the end."""
    rows = await db.pool().fetch(
        f"""SELECT id, lang FROM users
            WHERE tour_at IS NOT NULL AND guide_sent_at IS NULL AND NOT blocked
              AND tour_at < now() - interval '{CATCH_UP_MINUTES} minutes'
              AND tour_at > now() - interval '{CATCH_UP_DAYS} days'
            ORDER BY tour_at LIMIT 50""")
    n = 0
    for r in rows:
        if await send_guide_once(bot, r["id"], r["lang"]):
            n += 1
    return n


# ───────────── the steps ─────────────

def sign_keyboard(lang: str) -> InlineKeyboardMarkup:
    from ..astro.names import SIGN_GLYPH, sign_name
    btns = [InlineKeyboardButton(text=f"{SIGN_GLYPH[i]} {sign_name(i, lang)}", callback_data=f"tour:s:{i}")
            for i in range(12)]
    rows = [btns[i:i + 3] for i in range(0, 12, 3)]
    rows.append([InlineKeyboardButton(text=tx(lang, "lang_btn"), callback_data="tour:l"),
                 InlineKeyboardButton(text=tx(lang, "skip_btn"), callback_data="tour:x")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def begin(bot, uid: int, lang: str, first_name: str | None) -> None:
    """Step 1: hello, and which sign are you."""
    await bot.send_message(uid, tx(lang, "hello", name=escape(first_name or "")), reply_markup=sign_keyboard(lang))
    await db.event(uid, "tour_start", lang)
    guide_later(bot, uid, lang)


async def offer(bot, uid: int, lang: str) -> None:
    """A newcomer who arrived through a link with its own purpose (an invite, a booking...): that comes first,
    then this one-line offer of the tour."""
    await bot.send_message(uid, tx(lang, "offer"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=tx(lang, "offer_btn"), callback_data="tour:go"),
        InlineKeyboardButton(text=tx(lang, "later_btn"), callback_data="tour:xo")]]))
    await db.event(uid, "tour_offer", lang)
    guide_later(bot, uid, lang)


async def today_text(sign: int, lang: str) -> str:
    """Today's horoscope for one sign, short, in the reader's language (falls back like the daily posts)."""
    from .. import content, forecasts
    from ..astro.names import SIGN_GLYPH, SIGN_KEYS, sign_name
    glyph, name = SIGN_GLYPH[sign], sign_name(sign, lang)
    tz = settings.default_tz
    try:
        day = datetime.now(ZoneInfo(tz)).date()
        data = await content.daily_fresh(day, lang if lang in ("ar", "ru", "kk") else "en")
        text = forecasts.daily_sign_short(data, SIGN_KEYS[sign], lang, tz, sentences=3) if data else ""
    except Exception as e:
        log.info("tour daily text failed: %s", e)
        text = ""
    if not text:
        return tx(lang, "no_daily", glyph=glyph, sign=name)
    return tx(lang, "today", glyph=glyph, sign=name, text=text)


async def show_sign(bot, uid: int, lang: str, sign: int) -> None:
    """Step 2: something useful straight away, then why the full chart is worth it."""
    await bot.send_message(uid, await today_text(sign, lang) + "\n\n" + tx(lang, "chart"),
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                               [InlineKeyboardButton(text=tx(lang, "chart_btn"),
                                                     web_app=WebAppInfo(url=f"{settings.public_url}/#chart"))],
                               [InlineKeyboardButton(text=tx(lang, "next_btn"), callback_data="tour:n")]]),
                           disable_web_page_preview=True)


async def show_more(bot, uid: int, lang: str) -> None:
    """Step 3: the rest of the bot in five lines."""
    await bot.send_message(uid, tx(lang, "more"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=tx(lang, "next_btn"), callback_data="tour:d")]]))


async def finish(bot, uid: int, lang: str, skipped: bool = False) -> None:
    """Step 4 (or Skip): the main menu, then the guide."""
    from .handlers import founder_line, main_keyboard
    founder = await founder_line(lang, uid)
    await bot.send_message(uid, tx(lang, "skipped" if skipped else "done", founder=founder).rstrip(),
                           reply_markup=main_keyboard(lang), disable_web_page_preview=True)
    await db.event(uid, "tour_skip" if skipped else "tour_done", lang)
    await send_guide_once(bot, uid, lang)


# ───────────── buttons ─────────────

async def _lang(c: CallbackQuery) -> str:
    from .handlers import lang_of
    return lang_of(c.from_user.language_code)


async def _clear(c: CallbackQuery) -> None:
    """Take the buttons off the step just answered, so an old step can't be pressed twice."""
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


@router.callback_query(F.data.startswith("tour:"))
async def cb_tour(c: CallbackQuery):
    parts = (c.data or "").split(":")
    act, uid, bot = parts[1] if len(parts) > 1 else "", c.from_user.id, c.bot
    lang = await _lang(c)
    await c.answer()
    if act == "s" and len(parts) == 3 and parts[2].isdigit() and int(parts[2]) < 12:
        await _clear(c)
        await db.event(uid, "tour_sign", parts[2])
        await show_sign(bot, uid, lang, int(parts[2]))
    elif act == "n":
        await _clear(c)
        await show_more(bot, uid, lang)
    elif act == "d":
        await _clear(c)
        await finish(bot, uid, lang)
    elif act == "x":
        await _clear(c)
        await finish(bot, uid, lang, skipped=True)
    elif act == "go":
        await _clear(c)
        await begin(bot, uid, lang, c.from_user.first_name)
    elif act == "xo":
        await _clear(c)
        await send_guide_once(bot, uid, lang)
    elif act == "l":
        from .handlers import LANG_NAMES
        await c.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=n, callback_data=f"tourl:{code}") for code, n in LANG_NAMES[:2]],
            [InlineKeyboardButton(text=n, callback_data=f"tourl:{code}") for code, n in LANG_NAMES[2:]]]))


@router.callback_query(F.data.startswith("tourl:"))
async def cb_tour_lang(c: CallbackQuery):
    """Language picked from the tour's first step: save it and start the tour again in that language.
    Russian goes through the 152-FZ notice first; the tour then starts after they confirm."""
    from .handlers import needs_ru_gate, ru_gate_keyboard, set_user_lang
    from .texts import t
    lang = (c.data or "").split(":", 1)[1]
    await c.answer()
    if lang not in LANGS:
        return
    uid = c.from_user.id
    await _clear(c)
    if await needs_ru_gate(uid, lang):
        await db.pool().execute("UPDATE users SET onboard_pending=TRUE WHERE id=$1", uid)
        await c.bot.send_message(uid, t("ru", "ru_gate"), reply_markup=ru_gate_keyboard())
        return
    await set_user_lang(uid, lang)
    await begin(c.bot, uid, lang, c.from_user.first_name)
