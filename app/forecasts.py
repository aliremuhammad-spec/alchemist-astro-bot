"""Parse the Markdown forecast files (daily horoscopes, weekly elections) and localise their times.

Source files (written by the astrologer, updated periodically):
  daily-forecast.md   — one Dubai day: "**التاريخ:** ... YYYY-MM-DD", "## أجواء اليوم العامة", then "## <sign>" × 12
                         with "**عامة:** / **عاطفية:** / **مالية:** / **مهنية:** / **نصيحة اليوم:**" paragraphs.
                         Clock times appear as "18:29 بتوقيت دبي".
  weekly-elections.md — "## ..." sections, "### <weekday> D/M/YYYY" days, times as `2026-11-28T11:21Z` (UTC) followed
                         by a Dubai copy "(دبي ...)", plus a ```json``` block with machine-readable events.

All times are converted to the reader's time zone at send/render time, so one stored copy serves everyone.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .astro.names import SIGN_KEYS, SIGNS
from .langs import base, pick

SOURCE_TZ = ZoneInfo("Asia/Dubai")
_AR_SIGN = {n: SIGN_KEYS[i] for i, n in enumerate(SIGNS["ar"])}
_AR_SIGN.update({n: SIGN_KEYS[i] for i, n in enumerate(SIGNS["en"])})
_AR_SIGN.update({k.title(): k for k in SIGN_KEYS})
for _l in ("ru", "kk"):                 # Russian and Kazakh files name the signs in their own language
    _AR_SIGN.update({n: SIGN_KEYS[i] for i, n in enumerate(SIGNS[_l])})
WEEKDAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
WEEKDAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS = {"ar": WEEKDAYS_AR, "en": WEEKDAYS_EN, "ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
            "kk": ["Дс", "Сс", "Ср", "Бс", "Жм", "Сн", "Жк"]}
# the word for Dubai in every language a file may be written in (Russian declines it: Дубая, Дубае)
_DUBAI = r"(?:دبي|Dubai|Дуба[йяею])"

# ───────────────────────── helpers ─────────────────────────


def gh_raw(url: str) -> str:
    """github.com/<o>/<r>/blob/<branch>/<path>  ->  raw.githubusercontent.com/<o>/<r>/<branch>/<path>."""
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+)/(?:blob|raw)/([^/]+)/(.+)", url.strip())
    if m:
        return f"https://raw.githubusercontent.com/{m[1]}/{m[2]}/{m[3]}/{m[4]}"
    return url.strip()


def gh_api(url: str) -> str | None:
    """Contents-API URL for a GitHub file (not CDN-cached, so edits show up immediately)."""
    m = re.match(r"https?://(?:github\.com/([^/]+)/([^/]+)/(?:blob|raw)/([^/]+)/(.+)"
                 r"|raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+))", url.strip())
    if not m:
        return None
    o, r, b, p = (m[1], m[2], m[3], m[4]) if m[1] else (m[5], m[6], m[7], m[8])
    return f"https://api.github.com/repos/{o}/{r}/contents/{p}?ref={b}"


def _md_inline(s: str) -> str:
    """Escape, then **bold** -> <b>, `code` -> plain."""
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = s.replace("`", "")
    return s.replace("\x02", "<b class='t'>").replace("\x03", "</b>")


def _sections(md: str, level: str) -> list[tuple[str, str]]:
    """Split on headings of exactly this level ('## ' or '### '); returns [(title, body)]; preamble title=''."""
    out, title, buf = [], "", []
    for line in md.splitlines():
        if line.startswith(level) and not line.startswith(level + "#"):
            out.append((title, "\n".join(buf).strip()))
            title, buf = line[len(level):].strip(), []
        else:
            buf.append(line)
    out.append((title, "\n".join(buf).strip()))
    return out


def fmt_local(dt_utc: datetime, tz: str, ref_day: date | None, lang: str = "ar") -> str:
    """'15:21', or '15:21 (السبت 28/11)' when the local date differs from the reference day."""
    loc = dt_utc.astimezone(ZoneInfo(tz))
    hm = loc.strftime("%H:%M")
    if ref_day is not None and loc.date() == ref_day:
        return hm
    wd = WEEKDAYS.get(lang, WEEKDAYS_EN)[loc.weekday()]
    return f"{hm} ({wd} {loc.day}/{loc.month})"


def _strip_paren_group(s: str, start: int) -> int:
    """Given s[start] == '(', return index after the matching ')'."""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(s)


def _drop_dubai_parens(s: str) -> str:
    """Remove every parenthesised group that carries a Dubai copy of a time, e.g. '(دبي 28/11 15:21 ثم الأسد)'
    or '(Dubai 28/11 15:21, then Leo)'."""
    for word in ("دبي", "Dubai", "Дубай", "Дубая", "Дубае"):
        while True:
            k = s.find(word)
            while k >= 0:
                j = s.rfind("(", 0, k)
                if j >= 0 and s.find(")", j, k) < 0:
                    break
                k = s.find(word, k + 1)
            if k < 0:
                break
            end = _strip_paren_group(s, j)
            s = s[:j].rstrip(" ") + s[end:]
    return s


# ───────────────────────── daily ─────────────────────────

DAILY_LABELS = {"عامة": "general", "عاطفية": "love", "مالية": "money", "مهنية": "career", "نصيحة اليوم": "advice",
                "General": "general", "Emotional": "love", "Love": "love", "Financial": "money", "Money": "money",
                "Career": "career", "Work": "career", "Advice of the day": "advice", "Advice": "advice",
                "Общее": "general", "Общая": "general", "Любовь": "love", "Чувства": "love", "Эмоции": "love",
                "Финансы": "money", "Деньги": "money", "Карьера": "career", "Работа": "career",
                "Совет дня": "advice", "Совет": "advice",
                "Жалпы": "general", "Махаббат": "love", "Сезім": "love", "Қаржы": "money", "Ақша": "money",
                "Мансап": "career", "Жұмыс": "career", "Күннің кеңесі": "advice", "Кеңес": "advice",
                "Күн кеңесі": "advice", "Сезім мен қарым-қатынас": "love"}
_DATE_WORDS = r"(?:التاريخ|Date|Дата|Күні|Күн)"
_OVERVIEW_WORDS = ("أجواء", "atmosphere", "атмосфер", "ахуал", "обзор", "шолу")


def is_markdown(text: str) -> bool:
    t = text.lstrip("﻿ \n")
    return not t.startswith(("{", "["))


def parse_daily_md(md: str) -> dict[date, dict]:
    m = re.search(r"\*\*" + _DATE_WORDS + r":\*\*[^\n]*?(\d{4}-\d{2}-\d{2})", md)
    if not m:
        raise ValueError("daily file: missing '**التاريخ:** / **Date:** YYYY-MM-DD'")
    day = date.fromisoformat(m[1])
    secs = _sections(md, "## ")
    intro = [ln[1:].strip() for ln in secs[0][1].splitlines() if ln.startswith(">")]
    data = {"format": "md", "source_tz": "Asia/Dubai", "date": day.isoformat(), "intro": " ".join(intro),
            "overview": [], "signs": {}}
    for title, body in secs[1:]:
        key = _AR_SIGN.get(title.strip())
        if key:
            parts = []
            for para in re.split(r"\n\s*\n", body):
                para = " ".join(x.strip() for x in para.splitlines() if x.strip())
                pm = re.match(r"\*\*(.+?):\*\*\s*(.*)", para)
                if pm:
                    label, text = pm[1].strip(), pm[2].strip()
                    if text.lower().startswith(label.lower() + ":"):  # "**نصيحة اليوم:** نصيحة اليوم: ..."
                        text = text[len(label) + 1:].strip()
                    parts.append({"k": DAILY_LABELS.get(label, "other"), "label": label, "text": text})
                elif para:
                    parts.append({"k": "other", "label": "", "text": para})
            data["signs"][key] = {"parts": parts}
        elif any(w in title.lower() for w in _OVERVIEW_WORDS):
            data["overview"] = [ln[1:].strip() for ln in body.splitlines() if ln.startswith("- ")]
            notes = [ln[1:].strip() for ln in body.splitlines() if ln.startswith(">")]
            if notes:
                data["overview_note"] = " ".join(notes)
    if len(data["signs"]) != 12:
        raise ValueError(f"daily file: found {len(data['signs'])} of 12 signs")
    return {day: data}


_DUBAI_TIME = r"(?:بتوقيت\s+دبي|Dubai\s+time|по\s+(?:времени\s+)?Дуба[йяею]|по\s+дубайскому\s+времени|Дубай\s+уақыты(?:мен|\s+бойынша)?)"
_DUBAI_CLOCK = re.compile(r"(\d{1,2}):(\d{2})\s*" + _DUBAI_TIME)
YOUR_TIME = {"ar": "بتوقيتك", "en": "your time", "ru": "по вашему времени", "kk": "сіздің уақытыңызбен"}


_DUBAI_LABEL = re.compile(_DUBAI_TIME + r"(?:\s*\(\+04\))?\s*:")
_BARE_CLOCK = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])")
_DEGREE = re.compile(r"(?<![\d\u2066])(\d{1,3}°(?:\s?\d{1,2}[′'])?)")
LRI, PDI = "\u2066", "\u2069"  # keep "22°" whole inside right-to-left text


def localise_daily(text: str, day: date, tz: str, lang: str = "ar") -> str:
    def local(h: int, mi: int) -> str:
        src = datetime(day.year, day.month, day.day, h, mi, tzinfo=SOURCE_TZ)
        return fmt_local(src.astimezone(timezone.utc), tz, day, lang)

    your = YOUR_TIME.get(lang) or YOUR_TIME[base(lang)]
    # "17:47 بتوقيت دبي": the label follows the time.
    text = _DUBAI_CLOCK.sub(lambda m: f"{local(int(m[1]), int(m[2]))} {your}", text)
    # "بتوقيت دبي: ... الساعة 17:47": the label opens the line, so every clock after it is Dubai time.
    lab = _DUBAI_LABEL.search(text)
    if lab:
        rest = _BARE_CLOCK.sub(lambda m: local(int(m[1]), int(m[2])), text[lab.end():])
        text = f"{text[:lab.start()]}{your}:{rest}"
    text = re.sub(_DUBAI_TIME + r"(\s*\(\+04\))?", your, text)
    return _DEGREE.sub(lambda m: f"{LRI}{m[1]}{PDI}", text)


def daily_sign_html(data: dict, key: str, lang: str, tz: str) -> str:
    """Telegram-HTML body for one sign (Markdown format) or the legacy plain text."""
    entry = data["signs"].get(key) or {}
    if data.get("format") != "md":
        return pick(entry, lang) or ""
    day = date.fromisoformat(data["date"])
    icons = {"general": "🌗", "love": "💞", "money": "💰", "career": "💼", "advice": "🗝"}
    out = []
    for p in entry.get("parts", []):
        txt = _md_inline(localise_daily(p["text"], day, tz, lang))
        if p["label"]:
            out.append(f"{icons.get(p['k'], '•')} <b>{html.escape(p['label'])}</b>\n{txt}")
        else:
            out.append(txt)
    return "\n\n".join(out)


def daily_sign_parts(data: dict, key: str, lang: str, tz: str) -> list[dict]:
    """The same reading as daily_sign_html, cut into its sections for the app's tabs. Empty for the legacy format."""
    if data.get("format") != "md":
        return []
    day = date.fromisoformat(data["date"])
    return [{"k": p["k"], "label": p["label"], "html": _md_inline(localise_daily(p["text"], day, tz, lang)).replace("\n", "<br>")}
            for p in (data["signs"].get(key) or {}).get("parts", [])]


