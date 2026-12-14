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
    m = re.search(r'\$\("#t-body"\)\.innerHTML = r\.available \? `(.*?)`\s*:', APP, re.S)
    assert m and m[1].index("r.html") < m[1].index("r.overview")
