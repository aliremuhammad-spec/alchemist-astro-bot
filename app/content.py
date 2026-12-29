"""Pull daily horoscopes / weekly elections from raw GitHub files and store them per day.

Accepted daily shapes (lenient, so the generator can evolve):
  {"date": "2026-12-01", "signs": {"aries": {"ar": "...", "en": "..."}, ...}}
  {"date": "2026-12-01", "signs": {"aries": "...", ...}}                 # one language
  {"days": [ <the object above>, ... ]}  or a top-level list of them
  {"2026-12-01": {"aries": ..., ...}, "2026-12-02": {...}}
Sign keys: english names (aries..pisces), case-insensitive; Arabic names also accepted.
"""
from __future__ import annotations

import json
import logging
from datetime import date

import httpx

from . import db, forecasts
from .astro.names import SIGN_KEYS, SIGNS

log = logging.getLogger(__name__)
_AR_TO_KEY = {n: SIGN_KEYS[i] for i, n in enumerate(SIGNS["ar"])}


def _norm_sign(k: str) -> str | None:
    k2 = k.strip().lower()
    if k2 in SIGN_KEYS:
        return k2
    return _AR_TO_KEY.get(k.strip())


def _norm_signs(raw: dict) -> dict:
    out = {}
    for k, v in raw.items():
        key = _norm_sign(k)
        if not key:
            continue
        if isinstance(v, str):
            out[key] = {"ar": v, "en": v}
        elif isinstance(v, dict):
            text_ar = v.get("ar") or v.get("text") or v.get("en") or ""
            text_en = v.get("en") or v.get("text") or v.get("ar") or ""
            out[key] = {"ar": text_ar, "en": text_en, **{x: v[x] for x in ("title", "lucky") if x in v}}
    return out


def parse_daily(payload) -> dict[date, dict]:
    days: dict[date, dict] = {}

    def one(obj):
        if isinstance(obj, dict) and "date" in obj and "signs" in obj:
            signs = _norm_signs(obj["signs"])
            if len(signs) == 12:
                days[date.fromisoformat(str(obj["date"])[:10])] = {"signs": signs}

    if isinstance(payload, list):
        for o in payload:
            one(o)
    elif isinstance(payload, dict):
        if "days" in payload and isinstance(payload["days"], list):
            for o in payload["days"]:
                one(o)
        elif "date" in payload:
            one(payload)
        else:
            for k, v in payload.items():
                try:
                    d = date.fromisoformat(k[:10])
                except ValueError:
                    continue
                if isinstance(v, dict):
                    one({"date": d.isoformat(), "signs": v.get("signs", v)})
    return days


async def fetch_text(url: str) -> str:
    """GitHub files: try the contents API first (no CDN cache, edits show up at once), then raw."""
    api = forecasts.gh_api(url)
    async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                 headers={"User-Agent": "alchemist-astro-bot", "Cache-Control": "no-cache"}) as c:
        if api:
            try:
                r = await c.get(api, headers={"Accept": "application/vnd.github.raw"})
                if r.status_code == 200:
                    return r.text
                log.info("github api %s -> %s, falling back to raw", api, r.status_code)
            except httpx.HTTPError as e:
                log.info("github api failed: %s", e)
        r = await c.get(forecasts.gh_raw(url))
        r.raise_for_status()
        return r.text


_last_hash: dict[str, str] = {}


_seen_hash: dict[str, str] = {}      # fetched but not stored yet


def _unchanged(url: str, text: str) -> bool:
    """True if this exact file was already stored. The new hash is only remembered once the content is
    safely in the database (see fetch_feed), so a failed write is retried on the next pull."""
    import hashlib
    h = hashlib.sha256(text.encode()).hexdigest()
    if _last_hash.get(url) == h:
        return True
    _seen_hash[url] = h
    return False


def _t(kind: str, lang: str) -> str:
    return f"content_{kind}" + ("" if lang == "ar" else f"_{lang if lang in ('en', 'ru', 'kk') else 'en'}")


def _reads(lang: str) -> tuple[str, ...]:
    """Which files a reader's language looks at, in order: ru/kk read their own file when one is set,
    then the English one."""
    return {"ar": ("ar",), "ru": ("ru", "en"), "kk": ("kk", "ru", "en")}.get(lang, ("en",))


# (kind, lang, settings key) for every forecast file the bot follows
FEEDS = [("daily", "ar", "daily_url"), ("weekly", "ar", "weekly_url"),
         ("daily", "en", "daily_url_en"), ("weekly", "en", "weekly_url_en"),
         ("monthly", "ar", "monthly_url"), ("monthly", "en", "monthly_url_en"),
         ("daily", "ru", "daily_url_ru"), ("weekly", "ru", "weekly_url_ru"), ("monthly", "ru", "monthly_url_ru"),
         ("daily", "kk", "daily_url_kk"), ("weekly", "kk", "weekly_url_kk"), ("monthly", "kk", "monthly_url_kk")]
_KIND_AR = {"daily": "التوقعات اليومية", "weekly": "الاختيارات الأسبوعية", "monthly": "التوقعات الشهرية"}
_LANG_AR = {"ar": "عربي", "en": "إنكليزي", "ru": "روسي", "kk": "كازاخي"}
FEED_LABELS = {(k, l): f"{_KIND_AR[k]} ({_LANG_AR[l]})" for k, l, _ in FEEDS}


async def feed_url(key: str) -> str:
    from .config import settings
    default = getattr(settings, key)
    return await db.kv_get(key, default) or default