def daily_sign_short(data: dict, key: str, lang: str, tz: str, sentences: int = 2) -> str:
    """Compact text for channel digests: first sentences of the general paragraph."""
    entry = data["signs"].get(key) or {}
    if data.get("format") != "md":
        return pick(entry, lang) or ""
    day = date.fromisoformat(data["date"])
    gen = next((p["text"] for p in entry.get("parts", []) if p["k"] == "general"), "")
    gen = localise_daily(gen, day, tz, lang)
    sent = re.split(r"(?<=[.!؟?])\s+", gen)
    return _md_inline(" ".join(sent[:sentences]))


# ───────────── the short daily message, and no slow planet twice ─────────────
# Saturn, Uranus, Neptune and Pluto stand on the same spot for weeks. The daily file names them for every sign, so
# readers got "Saturn in your house 1" day after day. A slow planet is news once a week; and a sentence that was
# already sent this week is not sent again.

_W0, _W1 = r"(?<![\w])", r"(?![\w])"
SLOW = {"saturn": r"[وبلف]{0,2}زحل|Saturn|Сатурн\w*", "uranus": r"[وبلف]{0,2}[أا]ورانوس|Uranus|Уран(?!и)\w*",
        "neptune": r"[وبلف]{0,2}نبتون|Neptune|Нептун\w*", "pluto": r"[وبلف]{0,2}بلوتو|Pluto|Плутон\w*"}
