"""Astrocartography world map as SVG (own drawing: no map tiles, no outside service).

Equirectangular projection on a 360 × 160 grid: x = longitude + 180, y = 80 − latitude, so the map
covers latitudes −80…80. The land outline is Natural Earth's 1:110m land (public domain), prebuilt
into web/world-land.json; the Mini App draws the same projection in the browser."""
from __future__ import annotations

import json
from functools import lru_cache
from html import escape
from pathlib import Path

from .names import PLANETS

W, H = 360, 160
LAND_FILE = Path(__file__).resolve().parents[2] / "web" / "world-land.json"
FONT = "Readex Pro, Noto Sans Arabic, DejaVu Sans, Noto Sans Symbols, sans-serif"

COLORS = {
    "dark": {"sun": "#f2c14e", "moon": "#d7dde8", "mercury": "#9fd36b", "venus": "#f59ac0", "mars": "#ef6a5b",
             "jupiter": "#b085f5", "saturn": "#c9a27a", "uranus": "#4fd6e0", "neptune": "#5aa9f5", "pluto": "#a3acc2"},
    "light": {"sun": "#c48a00", "moon": "#6b7686", "mercury": "#4f8a1f", "venus": "#c2407a", "mars": "#c62f22",
              "jupiter": "#6c3fc4", "saturn": "#8a5b2e", "uranus": "#00838f", "neptune": "#1565c0", "pluto": "#59607a"},
}
BG = {"dark": {"sea": "#0f1629", "land": "#22305a", "edge": "#33427a", "grid": "#1b2647", "text": "#e9e4d8",
               "pin": "#e2b866"},
      "light": {"sea": "#eef2f7", "land": "#d9d1bf", "edge": "#c2b89f", "grid": "#e1e6ee", "text": "#1f2233",
                "pin": "#a5741c"}}
DASH = {"mc": "", "ic": "3 2", "asc": "", "dsc": "1.2 1.6"}


@lru_cache(maxsize=1)
def land_path() -> str:
    return json.loads(LAND_FILE.read_text())["d"]


def xy(lat: float, lon: float) -> tuple[float, float]:
    return round(lon + 180.0, 2), round(80.0 - max(-80.0, min(80.0, lat)), 2)


def _polylines(points: list[list[float]]) -> list[str]:
    """Split a south-to-north line where it crosses ±180° and turn each piece into path data."""
    pieces, cur, prev = [], [], None
    for lat, lon in points:
        if abs(lat) > 80.0:
            continue
        if prev is not None and abs(lon - prev) > 180.0:
            if len(cur) > 1:
                pieces.append(cur)
            cur = []
        cur.append(xy(lat, lon))
        prev = lon
    if len(cur) > 1:
        pieces.append(cur)
    return ["M" + "L".join(f"{x:g} {y:g}" for x, y in p) for p in pieces]


def line_paths(lines: dict) -> list[dict]:
    """[{planet, angle, d}] in the map's coordinates, for the SVG here and for the Mini App."""
    out = []
    for p, ln in lines.items():
        for a in ("mc", "ic"):
            x = round(ln[a] + 180.0, 2)
            out.append({"planet": p, "angle": a, "d": f"M{x:g} 0L{x:g} {H}"})
        for a in ("asc", "dsc"):
            for d in _polylines(ln[a]):
                out.append({"planet": p, "angle": a, "d": d})
    return out


def map_svg(lines: dict, theme: str = "dark", pins: list[dict] | None = None, title: str = "",
            only: set[str] | None = None) -> str:
    """Full map: sea, land, graticule, the lines (all, or only some planets) and optional city pins
    ({lat, lng, label}). Scales cleanly; the PNG for the chat is rendered from it."""
    t = "light" if theme == "light" else "dark"
    bg, col = BG[t], COLORS[t]
    top = 14 if title else 0
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {-top} {W} {H + top + 12}" '
             f'width="{W * 4}" height="{(H + top + 12) * 4}" font-family="{FONT}">',
             f'<rect x="0" y="{-top}" width="{W}" height="{H + top + 12}" fill="{bg["sea"]}"/>']
    grid = "".join(f"M{x} 0V{H}" for x in range(0, W + 1, 30)) + "".join(f"M0 {y}H{W}" for y in range(20, H, 20))
    parts.append(f'<path d="{grid}" stroke="{bg["grid"]}" stroke-width=".3" fill="none"/>')
    parts.append(f'<path d="{land_path()}" fill="{bg["land"]}" stroke="{bg["edge"]}" stroke-width=".25" '
                 f'fill-rule="nonzero"/>')
    for ln in line_paths(lines):
        if only and ln["planet"] not in only:
            continue
        dash = f' stroke-dasharray="{DASH[ln["angle"]]}"' if DASH[ln["angle"]] else ""
        parts.append(f'<path d="{ln["d"]}" stroke="{col[ln["planet"]]}" stroke-width=".7" fill="none" '
                     f'stroke-linecap="round" opacity=".95"{dash}/>')
    # glyphs at the top of each MC line and the bottom of each IC line
    for p, ln in lines.items():
        if only and p not in only:
            continue
        g = PLANETS[p][0]
        for a, y in (("mc", 6), ("ic", H - 2)):
            x = ln[a] + 180.0
            parts.append(f'<text x="{x:.1f}" y="{y}" font-size="6" text-anchor="middle" fill="{col[p]}" '
                         f'stroke="{bg["sea"]}" stroke-width=".8" paint-order="stroke">{g}</text>')
    for pin in pins or []:
        x, y = xy(pin["lat"], pin["lng"])
        parts.append(f'<circle cx="{x}" cy="{y}" r="1.6" fill="{bg["pin"]}" stroke="{bg["sea"]}" stroke-width=".5"/>')
        if pin.get("label"):
            parts.append(f'<text x="{x + 2.4:.1f}" y="{y + 1.6:.1f}" font-size="4.5" fill="{bg["text"]}" '
                         f'stroke="{bg["sea"]}" stroke-width=".8" paint-order="stroke">{escape(pin["label"])}</text>')
    if title:
        parts.append(f'<text x="{W / 2}" y="{-4}" font-size="7" text-anchor="middle" fill="{bg["text"]}">'
                     f'{escape(title)}</text>')
    # legend: line styles
    parts.append(_legend(bg, t))
    parts.append("</svg>")
    return "".join(parts)


def _legend(bg: dict, t: str) -> str:
    y = H + 7.5
    items = [("MC", ""), ("IC", DASH["ic"]), ("ASC", ""), ("DSC", DASH["dsc"])]
    out, x = [], 6
    for label, dash in items:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<path d="M{x} {y - 1.5}h10" stroke="{bg["text"]}" stroke-width=".6"{d}/>'
                   f'<text x="{x + 12}" y="{y}" font-size="4.2" fill="{bg["text"]}">{label}</text>')
        x += 32
    return "".join(out)
