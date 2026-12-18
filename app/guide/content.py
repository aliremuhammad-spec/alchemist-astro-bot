"""User guide text, Arabic and English. Written from the live Mini App (December 2026).

Keep numbers here in step with the app: if a limit changes in app/config.py or web/i18n, change it here too
and rebuild the PDFs with `python scripts/build_guide.py`. Prices are left out on purpose (admins change them).
`{bot}` is replaced with the bot's @username. Strings are trusted HTML (only <b> and <i>).
"""

GUIDE = {
    "ar": {
        "brand": "الخيميائي",
        "kicker": "دليل الاستخدام",
        "tagline": "خارطتك، توافقك، ويومك. خطوة بخطوة.",
        "contents": "المحتوى",
        "premium": "مميز",
        "tip": "معلومة",
        "page": "صفحة",
        "sections": [
            {
                "title": "ابدأ من هون",
                "lead": "كل شي بالخيميائي بيصير من التطبيق الصغير جوّا تلغرام. ما بدك تنزّل شي.",
                "shots": ["chart_top"],
                "steps": [
                    "افتح البوت {bot} واضغط <b>ابدأ</b>.",
                    "اضغط <b>🔭 افتح التطبيق</b> تحت رسالة الترحيب، أو زر <b>🔭 الخيميائي</b> جنب خانة الكتابة.",
                    "تحت بتلاقي خمس تبويبات، وفوق زر <b>✨ مميز</b> لصفحة الاشتراك.",
                ],
                "bullets": [
                    "<b>الخرائط:</b> خارطتك وخرائط العيلة والأصحاب.",
                    "<b>التوافق:</b> قارن بين خارطتين.",
                    "<b>اليوم:</b> برجك اليوم، سما اليوم، والتوقعات.",
                    "<b>قنواتي:</b> أبراج يومية لقناتك أو مجموعتك.",
                    "<b>حول:</b> اللغة، الاقتراحات، الخصوصية، وهالدليل.",
                ],
            },
            {
                "title": "احسب خارطتك",
                "lead": "خارطة الميلاد هي أساس كل شي: برجك اليومي، التوافق، والتقارير.",
                "shots": ["new_chart"],
                "steps": [
                    "من تبويب <b>الخرائط</b> اضغط <b>+ خارطة جديدة</b>.",
                    "اكتب الاسم وتاريخ الولادة وساعتها، واختار القارة والدولة والمدينة.",
                    "إذا هي خارطتك إنت، علّم <b>هاي خارطتي أنا</b>.",
                    "اختار شكل الخارطة الهندية (شمالي أو جنوبي)، واضغط <b>احسب الخارطة</b>.",
                ],
                "notes": [
                    "<b>⭐ خارطتي</b> هي الخارطة اللي بيمشي عليها برجك اليومي والعبورات والتوقعات الشخصية. "
                    "فيك تغيّرها مرتين بس كل 30 يوم، فخليها لخارطتك إنت.",
                    "ما بتعرف ساعة الولادة؟ علّم <b>لا أعرف وقت الولادة</b>: بتنحسب الخارطة عالضهر، بدون طالع وبيوت.",
                ],
            },
            {
                "title": "اقرا خارطتك",
                "lead": "فوق بتشوف الشمس والقمر والطالع، وتحتها الدائرة وكل التفاصيل.",
                "shots": ["chart_wheel", "vedic"],
                "bullets": [
                    "<b>غربية / فيدية:</b> بدّل بين النظامين بكبسة.",
                    "<b>بالفيدية:</b> الشكل الهندي الشمالي أو الجنوبي، والخرائط الفرعية. النافامشا D9 مجانية، ومن D2 لـD60 للمميز.",
                    "<b>تحت الدائرة:</b> الكواكب، الجوانب، العناصر والصفات، و<b>النص الكامل</b> لتفسير خارطتك.",
                    "<b>الأسماء فوق:</b> بتنقلك بين خرائطك المحفوظة. الخطة المجانية بتحفظ عدد محدود، والمميز بلا حد.",
                ],
            },
            {
                "title": "ابعت، شارك، واطلب تقريرك",
                "lead": "آخر صفحة الخارطة فيها الأزرار اللي بتطلّع الخارطة لبرّا التطبيق.",
                "shots": ["chart_actions"],
                "bullets": [
                    "<b>ابعتها عالمحادثة:</b> بتوصلك صور الخارطة ونصها الكامل بمحادثتك مع البوت.",
                    "<b>📄 تقرير فلكي PDF:</b> تفسير كامل غربي وفيدي مع اليوغات والدشا، وبتختار لغته. "
                    "للمميز 10 تقارير بالشهر، وأي حدا فيه يشتري تقرير لحاله بالنجوم.",
                    "<b>شارك:</b> ابعت الخارطة لصديق.",
                    "<b>حذف:</b> بيمسح الخارطة من خرائطك.",
                ],
                "notes": [
                    "<b>🎁 ادعُ صديق:</b> صديقك بياخد تقرير فلكي مجاني، وإنت بتاخد 3 أيام مميز عن كل صديق بيصير نشط. "
                    "رابطك من <b>/invite</b>.",
                ],
            },
            {
                "title": "خريطة أماكنك",
                "premium": True,
                "lead": "وين بالعالم إلك أفضل حظ؟ خطوط كواكب «خارطتي» مرسومة على خريطة العالم.",
                "shots": ["places_map", "places_cities"],
                "steps": [
                    "من صفحة خارطتك اضغط <b>🌍 خريطة أماكنك</b>.",
                    "اضغط أي خط لتقرا معناه. النقطة الذهبية هي مكان ولادتك.",
                    "تحت بتلاقي <b>أفضل المدن إلك</b>: عام، حب، شغل، بيت. وفيك تشارك أي مدينة.",
                    "من <b>اقرا أي مدينة</b> اختار مدينة، وشوف خارطتك المنقولة إذا عشت فيها.",
                ],
                "notes": [
                    "للمميز، وعلى «خارطتي» بس، ولازم ساعة الولادة تكون معروفة. "
                    "الخارطة المنقولة لـ15 مدينة جديدة كل 30 يوم، وفتح نفس المدينة مرة تانية ما بينحسب.",
                ],
            },
            {
                "title": "التوافق",
                "lead": "قارن بين أي خارطتين محفوظتين: نسبة التوافق وأبعاد العلاقة.",
                "shots": ["match_pick", "match_summary"],
                "steps": [
                    "من تبويب <b>التوافق</b> اختار الشخص الأول والشخص التاني.",
                    "اضغط <b>احسب التوافق</b>.",
                    "بتطلع الخلاصة والنسبة، وتحتها أبعاد العلاقة والدائرة المزدوجة والجوانب.",
                ],
                "bullets": [
                    "القراءة الأساسية مجانية بعد إعلان قصير.",
                    "المفصّلة للمميز وبلا إعلانات: غربي وفيدي (الأشتاكوتا 36 نقطة)، مع تقرير توافق PDF.",
                    "<b>💞 شوف توافقك مع حدا:</b> ابعت دعوة صداقة أو عاطفية أو مهنية، أو بمجموعة. "
                    "لما يقبل الطرف التاني ويضيف خارطته، بتوصلكم النتيجة سوا.",
                ],
            },
            {
                "title": "اليوم",
                "lead": "قراءة يومية، سما اليوم، وتوقعات الأسبوع والشهر.",
                "shots": ["today", "today_more", "daily_settings"],
                "bullets": [
                    "<b>توقعات اليوم:</b> اختار برجك، واقرا العام والعاطفي والمالي والمهني ونصيحة اليوم.",
                    "<b>وين الكواكب اليوم:</b> مواقع الكواكب كلها.",
                    "<b>الاختيارات الفلكية الأسبوعية:</b> أنسب الأوقات للبدايات والعقود والسفر، والأوقات اللي يُفضّل تتجنبها، بتوقيتك.",
                    "<b>توقعات الشهر:</b> برجك هالشهر، الحب والمال والشغل، أسبوع بأسبوع. أو اكتب <b>/month</b>.",
                    "<b>توقعاتي الأسبوعية</b> (للمميز): عبور الكواكب والداشا على «خارطتي»، كل أسبوع بيوم ميلادك.",
                    "<b>سما اليوم:</b> القمر وطوره والكواكب الراجعة.",
                    "<b>🔮 احجز قراءة شخصية معنا:</b> قراءات بالعربي مع فلكي الخيميائي.",
                ],
                "notes": [
                    "<b>برجك يوصلك كل يوم:</b> افتح <b>إعدادات رسالة البرج اليومية</b>، علّم <b>ابعتلي برجي كل يوم</b>، "
                    "اختار البرج ووقت الإرسال والمنطقة الزمنية، واضغط <b>احفظ</b>.",
                ],
            },
            {
                "title": "قنواتي",
                "lead": "عندك قناة أو مجموعة؟ البوت بينشر أبراج الـ12 برج كل يوم لحاله، ومجاناً.",
                "shots": ["channels"],
                "steps": [
                    "اضغط <b>أضف لقناة</b> أو <b>أضف لمجموعة</b> واختار المكان.",
                    "بالقنوات لازم يكون البوت مشرف مع صلاحية نشر الرسائل.",
                    "بعد الإضافة بتطلع القناة بهالتبويب، وبتختار وقت النشر والمنطقة الزمنية واللغة، أو بتوقف النشر.",
                ],
                "notes": [
                    "<b>💰 عمولة 20%:</b> من بروفايل البوت بتلغرام افتح <b>برنامج الإحالة</b>، انضم بقناتك، "
                    "وحط رابطك بإعدادات القناة. كل متابع بيفوت من رابطك بتاخد 20% من النجوم اللي بيدفعها لمدة 3 شهور.",
                ],
            },
            {
                "title": "الخيميائي المميز",
                "premium": True,
                "lead": "اشتراك بنجوم تلغرام ⭐ بيفتح كل المزايا المتقدمة. الأسعار ظاهرة بصفحة المميز.",
                "shots": ["premium"],
                "bullets": [
                    "الخرائط الفرعية من D2 لـD60.",
                    "توافق مفصّل بلا إعلانات، مع 30 تقرير توافق PDF بالشهر.",
                    "خرائط محفوظة بلا حد.",
                    "10 تقارير فلكية PDF بالشهر.",
                    "خريطة الأماكن وأفضل المدن والخارطة المنقولة.",
                    "توقعات أسبوعية شخصية على «خارطتي».",
                ],
                "notes": [
                    "<b>الباقات:</b> شهري بيتجدد تلقائياً (بتوقفه من إعدادات تلغرام ← نجومي)، أو 6 أشهر، أو سنة. "
                    "ما عندك نجوم؟ <b>/pay</b> بيعرضلك طرق تانية عن طريق وسطاء. "
                    "باقات 6 أشهر والسنة بترجع خلال 21 يوم من <b>/paysupport</b>.",
                    "<b>ببلاش:</b> كل صديق نشط بتدعيه بيعطيك 3 أيام مميز.",
                ],
            },
            {
                "title": "حول وإعداداتك",
                "lead": "اللغة، الاقتراحات، وخصوصيتك.",
                "shots": ["about"],
                "bullets": [
                    "<b>لغة الواجهة:</b> العربية أو English أو Русский أو Қазақша.",
                    "<b>اقتراح للتطوير:</b> اكتب فكرتك وبتوصل للمطوّر مباشرة. أو <b>/suggest</b>.",
                    "<b>تابعنا على إنستغرام:</b> صفحة الخيميائي والصفحة المتعاونة.",
                    "<b>الخصوصية:</b> شو منجمع وليش، و<b>🗑 مسح بياناتي</b> لمسح كل شي. أو <b>/deletemydata</b>.",
                    "<b>📘 دليل الاستخدام:</b> بيبعتلك هالملف عالمحادثة، بلغتك.",
                ],
            },
        ],
        "commands_title": "أوامر واختصارات",
        "commands_lead": "اكتبها بمحادثة البوت، أو اضغط زر القائمة جنب خانة الكتابة.",
        "commands": [
            ("/start", "البداية ورسالة الترحيب"),
            ("/app", "فتح التطبيق"),
            ("/guide", "دليل الاستخدام PDF"),
            ("/month", "توقعات الشهر لبرجك"),
            ("/invite", "ادعُ أصحابك واربح أيام مميز"),
            ("/channel", "الأبراج لقناتك أو مجموعتك"),
            ("/suggest", "اقتراح للتطوير"),
            ("/pay", "طرق دفع تانية"),
            ("/paysupport", "دعم الدفعات والاسترداد"),
            ("/privacy", "سياسة الخصوصية"),
            ("/deletemydata", "مسح بياناتي"),
            ("/about", "عن البوت والكود المصدري"),
        ],
        "inline_h": "بأي محادثة",
        "inline": "اكتب {bot} وبعدها برجك، أو «القمر في الأسد»، أو «الاختيارات الأسبوعية»، "
                  "وابعت النتيجة لأي حدا بدون ما تطلع من المحادثة.",
        "disc": "المحتوى للتأمل والترفيه، وما بيغني عن استشارة مختص بالقرارات المهمة. "
                "الأسماء والتواريخ بالصور أمثلة.",
        "follow": "تابعنا",
    },
    "en": {
        "brand": "The Alchemist",
        "kicker": "User guide",
        "tagline": "Your chart, your matches and your day, step by step.",
        "contents": "Contents",
        "premium": "Premium",
        "tip": "Good to know",
        "page": "page",
        "sections": [
            {
                "title": "Start here",
                "lead": "Everything in The Alchemist happens in a small app inside Telegram. There's nothing to install.",
                "shots": ["chart_top"],
                "steps": [
                    "Open {bot} and tap <b>Start</b>.",
                    "Tap <b>🔭 Open the app</b> under the welcome message, or the <b>🔭 الخيميائي</b> button next to the message box.",
                    "Five tabs sit at the bottom, and <b>✨ Premium</b> at the top opens the subscription page.",
                ],
                "bullets": [
                    "<b>Charts:</b> your chart and those of family and friends.",
                    "<b>Match:</b> compare two charts.",
                    "<b>Today:</b> today's reading, today's sky and forecasts.",
                    "<b>Channels:</b> daily horoscopes for your channel or group.",
                    "<b>About:</b> language, suggestions, privacy and this guide.",
                ],
            },
            {
                "title": "Cast your chart",
                "lead": "Your birth chart is the base for everything: your daily horoscope, matches and reports.",
                "shots": ["new_chart"],
                "steps": [
                    "In <b>Charts</b>, tap <b>+ New chart</b>.",
                    "Enter the name, birth date and time, then pick the continent, country and city.",
                    "If it's your own chart, tick <b>This is my own chart</b>.",
                    "Choose the Indian chart style (North or South) and tap <b>Calculate chart</b>.",
                ],
                "notes": [
                    "<b>⭐ My chart</b> is the one your daily horoscope, transits and personal forecasts follow. "
                    "You can change it only twice every 30 days, so keep it for your own chart.",
                    "Don't know the birth time? Tick <b>I don't know the birth time</b>: the chart is cast for noon, "
                    "without Ascendant and houses.",
                ],
            },
            {
                "title": "Read your chart",
                "lead": "Sun, Moon and Rising sit at the top, with the wheel and every detail below.",
                "shots": ["chart_wheel", "vedic"],
                "bullets": [
                    "<b>Western / Vedic:</b> switch systems with one tap.",
                    "<b>In Vedic:</b> North or South Indian style, and divisional charts. Navamsha D9 is free; D2 to D60 are Premium.",
                    "<b>Below the wheel:</b> planets, aspects, elements and modalities, and the <b>Full text</b> reading.",
                    "<b>Names at the top:</b> switch between saved charts. The free plan keeps a few; Premium has no limit.",
                ],
            },
            {
                "title": "Send, share, get your report",
                "lead": "The buttons at the end of a chart take it out of the app.",
                "shots": ["chart_actions"],
                "bullets": [
                    "<b>Send to chat:</b> the chart images and full text arrive in your chat with the bot.",
                    "<b>📄 Astrological report PDF:</b> a full Western and Vedic reading with yogas and dashas, in the language you pick. "
                    "Premium includes 10 a month, and anyone can buy a single report with Stars.",
                    "<b>Share:</b> send the chart to a friend.",
                    "<b>Delete:</b> removes the chart from your list.",
                ],
                "notes": [
                    "<b>🎁 Invite a friend:</b> they get a free astrological report, and you get 3 Premium days "
                    "for every friend who becomes active. Your link is in <b>/invite</b>.",
                ],
            },
            {
                "title": "Your places map",
                "premium": True,
                "lead": "Where in the world are you luckiest? The planet lines of “My chart”, drawn on the world map.",
                "shots": ["places_map", "places_cities"],
                "steps": [
                    "On your chart page, tap <b>🌍 Your places map</b>.",
                    "Tap any line to read what it means. The gold dot is where you were born.",
                    "Below, <b>Your best cities</b> ranks cities for overall, love, career and home. Share any of them.",
                    "In <b>Read any city</b>, pick a city and see your relocated chart if you lived there.",
                ],
                "notes": [
                    "Premium, for “My chart” only, and the birth time must be known. "
                    "Relocated charts cover 15 new cities every 30 days; reopening a city doesn't count again.",
                ],
            },
            {
                "title": "Match",
                "lead": "Compare any two saved charts: a compatibility score and each side of the relationship.",
                "shots": ["match_pick", "match_wheel"],
                "steps": [
                    "In <b>Match</b>, pick the first and second person.",
                    "Tap <b>Compare charts</b>.",
                    "You get the summary and score, then the relationship's dimensions, the bi-wheel and aspects.",
                ],
                "bullets": [
                    "The basic reading is free after a short ad.",
                    "The detailed one is Premium and ad-free: Western and Vedic (36-point Ashtakoota), with a compatibility PDF.",
                    "<b>💞 See your match with someone:</b> send a friendship, romantic or work invite, or post it in a group. "
                    "When they accept and add their chart, you both get the result at once.",
                ],
            },
            {
                "title": "Today",
                "lead": "A daily reading, today's sky, and forecasts for the week and month.",
                "shots": ["today", "today_more"],
                "bullets": [
                    "<b>Today's reading:</b> general, love, money, career and advice for your sign.",
                    "<b>Where the planets are today:</b> every planet's position.",
                    "<b>Weekly electional picks:</b> the best times for beginnings, contracts and travel, in your time zone.",
                    "<b>Monthly forecast:</b> your sign week by week. Or type <b>/month</b>.",
                    "<b>My weekly forecast</b> (Premium): transits and dashas on “My chart”, weekly.",
                    "<b>Today's sky:</b> the Moon, its phase and planets in retrograde.",
                    "<b>🔮 Book a personal reading</b> in Arabic with our astrologer.",
                ],
                "notes": [
                    "<b>Get your horoscope every day:</b> open <b>Daily horoscope message settings</b>, tick "
                    "<b>Send me my horoscope every day</b>, choose the sign, time and time zone, and tap <b>Save</b>.",
                ],
            },
            {
                "title": "Channels",
                "lead": "Run a channel or group? The bot posts all 12 signs every day on its own, for free.",
                "shots": ["channels"],
                "steps": [
                    "Tap <b>Add to a channel</b> or <b>Add to a group</b> and pick where.",
                    "In channels, the bot must be an admin allowed to post messages.",
                    "Once added, it shows in this tab: set the time, time zone and language, or pause posting.",
                ],
                "notes": [
                    "<b>💰 20% commission:</b> in Telegram, open the bot's profile → <b>Affiliate program</b>, join with your channel, "
                    "and paste your link in the channel settings. You get 20% of the Stars spent by everyone "
                    "who joins through your link, for 3 months.",
                ],
            },
            {
                "title": "Alchemist Premium",
                "premium": True,
                "lead": "A Telegram Stars ⭐ subscription that unlocks every advanced feature. Prices are on the Premium page.",
                "shots": ["premium"],
                "bullets": [
                    "Divisional charts D2 to D60.",
                    "Detailed, ad-free compatibility with 30 compatibility PDFs a month.",
                    "Unlimited saved charts.",
                    "10 astrological PDF reports a month.",
                    "The places map, best cities and relocated charts.",
                    "A personal weekly forecast on “My chart”.",
                ],
                "notes": [
                    "<b>Plans:</b> monthly with auto-renewal (stop it in Telegram Settings → My Stars), 6 months, or a year. "
                    "No Stars? <b>/pay</b> lists other ways through resellers. "
                    "6-month and yearly plans are refundable within 21 days via <b>/paysupport</b>.",
                    "<b>For free:</b> every active friend you invite gives you 3 Premium days.",
                ],
            },
            {
                "title": "About and your settings",
                "lead": "Language, suggestions and your privacy.",
                "shots": ["about"],
                "bullets": [
                    "<b>Interface language:</b> العربية, English, Русский or Қазақша.",
                    "<b>Suggest an improvement:</b> your idea goes straight to the developer. Or type <b>/suggest</b>.",
                    "<b>Follow us on Instagram:</b> The Alchemist and our partner page.",
                    "<b>Privacy:</b> what we collect and why, and <b>🗑 Delete my data</b> to erase everything. Or <b>/deletemydata</b>.",
                    "<b>📘 User guide:</b> sends you this file in your language.",
                ],
            },
        ],
        "commands_title": "Commands and shortcuts",
        "commands_lead": "Type them in the bot chat, or tap the menu button next to the message box.",
        "commands": [
            ("/start", "Start and welcome message"),
            ("/app", "Open the app"),
            ("/guide", "This user guide as a PDF"),
            ("/month", "Your sign's monthly forecast"),
            ("/invite", "Invite friends, earn Premium days"),
            ("/channel", "Horoscopes for your channel or group"),
            ("/suggest", "Suggest an improvement"),
            ("/pay", "Other ways to pay"),
            ("/paysupport", "Payment support and refunds"),
            ("/privacy", "Privacy policy"),
            ("/deletemydata", "Delete my data"),
            ("/about", "About and source code"),
        ],
        "inline_h": "In any chat",
        "inline": "Type {bot} followed by your sign, “Moon in Leo” or “weekly picks”, "
                  "and send the result to anyone without leaving the chat.",
        "disc": "Content is for reflection and entertainment, not a substitute for professional advice. "
                "Names and dates in the pictures are examples.",
        "follow": "Follow us",
    },
}