_SLOW = {k: re.compile(_W0 + f"(?:{v})" + _W1, re.I) for k, v in SLOW.items()}
_CLOCK = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])")
_SENT = re.compile(r"(?<=[.!؟?])\s+(?=\S)")


def slow_in(text: str) -> set[str]:
    return {k for k, r in _SLOW.items() if r.search(text)}


def sentences(text: str) -> list[str]:
    return [x.strip() for x in _SENT.split(text or "") if x.strip()]


def fresh(data: dict, earlier: list[dict]) -> dict:
    """The same day without what this week's days (`earlier`) already said: sentences word for word, and slow planets
    with nothing timed about them. A paragraph never gets empty: then its first sentence that names no slow planet stays."""
    if data.get("format") != "md" or not earlier:
        return data
    out = {**data, "signs": {}}
    for key, entry in data["signs"].items():
        old = [p["text"] for d in earlier for p in (d.get("signs", {}).get(key) or {}).get("parts", [])]
        said = {s for t in old for s in sentences(t)}
        known = slow_in(" ".join(old))
        parts = []
        for p in entry.get("parts", []):
            ss = sentences(p["text"])
            keep = [s for s in ss if s not in said and not (slow_in(s) & known and not _CLOCK.search(s))]
            parts.append({**p, "text": " ".join(keep or [s for s in ss if not slow_in(s)][:1] or ss[:1])})
        out["signs"][key] = {**entry, "parts": parts}
    known = slow_in(" ".join(x for d in earlier for x in d.get("overview", [])))
    lines = [x for x in data.get("overview", []) if not (slow_in(x) & known and not _CLOCK.search(x))]
    out["overview"] = lines or data.get("overview", [])
    return out


