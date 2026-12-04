"""Install the report's brand fonts (WOFF in app/report/fonts) as system TTFs so rsvg-convert can use them
for the compatibility cards. Run at image build time; safe to run twice."""
import pathlib
import subprocess
import sys

from fontTools.ttLib import TTFont

src = pathlib.Path(__file__).resolve().parents[1] / "app" / "report" / "fonts"
dst = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/local/share/fonts/alchemist")
dst.mkdir(parents=True, exist_ok=True)
for f in sorted(src.glob("*.woff")):
    font = TTFont(str(f))
    font.flavor = None
    font.save(str(dst / (f.stem + ".ttf")))
subprocess.run(["fc-cache", "-f", str(dst)], check=False)
print("fonts:", len(list(dst.glob("*.ttf"))))
