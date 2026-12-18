"""User guide text in Arabic, English, Russian and Kazakh. Written from the live Mini App (December 2026),
for people new to both astrology and technology.

Keep numbers here in step with the app: if a limit changes in app/config.py or web/i18n, change it in every
lang_*.py file and rebuild the PDFs with `python scripts/build_guide.py`. Prices are left out on purpose
(admins change them). `{bot}` is replaced with the bot's @username. Strings are trusted HTML (only <b> and <i>).
Button names in Russian and Kazakh are copied from web/i18n so they match the app.
"""
from .lang_ar import AR
from .lang_en import EN
from .lang_kk import KK
from .lang_ru import RU

GUIDE = {"ar": AR, "en": EN, "ru": RU, "kk": KK}
