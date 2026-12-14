"""Rebuild the user guide PDFs (app/guide/pdf/) after changing app/guide/content.py, guide.css or the screenshots.

    python scripts/build_guide.py            # both languages
    python scripts/build_guide.py en         # one

The PDFs are committed, so the server only sends them and never needs WeasyPrint for the guide."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app import guide  # noqa: E402

for lang in sys.argv[1:] or guide.LANGS:
    out = guide.pdf_path(lang)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(guide.build_pdf(lang))
    print(out, out.stat().st_size // 1024, "KB")
