"""Display names for signs, planets, houses, aspects, nakshatras (Arabic, English, Russian, Kazakh)."""

SIGN_KEYS = ["aries", "taurus", "gemini", "cancer", "leo", "virgo",
             "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"]
SIGN_ABBR = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
SIGN_GLYPH = ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"]
SIGNS = {
    "ar": ["الحمل", "الثور", "الجوزاء", "السرطان", "الأسد", "العذراء",
           "الميزان", "العقرب", "القوس", "الجدي", "الدلو", "الحوت"],
    "en": ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
           "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"],
    "ru": ["Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
           "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы"],
    "kk": ["Тоқты", "Торпақ", "Егіздер", "Шаян", "Арыстан", "Бикеш",
           "Таразы", "Сарышаян", "Мерген", "Тауешкі", "Суқұйғыш", "Балықтар"],
}

# key -> (glyph, ar, en)
PLANETS = {
    "sun": ("☉", "الشمس", "Sun"),
    "moon": ("☽", "القمر", "Moon"),
    "mercury": ("☿", "عطارد", "Mercury"),
    "venus": ("♀", "الزهرة", "Venus"),
    "mars": ("♂", "المريخ", "Mars"),
    "jupiter": ("♃", "المشتري", "Jupiter"),
    "saturn": ("♄", "زحل", "Saturn"),
    "uranus": ("♅", "أورانوس", "Uranus"),
    "neptune": ("♆", "نبتون", "Neptune"),
    "pluto": ("♇", "بلوتو", "Pluto"),
    "mean_north_lunar_node": ("☊", "العقدة الشمالية", "North Node"),
    "mean_south_lunar_node": ("☋", "العقدة الجنوبية", "South Node"),
    "chiron": ("⚷", "كايرون", "Chiron"),
}
# Russian and Kazakh names, keyed like PLANETS (the tuples above stay ar/en).
PLANET_NAMES = {
    "ru": {"sun": "Солнце", "moon": "Луна", "mercury": "Меркурий", "venus": "Венера", "mars": "Марс",
           "jupiter": "Юпитер", "saturn": "Сатурн", "uranus": "Уран", "neptune": "Нептун",
           "pluto": "Плутон", "mean_north_lunar_node": "Северный узел",
           "mean_south_lunar_node": "Южный узел", "chiron": "Хирон"},
    "kk": {"sun": "Күн", "moon": "Ай", "mercury": "Меркурий", "venus": "Шолпан", "mars": "Марс",
           "jupiter": "Юпитер", "saturn": "Сатурн", "uranus": "Уран", "neptune": "Нептун",
           "pluto": "Плутон", "mean_north_lunar_node": "Солтүстік түйін",
           "mean_south_lunar_node": "Оңтүстік түйін", "chiron": "Хирон"},
}
VEDIC_NAMES = {  # Sanskrit-style names used in Vedic context
    "sun": ("Su", "سوريا (الشمس)", "Surya (Sun)"),
    "moon": ("Mo", "شاندرا (القمر)", "Chandra (Moon)"),
    "mars": ("Ma", "مانغالا (المريخ)", "Mangala (Mars)"),
    "mercury": ("Me", "بودها (عطارد)", "Budha (Mercury)"),
    "jupiter": ("Ju", "غورو (المشتري)", "Guru (Jupiter)"),
    "venus": ("Ve", "شوكرا (الزهرة)", "Shukra (Venus)"),
    "saturn": ("Sa", "شاني (زحل)", "Shani (Saturn)"),
    "mean_north_lunar_node": ("Ra", "راهو", "Rahu"),
    "mean_south_lunar_node": ("Ke", "كيتو", "Ketu"),
}
VEDIC_NAMES_X = {
    "ru": {"sun": "Сурья (Солнце)", "moon": "Чандра (Луна)", "mars": "Мангала (Марс)",
           "mercury": "Будха (Меркурий)", "jupiter": "Гуру (Юпитер)", "venus": "Шукра (Венера)",
           "saturn": "Шани (Сатурн)", "mean_north_lunar_node": "Раху", "mean_south_lunar_node": "Кету"},
    "kk": {"sun": "Сурья (Күн)", "moon": "Чандра (Ай)", "mars": "Мангала (Марс)",
           "mercury": "Будха (Меркурий)", "jupiter": "Гуру (Юпитер)", "venus": "Шукра (Шолпан)",
           "saturn": "Шани (Сатурн)", "mean_north_lunar_node": "Раху", "mean_south_lunar_node": "Кету"},
}
VEDIC_SHORT = {
    "ar": {"sun": "ش", "moon": "ق", "mars": "مر", "mercury": "عط", "jupiter": "مش",
           "venus": "زه", "saturn": "زح", "mean_north_lunar_node": "را", "mean_south_lunar_node": "كي"},
    "en": {"sun": "Su", "moon": "Mo", "mars": "Ma", "mercury": "Me", "jupiter": "Ju",
           "venus": "Ve", "saturn": "Sa", "mean_north_lunar_node": "Ra", "mean_south_lunar_node": "Ke"},
    "ru": {"sun": "Сл", "moon": "Лн", "mars": "Мр", "mercury": "Мк", "jupiter": "Юп",
           "venus": "Вн", "saturn": "Ст", "mean_north_lunar_node": "Рх", "mean_south_lunar_node": "Кт"},
    "kk": {"sun": "Кн", "moon": "Ай", "mars": "Мр", "mercury": "Мк", "jupiter": "Юп",
           "venus": "Шл", "saturn": "Ст", "mean_north_lunar_node": "Рх", "mean_south_lunar_node": "Кт"},
}