def _own(data: dict, key: str, kind: str) -> list[str]:
    """What this sign's paragraph says that the others' don't (most of a day's text is shared by all twelve), slow
    planets left out. All of it when nothing is its own."""
    def text(k):
        return next((p["text"] for p in (data["signs"].get(k) or {}).get("parts", []) if p["k"] == kind), "")
    ss = [s for s in sentences(text(key)) if not slow_in(s)] or sentences(text(key))
    bare = lambda x: re.sub(r"\d+", "#", x)              # noqa: E731  "your house 6" / "your house 7" is still the shared line
    others = {bare(s) for k in data["signs"] if k != key for s in sentences(text(k))}
    return [s for s in ss if bare(s) not in others] or ss


BRIEF_ICON = {"general": "🌗", "love": "💞", "advice": "🗝"}


def daily_brief_html(data: dict, key: str, lang: str, tz: str, limit: int = 230) -> str:
    """The few lines that go out as a message; the whole reading is behind its button, in the app."""
    if data.get("format") != "md":
        t = html.unescape(re.sub(r"<[^>]+>", "", pick(data["signs"].get(key) or {}, lang) or ""))
        ss, out = sentences(t), ""
        for s in ss:
            if out and len(out) + len(s) > limit * 1.6:
                break
            out = f"{out} {s}".strip()
        return html.escape(out, quote=False)
    day = date.fromisoformat(data["date"])
    lines = []
    for kind, icon in BRIEF_ICON.items():
        own = _own(data, key, kind)
        if not own:
            continue
        t = own[0]
        if kind == "general" and len(own) > 1 and len(t) + len(own[1]) <= limit:
            t += " " + own[1]
        lines.append(f"{icon} " + _md_inline(localise_daily(t, day, tz, lang)))
    return "\n\n".join(lines)


