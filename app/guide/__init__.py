"""The user guide: an illustrated PDF in Arabic, English, Russian and Kazakh that people ask for from the app or /guide.

The PDFs are built ahead of time (`python scripts/build_guide.py`) and committed under app/guide/pdf/, so the
free Render instance never runs WeasyPrint for them. Sending reuses Telegram's file_id after the first upload.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

from .content import GUIDE

HERE = Path(__file__).parent
PDF_DIR = HERE / "pdf"
SHOTS = HERE / "shots"
LANGS = ("ar", "en", "ru", "kk")


def _lang(lang: str) -> str:
    return lang if lang in GUIDE else "ar"


def pdf_path(lang: str) -> Path:
    return PDF_DIR / f"alchemist-guide-{_lang(lang)}.pdf"


def filename(lang: str) -> str:
    return _FILENAME[_lang(lang)]


_FILENAME = {"ar": "دليل-الخيميائي.pdf", "en": "The-Alchemist-guide.pdf",
             "ru": "The-Alchemist-rukovodstvo.pdf", "kk": "The-Alchemist-nusqaulyq.pdf"}


CAPTION = {
    "ar": "📘 <b>دليل استخدام الخيميائي</b>\nكل شي بالتطبيق خطوة بخطوة. احفظه وارجعله وقت ما بدك.",
    "en": "📘 <b>The Alchemist user guide</b>\nEverything in the app, step by step. Keep it for later.",
    "ru": "📘 <b>Руководство пользователя The Alchemist</b>\nВсё о приложении по шагам. Сохрани, чтобы вернуться позже.",
    "kk": "📘 <b>The Alchemist пайдаланушы нұсқаулығы</b>\nҚолданба туралы бәрі қадам-қадаммен. Кейін оралу үшін сақтап қойыңыз.",
}


_file_ids: dict[str, str] = {}   # Telegram file_id per language after the first upload


async def send(bot, chat_id: int, lang: str) -> None:
    """Send the guide PDF in `lang` to a chat. Reuses Telegram's file_id so the file is uploaded once per run."""
    from aiogram.types import BufferedInputFile
    lang = _lang(lang)         # unknown codes get Arabic
    fid = _file_ids.get(lang)
    if fid:
        try:
            await bot.send_document(chat_id, fid, caption=CAPTION[lang])
            return
        except Exception:
            _file_ids.pop(lang, None)
    msg = await bot.send_document(chat_id, BufferedInputFile(pdf_path(lang).read_bytes(), filename(lang)),
                                  caption=CAPTION[lang])
    doc = getattr(msg, "document", None)
    if doc is not None and getattr(doc, "file_id", None):
        _file_ids[lang] = doc.file_id


# ───────────── building (local / CI only) ─────────────

def _ltr(s: str) -> str:
    return f'<span class="ltr">⁦{escape(s)}⁩</span>'


def _fill(s: str, bot: str) -> str:
    s = re.sub(r"(?<![\w<])/([a-z]+)", '<span class="ltr">\u2066/\\1\u2069</span>', s)   # keep /commands left-to-right in Arabic text
    return s.replace("{bot}", _ltr("@" + bot))


def shot_file(lang: str, name: str) -> Path:
    """The picture for a language: its own, else the English app (ru/kk read left to right), else the Arabic one."""
    for code in (lang, "en", "ar") if lang != "ar" else ("ar",):
        f = SHOTS / f"{code}_{name}.jpg"
        if f.exists():
            return f
    return SHOTS / f"ar_{name}.jpg"


def _shot(lang: str, name: str) -> str:
    f = shot_file(lang, name)
    return f'<figure class="phone"><img src="{f.as_uri()}" alt=""></figure>'


SIGIL = """<svg class="sigil" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#d9a441">
<circle cx="100" cy="100" r="92" stroke-width="0.8"/><circle cx="100" cy="100" r="84" stroke-width="0.4"/>
<circle cx="100" cy="100" r="58" stroke-width="1.2"/>
<path d="M100 22 L167.5 139 L32.5 139 Z" stroke-width="1"/><path d="M100 178 L32.5 61 L167.5 61 Z" stroke-width="1"/>
<circle cx="100" cy="100" r="16" stroke-width="1.4"/><circle cx="100" cy="100" r="2.5" fill="#d9a441"/>
<g stroke-width="0.6">""" + "".join(
    f'<line x1="100" y1="8" x2="100" y2="16" transform="rotate({i * 30} 100 100)"/>' for i in range(12)) + "</g></svg>"


