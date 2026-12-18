"""SVG rendering: western wheel (kerykeion) and Indian North/South square charts (own SVG)."""
from __future__ import annotations

import shutil
import subprocess
from html import escape

from kerykeion import ChartDrawer
from kerykeion.utilities.core import inline_css_variables_in_svg

from .names import SIGNS, VEDIC_SHORT, name_lang, nakshatra_name

FONT = "Readex Pro, Noto Sans Arabic, Noto Naskh Arabic, DejaVu Sans, Arial, sans-serif"
LRI, PDI = "⁦", "⁩"  # isolate numbers inside Arabic text

THEMES = {
    "dark": {"bg": "#0f1629", "line": "#c9a45c", "grid": "#3a4466", "text": "#e9e4d8",
             "muted": "#9aa3bf", "accent": "#e2b866", "asc": "#e2b866", "panel": "#141d36"},
    "light": {"bg": "#fbf8f1", "line": "#8a6a2c", "grid": "#d8cdb5", "text": "#1f2233",
              "muted": "#6b6f80", "accent": "#a5741c", "asc": "#a5741c", "panel": "#f3eee2"},
}


# Brand palettes for the western wheel. Kerykeion's own themes (sky blue, pink,
# orange) clash with the app's ink, brass and verdigris, so we override its CSS
# variables before inlining them. Signs cycle fire, earth, air, water.
_FIRE, _EARTH, _AIR, _WATER = 0, 1, 2, 3
WHEEL_PALETTES = {
    "dark": {
        "base": {
            "kerykeion-chart-color-paper-0": "#e9e4d8",
            "kerykeion-chart-color-paper-1": "#0f1629",
            "kerykeion-color-base-100": "#0f1629",
            "kerykeion-color-base-200": "#121a31",
            "kerykeion-color-base-300": "#18213d",
            "kerykeion-color-base-content": "#e9e4d8",
            "kerykeion-color-neutral": "#3a4466",
            "kerykeion-color-neutral-content": "#e9e4d8",
            "kerykeion-color-primary": "#9fb4e0",    # Mercury, Jupiter, Neptune
            "kerykeion-color-secondary": "#b9bfd6",  # Moon, Saturn, minor aspects
            "kerykeion-color-accent": "#d8a08f",     # Venus, Uranus
            "kerykeion-color-warning": "#e2b866",    # Sun, Mars, nodes
            "kerykeion-color-success": "#4fb796",    # easy aspects
            "kerykeion-color-error": "#d9806f",      # hard aspects
        },
        "modern": {"planet-ring": "#18203b", "planet-ring-outer": "#141c34", "house-ring": "#1f2947",
                   "stroke": "#3a4466", "cusp": "#8f7a4e", "cusp-dim": "#3a4466",
                   "cusp-dim-outer": "#343e5e", "retrograde": "#d9806f", "stationary": "#e2b866",
                   "indicator": "#9ba3c2"},
        "sign_bg": ("#3a2e1c", "#2c2f22", "#1f2a47", "#163731"),
        "sign_icon": ("#e2b866", "#c2b48a", "#a9b6e0", "#6fcfae"),
    },
    "light": {
        "base": {
            "kerykeion-chart-color-paper-0": "#1f2233",
            "kerykeion-chart-color-paper-1": "#fbf8f1",
            "kerykeion-color-base-100": "#fbf8f1",
            "kerykeion-color-base-200": "#f5f0e4",
            "kerykeion-color-base-300": "#ede6d4",
            "kerykeion-color-base-content": "#1f2233",
            "kerykeion-color-neutral": "#8a7a5a",
            "kerykeion-color-neutral-content": "#1f2233",
            "kerykeion-color-primary": "#3d5a8a",
            "kerykeion-color-secondary": "#5d6478",
            "kerykeion-color-accent": "#a8584a",
            "kerykeion-color-warning": "#8a6a2c",
            "kerykeion-color-success": "#1a6f58",
            "kerykeion-color-error": "#b2493a",
        },
        "modern": {"planet-ring": "#f5f0e4", "planet-ring-outer": "#efe8d8", "house-ring": "#ece4d0",
                   "stroke": "#d6cdb8", "cusp": "#8a7a5a", "cusp-dim": "#d6cdb8",
                   "cusp-dim-outer": "#cfc5ae", "retrograde": "#b2493a", "stationary": "#8a6a2c",
                   "indicator": "#6b6f80"},
        "sign_bg": ("#ecdcb4", "#e0d9c2", "#dde2ef", "#cfe7df"),
        "sign_icon": ("#7a5a1c", "#5e5236", "#3f4a73", "#1a6f58"),
    },
}


