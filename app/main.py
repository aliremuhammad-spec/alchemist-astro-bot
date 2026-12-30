from __future__ import annotations

import logging
import hashlib
import hmac
from contextlib import asynccontextmanager
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, Update, WebAppInfo
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from . import db, interp, scheduler
from .api import router as api_router
from .monetize import router as monetize_router
from .donate import router as donate_router
from .admin import router as admin_router
from .card import api as card_api
from .places import router as places_router
from .transits import router as transits_router
from .bot.handlers import router as bot_router
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")
WEB_DIR = Path(__file__).resolve().parents[1] / "web"

# Stable across restarts: explicit secret, else derived from the bot token.
WEBHOOK_SECRET = settings.webhook_secret or hashlib.sha256(f"wh:{settings.bot_token}".encode()).hexdigest()[:48]

COMMANDS = {
    "ar": [("start", "البداية"), ("app", "فتح التطبيق"), ("guide", "دليل الاستخدام"), ("invite", "ادعُ أصحابك واربح أيام مميز"), ("channel", "الأبراج لقناتك أو مجموعتك"),
           ("month", "توقعات الشهر"), ("suggest", "اقتراح للتطوير"), ("paysupport", "دعم الدفعات والاسترداد"), ("donate", "ادعم البوت"),
           ("language", "اللغة / Language"), ("privacy", "سياسة الخصوصية"), ("deletemydata", "مسح بياناتي"), ("about", "عن البوت والكود المصدري")],
    "en": [("start", "Start"), ("app", "Open the app"), ("guide", "User guide (PDF)"), ("invite", "Invite friends, earn Premium days"), ("channel", "Horoscopes for your channel"),
           ("month", "Monthly forecast"), ("suggest", "Suggest an improvement"), ("paysupport", "Payment support & refunds"), ("donate", "Support the bot"),
           ("language", "Language"), ("privacy", "Privacy policy"), ("deletemydata", "Delete my data"), ("about", "About & source code")],
    "ru": [("start", "Начать"), ("app", "Открыть приложение"), ("guide", "Руководство (PDF)"), ("invite", "Пригласить друзей и получить дни Премиум"), ("channel", "Гороскопы для твоего канала"),
           ("month", "Прогноз на месяц"), ("suggest", "Предложить улучшение"), ("paysupport", "Поддержка по оплате и возвратам"), ("donate", "Поддержать бота"),
           ("language", "Язык"), ("privacy", "Политика конфиденциальности"), ("deletemydata", "Удалить мои данные"), ("about", "О боте и исходный код")],
    "kk": [("start", "Бастау"), ("app", "Қолданбаны ашу"), ("guide", "Пайдалану нұсқаулығы (PDF)"), ("invite", "Достарды шақырып, Премиум күндерін алу"), ("channel", "Арнаңызға арналған жұлдызнамалар"),
           ("month", "Айлық болжам"), ("suggest", "Жақсарту ұсынысы"), ("paysupport", "Төлем және қайтару бойынша көмек"), ("donate", "Ботты қолдау"),
           ("language", "Тіл"), ("privacy", "Құпиялылық саясаты"), ("deletemydata", "Деректерімді жою"), ("about", "Бот туралы және бастапқы код")],
}


DESCRIPTIONS = {
    "": {   # default (Arabic)
        "long": ("🔭 الخيميائي: فلك غربي وفيدي بحسابات دقيقة\n\n"
                 "• خارطتك الفلكية بالنظامين، بالشكل الهندي الشمالي أو الجنوبي\n"
                 "• برجك اليومي بيوصلك بالساعة اللي بتختارها، والأوقات بتوقيتك\n"
                 "• توافق مفصّل بين شخصين، وتقارير فلكية PDF\n"
                 "• اختيارات فلكية أسبوعية لأنسب الأوقات\n"
                 "• أبراج يومية مجانية لقناتك أو مجموعتك\n\n"
                 "اضغط «ابدأ» واطلع خارطتك بدقيقة 👇"),
        "short": "خارطتك الفلكية الغربية والفيدية، برجك اليومي بتوقيتك، وتوافق مفصّل بين شخصين 🔭",
    },
    "en": {
        "long": ("🔭 The Alchemist: Western and Vedic astrology, precisely calculated\n\n"
                 "• Your birth chart in both systems, North or South Indian style\n"
                 "• Your daily horoscope at the hour you pick, in your local time\n"
                 "• Detailed compatibility between two people, and PDF reports\n"
                 "• Weekly electional picks for the best times\n"
                 "• Free daily horoscopes for your channel or group\n\n"
                 "Tap Start and cast your chart in a minute 👇"),
        "short": "Your Western & Vedic birth chart, a daily horoscope in your time, and detailed compatibility 🔭",
    },
    "ru": {
        "long": ("🔭 The Alchemist: западная и ведическая астрология с точными расчётами\n\n"
                 "• Твоя натальная карта в обеих системах, в северно- или южноиндийском стиле\n"
                 "• Гороскоп на день в час, который ты выберешь, по твоему времени\n"
                 "• Подробная совместимость двух людей и отчёты в PDF\n"
                 "• Лучшие окна недели для важных дел\n"
                 "• Бесплатные ежедневные гороскопы для твоего канала или группы\n\n"
                 "Нажми «Начать» и построй карту за минуту 👇"),
        "short": "Западная и ведическая натальная карта, гороскоп на день по твоему времени и подробная совместимость 🔭",
    },
    "kk": {
        "long": ("🔭 The Alchemist: дәл есептелген батыстық және ведалық астрология\n\n"
                 "• Екі жүйедегі туу картаңыз, солтүстік немесе оңтүстік үнді стилінде\n"
                 "• Өзіңіз таңдаған сағатта, өз уақытыңызбен келетін күнделікті жұлдызнама\n"
                 "• Екі адамның толық үйлесімділігі және PDF есептер\n"
                 "• Аптаның ең қолайлы сәттері\n"
                 "• Арнаңызға немесе тобыңызға тегін күнделікті жұлдызнамалар\n\n"
                 "«Бастау» түймесін басып, картаңызды бір минутта жасаңыз 👇"),
        "short": "Батыстық және ведалық туу картасы, өз уақытыңызбен күнделікті жұлдызнама және толық үйлесімділік 🔭",
    },
}
AVATAR_VERSION = "2026-11-27"