def daily_overview_html(data: dict, lang: str, tz: str) -> str:
    if data.get("format") != "md" or not data.get("overview"):
        return ""
    day = date.fromisoformat(data["date"])
    return "\n".join("• " + _md_inline(localise_daily(x, day, tz, lang)) for x in data["overview"])


# ───────────────────────── weekly ─────────────────────────

WEEKLY_SKIP = ("كيف تُقرأ", "مصادر", "المصادر", "ملاحظات الدشاس", "الدشاس", "Dashas", "Даши", "Дашалар", "بيانات للبوت",
               "How to read", "Sources", "Dasha notes", "Bot data",
               "Как читать", "Источники", "Заметки о дашах", "Данные для бота",
               "Қалай оқу", "Дереккөздер", "Даша туралы", "Бот деректері", "Ботқа арналған")
_DAY_BY_DAY = ("تفصيل الأيام", "يوم بيوم", "день за днём", "day by day", "по дням", "күн сайын", "күндер бойынша")
_ISO = re.compile(r"`(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z)`(?:\s*UTC\b)?")
_DUBAI_COPY = re.compile(r"[،,]\s*" + _DUBAI + r"\s+\d{1,2}:\d{2}(?:\s*\(\d{1,2}/\d{1,2}\))?")
B0, B1 = "\x02", "\x03"  # markers for localised times, turned into <b> after escaping
_DAY_HEAD = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_DUBAI_HM = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})\s+" + _DUBAI)
_DUBAI_SAID = re.compile(r"\s*(?:" + _DUBAI_TIME + r"|بدبي|время\s+Дубая|(?<=\d)\s+Dubai\b)")   # "13:29 بتوقيت دبي", "00:17 بدبي", "13:29 Dubai"
_BARE_HM = re.compile(r"(?<![\d:T(`])(\d{1,2}):(\d{2})(?![\d:Z]|\s*UTC)")


def parse_weekly_md(md: str) -> dict:
    m = re.search(r"```json\s*(\{.*?\})\s*```", md, re.S)
    events = json.loads(m[1]) if m else {}
    rng = re.search(r"\*\*(?:الأسبوع|Week|Неделя|Апта):\*\*[^\n]*?(\d{4}-\d{2}-\d{2})[^\n]*?(\d{4}-\d{2}-\d{2})", md)
    if not rng and not events.get("week_start_utc"):
        raise ValueError("weekly file: missing '**الأسبوع:** من YYYY-MM-DD إلى YYYY-MM-DD'")
    week_start = date.fromisoformat(rng[1]) if rng else date.fromisoformat(events["week_start_utc"][:10])
    week_end = date.fromisoformat(rng[2]) if rng else None
    md_wo_json = md[:m.start()] if m else md
    secs = _sections(md_wo_json, "## ")
    intro = " ".join(ln[1:].strip() for ln in secs[0][1].splitlines() if ln.startswith(">"))
    sections = []
    for title, body in secs[1:]:
        if any(title.startswith(s) for s in WEEKLY_SKIP):
            continue
        if any(w in title.lower() for w in _DAY_BY_DAY):
            days = []
            for dt, db_ in _sections(body, "### ")[1:]:
                dm = _DAY_HEAD.search(dt)
                d = date(int(dm[3]), int(dm[2]), int(dm[1])) if dm else None
                days.append({"title": dt, "day": d.isoformat() if d else None, "body": db_})
            sections.append({"title": title, "days": days})
        else:
            sections.append({"title": title, "body": body})
    return {"format": "md", "source_tz": "Asia/Dubai", "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat() if week_end else None, "intro": intro, "sections": sections,
            "events": events.get("events", []), "week_start_utc": events.get("week_start_utc"),
            "week_end_utc": events.get("week_end_utc")}


