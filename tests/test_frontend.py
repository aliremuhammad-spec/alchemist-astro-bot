"""Static checks on the Mini App files for problems a browser test would catch late."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")


def test_buttons_keep_their_button_role():
    # role=listitem on a <button> hides it from screen readers as a button (the plan buttons were list items)
    assert not re.search(r"<button[^>]*\brole=\"listitem\"", APP)


def test_instagram_handles_isolated_from_arabic():
    for m in re.finditer(r"@\$\{esc\(m\.instagram_(?:main|partner)\)\}", APP):
        assert APP[max(0, m.start() - 16):m.start()].endswith('<bdi dir="ltr">'), "handle not wrapped in <bdi dir=ltr>"


def test_check_marks_rule_beats_plain_list_padding():
    plain = CSS.index("ul.plain li {")
    checks = CSS.index("ul.checks li {")
    assert checks > plain  # same specificity, so the later rule keeps the room for the mark


def test_toast_stays_long_enough_to_read():
    m = re.search(r"Math\.min\((\d+), Math\.max\((\d+),", APP)
    assert m and int(m[2]) >= 4000


def test_no_beta_leftovers():
    assert ".beta" not in CSS and 'class="beta"' not in (WEB / "index.html").read_text(encoding="utf-8")


def test_today_reading_comes_before_sky_summary():
    page = APP[APP.index('<p class="td-line"'):]
    assert page.index('id="t-body"') < page.index('id="t-share"') < page.index('id="t-foot"') < page.index("${sky}")
    assert "r.overview" in re.search(r"const foot = (.*?);\n", APP, re.S)[1]        # and the summary goes in the foot


def test_chart_screen_shows_wheel_before_places_invite():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    view = js[js.index("function chartView()"):js.index("function vargaOptions()")]
    assert view.index('id="svg" class="wheel"') < view.index("places-cta")


def test_light_mode_is_paper_and_matches_telegram_header():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")
    light = re.search(r"html\.light \{([^}]*)\}", css).group(1)
    ink = re.search(r"--ink:\s*(#[0-9a-f]{6})", light).group(1)
    assert ink == "#f6f0e2"
    assert f'"light" ? "{ink}"' in js  # Telegram header and background follow the page
    assert "html.light .sky-in i" in css and "prefers-reduced-motion: reduce) { .sky-in" in css    # the sky has a day version and stops on request
