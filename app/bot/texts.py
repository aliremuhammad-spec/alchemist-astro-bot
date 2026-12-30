"""Bot message texts (Arabic default, English)."""
from ..config import settings

T = {
    "ar": {
        "welcome": (
            "✨ أهلاً {name}، أنا <b>بوت الخيميائي للفلك</b>، من تطوير الخيميائي.\n\n"
            "مع البوت بتقدر:\n"
            "🔭 تطلع خارطتك الفلكية بالنظامين الغربي والفيدي، بالشكل الهندي الشمالي أو الجنوبي\n"
            "💞 تشوف توافقك مع أي شخص: نسبة التوافق وتحليل العلاقة بالغربي والفيدي\n"
            "🌅 تشترك بالأبراج اليومية بالوقت اللي بيناسبك، وتقرا توقعات الشهر لبرجك\n"
            "📢 تضيف البوت لقناتك أو مجموعتك لينشر الأبراج كل يوم تلقائياً\n"
            "🎁 تدعي أصحابك: كل صديق بيوصله تقرير فلكي مجاني، وإنت بتاخد 3 أيام مميز عن كل صديق نشط (/invite)\n"
            "💡 تبعتلنا اقتراحاتك لتطوير البوت\n"
            "✍️ تكتب @{bot} بأي محادثة: برجك، أو «القمر في الأسد»، أو «الاختيارات الأسبوعية»\n\n"
            "{founder}"
            "📸 وتابعنا على إنستغرام حتى توصلك كل الأخبار الفلكية أول بأول 👇"
        ),
        "welcome_founder": "🌟 <b>العضوية المؤسسة:</b> شهر مميز مجاني لأول {total} عضو، باقي <b>{left}</b> مقعد. "
                           "احسب خارطتك بالتطبيق واحجز مقعدك.\n\n",
        "open_app": "🔭 افتح التطبيق",
        "follow_main": "📸 تابع الخيميائي",
        "follow_partner": "📜 تابع {label}",
        "add_channel": "📢 أضفني لقناتك",
        "add_group": "👥 أضفني لمجموعتك",
        "suggest_btn": "💡 اقتراح للتطوير",
        "suggest_prompt": "💡 اكتب اقتراحك أو ملاحظتك برسالة وحدة، وبتوصل مباشرة للمطوّر.\n(للإلغاء: /cancel)",
        "suggest_thanks": "🙏 شكراً! وصل اقتراحك للمطوّر.",
        "cancelled": "تم الإلغاء.",
        "channel_info": (
            "📢 <b>الأبراج اليومية لقناتك أو مجموعتك</b>\n\n"
            "<b>شو بتستفيد إنت؟</b>\n"
            "• محتوى يومي جاهز ومجاني: البوت بينشر أبراج الـ12 برج كل يوم لحاله، بالساعة واللغة اللي بتختارها.\n"
            "• الأوقات بالمنشور بتنحوّل لتوقيت جمهورك، فما في داعي تعدّل شي.\n"
            "• منشور ثابت كل يوم بيخلي قناتك حيّة وبيرفع التفاعل.\n"
            "• 💰 <b>عمولة 20% بالنجوم</b>: انضم لبرنامج الإحالة تبع البوت، وكل متابع بيفوت من رابطك بتاخد 20% من النجوم "
            "اللي بيدفعها لمدة 3 شهور. تلغرام بيحوّلها لرصيدك مباشرة.\n"
            "• بتوقف النشر أو بتغيّر الإعدادات بأي وقت من التطبيق (تبويب «قنواتي»).\n\n"
            "<b>كيف بتربطها؟</b>\n"
            "1. اضغط الزر تحت واختار القناة أو المجموعة.\n"
            "2. بالقنوات لازم يكون البوت مشرف مع صلاحية «نشر الرسائل» بس.\n"
            "3. للعمولة: من تلغرام افتح بروفايل البوت ← «برنامج الإحالة» (أو الإعدادات ← نجومي ← اربح نجوم) ← انضم، وانسخ رابطك وحطه بالتطبيق ← قنواتي. "
            "هيك كل منشور يومي بيحمل رابطك.\n\n"
            "مجاني بالكامل 🤍"
        ),
        "chat_added_dm": "✅ تم ربط «{title}». رح ينشر البوت الأبراج اليومية فيها كل يوم الساعة {time} ({tz}). بتقدر تغيّر الوقت من التطبيق ← قنواتي.",
        "chat_added_post": "✨ تم تفعيل <b>الأبراج اليومية</b> هنا بواسطة @{bot}.\nرح تنشر كل يوم الساعة {time}.",
        "chat_need_admin": "⚠️ لازم تخلّي البوت مشرف بالقناة مع صلاحية «نشر الرسائل» حتى يقدر ينشر الأبراج.",
        "daily_title": "🌅 <b>برجك اليوم · {sign} {glyph}</b>\n<i>{date}</i>",
        "digest_title": "🔮 <b>أبراج اليوم</b> · {date}",
        "month_btn": "🌙 توقعات الشهر",
        "month_open": "🌙 توقعات الشهر لبرجك: الحب والمال والشغل، أسبوع بأسبوع. اضغط الزر 👇",
        "inline_daily": "أهلاً {name} 👋 وصلت من رسالة برج اليوم.\nبالتطبيق بتطلع خارطتك الكاملة مجاناً، وبتشترك ببرجك اليومي ليوصلك كل يوم بالساعة اللي بتناسبك وبتوقيتك 👇",
        "inline_weekly": "أهلاً {name} 👋 الاختيارات الفلكية الأسبوعية مجانية بالتطبيق: أفضل الأوقات للبدايات والعقود والسفر، والأوقات اللي يُفضّل تتجنبها، كلها بتوقيتك 👇",
        "inline_place": "أهلاً {name} 👋 هالتفسير جزء صغير من خارطتك. احسب خارطتك الكاملة مجاناً بالتطبيق وشوف وين كواكبك كلها وشو بتعني 👇",
        "start_daily": "🌅 فعّل برجك اليومي من التطبيق: اختار برجك والساعة اللي بتناسبك، والأوقات بتوصلك بتوقيتك المحلي.",
        "start_weekly": "🗓 الاختيارات الفلكية الأسبوعية: أفضل الأوقات للبدايات والعقود والسفر، محوّلة لتوقيتك.",
        "digest_more": "📖 التوقعات الكاملة لبرجك (عاطفية، مالية، مهنية) بتوصلك كل يوم عالخاص: {link}",
        "digest_footer": "🤖 من @{bot} · أضف الأبراج اليومية لقناتك مجاناً: {link}",
        "card_btn": "🖼 بطاقتي اليوم",
        "card_cap": "{glyph} <b>{sign}</b> · {date}\n\n✨ وبرجك إنت، شو بيقول اليوم؟\n{link}",
        "card_send": "📤 ابعتها لصديق",
        "card_story": "📲 نزّلها ستوري",
        "card_get": "✨ اعرف توقعي اليوم",
        "card_none": "بطاقة هاليوم مو متوفرة. بتلاقي بطاقة اليوم بالتطبيق أول ما تنزل التوقعات.",
        "card_wait": "طلبت بطاقات كتير، جرّب بعد كم دقيقة.",
        "card_join": "🖼 <b>صديقك شاركك بطاقته اليوم!</b>\n\nاكبس على برجك، وبيوصلك توقعك كل يوم ومعه بطاقتك 👇",
        "card_join_sub": "🖼 صديقك شاركك بطاقته اليوم، وبطاقتك إنت كمان جاهزة 👇",
        "daily_more": "📖 كمّل القراءة بالتطبيق",
        "daily_tease": "💰 المال و💼 الشغل وباقي تفاصيل يومك جوا التطبيق 👇",
        "dn_1": "🌅 <b>برجك اليوم ناطرك</b>\nكل يوم في شي صغير مكتوب لبرجك: المزاج، الحب، ونصيحة وحدة. فيك تخليه يوصلك لحاله، ومجاناً.",
        "dn_2": "☕️ <b>بلّش نهارك بشي إلك</b>\nموجز صغير لبرجك كل يوم، بيتقرا بنص دقيقة، وباقي التفاصيل جوا التطبيق.",
        "dn_3": "🔔 <b>الأبراج اليومية مجانية</b>\nبتوصلك هون بالساعة اللي بتختارها، وبتوقفها أي وقت من التطبيق.",
        "dn_taste": "{glyph} <b>من برج {sign} اليوم:</b>\n<i>{line}</i>",
        "dn_pick": "اكبس على برجك، وبيبلّش يوصلك كل يوم 👇",
        "dn_btn": "🌅 ابعتلي برجي كل يوم",
        "dn_off_btn": "🔕 لا تذكّرني",
        "dn_set": "⚙️ غيّر الساعة أو البرج",
        "dn_ok": "✅ تمام! {glyph} برج {sign} رح يوصلك كل يوم الساعة {time} ({tz}).",
        "dn_off_ok": "تمام، ما رح ذكّرك مرة تانية. إذا غيّرت رأيك، الأبراج اليومية بالتطبيق ← اليوم.",
        "invite_info": (
            "🎁 <b>ادعُ أصحابك للخيميائي</b>\n\n"
            "• صديقك بياخد <b>تقرير فلكي مجاني</b> لخارطته (غربي + فيدي، PDF).\n"
            "• وإنت بتاخد <b>3 أيام مميز</b> عن كل صديق بيصير نشط: بيحفظ خارطته وبيرجع للبوت بيوم تاني.\n\n"
            "رابطك الخاص:\n{link}\n\n"
            "لحد هلأ: دعيت {invited}، النشطين {active}، وربحت {days} يوم."
        ),
        "invite_share": "📤 شارك الرابط",
        "invite_share_text": "طلعت خارطتي الفلكية بالخيميائي 🔭 جرّب إنت كمان، وبيوصلك تقرير فلكي مجاني لخارطتك 🎁",
        "ref_gift": (
            "🎁 <b>وصلتك هدية من صديقك:</b> تقرير فلكي مجاني لخارطتك!\n"
            "افتح التطبيق، احسب خارطتك، واضغط «📄 تقرير فلكي PDF»."
        ),
        "pay_prompt": (
            "💳 <b>طرق دفع تانية</b>\n"
            "تلغرام بيسمح ندفع للخدمات الرقمية بالبوت <b>بنجوم تلغرام ⭐ بس</b>. إذا ما فيك تشتري نجوم مباشرة، "
            "فيك تشتريها من <b>وسيط</b> بالطريقة اللي بتناسبك، وبتوصل النجوم لحسابك، وبعدها بتدفع فيها هون عادي.\n\n"
            "{list}\n"
            "⚠️ الوسطاء جهات مستقلة ومنن تابعين إلنا، فما منضمنن. ابدأ بكمية صغيرة، ولا تعطي حدا كلمة سرك أو كود الدخول؛ "
            "الوسيط بيحتاج اسم المستخدم (@username) بس.\n\n"
            "ما زبطت معك ولا طريقة؟ اضغط «تواصل مع الإدارة» واكتبلنا من وين إنت."
        ),
        "pay_contact": "💬 تواصل مع الإدارة",
        "pay_write": "اكتبلنا برسالة وحدة من وين إنت وشو طريقة الدفع اللي بتناسبك، والإدارة بترد عليك هون.\n(للإلغاء: /cancel)",
        "ps_intro": (
            "🧾 <b>دعم الدفعات</b>\n{list}\n\n"
            "اكتب مشكلتك برسالة وحدة (مثلاً: دفعت وما تفعّل الاشتراك، أو بدك استرداد ولّيش)، وبتوصل مباشرة للإدارة "
            "مع تفاصيل دفعاتك. منرد عليك هون خلال 48 ساعة.\n\n"
            "<b>سياسة الاسترداد:</b> باقات 6 أشهر والسنة قابلة للاسترداد خلال 21 يوم من الشراء. الاشتراك الشهري والتقارير "
            "ما بترجع لتغيير الرأي، بس إذا الخدمة ما وصلت أو ما اشتغلت. ولتوقف التجديد الشهري: إعدادات تلغرام ← نجومي.\n(للإلغاء: /cancel)"
        ),
        "ps_none": "ما لقينا أي دفعة بنجوم تلغرام على حسابك.",
        "ps_row": "• {date} · {stars}⭐ · {what}{ref}",
        "ps_refunded": " · ↩️ مسترَدة",
        "ps_thanks": "✅ وصل طلبك لإدارة الدفعات، رح نرد عليك هون قريباً.",
        "ps_refund_done": "↩️ تم استرداد {stars} نجمة لحسابك. رح تشوفها برصيد نجومك بتلغرام.",
        "what_premium": "اشتراك مميز",
        "what_natrep": "تقرير فلكي",
        "what_synrep": "تقرير توافق",
        "del_confirm": (
            "🗑 <b>مسح بياناتي</b>\n"
            "رح ينمسح فوراً ونهائياً: حسابك، {n} خارطة، إعدادات الأبراج اليومية، الدعوات، رسائلك وسجل استخدامك.{prem}\n"
            "بيضل بس سجل الدفعات (للاسترداد) وبصمة مشفّرة بتمنع تكرار الهدايا. التفاصيل: {url}\n\n"
            "متأكد؟"
        ),
        "del_prem": "\n⚠️ <b>اشتراكك المميز الحالي رح ينتهي وما بيرجع.</b>",
        "del_yes": "🗑 إي، امسح كل شي",
        "del_no": "↩️ لا، تراجع",
        "del_done": "✅ انمسحت بياناتك. إذا رجعت استخدمت البوت بيبدأ حساب جديد فاضي. منتمنالك الخير ✨",
        "del_admin": "حسابات الإدارة ما بتنمسح من هون.",
        "privacy": "🔐 <b>سياسة الخصوصية</b>\nشو منجمع وليش وكيف تمسحه:\n{url}\n\nلمسح كل بياناتك: /deletemydata",
        "pay_thanks": "✅ وصلت رسالتك للإدارة، رح نرد عليك قريباً.",
        "don_btn": "💚 ادعم البوت",
        "don_intro": "💚 <b>ادعم بوت الخيميائي</b>\nمعظم البوت مجاني، ودعمك بيساعدنا نغطي الاستضافة ونضيف ميزات جديدة. اختار عدد النجوم:\n\nالتبرع ما بيفتح ميزات إضافية، هو شكر منك إلنا 🙏",
        "don_gift_note": "🎁 تلغرام ما بيسمح ترسل هدية لبوت، فالهدية بتوصل لحساب الخيميائي.",
        "don_gift": "🎁 أرسل هدية",
        "don_title": "دعم بوت الخيميائي",
        "don_desc": "تبرع بالنجوم لدعم البوت، وما بيفتح ميزات إضافية. إذا تبرعت بالغلط، اطلب الاسترداد خلال 21 يوم عبر /paysupport.",
        "don_pay": "اضغط الزر لتدعم البوت بـ {n} نجمة ⭐",
        "don_pay_btn": "💚 ادعم بـ {n} نجمة",
        "don_thanks": "💚 <b>شكراً من القلب!</b> وصل دعمك ({n} نجمة)، وهاد بيساعدنا نكمّل ونطوّر البوت.",
        "lang_pick": "🌐 اختار لغة البوت والتطبيق:",
        "lang_done": "✅ تم، البوت صار يحكي عربي.",
        "ru_gate": "⚖️ <b>تنبيه مهم</b>\n\nالقانون الفيدرالي الروسي رقم 152 «عن البيانات الشخصية» بيفرض إنو البيانات الشخصية لمواطني روسيا الاتحادية تنسجل وتنحفظ بقواعد بيانات جوا روسيا. خدمتنا بتحفظ البيانات برا روسيا، لهيك ما منجمع ولا منعالج بيانات شخصية لمواطنين روس.\n\nلما تضغط «بأكد»، إنت بتقر إنو:\n• إنت مو مواطن بروسيا الاتحادية؛\n• عم تعطي بياناتك (الاسم وتاريخ ووقت ومكان الولادة) بإرادتك لحساب الخارطة؛\n• المحتوى الفلكي للاطلاع والتسلية، ومو استشارة طبية أو قانونية أو مالية أو نفسية؛\n• إنت المسؤول عن صحة هالإقرار وعن أي قرار بتاخدو بناءً على محتوى البوت.\n\nإذا كنت مواطن روسي، اضغط «إلغاء».",
        "ru_gate_yes": "✅ بأكد",
        "ru_gate_no": "إلغاء",
        "ru_gate_ok": "شكراً، تفعّلت اللغة الروسية.",
        "ru_declined": "عذراً، التزاماً بالقانون الروسي رقم 152-ФЗ ما منقدر نخدم مواطني روسيا، لهيك البوت مو متاح إلك. إذا ضغطت «إلغاء» بالغلط، ابعت أي رسالة للبوت ووافق على الإقرار.",
        "don_nudge": "💚 عم يعجبك بوت الخيميائي؟ إذا حابب تساعدنا نكمّل ونطوّره، فيك تدعمه بالنجوم. الدعم اختياري تماماً وما بيفتح ميزات، وما منذكّرك أكتر من مرة كل 15 يوم.",
        "what_donate": "تبرع",
        "reading_btn": "🔮 احجز قراءة شخصية معنا",
        "pay_report_ok": "✅ تم الدفع. عم نجهّز تقرير التوافق الكامل، وبيوصل إلك وللطرف التاني 📄",
        "prem_active": "✨ <b>تم تفعيل الاشتراك المميز!</b> شكراً لدعمك. افتح التطبيق وجرّب الخرائط الفرعية والتوافق بلا إعلانات.",
        "pm_sy": "🇸🇾 داخل سوريا",
        "pm_intl": "🌍 بطاقات فيزا وماستر وغيرها",
        "what_plan6": "مميز 6 أشهر",
        "what_plan12": "مميز سنة",
        "bk_end": "✖️ إنهاء المحادثة",
        "bk_general": "استفسار عام",
        "bk_premium": "دفع المميز بطريقة تانية",
        "bk_premium_text": ("💳 <b>دفع المميز بدون نجوم</b>\n\nاكتبلنا هون الباقة اللي بدك ياها (شهري، 6 أشهر أو سنة) "
                            "والطريقة اللي بتناسبك: شام كاش، حوالة، أو باي بال. منبعتلك المبلغ والتفاصيل، "
                            "وبعد ما يوصل الدفع منفعّلك المميز على حسابك مباشرة."),
        "ref_friend": "صديقك",
        "ref_active": "🎉 <b>{name}</b> صار مستخدم نشط بالخيميائي، وربحت <b>{days} أيام مميز</b>! كمّل دعوات وكل صديق نشط بيزيدلك 3 أيام.",
        "founder_ok": "🌟 <b>مبروك! صرت العضو المؤسس رقم {number}</b>\nاشتراكك المميز المجاني فعّال لمدة {days} يوم: الخرائط التقسيمية، التوافق المفصّل بلا إعلانات، خرائط بلا حد، و{nat} تقارير فلكية + {syn} تقارير توافق PDF.",
        "kb_open": "🔭 افتح التطبيق",
        "kb_extend": "⭐ مدّد اشتراكك",
        "kb_invite": "🎁 ادعُ صديق واربح 3 أيام",
        "len6": "6 أشهر",
        "len12": "سنة كاملة",
        "inv_plan_title": "الخيميائي المميز · {len}",
        "inv_plan_desc": "المميز لمدة {len} بدفعة وحدة وبدون تجديد تلقائي: توقعاتك الشخصية كل أسبوع، توافقك الكامل بلا إعلانات، تقارير PDF شهرية، وأفضل مدينة إلك. بتنضاف لاشتراكك الحالي إذا عندك. قابلة للاسترداد خلال {days} يوم من الشراء عبر /paysupport.",
        "inv_m1_title": "الخيميائي المميز",
        "inv_m1_desc": "اشتراك شهري: توقعاتك الشخصية كل أسبوع، توافقك الكامل بلا إعلانات، تقاريرك الفلكية PDF، أفضل مدينة إلك، وخرائط بلا حد.",
        "help": (
            "✍️ اكتب @{bot} بأي محادثة: برجك، أو «القمر في الأسد»، أو «الاختيارات الأسبوعية»\n"
            "🌙 /month توقعات الشهر لبرجك\n"
            "🔭 /app فتح التطبيق · 📘 /guide دليل الاستخدام\n🎁 /invite ادعُ أصحابك واربح أيام مميز\n📢 /channel الأبراج لقناتك أو مجموعتك\n💡 /suggest اقتراح للتطوير\n"
            "🧾 /paysupport دعم الدفعات والاسترداد\n🔐 /privacy سياسة الخصوصية · /deletemydata مسح بياناتي\n"
            "🌐 /language تغيير اللغة\n💚 /donate ادعم البوت\nℹ️ /about عن البوت والكود المصدري"
        ),
        "about": (
            "✨ <b>بوت الخيميائي للفلك</b> · من تطوير الخيميائي.\n\n"
            "الحسابات بمكتبة Swiss Ephemeris عبر kerykeion. الكود مفتوح المصدر بترخيص AGPL-3.0:\n{source}\n\n"
            "المحتوى للتأمل والترفيه، ولا يغني عن استشارة مختص بالقرارات المهمة."
        ),
        "chart_caption": "🔭 خارطة {name}",
    },
    "en": {
        "welcome": (
            "✨ Hi {name}, I'm <b>The Alchemist Astro bot</b>, developed by The Alchemist.\n\n"
            "Here you can:\n"
            "🔭 Cast your birth chart in Western and Vedic systems (North or South Indian style)\n"
            "💞 Check your compatibility with anyone: a score and a relationship analysis, Western and Vedic\n"
            "🌅 Get your daily horoscope at a time you choose, and the monthly forecast for your sign\n"
            "📢 Add the bot to your channel or group to post daily horoscopes automatically\n"
            "🎁 Invite friends: each friend gets a free astrological report, you get 3 Premium days per active friend (/invite)\n"
            "💡 Send us your ideas to improve the bot\n"
            "✍️ Type @{bot} in any chat: your sign, “Moon in Leo”, or “weekly picks”\n\n"
            "{founder}"
            "📸 Follow us on Instagram for astro news 👇"
        ),
        "welcome_founder": "🌟 <b>Founding members:</b> a free month of Premium for the first {total} members, "
                           "<b>{left}</b> seats left. Cast your chart in the app to claim yours.\n\n",
        "open_app": "🔭 Open the app",
        "follow_main": "📸 Follow The Alchemist",
        "follow_partner": "📜 Follow {label}",
        "add_channel": "📢 Add me to your channel",
        "add_group": "👥 Add me to your group",
        "suggest_btn": "💡 Suggest an improvement",
        "suggest_prompt": "💡 Write your suggestion in one message and it goes straight to the developer.\n(/cancel to stop)",
        "suggest_thanks": "🙏 Thanks! Your suggestion reached the developer.",
        "cancelled": "Cancelled.",
        "channel_info": (
            "📢 <b>Daily horoscopes for your channel or group</b>\n\n"
            "<b>What you get</b>\n"
            "• Free daily content: the bot posts all 12 signs every day on its own, at the time and language you choose.\n"
            "• Times in the post are converted to your audience's time zone.\n"
            "• A steady daily post keeps the channel alive and lifts engagement.\n"
            "• 💰 <b>20% commission in Stars</b>: join the bot's affiliate program and earn 20% of the Stars spent by "
            "everyone who arrives through your link, for 3 months. Telegram pays it straight to your balance.\n"
            "• Pause or change it any time in the app (My channels).\n\n"
            "<b>How to connect</b>\n"
            "1. Tap the button below and pick the channel or group.\n"
            "2. In channels the bot only needs admin rights to “Post messages”.\n"
            "3. For the commission: open the bot's profile in Telegram → Affiliate program (or Settings → My Stars → Earn Stars) → Join, copy your link and paste it "
            "in the app → My channels, so every daily post carries it.\n\n"
            "Completely free 🤍"
        ),
        "chat_added_dm": "✅ “{title}” is connected. Daily horoscopes will be posted there every day at {time} ({tz}). Change it in the app → My channels.",
        "chat_added_post": "✨ <b>Daily horoscopes</b> are now enabled here by @{bot}.\nPosted every day at {time}.",
        "chat_need_admin": "⚠️ Make the bot an admin with “Post messages” permission so it can post horoscopes.",
        "daily_title": "🌅 <b>Your day · {sign} {glyph}</b>\n<i>{date}</i>",
        "digest_title": "🔮 <b>Today's horoscopes</b> · {date}",
        "month_btn": "🌙 Monthly forecast",
        "month_open": "🌙 This month's forecast for your sign: love, money and work, week by week. Tap below 👇",
        "inline_daily": "Hi {name} 👋 you came from a daily horoscope message.\nIn the app you get your full chart for free, and can subscribe to your daily horoscope at the hour you like, in your time zone 👇",
        "inline_weekly": "Hi {name} 👋 the weekly electional picks are free in the app: the best windows for beginnings, contracts and travel, plus times to avoid, all in your time zone 👇",
        "inline_place": "Hi {name} 👋 that reading is one small piece of a chart. Cast your full chart for free in the app and see where all your planets are and what they mean 👇",
        "start_daily": "🌅 Turn on your daily horoscope in the app: pick your sign and time; times arrive in your local zone.",
        "start_weekly": "🗓 Weekly electional picks: the best windows for beginnings, contracts and travel, in your time zone.",
        "digest_more": "📖 Your sign's full reading (love, money, career) in private, every day: {link}",
        "digest_footer": "🤖 By @{bot} · Add free daily horoscopes to your channel: {link}",
        "card_btn": "🖼 My card today",
        "card_cap": "{glyph} <b>{sign}</b> · {date}\n\n✨ And what does your sign say today?\n{link}",
        "card_send": "📤 Send to a friend",
        "card_story": "📲 Post it as a story",
        "card_get": "✨ Get mine",
        "card_none": "This day's card is not available. Today's card is in the app as soon as the forecast is out.",
        "card_wait": "That is a lot of cards. Try again in a few minutes.",
        "card_join": "🖼 <b>Your friend shared today's card with you!</b>\n\nTap your sign to get your own horoscope and card every day 👇",
        "card_join_sub": "🖼 Your friend shared today's card. Yours is ready too 👇",
        "daily_more": "📖 Read the rest in the app",
        "daily_tease": "💰 Money, 💼 work and the rest of your day are in the app 👇",
        "dn_1": "🌅 <b>Your sign has something today</b>\nEvery day there's a short note for your sign: the mood, love and one piece of advice. It can come to you on its own, for free.",
        "dn_2": "☕️ <b>Start your day with something of yours</b>\nA short note for your sign every day. It takes half a minute to read, and the details are in the app.",
        "dn_3": "🔔 <b>The daily horoscope is free</b>\nIt arrives here at the time you choose, and you can turn it off in the app whenever you like.",
        "dn_taste": "{glyph} <b>{sign} today:</b>\n<i>{line}</i>",
        "dn_pick": "Tap your sign and it starts coming every day 👇",
        "dn_btn": "🌅 Send me my horoscope daily",
        "dn_off_btn": "🔕 Don't remind me",
        "dn_set": "⚙️ Change the time or sign",
        "dn_ok": "✅ Done! {glyph} {sign} will reach you every day at {time} ({tz}).",
        "dn_off_ok": "Got it, I won't remind you again. If you change your mind, the daily horoscope is in the app → Today.",
        "invite_info": (
            "🎁 <b>Invite friends to The Alchemist</b>\n\n"
            "• Your friend gets a <b>free astrological report</b> of their chart (Western + Vedic, PDF).\n"
            "• You get <b>3 Premium days</b> for every friend who becomes active: saves a chart and comes back another day.\n\n"
            "Your link:\n{link}\n\n"
            "So far: {invited} invited, {active} active, {days} days earned."
        ),
        "invite_share": "📤 Share the link",
        "invite_share_text": "I cast my birth chart with The Alchemist 🔭 Try it and get a free astrological report of yours 🎁",
        "ref_gift": (
            "🎁 <b>A gift from your friend:</b> a free astrological report of your chart!\n"
            "Open the app, cast your chart and tap “📄 Astrological report PDF”."
        ),
        "pay_prompt": (
            "💳 <b>Other payment methods</b>\n"
            "Telegram only allows digital services in bots to be paid with <b>Telegram Stars ⭐</b>. If you can't buy Stars "
            "directly, buy them from a <b>reseller</b> with a method that suits you; the Stars land in your account and you "
            "pay here as usual.\n\n{list}\n"
            "⚠️ Resellers are independent and not affiliated with us, so we can't guarantee them. Start small and never "
            "share your password or login code; a reseller only needs your @username.\n\n"
            "None of these work for you? Tap “Contact the team” and tell us where you are."
        ),
        "pay_contact": "💬 Contact the team",
        "pay_write": "Tell us in one message where you are and which payment method suits you; the team will reply here.\n(/cancel to stop)",
        "ps_intro": (
            "🧾 <b>Payment support</b>\n{list}\n\n"
            "Describe the problem in one message (e.g. you paid and Premium didn't activate, or you want a refund and why). "
            "It goes straight to the team with your payment details. We reply here within 48 hours.\n\n"
            "<b>Refund policy:</b> 6-month and 1-year plans are refundable within 21 days of purchase. Monthly payments and "
            "reports aren't refunded for a change of mind, only if the service wasn't delivered or didn't work. To stop the "
            "monthly renewal: Telegram Settings → My Stars.\n(/cancel to stop)"
        ),
        "ps_none": "We found no Telegram Stars payments on your account.",
        "ps_row": "• {date} · {stars}⭐ · {what}{ref}",
        "ps_refunded": " · ↩️ refunded",
        "ps_thanks": "✅ Your request reached the payments team; we'll reply here soon.",
        "ps_refund_done": "↩️ {stars} Stars were refunded to your account. You'll see them in your Telegram Stars balance.",
        "what_premium": "Premium",
        "what_natrep": "Astrological report",
        "what_synrep": "Compatibility report",
        "del_confirm": (
            "🗑 <b>Delete my data</b>\n"
            "This immediately and permanently deletes your account, {n} chart(s), daily horoscope settings, invites, "
            "messages and usage history.{prem}\n"
            "Only payment records (for refunds) and an encrypted fingerprint that blocks repeat gifts remain. Details: {url}\n\n"
            "Are you sure?"
        ),
        "del_prem": "\n⚠️ <b>Your active Premium will end and is not refunded.</b>",
        "del_yes": "🗑 Yes, delete everything",
        "del_no": "↩️ No, keep it",
        "del_done": "✅ Your data has been deleted. If you use the bot again it starts a fresh, empty account. All the best ✨",
        "del_admin": "Admin accounts can't be erased from here.",
        "privacy": "🔐 <b>Privacy policy</b>\nWhat we collect, why, and how to delete it:\n{url}\n\nTo delete all your data: /deletemydata",
        "pay_thanks": "✅ Your message reached the team; we'll reply soon.",
        "don_btn": "💚 Support the bot",
        "don_intro": "💚 <b>Support The Alchemist bot</b>\nMost of the bot is free, and your support helps cover hosting and new features. Pick an amount of Stars:\n\nA donation unlocks no extra features; it's a thank-you from you to us 🙏",
        "don_gift_note": "🎁 Telegram doesn't allow gifts to bots, so a gift goes to The Alchemist's account.",
        "don_gift": "🎁 Send a gift",
        "don_title": "Support The Alchemist",
        "don_desc": "A Stars donation to support the bot; it unlocks no extra features. Donated by mistake? Ask for a refund within 21 days via /paysupport.",
        "don_pay": "Tap the button to support the bot with {n} Stars ⭐",
        "don_pay_btn": "💚 Support with {n} Stars",
        "don_thanks": "💚 <b>Thank you so much!</b> Your support ({n} Stars) arrived and helps us keep the bot going and growing.",
        "lang_pick": "🌐 Pick the language for the bot and the app:",
        "lang_done": "✅ Done, the bot now speaks English.",
        "ru_gate": "⚖️ <b>Important notice</b>\n\nRussian Federal Law No. 152-FZ “On Personal Data” requires the personal data of citizens of the Russian Federation to be recorded and stored in databases located in Russia. Our service stores data outside Russia, so we do not collect or process the personal data of Russian citizens.\n\nBy tapping “I confirm” you declare that:\n• you are not a citizen of the Russian Federation;\n• you give your data (name, date, time and place of birth) voluntarily to calculate your chart;\n• the astrology content is for information and entertainment and is not medical, legal, financial or psychological advice;\n• you are responsible for the truth of this declaration and for any decision you make based on the bot's content.\n\nIf you are a Russian citizen, tap “Cancel”.",
        "ru_gate_yes": "✅ I confirm",
        "ru_gate_no": "Cancel",
        "ru_gate_ok": "Thank you. Russian is now on.",
        "ru_declined": "Sorry. Under Russian law No. 152-FZ we can't serve citizens of the Russian Federation, so the bot isn't available to you. If you pressed Cancel by mistake, send the bot any message and confirm the statement.",
        "reading_btn": "🔮 Book a personal reading",
        "pay_report_ok": "✅ Paid. Preparing the full compatibility report; it will reach both of you 📄",
        "prem_active": "✨ <b>Premium is active!</b> Thanks for your support. Open the app to explore.",
        "pm_sy": "🇸🇾 Inside Syria",
        "pm_intl": "🌍 Visa, Mastercard and more",
        "what_plan6": "Premium 6 months",
        "what_plan12": "Premium 1 year",
        "bk_end": "✖️ End chat",
        "bk_general": "General question",
        "bk_premium": "Paying for Premium another way",
        "bk_premium_text": ("💳 <b>Pay for Premium without Stars</b>\n\nTell us here which plan you'd like (monthly, 6 months "
                            "or a year) and how you'd like to pay: bank transfer, PayPal or a local method. We'll send you "
                            "the amount and details, and turn Premium on for your account as soon as the payment arrives."),
        "ref_friend": "your friend",
        "ref_active": "🎉 <b>{name}</b> is now active on The Alchemist: you earned <b>{days} Premium days</b>! Every active friend adds 3 more.",
        "founder_ok": "🌟 <b>Welcome, founding member #{number}!</b>\nYour free Premium is active for {days} days: divisional charts, ad-free detailed compatibility, unlimited saved charts, {nat} astrological and {syn} compatibility PDF reports.",
        "kb_open": "🔭 Open the app",
        "kb_extend": "⭐ Extend Premium",
        "kb_invite": "🎁 Invite a friend, earn 3 days",
        "len6": "6 months",
        "len12": "1 year",
        "inv_plan_title": "Alchemist Premium · {len}",
        "inv_plan_desc": "Premium for {len}, one payment, no auto-renewal: your personal forecast every week, full compatibility without ads, monthly PDF reports and your best city. Added on top of any current subscription. Refundable within {days} days of purchase via /paysupport.",
        "inv_m1_title": "Alchemist Premium",
        "inv_m1_desc": "Monthly: your personal forecast every week, full compatibility without ads, astrological PDF reports, your best city, and unlimited charts.",
        "don_nudge": "💚 Enjoying The Alchemist? If you'd like to help us keep it going and growing, you can support the bot with Stars. It's completely optional and unlocks nothing, and we ask no more than once every 15 days.",
        "what_donate": "Donation",
        "help": "✍️ Type @{bot} in any chat: your sign, “Moon in Leo”, or “weekly picks”\n🌙 /month this month's forecast\n🔭 /app open the app · 📘 /guide user guide\n🎁 /invite invite friends, earn Premium days\n📢 /channel horoscopes for your channel\n💡 /suggest suggest an improvement\n🧾 /paysupport payment support & refunds\n🔐 /privacy privacy policy · /deletemydata delete my data\n🌐 /language change language\n💚 /donate support the bot\nℹ️ /about about & source code",
        "about": (
            "✨ <b>The Alchemist Astro</b> · developed by The Alchemist.\n\n"
            "Calculations use the Swiss Ephemeris via kerykeion. Open source under AGPL-3.0:\n{source}\n\n"
            "Content is for reflection and entertainment, not a substitute for professional advice."
        ),
        "chart_caption": "🔭 {name}'s chart",
    },
}


def _load_extra() -> None:
    """Russian and Kazakh messages live in i18n/<lang>.json (same keys as T["en"])."""
    import json
    from pathlib import Path
    for lang in ("ru", "kk"):
        p = Path(__file__).with_name("i18n") / f"{lang}.json"
        if p.exists():
            T[lang] = json.loads(p.read_text(encoding="utf-8"))


_load_extra()


def t(lang: str, key: str, **kw) -> str:
    from ..langs import CHAIN, norm
    for l in CHAIN[norm(lang)]:
        s = T.get(l, {}).get(key)
        if s:
            return s.format(bot=settings.bot_username, **kw)
    raise KeyError(key)


def add_channel_link() -> str:
    return f"https://t.me/{settings.bot_username}?startchannel=true&admin=post_messages"


def add_group_link() -> str:
    return f"https://t.me/{settings.bot_username}?startgroup=true"