def build_html(lang: str, bot: str = "TheAlchemistAstroBot", instagram: str = "the.alchemist.astro") -> str:
    lang = _lang(lang)
    g = GUIDE[lang]
    f = lambda s: _fill(s, bot)  # noqa: E731
    secs = g["sections"]

    cover = f"""<section class="cover">
<div class="cv-brand">{escape(g['brand'])}</div>{SIGIL}
<div class="cv-kicker">{escape(g['kicker'])}</div>
<h1 class="cv-title">{escape(g['brand'])}</h1>
<p class="cv-tag">{escape(g['tagline'])}</p>
<div class="cv-phones">{_shot(lang, 'match_pick')}{_shot(lang, 'chart_top')}{_shot(lang, 'today')}</div>
<div class="cv-bot">{_ltr('@' + bot)}</div></section>"""

    toc_rows = "".join(
        f'<li><a href="#s{i}"><span class="pg" data-t="#s{i}"></span><span class="tn">{i:02d}</span><span class="tt">{escape(s["title"])}'
        f'{" <em>" + escape(g["premium"]) + "</em>" if s.get("premium") else ""}</span></a></li>'
        for i, s in enumerate(secs, 1))
    toc_rows += (f'<li><a href="#cmd"><span class="pg" data-t="#cmd"></span><span class="tn">{len(secs) + 1:02d}</span>'
                 f'<span class="tt">{escape(g["commands_title"])}</span></a></li>')
    toc = f'<section class="toc"><h2>{escape(g["contents"])}</h2><ol>{toc_rows}</ol></section>'

    body = []
    for i, s in enumerate(secs, 1):
        shots = s.get("shots", [])
        figs = "".join(_shot(lang, n) for n in shots)
        tag = f'<span class="tag">✦ {escape(g["premium"])}</span>' if s.get("premium") else ""
        steps = "".join(f"<li>{f(x)}</li>" for x in s.get("steps", []))
        bullets = "".join(f"<li>{f(x)}</li>" for x in s.get("bullets", []))
        notes = "".join(f'<div class="note">{f(x)}</div>' for x in s.get("notes", []))
        terms = "".join(f'<div class="term"><dt>{escape(a)}</dt><dd>{f(b)}</dd></div>' for a, b in s.get("terms", []))
        faq = "".join(f'<div class="qa"><p class="q">{f(a)}</p><p class="a">{f(b)}</p></div>' for a, b in s.get("faq", []))
        # beside one picture the steps alone fill the column; the list goes under both, or the block outgrows the page
        below = ""
        if len(shots) == 1 and steps and bullets and not s.get("premium"):
            below, bullets = f"<ul class=dots>{bullets}</ul>", ""
        text = (f'{"<ul class=dots>" + bullets + "</ul>" if bullets and steps and s.get("premium") else ""}'
                f'{"<ol class=steps>" + steps + "</ol>" if steps else ""}'
                f'{"<ul class=dots>" + bullets + "</ul>" if bullets and not (steps and s.get("premium")) else ""}'
                f'{"<dl class=terms>" + terms + "</dl>" if terms else ""}'
                f'{"<div class=faq>" + faq + "</div>" if faq else ""}')
        shots_html = f'<div class="shots n{len(shots)}">{figs}</div>' if shots else ""
        inner = (f'<div class="side">{shots_html}<div class="txt">{text}</div></div>{below}{notes}' if len(shots) == 1
                 else f'{shots_html}<div class="txt">{text}</div>{notes}')
        body.append(f"""<section class="sec" id="s{i}">
<div class="sh"><span class="num">{i:02d}</span><div><h2>{escape(s['title'])}</h2>{tag}</div></div>
<p class="lead">{f(s['lead'])}</p>{inner}</section>""")

    rows = "".join(f'<tr><td class="c">{_ltr(c)}</td><td>{escape(d)}</td></tr>' for c, d in g["commands"])
    cmds = f"""<section class="sec last" id="cmd">
<div class="sh"><span class="num">{len(secs) + 1:02d}</span><div><h2>{escape(g['commands_title'])}</h2></div></div>
<p class="lead">{escape(g['commands_lead'])}</p><table class="cmds">{rows}</table>
<div class="note inline"><b>{escape(g['inline_h'])}</b> {f(g['inline'])}</div>
<div class="end">{SIGIL}<div class="end-brand">{escape(g['brand'])}</div>
<div class="end-links">{_ltr('@' + bot)} · {escape(g['follow'])} {_ltr('instagram.com/' + instagram)}</div>
<p class="disc">{escape(g['disc'])}</p></div></section>"""

    css = (HERE / "guide.css").read_text(encoding="utf-8")
    running = f'<div class="running"><span>{escape(g["brand"])}</span><span>{escape(g["kicker"])}</span></div>'
    return (f'<!DOCTYPE html><html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}"><head><meta charset="utf-8">'
            f'<title>{escape(g["kicker"])} · {escape(g["brand"])}</title><style>{css}</style></head>'
            f'<body class="{lang}">{running}{cover}{toc}{"".join(body)}{cmds}</body></html>')


def build_pdf(lang: str, **kw) -> bytes:
    from weasyprint import HTML
    return HTML(string=build_html(lang, **kw), base_url=str(HERE)).write_pdf()
