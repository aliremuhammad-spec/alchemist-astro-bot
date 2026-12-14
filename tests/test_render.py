"""The western and synastry wheels use the app's palette, not kerykeion's stock colours."""
import re

import pytest

from app.astro.engine import BirthInput, compute
from app.astro.render import WHEEL_PALETTES, synastry_wheel_svg, western_wheel_svg

# kerykeion stock colours that clashed with the app (sky blue, pink, orange, red, purple)
STOCK = {"#38bdf8", "#f792c6", "#a3abfa", "#ff7200", "#ffb880", "#b4d6f8", "#1473d6",
         "#dc0000", "#510060", "#fb7085", "#627cad", "#81818d", "#f4f4f5"}

A = BirthInput("T", 1993, 4, 6, 16, 35, True, 35.52, 35.79, "Asia/Damascus")
B = BirthInput("B", 1995, 5, 15, 14, 30, True, 33.51, 36.27, "Asia/Damascus")


def _colours(svg):
    return {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", svg)}


def _allowed(theme):
    p = WHEEL_PALETTES[theme]
    return set(p["base"].values()) | set(p["modern"].values()) | set(p["sign_bg"]) | set(p["sign_icon"])


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_wheel_uses_brand_palette_only(theme):
    svg = western_wheel_svg(compute(A), theme)
    assert "var(--" not in svg and "<style" not in svg
    used = _colours(svg)
    assert not used & STOCK
    assert used <= _allowed(theme), used - _allowed(theme)
    # each element tints its signs: fire, earth, air, water all present
    assert set(WHEEL_PALETTES[theme]["sign_bg"]) <= used


def test_wheel_themes_differ():
    c = compute(A)
    assert WHEEL_PALETTES["dark"]["base"]["kerykeion-color-base-100"] in western_wheel_svg(c, "dark")
    assert WHEEL_PALETTES["light"]["base"]["kerykeion-color-base-100"] in western_wheel_svg(c, "light")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_synastry_wheel_uses_brand_palette(theme):
    from app.astro.synastry import compute_synastry
    svg = synastry_wheel_svg(compute_synastry(A, B)["_data"], theme)
    assert "var(--" not in svg
    assert not _colours(svg) & STOCK