def localise_weekly(text: str, tz: str, ref_day: date | None, lang: str = "ar", hm_day: date | None = None) -> str:
    """hm_day: the day a bare "13:29 Dubai" belongs to when the section itself has no day (ref_day None)."""
    hm_day = hm_day or ref_day
    def iso(m):
        dt = datetime.strptime(m[1].replace("Z", "+0000"),
                               "%Y-%m-%dT%H:%M%z" if len(m[1]) == 17 else "%Y-%m-%dT%H:%M:%S%z")
        return f"{B0}{fmt_local(dt, tz, ref_day, lang)}{B1}"
    text = _DUBAI_COPY.sub("", _drop_dubai_parens(text))

    def dubai_hm(m):
        if hm_day is None:
            return m[0]
        src = datetime(hm_day.year, hm_day.month, hm_day.day, int(m[1]), int(m[2]), tzinfo=SOURCE_TZ)
        return f"{B0}{fmt_local(src.astimezone(timezone.utc), tz, ref_day, lang)}{B1}"
    text = _dubai_prose(text, tz, hm_day, lang)
    text = _DUBAI_HM.sub(dubai_hm, text)
    text = _ISO.sub(iso, text)
    text = re.sub(r"\s+UTC\b", "", text)
    text = re.sub(r"\.\.", ".", text)
    text = re.sub("\u2066(" + B0 + "[^" + B1 + "]*" + B1 + ")\u2069", r"\1", text)      # the file wraps its ISO times left-to-right; ours read with the line
    return text


def _dubai_prose(text: str, tz: str, day: date | None, lang: str) -> str:
    """Prose that says a time is Dubai's: every bare clock time in the section is then Dubai's too, so all of them
    move to the reader's zone and the words "Dubai time" go. A sentence that only explains the source's zone goes too."""
    if day is None or not _DUBAI_SAID.search(text):
        return text
    keep = []
    for ln in text.split("\n"):
        parts = re.split(r"(?<=[.!؟?])\s+", ln)
        keep.append(" ".join(p for p in parts if not (_DUBAI_SAID.search(p) and not _BARE_HM.search(p))))

    def conv(m):
        if int(m[1]) > 23 or int(m[2]) > 59:
            return m[0]
        src = datetime(day.year, day.month, day.day, int(m[1]), int(m[2]), tzinfo=SOURCE_TZ)
        return f"{B0}{fmt_local(src.astimezone(timezone.utc), tz, day, lang)}{B1}"
    return _BARE_HM.sub(conv, _DUBAI_SAID.sub("", "\n".join(keep)))


def _links(s: str) -> str:
    """<https://site/long/address> -> a link that shows only the site."""
    return re.sub(r"&lt;(https?://([^\s/&]+)[^\s&]*)&gt;", r'<a href="\1" target="_blank" rel="noopener">\2</a>', s)


def _md_block_html(md: str) -> str:
    """Minimal Markdown (paragraphs, '- ' lists, **bold**) -> HTML for the Mini App."""
    out, items = [], []

    def flush():
        if items:
            out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items.clear()
    for ln in md.splitlines():
        s = ln.strip()
        if not s:
            flush()
            continue
        if s.startswith("- "):
            items.append(_links(_md_inline(s[2:])))
        elif s.startswith(">"):
            flush()
            out.append(f"<p class='note'>{_md_inline(s[1:].strip())}</p>")
        else:
            flush()
            out.append(f"<p>{_links(_md_inline(s))}</p>")
    flush()
    return "".join(out)


def _first_day(body: str) -> date | None:
    """The day a section starts with, so that a bare "13:29 Dubai" in it can be converted too."""
    m = _ISO.search(body)
    return datetime.fromisoformat(m[1].replace("Z", "+00:00")).astimezone(SOURCE_TZ).date() if m else None


def _day_of_title(title: str, week_start: str) -> date | None:
    """"الجمعة 25/12" has no year: take the one that falls next to the start of the week."""
    m, start = re.search(r"(?<!\d)(\d{1,2})/(\d{1,2})(?![\d/])", title), date.fromisoformat(week_start)
    if not m:
        return None
    try:
        return min((date(y, int(m[2]), int(m[1])) for y in (start.year - 1, start.year, start.year + 1)), key=lambda d: abs(d - start))
    except ValueError:
        return None