# Which palette role each wheel element takes (same grouping as kerykeion's
# dark theme). Applied to both themes so the light wheel loses its stock reds,
# purples and greens too.
_ROLES = {
    "warning": "sun mars true-node mean-node first-house tenth-house seventh-house fourth-house "
               "vesta earth sedna kronos earth-percentage fixed-percentage fixed-star-default",
    "primary": "mercury jupiter neptune pallas east-point makemake quaoar zeus vulkanus air-percentage "
               "houses-transit-line",
    "secondary": "quintile biquintile quincunx moon saturn pluto chiron mean-lilith true-lilith "
                 "interpolated-lilith white-moon vertex pholus ixion cupido apollon poseidon anti-vertex "
                 "water-percentage",
    "accent": "venus uranus ceres juno haumea orcus hades admetos pars-amoris fire-percentage "
              "midpoint-default",
    "success": "conjunction semi-sextile sextile trine pars-spiritus pars-fortunae pars-fidei "
               "cardinal-percentage",
    "error": "semi-square square sesquiquadrate opposition eris mutable-percentage",
    "neutral": "zodiac-radix-ring-0 zodiac-radix-ring-1 zodiac-radix-ring-2 houses-radix-line "
               "zodiac-transit-ring-0 zodiac-transit-ring-1 zodiac-transit-ring-2 zodiac-transit-ring-3",
    "base-content": "house-number",
}


def _wheel_overrides(theme: str) -> str:
    pal = WHEEL_PALETTES["dark" if theme == "dark" else "light"]
    css = dict(pal["base"])
    css.update({f"kerykeion-modern-{k}": v for k, v in pal["modern"].items()})
    for role, names in _ROLES.items():
        for n in names.split():
            css[f"kerykeion-chart-color-{n}"] = pal["base"][f"kerykeion-color-{role}"]
    for i in range(12):
        css[f"kerykeion-modern-zodiac-bg-{i}"] = pal["sign_bg"][i % 4]
        css[f"kerykeion-chart-color-zodiac-icon-{i}"] = pal["sign_icon"][i % 4]
        css[f"kerykeion-chart-color-zodiac-bg-{i}"] = pal["base"][f"kerykeion-color-base-{200 + 100 * (i % 2)}"]
    css["kerykeion-modern-zodiac-bg-opacity"] = "1"
    return "<style>:root{" + "".join(f"--{k}: {v};" for k, v in css.items()) + "}</style>"


def western_wheel_svg(chart: dict, theme: str = "dark") -> str:
    subj = chart["_subjects"]["western_data"]
    d = ChartDrawer(subj, theme="dark" if theme == "dark" else "classic",
                    transparent_background=False)
    return _branded(d, theme)


def _branded(drawer: ChartDrawer, theme: str) -> str:
    svg = drawer.generate_wheel_only_svg_string(remove_css_variables=False)
    if "</style>" not in svg:  # nothing to override
        return drawer.generate_wheel_only_svg_string(remove_css_variables=True)
    # a later definition wins when kerykeion inlines the variables
    svg = svg.replace("</style>", "</style>" + _wheel_overrides(theme), 1)
    return inline_css_variables_in_svg(svg)


def _placements(chart: dict, lang: str, varga: dict | None = None) -> tuple[int | None, dict[int, list[str]]]:
    v = chart["vedic"]
    labels = VEDIC_SHORT[name_lang(lang)]
    by_sign: dict[int, list[str]] = {i: [] for i in range(12)}
    if varga:  # divisional chart: signs only, no degrees
        for key, p in varga["points"].items():
            by_sign[p["sign"]].append(labels[key] + (" R" if p["retro"] and "node" not in key else ""))
        return varga["lagna"], by_sign
    asc = v["lagna"]["sign"] if v["lagna"] else None
    for key, p in v["points"].items():
        txt = f"{labels[key]} {LRI}{int(p['deg'])}°{PDI}"
        if p["retro"] and "node" not in key:
            txt += " R"
        by_sign[p["sign"]].append(txt)
    return asc, by_sign


def _lines(cx, cy, lines, size, fill, weight="400"):
    out, n = [], len(lines)
    y0 = cy - (n - 1) * size * 0.62
    for i, t in enumerate(lines):
        out.append(f'<text x="{cx:.1f}" y="{y0 + i * size * 1.24:.1f}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="middle" dominant-baseline="middle" fill="{fill}">{escape(t)}</text>')
    return "".join(out)


def _frame(body: str, c: dict, size: int = 440) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
            f'font-family="{FONT}"><rect width="100%" height="100%" rx="18" fill="{c["bg"]}"/>{body}</svg>')


# North Indian: houses fixed, signs rotate. (text centre, sign-number position)
_NORTH = {
    1: ((200, 96), (200, 172)), 2: ((100, 40), (100, 82)), 3: ((40, 100), (82, 100)),
    4: ((100, 200), (172, 200)), 5: ((40, 300), (82, 300)), 6: ((100, 360), (100, 318)),
    7: ((200, 304), (200, 228)), 8: ((300, 360), (300, 318)), 9: ((360, 300), (318, 300)),
    10: ((300, 200), (228, 200)), 11: ((360, 100), (318, 100)), 12: ((300, 40), (300, 82)),
}