async def set_avatar(bot: Bot) -> None:
    """Upload the bot's profile photo once per AVATAR_VERSION (Telegram keeps every upload in the photo list)."""
    from aiogram.types import BufferedInputFile, InputProfilePhotoStatic
    try:
        if await db.kv_get("avatar_version", "") == AVATAR_VERSION:
            return
        raw = (WEB_DIR / "brand" / "avatar.jpg").read_bytes()
        await bot.set_my_profile_photo(InputProfilePhotoStatic(photo=BufferedInputFile(raw, "avatar.jpg")))
        await db.kv_set("avatar_version", AVATAR_VERSION)
        log.info("bot avatar set (%s)", AVATAR_VERSION)
    except Exception as e:
        log.warning("avatar not set: %s", e)


async def configure_bot(bot: Bot) -> None:
    if not settings.public_url:
        log.warning("PUBLIC_URL/RENDER_EXTERNAL_URL not set: webhook not registered")
        return
    await bot.set_webhook(f"{settings.public_url}/tg/webhook", secret_token=WEBHOOK_SECRET,
                          allowed_updates=["message", "callback_query", "my_chat_member",
                                           "pre_checkout_query", "inline_query", "chosen_inline_result"],
                          drop_pending_updates=False)
    await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
        text="🔭 الخيميائي", web_app=WebAppInfo(url=settings.public_url)))
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS["ar"]])
    for code in ("en", "ru", "kk"):
        await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS[code]],
                                  language_code=code)
    for code, d in DESCRIPTIONS.items():
        try:
            await bot.set_my_description(d["long"], language_code=code)
            await bot.set_my_short_description(d["short"], language_code=code)
        except Exception as e:
            log.warning("description %s: %s", code or "default", e)
    await set_avatar(bot)
    log.info("webhook + menu registered at %s", settings.public_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import os
    if settings.dev_auth and os.getenv("RENDER"):
        raise RuntimeError("DEV_AUTH must never be on in production: anyone could log in as anyone")
    import anyio.to_thread
    anyio.to_thread.current_default_thread_limiter().total_tokens = 8   # was 40: threads cost memory, CPU is 0.1
    await db.init()
    try:
        await interp.load()
    except Exception:
        log.exception("interpretations not loaded")
    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    from .bot.inline import router as inline_router
    from .bot.booking import router as booking_router
    dp.include_router(booking_router)       # first: a user chatting with us owns their messages
    dp.include_router(inline_router)
    from .bot.tour import router as tour_router
    dp.include_router(tour_router)
    from .card import router as card_router
    from .dailynudge import router as nudge_router
    dp.include_router(nudge_router)
    dp.include_router(card_router)
    dp.include_router(bot_router)
    from .bot.handlers import lang_middleware
    dp.update.middleware(lang_middleware)   # the language the user picked, for every handler
    from . import activity
    dp.update.middleware(activity.bot_middleware)   # per-user activity for the dashboard (in memory, batched)
    app.state.bot, app.state.dp = bot, dp
    try:
        await configure_bot(bot)
    except Exception:
        log.exception("bot configuration failed")
    sched = scheduler.start(bot)
    from . import reports
    reports.start(bot)
    from .bot import booking as _booking
    try:
        await _booking.load_open()
    except Exception:
        log.exception("booking chats not loaded")
    from .report import links as _links
    try:
        await _links.load()
    except Exception:
        log.exception("report links not loaded")
    from . import jobs
    jobs.spawn(jobs.resume_all(bot))
    yield
    sched.shutdown(wait=False)
    try:
        await activity.flush(final=True)
    except Exception:
        log.exception("activity not flushed")
    await bot.session.close()
    await db.close()


app = FastAPI(title="The Alchemist Astro", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Strict-Transport-Security", "max-age=31536000")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    # the Mini App may only be framed by Telegram's web clients
    h.setdefault("Content-Security-Policy", "frame-ancestors 'self' https://web.telegram.org https://*.telegram.org; "
                                            "object-src 'none'; base-uri 'self'")
    # Scripts: report-only for now. Ad SDKs pull in more hosts than they document; the reports at
    # /csp-report tell us the full list, then this becomes an enforced allowlist.
    h.setdefault("Content-Security-Policy-Report-Only", CSP_SCRIPTS)
    return resp


CSP_SCRIPTS = ("script-src 'self' https://telegram.org https://cdn.tgads.space https://w.tads.me "
               "https://js.onclckvd.com https://libtl.com https://sad.adsgram.ai https://*.adexium.io; "
               "report-uri /csp-report")
_csp_seen: set[str] = set()


@app.post("/csp-report")
async def csp_report(request: Request):
    """Log each blocked script host once per process (no user data is kept)."""
    try:
        body = await request.body()
        if len(body) < 8192:
            import json as _json
            r = _json.loads(body or b"{}").get("csp-report", {})
            host = (r.get("blocked-uri") or "")[:120]
            if host and host not in _csp_seen and len(_csp_seen) < 500:
                _csp_seen.add(host)
                log.warning("CSP would block script: %s", host)
    except Exception:
        pass
    return {"ok": True}
app.include_router(api_router)
app.include_router(places_router)
app.include_router(card_api)
app.include_router(transits_router)
app.include_router(monetize_router)
app.include_router(donate_router)
app.include_router(admin_router)


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/tg/webhook")
async def webhook(request: Request, x_telegram_bot_api_secret_token: str = Header(default="")):
    if not hmac.compare_digest(x_telegram_bot_api_secret_token.encode(), WEBHOOK_SECRET.encode()):
        raise HTTPException(403)
    update = Update.model_validate(await request.json(), context={"bot": request.app.state.bot})
    try:
        await request.app.state.dp.feed_update(request.app.state.bot, update)
    except Exception:
        # A crashing handler must not make Telegram redeliver the update over and over (duplicate replies,
        # duplicate admin messages). Payments are the exception: recording them is idempotent, so let
        # Telegram retry a payment we failed to save.
        log.exception("update %s failed", update.update_id)
        if update.message and update.message.successful_payment:
            raise HTTPException(500)
    return {"ok": True}


_PRIVACY: str | None = None


def _doc_html(name: str, title: str) -> str:
    """A policy page: Arabic and English from docs/<name> (split at a --- line), plus Russian and Kazakh
    from docs/<stem>.ru.md / .kk.md when present. The app links to #ar, #en, #ru or #kk."""
    import markdown
    docs = Path(__file__).resolve().parents[1] / "docs"
    ar, en = (docs / name).read_text(encoding="utf-8").split("\n---\n", 1)
    parts = [("ar", "rtl", "العربية", ar), ("en", "ltr", "English", en)]
    stem = name.rsplit(".", 1)[0]
    for code, label in (("ru", "Русский"), ("kk", "Қазақша")):
        f = docs / f"{stem}.{code}.md"
        if f.exists():
            parts.append((code, "ltr", label, f.read_text(encoding="utf-8")))
    body = "<hr>".join(f'<article lang="{c}" dir="{d}" id="{c}">{markdown.markdown(src)}</article>' for c, d, _, src in parts)
    nav = "".join(f"<a href='#{c}'>{label}</a>" for c, _, label, _ in parts)
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>"
            "body{margin:0;background:#12142a;color:#e9e6f5;font:16px/1.75 system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif}"
            "article{max-width:44rem;margin:0 auto;padding:28px 20px}h1{font-size:1.5rem;line-height:1.35;color:#e8c77a}"
            "h2{font-size:1.1rem;margin-top:1.8em;color:#e8c77a}a{color:#9fb7ff}li{margin:.3em 0}"
            "hr{border:0;border-top:1px solid #2e3160;max-width:44rem;margin:0 auto}"
            "nav{text-align:center;padding:14px}nav a{margin:0 10px}</style></head><body>"
            f"<nav>{nav}</nav>" + body + "</body></html>")


def _privacy_html() -> str:
    global _PRIVACY
    if _PRIVACY is None:
        _PRIVACY = _doc_html("PRIVACY.md", "سياسة الخصوصية · Privacy Policy — The Alchemist Astro")
    return _PRIVACY


_TERMS: str | None = None


def _terms_html() -> str:
    global _TERMS
    if _TERMS is None:
        _TERMS = _doc_html("TERMS.md", "شروط الخدمة · Terms of Service — The Alchemist Astro")
    return _TERMS


@app.get("/terms")
async def terms_page():
    from fastapi.responses import HTMLResponse
    return HTMLResponse(_terms_html(), headers={"Cache-Control": "public, max-age=3600"})


@app.get("/privacy")
async def privacy_page():
    from fastapi.responses import HTMLResponse
    return HTMLResponse(_privacy_html(), headers={"Cache-Control": "public, max-age=3600"})


@app.get("/")
async def index():
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
