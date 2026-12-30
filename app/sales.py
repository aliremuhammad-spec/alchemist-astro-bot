"""Selling Premium: a personal monthly price (founding members, and a few days after a free month ends),
the messages around the end of a free month, the short free trial for brand-new users, and the sales
funnel the admin dashboard shows.

Prices and switches live in kv (set with /setprice): premium_stars (regular), founder_offer_stars,
offer_stars, offer_hours, trial_days, usd_per_star (only for the "≈ $" shown next to Stars).
Telegram renews a Star subscription at the price it was bought at, so a discounted price stays for as
long as the subscription keeps renewing."""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from . import db
from .config import settings

log = logging.getLogger(__name__)

FOUNDER_STARS = 150
FOUNDER_UNTIL = datetime.fromisoformat(os.getenv("FOUNDER_OFFER_UNTIL", "2026-12-31T23:59:59+03:00"))
FOUNDER_GRACE_DAYS = 3          # a founder whose free month ends after the date above still gets 3 days after it
OFFER_STARS = 200
OFFER_HOURS = 72
TRIAL_DAYS = 7
USD_PER_STAR = 0.015
FREE_SOURCES = ("founder", "manual", "trial", "referral")
PAID_PAYLOAD = "(p.payload LIKE 'premium:%' OR p.payload LIKE 'plan:%')"


def now() -> datetime:
    return datetime.now(timezone.utc)


async def _int(key: str, default: int) -> int:
    v = await db.kv_get(key, "")
    return int(v) if v.isdigit() else default


async def usd(stars: int) -> str:
    """'≈ $4.5' style figure; only a guide, since what Stars cost depends on where they are bought."""
    raw = await db.kv_get("usd_per_star", "")
    try:
        rate = float(raw) if raw else USD_PER_STAR
    except ValueError:
        rate = USD_PER_STAR
    v = int(stars * rate * 2 + 0.5) / 2
    return f"{v:g}"


async def free_end(uid: int, c=None) -> datetime | None:
    """When the user's free Premium (founder month, promotion, trial, invites) ends or ended."""
    return await (c or db.pool()).fetchval(
        "SELECT max(ends_at) FROM subscriptions WHERE user_id=$1 AND source = ANY($2::text[])", uid, list(FREE_SOURCES))


async def has_paid(uid: int) -> bool:
    return bool(await db.pool().fetchval(
        f"SELECT 1 FROM payments p WHERE p.user_id=$1 AND NOT p.refunded AND {PAID_PAYLOAD} LIMIT 1", uid))


async def founder_deadline(uid: int) -> datetime | None:
    if not await db.pool().fetchval("SELECT 1 FROM founders WHERE user_id=$1", uid):
        return None
    end = await free_end(uid)
    return max(FOUNDER_UNTIL, end + timedelta(days=FOUNDER_GRACE_DAYS)) if end else FOUNDER_UNTIL


async def monthly_price(uid: int) -> dict:
    """The monthly price this user is offered now: {stars, regular, kind (None|founder|comeback), until}."""
    from .monetize import premium_price
    regular = await premium_price()
    out = {"stars": regular, "regular": regular, "kind": None, "until": None}
    dl = await founder_deadline(uid)
    fs = await _int("founder_offer_stars", FOUNDER_STARS)
    if dl and now() < dl and fs < regular:
        return {**out, "stars": fs, "kind": "founder", "until": dl}
    row = await db.pool().fetchrow("SELECT stars, ends_at FROM offers WHERE user_id=$1 AND ends_at > now()", uid)
    if row and row["stars"] < regular:
        return {**out, "stars": row["stars"], "kind": "comeback", "until": row["ends_at"]}
    return out


# ───────────── funnel ─────────────

PLACES = {"premium", "syn_lock", "varga_lock", "mt_lock", "pl_lock", "report_lock", "week_lock", "profiles_lock"}
_seen: dict[tuple, float] = {}       # (uid, name, meta) -> last write, so a reopened screen isn't counted again
DEDUP_SECONDS = 1800


async def track(uid: int, name: str, meta: str | None = None) -> None:
    if uid in settings.admin_ids:          # the owner's own clicks would blur the numbers
        return
    key = (uid, name, meta)
    t = time.monotonic()
    if t - _seen.get(key, -1e9) < DEDUP_SECONDS:
        return
    if len(_seen) > 20000:
        _seen.clear()
    _seen[key] = t
    try:
        await db.event(uid, name, meta)
    except Exception:
        log.exception("track %s failed", name)