async def fetch_feed(kind: str, lang: str, url: str, only_if_changed: bool = False) -> int:
    fn = {"daily": fetch_daily, "weekly": fetch_weekly, "monthly": fetch_monthly}[kind]
    _seen_hash.pop(url, None)
    n = await fn(url, only_if_changed=only_if_changed, lang=lang)
    if url in _seen_hash:                 # stored without error: now it counts as seen
        _last_hash[url] = _seen_hash.pop(url)
    return n


async def fetch_daily(url: str, only_if_changed: bool = False, lang: str = "ar") -> int:
    if not url:
        return 0
    text = await fetch_text(url)
    if only_if_changed and _unchanged(url, text):
        return 0
    days = forecasts.parse_daily_md(text) if forecasts.is_markdown(text) else parse_daily(json.loads(text))
    if not days:
        raise ValueError("daily file has no complete day (12 signs)")
    for d, data in days.items():
        await db.pool().execute(
            f"""INSERT INTO {_t("daily", lang)}(day,data) VALUES($1,$2::jsonb)
               ON CONFLICT(day) DO UPDATE SET data=EXCLUDED.data, fetched_at=now()""",
            d, json.dumps(data, ensure_ascii=False))
    from . import scheduler
    _fresh_cache.clear()
    scheduler.forget_content()
    log.info("daily content: %d day(s) from %s", len(days), url)
    return len(days)


async def fetch_weekly(url: str, only_if_changed: bool = False, lang: str = "ar") -> int:
    if not url:
        return 0
    text = await fetch_text(url)
    if only_if_changed and _unchanged(url, text):
        return 0
    if forecasts.is_markdown(text):
        payload = forecasts.parse_weekly_md(text)
        n = sum(len(s.get("days", [])) for s in payload["sections"]) or len(payload["sections"])
    else:
        payload = json.loads(text)
        ws = payload.get("week_start") if isinstance(payload, dict) else None
        if not ws or not isinstance(payload.get("items"), list):
            raise ValueError("weekly file needs week_start + items[]")
        n = len(payload["items"])
    await db.pool().execute(
        f"""INSERT INTO {_t("weekly", lang)}(week_start,data) VALUES($1,$2::jsonb)
           ON CONFLICT(week_start) DO UPDATE SET data=EXCLUDED.data, fetched_at=now()""",
        date.fromisoformat(payload["week_start"][:10]), json.dumps(payload, ensure_ascii=False))
    return n


async def weekly_current(lang: str = "ar") -> dict | None:
    for lg in _reads(lang):
        rows = await db.pool().fetch(f"SELECT data FROM {_t('weekly', lg)} ORDER BY week_start DESC LIMIT 2")
        for r in rows:
            d = json.loads(r["data"]) if isinstance(r["data"], str) else r["data"]
            if d.get("format") == "md" and forecasts.weekly_is_current(d):
                return d
    return None


async def daily_for(d: date, lang: str = "ar") -> dict | None:
    for lg in _reads(lang):
        row = await db.pool().fetchval(f"SELECT data FROM {_t('daily', lg)} WHERE day=$1", d)
        if row:
            return json.loads(row) if isinstance(row, str) else row
    return None


FRESH_DAYS = 7
_fresh_cache: dict = {}


async def daily_fresh(d: date, lang: str = "ar") -> dict | None:
    """The day as readers get it: without the sentences and the slow planets this week already had (forecasts.fresh)."""
    key = (d, lang)
    if key in _fresh_cache:
        return _fresh_cache[key]
    for lg in _reads(lang):
        rows = await db.pool().fetch(
            f"SELECT day, data FROM {_t('daily', lg)} WHERE day <= $1 AND day >= $1 - {FRESH_DAYS}", d)
        got = {r["day"]: json.loads(r["data"]) if isinstance(r["data"], str) else r["data"] for r in rows}
        if d in got:
            data = forecasts.fresh(got.pop(d), list(got.values()))
            if len(_fresh_cache) > 40:
                _fresh_cache.clear()
            _fresh_cache[key] = data
            return data
    return None


_monthly_cache: dict[str, dict] = {}     # lang -> current month's data (read on every app open)


async def fetch_monthly(url: str, only_if_changed: bool = False, lang: str = "ar") -> int:
    if not url:
        return 0
    text = await fetch_text(url)
    if only_if_changed and _unchanged(url, text):
        return 0
    payload = forecasts.parse_monthly_md(text)
    await db.pool().execute(
        """INSERT INTO content_monthly(month,lang,data) VALUES($1,$2,$3::jsonb)
           ON CONFLICT(month,lang) DO UPDATE SET data=EXCLUDED.data, fetched_at=now()""",
        payload["month"], lang, json.dumps(payload, ensure_ascii=False))
    _monthly_cache.clear()          # ru/kk readers may have been served another language
    log.info("monthly content %s/%s from %s", payload["month"], lang, url)
    return 12


def this_month() -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Asia/Damascus")).strftime("%Y-%m")


async def monthly_current(lang: str = "ar") -> dict | None:
    """This month's forecast if it is in; else the latest one (a new month's file may land a day early)."""
    hit = _monthly_cache.get(lang)
    if hit and hit.get("_for") == this_month():
        return hit
    rows = []
    for lg in _reads(lang):
        rows = await db.pool().fetch(
            "SELECT month, data FROM content_monthly WHERE lang=$1 ORDER BY month DESC LIMIT 3", lg)
        if rows and any(r["month"] >= this_month() for r in rows):
            break                       # this reader's own file is current; else try the next language
    if not rows:
        return None
    pick = next((r for r in rows if r["month"] == this_month()), rows[0])
    d = json.loads(pick["data"]) if isinstance(pick["data"], str) else dict(pick["data"])
    d["_for"] = this_month()
    _monthly_cache[lang] = d
    return d