ASPECTS = {  # kerykeion name -> (glyph, ar, en)
    "conjunction": ("☌", "اقتران", "Conjunction"),
    "opposition": ("☍", "مقابلة", "Opposition"),
    "trine": ("△", "تثليث", "Trine"),
    "square": ("□", "تربيع", "Square"),
    "sextile": ("⚹", "تسديس", "Sextile"),
    "quincunx": ("⚻", "قينكونكس", "Quincunx"),
    "semi-sextile": ("⚺", "نصف تسديس", "Semi-sextile"),
    "semi-square": ("∠", "نصف تربيع", "Semi-square"),
    "sesquiquadrate": ("⚼", "تربيع ونصف", "Sesquiquadrate"),
    "quintile": ("Q", "خُمسي", "Quintile"),
    "biquintile": ("bQ", "خُمسي مزدوج", "Biquintile"),
}
ASPECT_NAMES = {
    "ru": {"conjunction": "Соединение", "opposition": "Оппозиция", "trine": "Трин", "square": "Квадрат",
           "sextile": "Секстиль", "quincunx": "Квинконс", "semi-sextile": "Полусекстиль",
           "semi-square": "Полуквадрат", "sesquiquadrate": "Сесквиквадрат", "quintile": "Квинтиль",
           "biquintile": "Биквинтиль"},
    "kk": {"conjunction": "Қосылу", "opposition": "Оппозиция", "trine": "Трин", "square": "Квадрат",
           "sextile": "Секстиль", "quincunx": "Квинконс", "semi-sextile": "Жартылай секстиль",
           "semi-square": "Жартылай квадрат", "sesquiquadrate": "Сесквиквадрат", "quintile": "Квинтиль",
           "biquintile": "Биквинтиль"},
}
MAJOR_ASPECTS = {"conjunction", "opposition", "trine", "square", "sextile"}

ELEMENTS = {"ar": {"fire": "نار", "earth": "تراب", "air": "هواء", "water": "ماء"},
            "en": {"fire": "Fire", "earth": "Earth", "air": "Air", "water": "Water"},
            "ru": {"fire": "Огонь", "earth": "Земля", "air": "Воздух", "water": "Вода"},
            "kk": {"fire": "От", "earth": "Жер", "air": "Ауа", "water": "Су"}}
QUALITIES = {"ar": {"cardinal": "كاردينال", "fixed": "ثابت", "mutable": "متحول"},
             "en": {"cardinal": "Cardinal", "fixed": "Fixed", "mutable": "Mutable"},
             "ru": {"cardinal": "Кардинальный", "fixed": "Фиксированный", "mutable": "Мутабельный"},
             "kk": {"cardinal": "Кардинал", "fixed": "Тұрақты", "mutable": "Өзгермелі"}}

MOON_PHASES = {
    "New Moon": "محاق", "Waxing Crescent": "هلال متزايد", "First Quarter": "تربيع أول",
    "Waxing Gibbous": "أحدب متزايد", "Full Moon": "بدر", "Waning Gibbous": "أحدب متناقص",
    "Last Quarter": "تربيع أخير", "Third Quarter": "تربيع أخير", "Waning Crescent": "هلال متناقص",
}