async def funnel(days: int = 30) -> dict:
    p = db.pool()
    since = f"now() - interval '{int(days)} days'"
    users = lambda name: p.fetchval(f"SELECT count(DISTINCT user_id) FROM events WHERE name=$1 AND created_at > {since}", name)
    out = {"days": days,
           "saw": await users("paywall_view"),
           "opened": await users("invoice_open"),
           "paid": await p.fetchval(f"SELECT count(DISTINCT user_id) FROM payments p WHERE NOT refunded AND {PAID_PAYLOAD} "
                                    f"AND created_at > {since}"),
           "stars": await p.fetchval(f"SELECT coalesce(sum(stars),0) FROM payments p WHERE NOT refunded AND {PAID_PAYLOAD} "
                                     f"AND created_at > {since}"),
           "trials": await users("trial_started"),
           "offers": await users("offer_sent"),
           "manual_asks": await users("pay_direct")}
    out["places"] = [dict(r) for r in await p.fetch(
        f"""SELECT meta place, count(DISTINCT user_id) n FROM events WHERE name='paywall_view' AND created_at > {since}
            GROUP BY meta ORDER BY n DESC LIMIT 10""")]
    out["sources"] = [dict(r) for r in await p.fetch(
        f"""SELECT CASE WHEN u.start_param ~ '^r[0-9]+$' THEN 'invite' WHEN u.start_param ~ '^dc[0-9]+$' THEN 'card' WHEN u.start_param LIKE '_tgr_%' THEN 'affiliate'
                    ELSE coalesce(u.start_param,'—') END src,
                  count(DISTINCT u.id) users,
                  count(DISTINCT e.user_id) saw,
                  count(DISTINCT pm.user_id) paid
            FROM users u
            LEFT JOIN events e ON e.user_id=u.id AND e.name='paywall_view' AND e.created_at > {since}
            LEFT JOIN payments pm ON pm.user_id=u.id AND NOT pm.refunded
                 AND (pm.payload LIKE 'premium:%' OR pm.payload LIKE 'plan:%')
            GROUP BY src ORDER BY users DESC LIMIT 8""")]
    return out


# ───────────── free trial for brand-new users ─────────────

async def start_trial(uid: int) -> int:
    """Days granted (0 = none): only for someone who has never had Premium in any form."""
    days = await _int("trial_days", TRIAL_DAYS)
    if days <= 0 or uid in settings.admin_ids:
        return 0
    from . import privacy
    async with db.pool().acquire() as c, c.transaction():
        await c.execute("SELECT pg_advisory_xact_lock(7102, $1::int)", uid % 2_000_000_000)
        if await c.fetchval("SELECT 1 FROM subscriptions WHERE user_id=$1 LIMIT 1", uid):
            return 0
        if await privacy.was_erased(uid):
            return 0
        await c.execute("INSERT INTO subscriptions(user_id,source,ends_at,note) VALUES($1,'trial',now() + make_interval(days => $2),'auto trial')",
                        uid, days)
    await db.event(uid, "trial_started", str(days))
    return days


# ───────────── a trial the admin gives by hand (7 or 10 days) ─────────────

TRIAL_OPTIONS = (7, 10)
TRIAL_GIFT_TX = {
    "ar": "🎁 صار عندك تجربة مجانية للمميز لمدة {d} أيام. افتح التطبيق وجرّب كل المزايا، وما في أي دفع تلقائي بعدها.",
    "en": "🎁 You now have a free {d}-day Premium trial. Open the app and try every feature. Nothing is charged when it ends.",
    "ru": "🎁 Вам открыт бесплатный пробный Премиум на {d} дн. Откройте приложение и попробуйте все возможности. После окончания ничего не списывается.",
    "kk": "🎁 Сізге {d} күнге тегін Премиум сынақ ашылды. Қосымшаны ашып, барлық мүмкіндікті көріңіз. Аяқталғаннан кейін ештеңе төленбейді.",
}


async def gift_trial(uid: int, days: int, by: int, note: str | None, bot=None) -> tuple[datetime, bool]:
    """Premium trial an admin gives to one user. Kept as source 'trial', so it counts like the new-user trial
    (trial limits, the end-of-free messages). Returns (when it ends, whether the user got the message)."""
    until = now() + timedelta(days=days)
    await db.pool().execute(
        "INSERT INTO subscriptions(user_id,source,ends_at,granted_by,note) VALUES($1,'trial',$2,$3,$4)",
        uid, until, by, note or f"admin trial {days}d")
    sent = False
    if bot is not None:
        lang = await db.pool().fetchval("SELECT lang FROM users WHERE id=$1", uid) or "ar"
        try:
            await bot.send_message(uid, TRIAL_GIFT_TX.get(lang, TRIAL_GIFT_TX["en"]).format(d=days))
            sent = True
        except Exception:
            log.info("trial gift message to %s not delivered", uid)
    return until, sent