def weekly_view(data: dict, tz: str, lang: str = "ar") -> dict:
    """Localised, render-ready weekly elections for the Mini App."""
    secs = []
    for s in data["sections"]:
        if s["title"].startswith(WEEKLY_SKIP):           # stored before the skip list knew this title
            continue
        if "days" in s:
            days = []
            for d in s["days"]:
                ref = date.fromisoformat(d["day"]) if d["day"] else _day_of_title(d["title"], data["week_start"])
                days.append({"title": d["title"], "html": _md_block_html(localise_weekly(d["body"], tz, ref, lang))})
            secs.append({"title": s["title"], "days": days})
        else:
            if _DUBAI_SAID.search(s["body"]) and not _ISO.search(s["body"]):      # how the source counts, not a forecast
                s = {**s, "body": " ".join(p for p in re.split(r"(?<=[.!؟?])\s+", s["body"]) if not _DUBAI_SAID.search(p))}
            secs.append({"title": s["title"], "html": _md_block_html(localise_weekly(s["body"], tz, None, lang, _first_day(s["body"])))})
    return {"week_start": data["week_start"], "week_end": data.get("week_end"), "tz": tz,
            "intro": _md_inline(data.get("intro", "")), "sections": secs}


def weekly_is_current(data: dict, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    end = data.get("week_end_utc")
    if end:
        return now < datetime.fromisoformat(end.replace("Z", "+00:00")) + timedelta(days=1)
    we = data.get("week_end") or data["week_start"]
    return now.date() <= date.fromisoformat(we) + timedelta(days=1)


# ───────────────────────── monthly forecast ─────────────────────────

_MONTHS = {
    "يناير": 1, "كانون الثاني": 1, "فبراير": 2, "شباط": 2, "مارس": 3, "آذار": 3, "اذار": 3, "أبريل": 4, "ابريل": 4,
    "نيسان": 4, "مايو": 5, "أيار": 5, "ايار": 5, "يونيو": 6, "حزيران": 6, "يوليو": 7, "تموز": 7, "أغسطس": 8,
    "اغسطس": 8, "آب": 8, "سبتمبر": 9, "أيلول": 9, "ايلول": 9, "أكتوبر": 10, "اكتوبر": 10, "تشرين الأول": 10,
    "نوفمبر": 11, "تشرين الثاني": 11, "ديسمبر": 12, "كانون الأول": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "январь": 1, "января": 1, "февраль": 2, "февраля": 2, "март": 3, "марта": 3, "апрель": 4, "апреля": 4,
    "май": 5, "мая": 5, "июнь": 6, "июня": 6, "июль": 7, "июля": 7, "август": 8, "августа": 8,
    "сентябрь": 9, "сентября": 9, "октябрь": 10, "октября": 10, "ноябрь": 11, "ноября": 11,
    "декабрь": 12, "декабря": 12,
    "қаңтар": 1, "ақпан": 2, "наурыз": 3, "сәуір": 4, "мамыр": 5, "маусым": 6, "шілде": 7, "тамыз": 8,
    "қыркүйек": 9, "қазан": 10, "қараша": 11, "желтоқсан": 12,
}
_PART_KEYS = {"عامة": "general", "general": "general", "عاطفية": "emotional", "emotional": "emotional",
              "مالية": "financial", "financial": "financial", "مهنية": "career", "career": "career",
              "общее": "general", "любовь": "emotional", "чувства": "emotional", "финансы": "financial",
              "деньги": "financial", "карьера": "career", "работа": "career",
              "жалпы": "general", "махаббат": "emotional", "сезім": "emotional", "қаржы": "financial",
              "мансап": "career", "жұмыс": "career"}
_ADVICE = ("نصيحة الشهر", "advice of the month", "month advice", "advice", "совет месяца", "совет",
           "айдың кеңесі", "кеңес")
_OVERVIEW = ("نظرة عامة على الشهر", "month overview", "overview", "обзор месяца", "обзор", "айға шолу", "шолу")
_LABEL = re.compile(r"^\*\*([^*]{1,40}?):\*\*\s*(.*)$")


def _month_of(text: str) -> str | None:
    m = re.search(r"(" + "|".join(sorted(map(re.escape, _MONTHS), key=len, reverse=True)) + r")\s+(\d{4})", text, re.I)
    if m:
        return f"{m[2]}-{_MONTHS[m[1].lower()]:02d}"
    # Kazakh puts the year first: "2026 жылғы желтоқсан"
    m = re.search(r"(\d{4})\s*(?:ж\.|жылғы|жыл)?\s+(" + "|".join(sorted(map(re.escape, _MONTHS), key=len, reverse=True))
                  + r")", text, re.I)
    return f"{m[1]}-{_MONTHS[m[2].lower()]:02d}" if m else None


def _labelled(body: str) -> list[tuple[str, str]]:
    """'**Label:** text' paragraphs -> [(label, text)]; unlabelled paragraphs get label ''."""
    out: list[tuple[str, str]] = []
    for para in re.split(r"\n\s*\n", body.strip()):
        p = " ".join(x.strip() for x in para.splitlines() if x.strip())
        if not p:
            continue
        m = _LABEL.match(p)
        out.append((m[1].strip(), m[2].strip()) if m else ("", p))
    return out


def parse_monthly_md(md: str) -> dict:
    """Monthly forecast Markdown (Arabic or English) -> render-ready dict:
    {format, month 'YYYY-MM', title, period, notes[], overview (html), signs{key: {overview, weeks[], advice}}}"""
    top = _sections(md, "# ")
    title = next((t for t, _ in top if t), "")
    month = _month_of(title) or _month_of(md[:600])
    if not month:
        raise ValueError("monthly file: can't find the month (e.g. 'ديسمبر 2026' / 'December 2026')")
    secs = _sections(md, "## ")
    pre = secs[0][1]
    period, notes = "", []
    for lab, txt in _labelled(pre):
        if lab.lower() in ("الفترة", "period", "период", "кезең"):
            period = _md_inline(txt)
        elif txt.startswith(">"):
            notes.append(_md_inline(txt.lstrip("> ").strip()))
        elif lab == "" and txt.startswith("*") and not txt.startswith("**"):
            # calculation note; drop the pointer to the other-language file
            t = txt.strip("* ").strip()
            t = " ".join(x for x in re.split(r"(?<=\.)\s+", t) if ".md" not in x)
            notes.append(_md_inline(t))
    overview, signs = "", {}
    for t, body in secs[1:]:
        key = _AR_SIGN.get(t.strip()) or _AR_SIGN.get(t.strip().title())
        if not key:
            if not overview and any(w in t.lower() for w in _OVERVIEW_WORDS):
                overview = _md_block_html(body)
            continue
        weeks_raw = _sections(body, "### ")
        s_over, advice, weeks = "", "", []
        for lab, txt in _labelled(weeks_raw[0][1]):
            if lab.lower() in _OVERVIEW or (lab == "" and not s_over):
                s_over = _md_inline(txt)
            elif lab.lower() in _ADVICE:
                advice = _md_inline(txt)
        for wt, wb in weeks_raw[1:]:
            parts = []
            for lab, txt in _labelled(wb):
                if lab.lower() in _ADVICE:
                    advice = _md_inline(txt)
                elif lab:
                    parts.append({"k": _PART_KEYS.get(lab.lower(), ""), "label": lab, "text": _md_inline(txt)})
                elif txt.startswith(">"):
                    parts.append({"k": "note", "label": "", "text": _md_inline(txt.lstrip("> "))})
            weeks.append({"title": _md_inline(wt), "parts": parts})
        signs[key] = {"overview": s_over, "weeks": weeks, "advice": advice}
    if len(signs) != 12:
        raise ValueError(f"monthly file has {len(signs)} signs, expected 12")
    title = re.sub(r"\s*\((?:English|Arabic|بالعربي|بالإنجليزي|Русский|на русском|Қазақша)\)", "", title)
    return {"format": "md", "month": month, "title": _md_inline(title), "period": period, "notes": notes,
            "overview": overview, "signs": signs}