NAKSHATRAS = [
    ("Ashwini", "أشويني"), ("Bharani", "بهاراني"), ("Krittika", "كريتيكا"), ("Rohini", "روهيني"),
    ("Mrigashira", "مريغاشيرا"), ("Ardra", "أردرا"), ("Punarvasu", "بونارفاسو"), ("Pushya", "بوشيا"),
    ("Ashlesha", "أشليشا"), ("Magha", "ماغا"), ("Purva Phalguni", "بورفا فالغوني"),
    ("Uttara Phalguni", "أوتارا فالغوني"), ("Hasta", "هاستا"), ("Chitra", "تشيترا"), ("Swati", "سواتي"),
    ("Vishakha", "فيشاكا"), ("Anuradha", "أنورادا"), ("Jyeshtha", "جييشتا"), ("Mula", "مولا"),
    ("Purva Ashadha", "بورفا أشادا"), ("Uttara Ashadha", "أوتارا أشادا"), ("Shravana", "شرافانا"),
    ("Dhanishta", "دانيشتا"), ("Shatabhisha", "شاتابيشا"), ("Purva Bhadrapada", "بورفا بادرابادا"),
    ("Uttara Bhadrapada", "أوتارا بادرابادا"), ("Revati", "ريفاتي"),
]
# Cyrillic spellings, shared by Russian and Kazakh (Vedic loanwords).
NAKSHATRAS_CYR = [
    "Ашвини", "Бхарани", "Криттика", "Рохини", "Мригашира", "Ардра", "Пунарвасу", "Пушья",
    "Ашлеша", "Магха", "Пурва Пхалгуни", "Уттара Пхалгуни", "Хаста", "Читра", "Свати",
    "Вишакха", "Анурадха", "Джйештха", "Мула", "Пурва Ашадха", "Уттара Ашадха", "Шравана",
    "Дхаништха", "Шатабхиша", "Пурва Бхадрапада", "Уттара Бхадрапада", "Ревати",
]
DASHA_LORDS = ["ketu", "venus", "sun", "moon", "mars", "rahu", "jupiter", "saturn", "mercury"]
DASHA_YEARS = {"ketu": 7, "venus": 20, "sun": 6, "moon": 10, "mars": 7,
               "rahu": 18, "jupiter": 16, "saturn": 19, "mercury": 17}
DASHA_NAMES = {
    "ketu": ("كيتو", "Ketu"), "venus": ("الزهرة", "Venus"), "sun": ("الشمس", "Sun"),
    "moon": ("القمر", "Moon"), "mars": ("المريخ", "Mars"), "rahu": ("راهو", "Rahu"),
    "jupiter": ("المشتري", "Jupiter"), "saturn": ("زحل", "Saturn"), "mercury": ("عطارد", "Mercury"),
}

DASHA_NAMES_X = {
    "ru": {"ketu": "Кету", "venus": "Венера", "sun": "Солнце", "moon": "Луна", "mars": "Марс",
           "rahu": "Раху", "jupiter": "Юпитер", "saturn": "Сатурн", "mercury": "Меркурий"},
    "kk": {"ketu": "Кету", "venus": "Шолпан", "sun": "Күн", "moon": "Ай", "mars": "Марс",
           "rahu": "Раху", "jupiter": "Юпитер", "saturn": "Сатурн", "mercury": "Меркурий"},
}

CONTINENTS = {
    "AS": ("آسيا", "Asia"), "AF": ("أفريقيا", "Africa"), "EU": ("أوروبا", "Europe"),
    "NA": ("أمريكا الشمالية", "North America"), "SA": ("أمريكا الجنوبية", "South America"),
    "OC": ("أوقيانوسيا", "Oceania"), "AN": ("القارة القطبية الجنوبية", "Antarctica"),
}


def name_lang(lang: str) -> str:
    """The language a name table has: ar, en, ru or kk (anything else reads as en)."""
    return lang if lang in ("ar", "en", "ru", "kk") else "en"


def sign_name(idx: int, lang: str) -> str:
    return SIGNS[name_lang(lang)][idx % 12]


def planet_name(key: str, lang: str) -> str:
    lang = name_lang(lang)
    if lang in PLANET_NAMES and key in PLANET_NAMES[lang]:
        return PLANET_NAMES[lang][key]
    g, ar, en = PLANETS[key]
    return ar if lang == "ar" else en


def vedic_name(key: str, lang: str) -> str:
    lang = name_lang(lang)
    if lang in VEDIC_NAMES_X and key in VEDIC_NAMES_X[lang]:
        return VEDIC_NAMES_X[lang][key]
    v = VEDIC_NAMES[key]
    return v[1] if lang == "ar" else v[2]


def aspect_name(key: str, lang: str) -> str:
    lang = name_lang(lang)
    if lang in ASPECT_NAMES and key in ASPECT_NAMES[lang]:
        return ASPECT_NAMES[lang][key]
    a = ASPECTS[key]
    return a[1] if lang == "ar" else a[2]


def nakshatra_name(en_name: str, lang: str, ar_name: str = "") -> str:
    """Nakshatra by its English name (as charts carry it)."""
    lang = name_lang(lang)
    for i, (en, ar) in enumerate(NAKSHATRAS):
        if en == en_name:
            return ar if lang == "ar" else NAKSHATRAS_CYR[i] if lang in ("ru", "kk") else en
    return ar_name if (lang == "ar" and ar_name) else en_name


def dasha_name(key: str, lang: str) -> str:
    lang = name_lang(lang)
    if lang in DASHA_NAMES_X and key in DASHA_NAMES_X[lang]:
        return DASHA_NAMES_X[lang][key]
    ar, en = DASHA_NAMES[key]
    return ar if lang == "ar" else en