# ───────────── messages around the end of a free month ─────────────

TX = {
    "ar": {
        "loses": "بعدها بتتسكّر:\n🔭 توقعاتك الشخصية كل أسبوع\n💞 تحليل التوافق الكامل وتقاريره\n📄 تقريرك الفلكي الكامل PDF\n🌍 خريطة أماكنك وأفضل المدن إلك",
        "pre": "⏳ {name}، مميزك بيخلص بعد <b>{days}</b> ({date}).\n\n{loses}\n\n{offer}",
        "ended": "{name}، خلص مميزك المجاني.\n\nتوقعاتك الأسبوعية وتوافقك الكامل وتقاريرك صاروا مسكّرين. خارطتك وبرجك اليومي بيضلوا مجانيين.\n\n{offer}",
        "last": "⏰ {name}، آخر فرصة لسعرك الخاص: المميز بـ<b>{s} ⭐ بالشهر بدل {r}</b>، لحد {date}.\n\nبيضل هالسعر إلك طول ما اشتراكك مستمر.",
        "founder": "🌟 لأنك عضو مؤسس: كمّل بـ<b>{s} ⭐ بالشهر بدل {r}</b> (≈ ${u})، وبيضل هالسعر إلك طول ما اشتراكك مستمر. العرض لحد {date}.",
        "comeback": "🎁 عرض إلك لمدة {h} ساعة: المميز بـ<b>{s} ⭐ بالشهر بدل {r}</b> (≈ ${u})، وبيضل هالسعر إلك طول ما اشتراكك مستمر.",
        "regular": "كمّل بـ<b>{r} ⭐ بالشهر</b> (≈ ${u})، أو ادعُ أصحابك: كل صديق نشط بيزيدلك 3 أيام مجاناً.",
        "d1": "يوم واحد", "d2": "يومين", "dn": "{n} أيام",
        "kb_go": "⭐ كمّل المميز", "kb_pay": "💳 ادفع بشام كاش أو حوالة", "kb_invite": "🎁 ادعُ صديق واربح 3 أيام",
        "friend": "صديقي",
    },
    "en": {
        "loses": "After that, these lock again:\n🔭 Your personal forecast every week\n💞 Full compatibility readings and reports\n📄 Your full astrological PDF report\n🌍 Your places map and best cities",
        "pre": "⏳ {name}, your Premium ends in <b>{days}</b> ({date}).\n\n{loses}\n\n{offer}",
        "ended": "{name}, your free Premium has ended.\n\nYour weekly forecast, full compatibility and reports are locked again. Your chart and daily horoscope stay free.\n\n{offer}",
        "last": "⏰ {name}, last chance for your special price: Premium for <b>{s} ⭐ a month instead of {r}</b>, until {date}.\n\nYou keep this price for as long as your subscription renews.",
        "founder": "🌟 As a founding member: continue for <b>{s} ⭐ a month instead of {r}</b> (≈ ${u}) and keep that price for as long as your subscription renews. Offer ends {date}.",
        "comeback": "🎁 A {h}-hour offer for you: Premium for <b>{s} ⭐ a month instead of {r}</b> (≈ ${u}), and you keep that price for as long as your subscription renews.",
        "regular": "Continue for <b>{r} ⭐ a month</b> (≈ ${u}), or invite friends: every active friend adds 3 free days.",
        "d1": "1 day", "d2": "2 days", "dn": "{n} days",
        "kb_go": "⭐ Keep Premium", "kb_pay": "💳 Pay another way", "kb_invite": "🎁 Invite a friend, earn 3 days",
        "friend": "friend",
    },
    "ru": {
        "loses": "После этого снова закроются:\n🔭 Твой личный прогноз каждую неделю\n💞 Полный разбор совместимости и отчёты\n📄 Твой полный астрологический отчёт PDF\n🌍 Карта мест и лучшие города для тебя",
        "pre": "⏳ {name}, твой Премиум закончится через <b>{days}</b> ({date}).\n\n{loses}\n\n{offer}",
        "ended": "{name}, твой бесплатный Премиум закончился.\n\nНедельный прогноз, полная совместимость и отчёты снова закрыты. Карта и ежедневный гороскоп остаются бесплатными.\n\n{offer}",
        "last": "⏰ {name}, последний шанс на твою цену: Премиум за <b>{s} ⭐ в месяц вместо {r}</b>, до {date}.\n\nЦена сохранится, пока подписка продлевается.",
        "founder": "🌟 Как основатель: продолжай за <b>{s} ⭐ в месяц вместо {r}</b> (≈ ${u}), цена сохранится, пока подписка продлевается. Предложение до {date}.",
        "comeback": "🎁 Предложение на {h} часов: Премиум за <b>{s} ⭐ в месяц вместо {r}</b> (≈ ${u}), цена сохранится, пока подписка продлевается.",
        "regular": "Продолжай за <b>{r} ⭐ в месяц</b> (≈ ${u}) или пригласи друзей: каждый активный друг даёт 3 бесплатных дня.",
        "d1": "1 день", "d2": "2 дня", "dn": "{n} дня",
        "kb_go": "⭐ Продлить Премиум", "kb_pay": "💳 Оплатить иначе", "kb_invite": "🎁 Пригласить друга: +3 дня",
        "friend": "друг",
    },
    "kk": {
        "loses": "Одан кейін қайта жабылады:\n🔭 Апта сайынғы жеке болжамыңыз\n💞 Толық үйлесімділік талдауы мен есептері\n📄 Толық астрологиялық PDF есебіңіз\n🌍 Орындар картасы және сізге ең жақсы қалалар",
        "pre": "⏳ {name}, Премиумыңыз <b>{days}</b> кейін бітеді ({date}).\n\n{loses}\n\n{offer}",
        "ended": "{name}, тегін Премиумыңыз бітті.\n\nАпталық болжам, толық үйлесімділік және есептер қайта жабылды. Картаңыз бен күнделікті жұлдыз жорамалы тегін болып қалады.\n\n{offer}",
        "last": "⏰ {name}, арнайы бағаңыздың соңғы мүмкіндігі: Премиум айына <b>{r} орнына {s} ⭐</b>, {date} дейін.\n\nЖазылым жаңарып тұрғанша баға сақталады.",
        "founder": "🌟 Негізін қалаушы ретінде: айына <b>{r} орнына {s} ⭐</b> (≈ ${u}), жазылым жаңарып тұрғанша баға сақталады. Ұсыныс {date} дейін.",
        "comeback": "🎁 Сізге {h} сағаттық ұсыныс: Премиум айына <b>{r} орнына {s} ⭐</b> (≈ ${u}), жазылым жаңарып тұрғанша баға сақталады.",
        "regular": "Айына <b>{r} ⭐</b> (≈ ${u}) жалғастырыңыз немесе достарыңызды шақырыңыз: әр белсенді дос 3 тегін күн қосады.",
        "d1": "1 күн", "d2": "2 күн", "dn": "{n} күн",
        "kb_go": "⭐ Премиумды жалғастыру", "kb_pay": "💳 Басқаша төлеу", "kb_invite": "🎁 Дос шақыру: +3 күн",
        "friend": "дос",
    },
}