def north_indian_svg(chart: dict, lang: str = "ar", theme: str = "dark", varga: dict | None = None) -> str:
    c = THEMES[theme]
    asc, by_sign = _placements(chart, lang, varga)
    asc_sign = asc if asc is not None else chart["vedic"]["points"]["moon"]["sign"]
    b = [f'<g transform="translate(20,20)">',
         f'<rect width="400" height="400" rx="6" fill="{c["panel"]}" stroke="{c["line"]}" stroke-width="2"/>',
         f'<path d="M0,0 L400,400 M400,0 L0,400" stroke="{c["line"]}" stroke-width="1.3"/>',
         f'<path d="M200,0 L400,200 L200,400 L0,200 Z" stroke="{c["line"]}" stroke-width="1.3" fill="none"/>']
    for house, ((tx, ty), (sx, sy)) in _NORTH.items():
        sign = (asc_sign + house - 1) % 12
        b.append(f'<text x="{sx}" y="{sy}" font-size="12" text-anchor="middle" dominant-baseline="middle" '
                 f'fill="{c["muted"]}">{sign + 1}</text>')
        lines = list(by_sign[sign])
        if house == 1:
            lines.insert(0, _ASC_LABEL[name_lang(lang)] if asc is not None else _MOON_LABEL[name_lang(lang)])
        size = 13 if len(lines) <= 3 else 11
        b.append(_lines(tx, ty, lines, size, c["text"]))
    b.append("</g>")
    return _frame("".join(b), c)


_ASC_LABEL = {"ar": "الطالع", "en": "Asc", "ru": "Асц", "kk": "Асц"}
_MOON_LABEL = {"ar": "القمر", "en": "Moon ↑", "ru": "Луна ↑", "kk": "Ай ↑"}

_SOUTH_POS = {11: (0, 0), 0: (0, 1), 1: (0, 2), 2: (0, 3), 3: (1, 3), 4: (2, 3),
              5: (3, 3), 6: (3, 2), 7: (3, 1), 8: (3, 0), 9: (2, 0), 10: (1, 0)}


def south_indian_svg(chart: dict, lang: str = "ar", theme: str = "dark", varga: dict | None = None) -> str:
    c = THEMES[theme]
    asc, by_sign = _placements(chart, lang, varga)
    names = SIGNS[name_lang(lang)]
    s = 100
    b = ['<g transform="translate(20,20)">']
    for sign, (r, col) in _SOUTH_POS.items():
        x, y = col * s, r * s
        b.append(f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="{c["panel"]}" '
                 f'stroke="{c["line"]}" stroke-width="1.3"/>')
        b.append(f'<text x="{x + s / 2}" y="{y + 14}" font-size="10" text-anchor="middle" '
                 f'fill="{c["muted"]}">{escape(names[sign])}</text>')
        lines = list(by_sign[sign])
        if asc is not None and sign == asc:
            b.append(f'<path d="M{x},{y + 22} L{x + 22},{y} L{x},{y} Z" fill="{c["asc"]}"/>')
            lines.insert(0, _ASC_LABEL[name_lang(lang)])
        size = 12 if len(lines) <= 3 else 10.5
        b.append(_lines(x + s / 2, y + s / 2 + 8, lines, size, c["text"]))
    # centre panel
    m = chart["meta"]
    nak = chart["vedic"]["moon_nakshatra"]
    nak_name = nakshatra_name(nak["name"], lang, nak.get("name_ar", ""))
    moon_line = {"ar": "\u202b" + f"نكشترا القمر: {nak_name} (بادا {nak['pada']})" + "\u202c",
                 "ru": f"Луна: {nak_name}, пада {nak['pada']}",
                 "kk": f"Ай: {nak_name}, пада {nak['pada']}"}.get(lang, f"Moon: {nak_name} pada {nak['pada']}")
    centre = [m.get("name") or "", m["local"], m.get("city") or "", moon_line]
    b.append(f'<rect x="{s + 1}" y="{s + 1}" width="{2 * s - 2}" height="{2 * s - 2}" fill="{c["bg"]}"/>')
    b.append(_lines(2 * s, 2 * s - 10, [t for t in centre if t], 12.5, c["text"]))
    tag = f"D{varga['n']} · Lahiri" if varga else "Lahiri · Whole Sign"
    b.append(f'<text x="{2 * s}" y="{3 * s - 14}" font-size="10" text-anchor="middle" fill="{c["accent"]}">'
             f'{tag}</text>')
    b.append(f'<rect width="400" height="400" fill="none" stroke="{c["line"]}" stroke-width="2"/>')
    b.append("</g>")
    return _frame("".join(b), c)


def indian_svg(chart: dict, style: str, lang: str, theme: str, varga: dict | None = None) -> str:
    return (south_indian_svg if style == "south" else north_indian_svg)(chart, lang, theme, varga)


def synastry_wheel_svg(dual_data, theme: str = "dark") -> str:
    d = ChartDrawer(dual_data, theme="dark" if theme == "dark" else "classic")
    return _branded(d, theme)


def svg_to_png(svg: str, width: int = 1000) -> bytes | None:
    exe = shutil.which("rsvg-convert")
    if not exe:
        return None
    r = subprocess.run([exe, "-w", str(width), "-f", "png"], input=svg.encode(),
                       capture_output=True, timeout=30)
    return r.stdout if r.returncode == 0 else None