def tx(lang: str, key: str, **kw) -> str:
    from .langs import CHAIN, norm
    for l in CHAIN[norm(lang)]:
        s = TX.get(l, {}).get(key)
        if s:
            return s.format(**kw)
    raise KeyError(key)


def _kb(lang: str, invite: bool = True) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=tx(lang, "kb_go"), web_app=WebAppInfo(url=f"{settings.public_url}/#premium"))],
            [InlineKeyboardButton(text=tx(lang, "kb_pay"), url=f"https://t.me/{settings.bot_username}?start=book_premium")]]
    if invite:
        rows.append([InlineKeyboardButton(text=tx(lang, "kb_invite"), web_app=WebAppInfo(url=f"{settings.public_url}/#invite"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _date(d: datetime, tz: str | None) -> str:
    from zoneinfo import ZoneInfo
    try:
        z = ZoneInfo(tz or settings.default_tz)
    except Exception:
        z = ZoneInfo(settings.default_tz)
    return d.astimezone(z).strftime("%Y-%m-%d")


def _days(lang: str, n: int) -> str:
    return tx(lang, "d1") if n == 1 else tx(lang, "d2") if n == 2 else tx(lang, "dn", n=n)


async def _offer_line(uid: int, lang: str, tz: str | None, create: bool) -> tuple[str, bool]:
    """(the offer sentence, whether it is a discount). create=True opens the comeback offer if none is running."""
    price = await monthly_price(uid)
    r = price["regular"]
    if price["kind"] is None and create and not await has_paid(uid):
        s = await _int("offer_stars", OFFER_STARS)
        hours = await _int("offer_hours", OFFER_HOURS)
        if s < r:
            await db.pool().execute(
                """INSERT INTO offers(user_id,kind,stars,ends_at) VALUES($1,'comeback',$2, now() + make_interval(hours => $3))
                   ON CONFLICT (user_id) DO NOTHING""", uid, s, hours)
            price = await monthly_price(uid)
    if price["kind"] == "founder":
        return tx(lang, "founder", s=price["stars"], r=r, u=await usd(price["stars"]), date=_date(price["until"], tz)), True
    if price["kind"] == "comeback":
        hours = max(1, round((price["until"] - now()).total_seconds() / 3600))
        return tx(lang, "comeback", s=price["stars"], r=r, u=await usd(price["stars"]), h=hours), True
    return tx(lang, "regular", r=r, u=await usd(r)), False


async def _claim(uid: int, kind: str, ref: str) -> bool:
    r = await db.pool().execute("INSERT INTO notices(user_id,kind,ref) VALUES($1,$2,$3) ON CONFLICT DO NOTHING", uid, kind, ref)
    return not r.endswith(" 0")


async def _send(bot: Bot, uid: int, text: str, kb) -> bool:
    try:
        await bot.send_message(uid, text, reply_markup=kb, disable_web_page_preview=True)
        return True
    except Exception as e:
        log.info("sales message to %s failed: %s", uid, e)
        return False


async def lifecycle(bot: Bot) -> int:
    """Runs from the six-hourly job: 3 days before a Premium end (unless it renews by itself), the day a free
    month ends (with a personal offer), and the last day of that offer. One message of each kind per end date,
    sent only between 10:00 and 21:00 in the person's time zone (a later run picks up the rest)."""
    from .donate import _local_hour_ok
    p = db.pool()
    sent = 0
    rows = await p.fetch(
        """WITH last AS (
             SELECT user_id, max(ends_at) ends_at, bool_and(source = ANY($1::text[])) free_only
             FROM subscriptions GROUP BY user_id)
           SELECT l.user_id, l.ends_at, l.free_only, u.lang, u.first_name, u.tz,
                  EXISTS (SELECT 1 FROM founders f WHERE f.user_id=l.user_id) founder
           FROM last l JOIN users u ON u.id=l.user_id
           WHERE NOT u.blocked AND l.ends_at > now() - interval '5 days' AND l.ends_at <= now() + interval '3 days'
             AND NOT EXISTS (SELECT 1 FROM payments pm WHERE pm.user_id=l.user_id AND pm.recurring AND NOT pm.refunded
                             AND pm.expires_at >= l.ends_at - interval '1 day')""", list(FREE_SOURCES))
    for r in rows:
        uid, lang, tz = r["user_id"], r["lang"], r["tz"]
        if uid in settings.admin_ids or not _local_hour_ok(tz):
            continue
        name = escape(r["first_name"] or tx(lang, "friend"))
        ref = r["ends_at"].date().isoformat()
        left = (r["ends_at"] - now()).total_seconds()
        if left > 0:
            if not await _claim(uid, "expiry", ref):
                continue
            offer, _ = await _offer_line(uid, lang, tz, create=False)
            days = max(1, round(left / 86400))
            txt = tx(lang, "pre", name=name, days=_days(lang, days), date=_date(r["ends_at"], tz),
                     loses=tx(lang, "loses"), offer=offer)
            if await _send(bot, uid, txt, _kb(lang)):
                sent += 1
                await track(uid, "offer_sent", "pre")
            continue
        if left > -2 * 86400 and r["free_only"] and await _claim(uid, "ended", ref):
            offer, discount = await _offer_line(uid, lang, tz, create=True)
            if await _send(bot, uid, tx(lang, "ended", name=name, offer=offer), _kb(lang)):
                sent += 1
                await track(uid, "offer_sent", "ended" + ("_offer" if discount else ""))
            continue
        price = await monthly_price(uid)          # last day of a running offer
        if r["free_only"] and price["kind"] and (price["until"] - now()).total_seconds() < 86400:
            if not await _claim(uid, "lastcall", ref):
                continue
            txt = tx(lang, "last", name=name, s=price["stars"], r=price["regular"], date=_date(price["until"], tz))
            if await _send(bot, uid, txt, _kb(lang, invite=False)):
                sent += 1
                await track(uid, "offer_sent", "last")
    return sent
