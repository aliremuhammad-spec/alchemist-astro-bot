/* The Alchemist Astro — Telegram Mini App (vanilla JS, no build step). */
(() => {
  const tg = window.Telegram && window.Telegram.WebApp;
  const qs = new URLSearchParams(location.search);
  const DEV = qs.get("dev"); // local preview only (server must run with DEV_AUTH=1)

  /* ───────────── text ───────────── */
  const I18N = {
    ar: {
      rd_entry: "🔮 احجز قراءة شخصية معنا", bo_title: "احجز قراءة شخصية معنا", bo_sub: "قراءات بالعربي من فلكي الخيميائي. اختار القراءة، ورح تنفتحلك محادثة معنا بالبوت لنتفق على التفاصيل.",
      bo_book: "💬 احجز", bo_ask: "💬 عندي سؤال أول", bo_note: "الأسعار بالدولار، والدفع منتفق عليه بالمحادثة. القراءات محتوى رمزي ترفيهي.", bo_terms: "شروط الخدمة",
      m_title: "شوف توافقك مع حدا", m_sub: "اختار نوع التوافق وابعت دعوة. لما يوافق الشخص التاني ويدخل خارطته، بتوصلكم النتيجة لتنينكم بنفس اللحظة.",
      m_kind: "نوع التوافق", m_kinds: { friend: "🤝 صداقة", love: "💞 عاطفي", work: "💼 مهني" }, m_mychart: "خارطتي",
      m_send: "📨 ابعت دعوة لشخص", m_group: "👥 اعرف توافقك مع أعضاء غروب", m_out: "🔗 شارك الرابط برا تلغرام",
      m_group_tip: "اختار الغروب من القائمة، والبوت بينضاف وبينشر الدعوة هناك. ملخص كل توافق بينبعت عالغروب، والتقارير لا.",
      m_copied: "انسخ الرابط ✅", m_need_chart: "لازم يكون عندك خارطة أولاً.", m_make_chart: "+ احسب خارطتي",
      m_inv_h: "{n} حابب يعرف توافقه معك", m_inv_note: "بيانات ولادتك بتضل خاصة: {n} ما بيشوف غير النتيجة واسمك الأول.",
      m_inv_group: "💡 تنبيه لطيف: ملخص التوافق (الاسمين والنسبة) رح ينبعت عالغروب «{g}». التقرير الكامل ما بينبعت للغروبات أبداً.",
      m_pick: "اختار خارطتك", m_yes: "✅ موافق، احسب التوافق", m_no: "❌ غير موافق", m_no_done: "تمام، وصلّناه إنك فضّلت ما تشارك 🙏",
      m_expired: "هالدعوة خلصت مدتها أو انلغت.", m_mine: "هاي دعوتك إنت 🙂 ابعتها للشخص التاني.", m_self: "ما فيك تحسب توافقك مع حالك 🙂",
      m_score: "درجة التوافق", m_report: "📄 اطلب تقرير التوافق الكامل", m_again: "🔁 جرّب مع شخص آخر",
      m_rep_q: "📄 عم نجهّز التقرير، رح يوصل إلك وللطرف التاني", m_rep_before: "التقرير انطلب من قبل وبيوصل لتنينكم",
      m_rep_paid: "تم الدفع ✅ التقرير عم يتجهّز لتنينكم", m_sent_both: "النتيجة انبعتت كمان لتنينكم على تلغرام 💌", m_entry: "💞 شوف توافقك مع حدا: صداقة، عاطفي أو مهني",
      brand: "الخيميائي", beta: "من تطوير الخيميائي", premium_btn: "✨ مميز",
      tab_chart: "الخرائط", my_chart: "خارطتي", make_main: "هاي خارطتي أنا",
      is_mine: "هاي خارطتي أنا", is_mine_note: "«خارطتي» هي الخارطة اللي بتنبعتلك على أساسها الأبراج اليومية والعبورات والتوقعات الشخصية. باقي الخرائط للعيلة والأصدقاء والتوافق.",
      main_set: "⭐ صارت هاي «خارطتي»: الأبراج اليومية والمزايا الشخصية بتتبعها", tab_syn: "التوافق", tab_daily: "اليوم", tab_channels: "قنواتي", tab_about: "حول", tab_admin: "الإدارة",
      hero_title: "خارطتك كما كانت السماء لحظة ولادتك",
      hero_sub: "بالنظامين الغربي والفيدي، مع الرسم الهندي الشمالي أو الجنوبي.",
      new_chart: "خارطة جديدة", name: "الاسم", name_ph: "اسمك أو اسم صاحب الخارطة",
      date: "تاريخ الولادة", day: "اليوم", month: "الشهر", year: "السنة",
      time: "وقت الولادة", hour: "الساعة", minute: "الدقيقة", unknown_time: "لا أعرف وقت الولادة",
      unknown_note: "بنحسب الخارطة على الظهر، وبدون طالع وبيوت لأنها بتعتمد على الوقت بالدقيقة.",
      place: "مكان الولادة", continent: "القارة", country: "الدولة", city_ph: "ابحث عن مدينتك…",
      indian_style: "شكل الخارطة الهندية", north: "شمالي", south: "جنوبي", calc: "احسب الخارطة", calculating: "عم نحسب…",
      western: "غربية", vedic: "فيدية", fd_title: "العضوية المؤسسة", fd_sub: "شهر مميز مجاني لأول {n} عضو: {d} يوم بكل المزايا المميزة.", fd_left: "باقي {n} من {t}",
      fd_soon: "بتبلش {d}: شهر مميز مجاني لأول {n} عضو. حضّر خارطتك من هلأ.", fd_claim: "🌟 احجز مقعدك المجاني", fd_claim_chart: "احسب خارطتك واحجز مقعدك",
      fd_need_chart: "احسب خارطتك واحفظها أول، بعدين احجز مقعدك.", fd_done: "🌟 مبروك! صرت العضو المؤسس رقم {n}", fd_full: "خلصت المقاعد المؤسسة",
      fd_already: "إنت عضو مؤسس من قبل", fd_not_started: "العضوية المؤسسة لسا ما بلّشت", fd_badge: "عضو مؤسس رقم {n}",
      q_natal: "باقيلك {n} من {m} تقارير فلكية هالشهر", q_syn: "باقيلك {n} من {m} تقارير توافق هالشهر",
      queued: "دخل تقريرك الطابور (دورك رقم {n})، ورح يوصلك عالمحادثة مع البوت.", in_progress: "في تقرير إلك عم يتجهّز، استنى يوصل وبعدين اطلب التاني.",
      extra_h: "خلصت تقارير هالشهر", extra_natal: "استخدمت كل التقارير الفلكية المشمولة باشتراكك ({m}). فيك تطلب تقرير إضافي بالنجوم.",
      extra_syn: "استخدمت كل تقارير التوافق المشمولة ({m}). فيك تطلب تقرير إضافي بالنجوم.", extra_buy: "⭐ تقرير إضافي بـ {n} نجمة", extra_paid: "تم الدفع، اطلب التقرير مرة تانية",
      guest_h: "تقرير PDF مفرد", guest_natal: "تقرير فلكي PDF مفصّل (غربي وفيدي) لخارطة من اختيارك.", guest_syn: "تقرير توافق PDF مفصّل (غربي وفيدي) بين خارطتين.",
      guest_buy: "⭐ اشتري تقرير واحد بـ {n} نجمة", guest_tip: "💡 أوفر إلك: الاشتراك المميز بـ {p} نجمة بالشهر فيه {r} تقارير من هالنوع، وكمان التوافق المفصّل والخرائط الفرعية بلا إعلانات. والتقرير الإضافي للمشترك بـ {m} نجمة بس.",
      guest_prem: "✨ شوف الاشتراك المميز", guest_syn_line: "بدك التحليل كامل بملف؟ اشتري تقرير التوافق PDF لوحده:",
      cancel: "إلغاء", rl_title: "بأي لغة بدك التقرير؟", rl_sub: "اختار لغة التقرير قبل ما نجهّزه.", report: "📄 تقرير فلكي PDF", report_gift: "🎁 تقرير فلكي مجاني", report_wait: "عم نجهّز التقرير الفلكي… بياخد شي دقيقة", report_sent: "وصلك التقرير الفلكي عالمحادثة مع البوت", report_lock: "التقرير الفلكي المفصّل للمشتركين المميزين، أو هدية لما حدا يدعيك",
      inv_title: "ادعُ أصحابك", inv_sub: "صديقك بياخد تقرير فلكي مجاني لخارطته، وإنت بتاخد 3 أيام مميز عن كل صديق بيصير نشط.",
      inv_how: "النشط = حفظ خارطته ورجع للبوت بيوم تاني.", inv_link: "رابطك الخاص", inv_copy: "انسخ", inv_copied: "انتسخ الرابط", inv_share: "📤 شارك مع صديق",
      inv_invited: "دعوات", inv_active: "نشطين", inv_days: "يوم مميز ربحته", inv_cta: "🎁 ادعُ صديق: هو بياخد تقرير فلكي مجاني، وإنت 3 أيام مميز",
      inv_share_text: "طلعت خارطتي الفلكية بالخيميائي 🔭 جرّب إنت كمان، وبيوصلك تقرير فلكي مجاني لخارطتك 🎁",
      syn_partner: "💞 ادعُ الشخص التاني: بيحسب خارطته لحاله وبياخد تقرير فلكي هدية.",
      syn_locked_h: "التوافق المفصّل للمميزين", syn_locked: "المشتركين المميزين بيشوفوا التوافق على مستويين مع تقرير PDF:",
      syn_locked_list: ["تفسير كامل لأبعاد العلاقة: الانجذاب، التواصل، القيم، الاستقرار، الاحتكاك", "أقوى الاتصالات بين الخارطتين، والبيوت اللي بيفعّلها كل طرف، والخارطة المركّبة", "الأشتاكوتا الفيدية (36 نقطة) مع الدوشا والمانغاليك", "تقرير توافق PDF مفصّل (30 تقرير بالشهر)"],
      syn_tab_s: "الخلاصة", syn_dims: "أبعاد العلاقة", syn_signs: "الشمس والقمر والزهرة والمريخ", syn_contacts: "أقوى الاتصالات بين الخارطتين",
      syn_balance: "توازن العناصر والطبائع", syn_composite: "الخارطة المركّبة", syn_policy: "حساب محايد: الكوتات الاتجاهية بتنحسب بالاتجاهين وبيأخذ المتوسط.",
      syn_dosha_h: "الدوشا وحالات التخفيف (حسب المدارس)", syn_moon_h: "علاقة برجي القمر والتارا",
      syn_tab_w: "غربي", syn_tab_v: "فيدي", syn_themes: "محاور العلاقة", syn_soft: "متناغم", syn_hard: "متوتر", syn_intense: "مكثّف",
      syn_overlays: "البيوت اللي بيفعّلها كل طرف", syn_ov_line: "كواكب {b} ببيوت {a}", syn_ov_none: "بحاجة لوقت ميلاد دقيق",
      syn_ak: "الأشتاكوتا", syn_ak_note: "الحساب التقليدي بيعتبر الشخص الأول طرف الرجل والتاني طرف المرأة.",
      syn_verdict: { excellent: "ممتاز", good: "جيد", average: "مقبول", low: "ضعيف" }, syn_manglik: "المانغاليك", syn_manglik_yes: "مانغاليك", syn_manglik_no: "غير مانغاليك",
      syn_mbal: "متوازن بين الطرفين", syn_munbal: "غير متوازن بين الطرفين",
      syn_doshas: { nadi: "نادي دوشا", bhakoot: "بهاكوت دوشا", gana: "تباين الغانا" },
      syn_report: "📄 تقرير التوافق PDF", syn_report_left: "باقيلك {n} من {m} هالشهر", syn_report_sent: "وصلك تقرير التوافق عالمحادثة",
      syn_report_buy: "⭐ تقرير إضافي بـ {n} نجمة", syn_report_quota: "خلصت تقارير هالشهر. فيك تشتري تقرير إضافي.", syn_report_paid: "تم الدفع، اضغط على زر التقرير مرة تانية",
      ch_why_h: "شو بتستفيد؟", ch_why: ["محتوى يومي جاهز ومجاني بينشر لحاله بالوقت واللغة اللي بتختارها", "الأوقات بالمنشور محوّلة لتوقيت جمهورك", "منشور ثابت كل يوم بيحافظ على تفاعل قناتك", "💰 عمولة 20% من النجوم اللي بيدفعها كل متابع بيدخل من رابطك، لمدة 3 شهور، وتلغرام بيحوّلها لرصيدك مباشرة"],
      ch_aff_h: "كيف تاخد عمولة 20%؟", ch_aff_steps: ["افتح بروفايل البوت بتلغرام ← «برنامج الإحالة» (أو الإعدادات ← نجومي ← اربح نجوم)", "انضم بقناتك وانسخ رابط الإحالة", "الصقه هون بإعدادات القناة، وكل منشور يومي بيحمل رابطك"],
      ch_ref: "رابط الإحالة تبعك (t.me/…?start=_tgr_…)", ch_ref_bad: "الرابط لازم يكون رابط إحالة البوت من تلغرام",
      prem_contact: "💬 تواصل مع الإدارة", prem_or_invite: "أو اربح أيام مميز مجاناً: كل صديق نشط = 3 أيام", interp_h: "قاعدة التفسيرات", interp_n: "مدخلات محمّلة", interp_up: "رفع ملف قاعدة (تفسيرات أو توافق أو خرائط فلكية أو عبورات وداشات: .sqlite أو .json أو .json.gz)، البوت بيتعرّف عليها لحاله", compat_db: "قاعدة التوافق", acg_db: "قاعدة الخرائط الفلكية", acg_on: "«أفضل أماكنك» شغّالة لكل المميزين (شيل الإشارة لتخفيها عنهم)", interp_ok: "تم الاستيراد: {n} مدخل", send: "ابعتها عالمحادثة", sent: "بعتنا الخارطة عالمحادثة مع البوت",
      share: "شارك", del: "حذف", deleted: "انحذفت الخارطة",
      delc_h: "حذف الخارطة", delc_body: "رح تنحذف خارطة «{n}» نهائياً من خرائطك.", delc_main: "هي «خارطتي»، فبعد الحذف بتصير أقدم خارطة باقية هي خارطتك وبرجك اليومي بيتبعها. وهاد بينحسب من التغييرين المسموحين كل شهر.",
      delc_main0: "وبما إنك غيّرت «خارطتي» مرتين هالشهر، ما رح يكون عندك «خارطتي» لحتى {d}.",
      pl_title: "خريطة أماكنك", pl_sub: "وين بالعالم كواكب «خارطتي» بتكون أقوى: للحب، للشغل، وللبيت. فلك غربي (Astrocartography).",
      pl_soon: "خريطة الأماكن رح تنزل قريباً.", pl_lock_prem: "خريطة الأماكن وأفضل المدن للمشتركين المميزين، وبتنحسب على «خارطتي» بس.",
      pl_lock_main: "حدّد «خارطتي» أول (خارطتك إنت)، وبعدها بتطلعلك الخريطة.", pl_lock_time: "الخريطة بدها وقت الولادة بالدقيقة، و«خارطتي» محفوظة بدون وقت. ضيف خارطتك مع الوقت وخليها «خارطتي».",
      pl_get_prem: "⭐ اشترك بالمميز", pl_go_chart: "روح عالخرائط", pl_all: "الكل", pl_mine: "«خارطتي»",
      pl_l_mc: "وسط السماء", pl_l_ic: "قاع السماء", pl_l_asc: "الطالع", pl_l_dsc: "الغارب", pl_tap: "اضغط على أي خط لتقرا معناه. الدائرة الصفرا مكان ولادتك.",
      pl_no_texts: "تفسيرات الخطوط لسا عم تنجهّز، هلق بتشوف أسماء الخطوط بس.",
      pl_best_h: "أفضل المدن إلك", pl_th_overall: "عام", pl_th_love: "حب", pl_th_career: "شغل", pl_th_home: "بيت",
      pl_best_none: "ما في مدينة كبيرة قريبة من خط مفيد لهالموضوع. جرّب موضوع تاني أو اقرا مدينة بعينها.",
      pl_city_h: "اقرا أي مدينة", pl_city_sub: "اختار مدينة لتشوف الخطوط اللي بتوصلها، وخارطتك المنقولة إذا عشت فيها.",
      pl_send: "ابعت الخريطة لمحادثتي", pl_sent: "بعتنا الخريطة عالمحادثة مع البوت", pl_share: "شارك", pl_share_city: "✈️ شارك هالمدينة مع صديق", km: "كم",
      pl_a_asc: "الطالع", pl_a_dsc: "الغارب", pl_a_mc: "وسط السماء", pl_a_ic: "قاع السماء",
      pl_a_note_asc: "خط الطالع: هون طاقة الكوكب بتبيّن عليك وعلى حضورك وطريقة تعامل الناس معك.",
      pl_a_note_dsc: "خط الغارب: هون الكوكب بيوصلك عن طريق الناس: الشراكات والعلاقات والحب.",
      pl_a_note_mc: "خط وسط السماء: هون الكوكب بيأثر عالشغل والسمعة والطموح.",
      pl_a_note_ic: "خط قاع السماء: هون الكوكب بيأثر عالبيت والعيلة والإحساس بالانتماء.",
      pl_near_h: "الخطوط اللي بتوصل لهون", pl_near_none: "ما في خط كوكب قريب من هالمدينة (أبعد من 800 كم)، فتأثيرها هادي ومحايد.",
      pl_away: "على بعد {n} كم", pl_reloc_h: "خارطتك المنقولة لهالمدينة", pl_reloc_sub: "شوف كيف بيتغير طالعك وبيوت كواكبك إذا عشت هون، مع شرح لكل تغيير.", pl_reloc_btn: "🧭 شوف خارطتي المنقولة (باقيلك {n} من {m})", pl_reloc_open: "🧭 شوف خارطتي المنقولة", pl_reloc_ask_h: "خارطة منقولة جديدة", pl_reloc_ask: "رح نحسب «خارطتي» لمدينة {c}. فيك تشوف الخارطة المنقولة لـ{m} مدينة مختلفة كل 30 يوم، وإذا رجعت لنفس المدينة ما بتنحسب مرة تانية.", pl_reloc_left: "باقيلك {n} مدن هالفترة.", pl_reloc_last: "هاي آخر مدينة إلك هالفترة.", pl_reloc_yes: "احسبها", pl_reloc_lim_h: "خلصت المدن لهالفترة", pl_reloc_lim: "شفت الخارطة المنقولة لـ{m} مدينة خلال آخر 30 يوم. فيك تفتح أي وحدة منهم من جديد، ومدينة جديدة بتصير متاحة بـ{d}.", pl_both_h: "🌗 الخارطتين سوا", pl_reloc_moved_h: "الكواكب اللي بتغيّر بيتها", pl_reloc_same: "بيضلوا بنفس البيت", pl_reloc_quota: "باقيلك {n} من {m} مدن جديدة خلال الـ30 يوم.",
      pl_reloc_asc: "طالعك بيصير {s} (بمكان ولادتك {h}).", pl_reloc_mc: "وسط السماء بيصير {s} (بمكان ولادتك {h}).",
      pl_moved: "بينتقل من البيت {a} للبيت {b}", pl_moved_none: "كل الكواكب بتضل بنفس بيوتها هون.",
      pl_reloc_none: "هالمدينة قريبة من القطب، والبيوت ما بتنحسب هونيك.",
      pl_entry: "🌍 خريطة أماكنك: وين بالعالم إلك أفضل حظ؟", pl_perk_b: "🌍 خريطة الأماكن وأفضل المدن", pl_perk_s: "خطوط كواكب «خارطتي» عالعالم، قراءة لأي مدينة، خارطتك المنقولة لـ15 مدينة بالشهر، وأفضل المدن للحب والشغل والبيت، مع مشاركة مع الأصدقاء",
      mc_h: "تغيير «خارطتي»", mc_body: "بتقدر تغيّر «خارطتي» مرتين بس كل شهر (30 يوم)، لأن برجك اليومي والعبورات والمزايا الشخصية بتنحسب على أساسها. خليها لخارطتك إنت.",
      mc_left2: "باقيلك تغييرين هالشهر.", mc_left1: "هاد آخر تغيير إلك هالشهر.", mc_ok: "أكّد التغيير", mc_admin: "إنت أدمن، فما في حد عليك.",
      mc_limit_h: "خلصت تغييرات هالشهر", mc_limit: "غيّرت «خارطتي» مرتين خلال آخر 30 يوم. بتقدر تغيّرها مرة تانية من {d}.", mc_okay: "تمام",
      mc_mine_off: "ما فيك تخلي هي الخارطة «خارطتي» هلق لأنك غيّرتها مرتين هالشهر. بترجع تقدر من {d}.",
      mc_locked: "انحفظت الخارطة، بس ما صارت «خارطتي» لأنك غيّرتها مرتين هالشهر. بتقدر تخليها خارطتك من {d}.", saved_charts: "خرائطك",
      limit: "الخطة المجانية بتحفظ {n} خرائط. الخارطة انحسبت بس ما انحفظت.",
      need_city: "اختار المدينة من القائمة", need_date: "التاريخ غير صحيح",
      big_sun: "الشمس", big_moon: "القمر", big_asc: "الطالع",
      planets: "الكواكب", sign: "البرج", house: "البيت", aspects: "الاتصالات", elements: "العناصر", modes: "الصفات",
      nak: "النكشترا", lagna: "اللغنا", moon_nak: "نكشترا القمر", dasha: "الدشا الحالية (فمشوتاري)",
      maha: "مها دشا", antar: "أنتار دشا", until: "حتى", timeline: "خط الدشا", full_text: "النص الكامل",
      applying: "يقترب", separating: "يبتعد", retro: "متراجع",
      varga_note: "البروج والبيوت هون حسب الخريطة الفرعية المختارة (البيوت من طالعها). الدرجات والنكشترات والداشا والنص الكامل من خريطة الراشي D1.",
      varga: "الخريطة الفرعية", varga_lock: "الخرائط الفرعية من D2 لـ D60 للمشتركين المميزين (D9 مجانية).",
      syn_title: "التوافق بين خارطتين", syn_sub: "اختار خارطتين من خرائطك. الحساب الأساسي مجاني مقابل فيديو إعلاني قصير، والمفصّل (غربي + فيدي) للمميزين.",
      syn_need: "لازم يكون عندك خارطتين محفوظتين. ضيف خارطة الشخص التاني من «خارطتي».",
      syn_a: "الشخص الأول", syn_b: "الشخص التاني", syn_go_ad: "شاهد إعلاناً واحسب التوافق", syn_go: "احسب التوافق",
      syn_same: "اختار شخصين مختلفين", ad_loading: "عم نحمّل الإعلان…", ad_closed: "انسكّر الإعلان قبل نهايته، جرّب مرة تانية.",
      ad_limit: "وصلت للحد اليومي، جرّب بكرا أو اشترك بالمميز.", ad_paused: "وقفنا مكافآت الإعلانات عحسابك ليوم واحد لأنو النشاط بيشبه البرامج الآلية. إذا هاد غلط، احكيلنا من تبويب «حول».",
      ad_expired: "طوّل الإعلان كتير، جرّب مرة تانية.", ad_fast: "خلص الإعلان قبل وقته، جرّب مرة تانية.", score: "مؤشر التوافق",
      levels: { Minimal: "ضعيف", Medium: "متوسط", Important: "مهم", "Very Important": "مهم جداً", Exceptional: "استثنائي", "Rare Exceptional": "نادر" },
      sky_title: "سماء اليوم", sky_moon: "القمر في", sky_retro: "متراجعة الآن", sky_none: "ولا كوكب متراجع",
      daily_title: "برجك كل يوم بوقتك", daily_sub: "رسالة يومية من البوت بالوقت اللي بتختاره.",
      daily_on: "ابعتلي برجي كل يوم", today_h: "توقعات اليوم", today_none: "توقعات اليوم لسا ما نزلت، جرّب بعد شوي.", tz_note: "الأوقات محوّلة لتوقيت:",
      mo_title: "توقعات الشهر", mo_sub: "برجك هالشهر: الحب والمال والشغل، أسبوع بأسبوع", mo_none: "توقعات هالشهر لسا ما نزلت، جرّب بعد شوي.",
      mo_yours: "برجك", mo_advice: "نصيحة الشهر", mo_sky: "أجواء الشهر العامة",
      mo_cta_h: "عندك سؤال عن برجك؟", mo_cta_sub: "تابعنا على إنستغرام، واترك سؤالك بتعليق على ريلاتنا، ومنرد عليك بالتعليقات أو بريل جديد.",
      mt_title: "توقعاتي الأسبوعية", mt_sub: "عبورات الكواكب على «خارطتي» والداشا، كل أسبوع بيوم ميلادك", mt_on: "ابعتلي ياها عالمحادثة كل أسبوع",
      mt_when: "بتوصلك كل {day} على ساعة الأبراج اليومية", mt_west: "🌍 العبورات", mt_vedic: "🕉 الفيدي", mt_quiet: "أسبوع هادي بدون عبورات قوية على خارطتك.",
      mt_soon: "التوقعات الأسبوعية الشخصية رح تنزل قريباً.", mt_nomain: "التوقعات بتنحسب على «خارطتي». ضيف خارطتك وأشّر عليها بالنجمة.",
      mt_locked: "التوقعات الكاملة، مع تواريخ كل عبور ونصيحته والداشا اللي عم تعيشها، للمشتركين المميزين.", mt_teaser: "أقوى عبور بأسبوعك",
      mt_notime: "ساعة ولادتك مش مسجلة، فما حسبنا البيوت والزوايا والداشا.", mt_advice: "نصيحة",
      weekdays: ["الاتنين", "التلاتا", "الأربعا", "الخميس", "الجمعة", "السبت", "الأحد"],
      timing_db: "قاعدة العبورات والداشات", transits_on: "التوقعات الأسبوعية الشخصية شغّالة للكل (طافية: بس الأدمن بيشوفها)", transits_test: "ابعتلي تقريري هلأ", transits_sent: "بعتنا تقريرك ({n} فقرات)",
      week_title: "الاختيارات الفلكية الأسبوعية", week_sub: "أفضل الأوقات للبدايات والعقود والسفر، بتوقيتك", week_none: "ما في اختيارات منشورة لهالأسبوع لسا.",
      week_locked: "الاختيارات الأسبوعية للمشتركين المميزين: أفضل نوافذ الأسبوع للبدايات والعقود والسفر، وأوقات يُفضّل تجنّبها، محوّلة لتوقيتك.",
      week_tz: "الأوقات محوّلة لتوقيت: ", go_premium: "اشترك بالمميز", send_time: "وقت الإرسال", tz: "المنطقة الزمنية", sign_pick: "البرج",
      sign_auto: "حسب «خارطتي»", save: "احفظ", saved: "انحفظت الإعدادات",
      ch_title: "الأبراج اليومية لقناتك أو مجموعتك",
      ch_sub: "ضيف البوت، وكل يوم بينشر أبراج الـ12 برج كاملة بالوقت اللي بتختاره. مجاناً بالكامل.",
      add_channel: "أضف لقناة", add_group: "أضف لمجموعة",
      ch_steps: "بالقناة لازم يكون البوت مشرف مع صلاحية نشر الرسائل. بعد الإضافة بتظهر هون وبتقدر تغيّر وقت النشر.",
      my_chats: "قنواتك ومجموعاتك", no_chats: "لسا ما ضفت البوت لأي قناة أو مجموعة.", post_lang: "لغة النشر", active: "النشر مفعّل",
      about_title: "عن الخيميائي",
      about_body: "بوت الخيميائي للفلك، من تطوير الخيميائي. الحسابات بمكتبة Swiss Ephemeris، والمحتوى للتأمل والترفيه.",
      follow: "تابعنا على إنستغرام", follow_main_sub: "الصفحة الرسمية للخيميائي", follow_partner_sub: "صفحة متعاونة",
      suggest_title: "اقتراح للتطوير", suggest_sub: "فكرتك أو ملاحظتك بتوصل مباشرة لحساب المطوّر.",
      suggest_ph: "شو الميزة اللي بتحب تشوفها؟ أو شو الشي اللي ما زبط معك؟", suggest_send: "ابعت الاقتراح",
      suggest_ok: "وصل اقتراحك للمطوّر، شكراً", source: "الكود المصدري", source_sub: "مفتوح المصدر بترخيص AGPL-3.0", ui_lang: "لغة الواجهة",
      prem_title: "الخيميائي المميز", prem_sub: "اشتراك شهري بالنجوم يفتح كل المزايا المتقدمة.",
      prem_active: "اشتراكك فعّال حتى ", prem_buy: "اشترك بـ {n} نجمة شهرياً",
      pl_m1: "شهري", pl_per_m: "بالشهر", pl_m1_note: "بيتجدد تلقائياً كل شهر، وفيك توقفه وقت ما بدك",
      pl_m6: "6 أشهر", pl_y1: "سنة كاملة", pl_best: "الأوفر", pl_save: "وفّر {n}%", pl_eq: "يعني {n} نجمة بالشهر",
      pl_once: "دفعة وحدة بدون تجديد تلقائي", pl_extend: "بتنضاف لآخر اشتراكك الحالي",
      pl_stop_note: "إذا اشتريت باقة 6 أشهر أو سنة، منوقّف التجديد الشهري التلقائي حتى ما تندفع مرتين.",
      pl_refund: "باقات 6 أشهر والسنة قابلة للاسترداد خلال 21 يوم من الشراء عبر /paysupport، وبعدها ما بترجع إلا إذا الخدمة ما اشتغلت. الشهري فيك توقف تجديده وقت ما بدك، والشهر المدفوع ما بيرجع إلا عند عطل.", prem_paid: "تم الاشتراك، أهلاً بك بالمميز ✨",
      prem_perks: [["الخرائط الفرعية D2 لـ D60", "الهورا، الدريكانا، النافامشا، الداشامشا وكل الشودشافارغا"],
        ["توافق مفصّل بلا إعلانات", "غربي وفيدي (الأشتاكوتا 36 نقطة) مع 30 تقرير توافق PDF بالشهر (5 بالشهر المجاني للمؤسسين)"],
        ["ملفات غير محدودة", "احفظ خرائط العائلة والأصدقاء بدون حد"],
        ["تقرير فلكي PDF مفصّل", "10 تقارير بالشهر (3 بالشهر المجاني للمؤسسين): تفسير كامل للخارطة الغربية والفيدية مع اليوغات والدشا"],
        ["قريباً للمشتركين", "اختيارات فلكية أسبوعية مخصصة لخارطتك، العبور اليومي الشخصي وتنبيهاته، الحسابات الفيدية المتقدمة (شادبالا وأشتاكافارغا)"]],
      mt_perk_b: "🔭 توقعات أسبوعية شخصية", mt_perk_s: "عبورات الكواكب والداشا على «خارطتي»، بتوصلك كل أسبوع بيوم ميلادك",
      prem_manual: "ما عندك نجوم تلغرام أو ما فيك تشتريها؟",
      pm_btn: "💳 طرق دفع تانية", pm_title: "طرق دفع تانية",
      pm_sub: "تلغرام بيسمح ندفع للخدمات الرقمية بنجوم تلغرام ⭐ بس. هالأزرار بتاخدك لـ<b>وسطاء بيبيعوا النجوم</b>: بتشتري النجوم منهم بالطريقة اللي بتناسبك، بتوصل لحسابك، وبعدها بترجع تدفع فيها هون عادي.",
      pm_sy: "🇸🇾 داخل سوريا", pm_intl: "🌍 بطاقات فيزا وماستر وغيرها", pm_official: "رسمي",
      pm_warn: "⚠️ الوسطاء جهات مستقلة ومنن تابعين إلنا، فما منضمنن. ابدأ بكمية صغيرة، ولا تعطي حدا كلمة سرك أو كود الدخول؛ الوسيط بيحتاج اسم المستخدم (@username) بس.",
      pm_contact: "💬 ما زبط؟ تواصل مع الإدارة",
      priv_h: "الخصوصية وبياناتك", priv_link: "سياسة الخصوصية", priv_sub: "شو منجمع وليش وكيف تمسحه",
      del_btn: "🗑 مسح بياناتي", del_h: "مسح كل بياناتك",
      del_body: "رح ينمسح فوراً ونهائياً: حسابك، كل خرائطك، إعدادات الأبراج اليومية، الدعوات، رسائلك وسجل استخدامك. بيضل بس سجل الدفعات (للاسترداد) وبصمة مشفّرة بتمنع تكرار الهدايا.",
      del_prem: "اشتراكك المميز الحالي رح ينتهي وما بيرجع.", del_type: "للتأكيد اكتب: مسح", del_word: "مسح",
      del_go: "امسح نهائياً", del_done: "انمسحت بياناتك ✨",
      err: "صار خطأ: ", e_net: "ما في اتصال بالإنترنت. تأكد من الشبكة وجرّب مرة تانية.", e_timeout: "السيرفر عم ياخد وقت أطول من العادة. جرّب مرة تانية.",
      e_server: "صار خلل عنا، مو منك. جرّب بعد شوي.", e_busy: "طلبات كتير ورا بعض. استنى دقيقة وجرّب.", e_auth: "انتهت الجلسة. سكّر التطبيق وافتحه من جديد.",
      e_generic: "ما زبط الطلب. جرّب مرة تانية.", e_too_fast: "شوي شوي، استنى ثواني وجرّب.", e_daily_limit: "خلصت محاولات اليوم. بترجع بكرا.",
      e_unknown_city: "ما لقينا هالمدينة. جرّب اسم تاني أو اكتبها بالإنكليزي.", e_invalid_date: "التاريخ مو صحيح. تأكد منه.", e_report_unavailable: "التقرير مو متاح هلق. جرّب بعد شوي.",
      e_title: "ما قدرنا نجيب هالصفحة", retry: "جرّب مرة تانية", waking: "عم نصحّي السيرفر، لحظات…", slow: "لسا شغالين عليها، لحظة…", open_in_tg: "افتح التطبيق من داخل تلغرام عبر البوت.",
      months: ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"],
      signs: ["الحمل", "الثور", "الجوزاء", "السرطان", "الأسد", "العذراء", "الميزان", "العقرب", "القوس", "الجدي", "الدلو", "الحوت"],
      el: { fire: "نار", earth: "تراب", air: "هواء", water: "ماء" }, md: { cardinal: "كاردينال", fixed: "ثابت", mutable: "متحول" },
      ad_overview: "نظرة عامة", ad_users: "المستخدمين", ad_msg: "الرسائل", ad_content: "المحتوى", ad_fb: "الاقتراحات", ad_chats: "القنوات",
      k_users: "المستخدمين", k_new: "جدد اليوم", k_active: "نشطين 7 أيام", k_daily: "مشتركين بالأبراج", k_chats: "قنوات ومجموعات",
      k_charts: "خرائط محسوبة", k_syn: "توافقات", k_prem: "مميزين الآن", k_stars: "نجوم مدفوعة", k_blocked: "حظروا البوت",
      k_series: "آخر 14 يوم", k_newusers: "مستخدمين جدد", k_ads: "الإعلانات (30 يوم)", k_adflags: "حسابات مكافآتها موقوفة", k_adfast: "دايماً عند الحد الأدنى (للمتابعة بس)", ad_unpause: "رجّع المكافآت", ad_until: "لحد", k_req: "طلبات", k_geo: "دول الولادة",
      k_tz: "المناطق الزمنية", k_founders: "مؤسسين", k_inv: "دعوات", k_inv_act: "دعوات نشطة", k_reports: "تقارير فلكية", k_syn_reports: "تقارير توافق", syn_price: "سعر تقرير التوافق الإضافي (نجوم)", k_lang: "اللغات", k_src: "مصادر الدخول", geo_note: "الموقع الحالي غير معروف؛ هاي دولة الولادة بالخارطة الرئيسية.",
      st: { completed: "مكتمل", nofill: "بدون إعلان متاح", skipped: "تخطّى", rejected_fast: "مرفوض (سريع)" },
      search_user: "ابحث بالرقم أو الاسم أو @username", premium_until: "مميز حتى", upgrade: "ترقية", days: "يوم", revoke: "إلغاء المميز",
      note: "ملاحظة (مثلاً: دفع بطريقة أخرى)", granted: "تمت الترقية", revoked: "تم إلغاء المميز", message_user: "راسله",
      msg_to: "إلى", msg_one: "مستخدم واحد (رقم)", msg_text: "نص الرسالة (يدعم <b> و <i> و <a>)", msg_send: "ارسل", msg_queued: "انضافت للإرسال: {n}",
      segs: { all: "الكل", ar: "العربية", en: "الإنجليزية", daily: "مشتركين بالأبراج", premium: "المميزين", free: "المجانيين", inactive7: "غير نشطين 7 أيام" },
      daily_url: "رابط ملف الأبراج اليومية (عربي)", weekly_url: "رابط ملف الاختيارات الأسبوعية (عربي)", daily_url_en: "رابط ملف الأبراج اليومية (إنكليزي)", weekly_url_en: "رابط ملف الاختيارات الأسبوعية (إنكليزي)", price: "سعر الاشتراك (نجوم)",
      rs_h: "وسطاء النجوم (طرق دفع تانية)", rs_sub: "قائمة JSON: region = sy أو intl، والرابط لازم يبدأ بـ https. احفظ قائمة فاضية لترجع الافتراضية.", rs_reset: "الافتراضية",
      bk_h: "النسخة الاحتياطية", bk_sub: "كل يوم الساعة 3:07 الفجر بتوقيت دمشق بتوصلك نسخة من بيانات المستخدمين عالبوت.", bk_now: "ابعتلي نسخة هلأ", bk_ok: "انبعتت النسخة ({n} مستخدم)",
      fetch_now: "اسحب الآن", today_ok: "أبراج اليوم موجودة", today_missing: "أبراج اليوم ناقصة", fetched_days: "آخر الأيام المسحوبة",
      reply: "رد", no_items: "لا يوجد شيء بعد", confirm_send: "رح تنبعت لـ «{n}». تأكيد؟",
    },
    en: {
      rd_entry: "🔮 Book a personal reading", bo_title: "Book a personal reading", bo_sub: "Readings in Arabic by The Alchemist's astrologer. Pick one and a chat with us opens in the bot to agree on the details.",
      bo_book: "💬 Book", bo_ask: "💬 I have a question first", bo_note: "Prices in US dollars; payment is agreed in the chat. Readings are symbolic entertainment content.", bo_terms: "Terms of Service",
      m_title: "See your match with someone", m_sub: "Pick a kind of compatibility and send an invite. When they agree and add their chart, you both get the result at the same moment.",
      m_kind: "Kind", m_kinds: { friend: "🤝 Friendship", love: "💞 Romantic", work: "💼 Work" }, m_mychart: "My chart",
      m_send: "📨 Invite someone", m_group: "👥 Match with a group's members", m_out: "🔗 Share the link outside Telegram",
      m_group_tip: "Pick the group; the bot joins and posts the invite there. Each match summary is posted in the group, reports never are.",
      m_copied: "Link copied ✅", m_need_chart: "You need a chart first.", m_make_chart: "+ Cast my chart",
      m_inv_h: "{n} would like to see your compatibility", m_inv_note: "Your birth details stay private: {n} only sees the result and your first name.",
      m_inv_group: "💡 Heads-up: the summary (both first names and the score) will be posted in «{g}». Full reports are never sent to groups.",
      m_pick: "Choose your chart", m_yes: "✅ I agree, show us", m_no: "❌ No thanks", m_no_done: "Done, we let them know you'd rather not 🙏",
      m_expired: "This invite has expired or was cancelled.", m_mine: "That's your own invite 🙂 send it to the other person.", m_self: "You can't match with yourself 🙂",
      m_score: "compatibility", m_report: "📄 Full compatibility report", m_again: "🔁 Try with someone else",
      m_rep_q: "📄 Preparing the report; it goes to both of you", m_rep_before: "Already requested; it goes to both of you",
      m_rep_paid: "Paid ✅ the report is being prepared for both of you", m_sent_both: "The result was also sent to both of you on Telegram 💌", m_entry: "💞 See your match with someone: friendship, romance or work",
      brand: "The Alchemist", beta: "Developed by The Alchemist", premium_btn: "✨ Premium",
      tab_chart: "Charts", my_chart: "My chart", make_main: "This is my chart",
      is_mine: "This is my own chart", is_mine_note: "“My chart” is the one your daily horoscope, transits and personal forecasts follow. Other charts are for family, friends and compatibility.",
      main_set: "⭐ This is now “My chart”: your daily horoscope and personal features follow it", tab_syn: "Match", tab_daily: "Today", tab_channels: "Channels", tab_about: "About", tab_admin: "Admin",
      hero_title: "Your chart: the sky at the moment you were born", hero_sub: "Western and Vedic, with a North or South Indian chart.",
      new_chart: "New chart", name: "Name", name_ph: "Your name or the chart owner's",
      date: "Birth date", day: "Day", month: "Month", year: "Year",
      time: "Birth time", hour: "Hour", minute: "Minute", unknown_time: "I don't know the birth time",
      unknown_note: "We'll cast it for noon, without Ascendant and houses, which need the exact time.",
      place: "Birthplace", continent: "Continent", country: "Country", city_ph: "Search your city…",
      indian_style: "Indian chart style", north: "North", south: "South", calc: "Calculate chart", calculating: "Calculating…",
      western: "Western", vedic: "Vedic", fd_title: "Founding membership", fd_sub: "A free Premium month for the first {n} members: {d} days of every Premium feature.", fd_left: "{n} of {t} left",
      fd_soon: "Opens {d}: a free Premium month for the first {n} members. Get your chart ready now.", fd_claim: "🌟 Claim your free seat", fd_claim_chart: "Cast your chart and claim a seat",
      fd_need_chart: "Cast and save your chart first, then claim your seat.", fd_done: "🌟 Welcome, founding member #{n}!", fd_full: "All founding seats are taken",
      fd_already: "You're already a founding member", fd_not_started: "Founding membership hasn't opened yet", fd_badge: "Founding member #{n}",
      q_natal: "{n} of {m} astrological reports left this month", q_syn: "{n} of {m} compatibility reports left this month",
      queued: "Your report is in the queue (position {n}); it will arrive in your chat with the bot.", in_progress: "One of your reports is being prepared; wait for it before requesting another.",
      extra_h: "This month's reports are used", extra_natal: "You've used the astrological reports included in your plan ({m}). You can order an extra one with Stars.",
      extra_syn: "You've used the compatibility reports included ({m}). You can order an extra one with Stars.", extra_buy: "⭐ Extra report for {n} Stars", extra_paid: "Paid. Request the report again",
      guest_h: "Single PDF report", guest_natal: "A detailed astrological PDF report (Western and Vedic) for a chart of your choice.", guest_syn: "A detailed compatibility PDF report (Western and Vedic) for two charts.",
      guest_buy: "⭐ Buy one report for {n} Stars", guest_tip: "💡 Better value: Premium is {p} Stars a month and includes {r} reports of this kind, plus detailed compatibility and divisional charts with no ads. Extra reports for members are only {m} Stars.",
      guest_prem: "✨ See Premium", guest_syn_line: "Want the full analysis as a file? Buy the compatibility PDF on its own:",
      cancel: "Cancel", rl_title: "Which language for the report?", rl_sub: "Choose the report language before we prepare it.", report: "📄 Astrological report PDF", report_gift: "🎁 Free astrological report", report_wait: "Preparing your astrological report… about a minute", report_sent: "Astrological report sent to your chat with the bot", report_lock: "The detailed astrological report is for Premium members, or a gift when someone invites you",
      inv_title: "Invite friends", inv_sub: "Your friend gets a free astrological report; you get 3 Premium days for every friend who becomes active.",
      inv_how: "Active = saved a chart and came back another day.", inv_link: "Your link", inv_copy: "Copy", inv_copied: "Link copied", inv_share: "📤 Share with a friend",
      inv_invited: "Invited", inv_active: "Active", inv_days: "Premium days earned", inv_cta: "🎁 Invite a friend: they get a free astrological report, you get 3 Premium days",
      inv_share_text: "I cast my birth chart with The Alchemist 🔭 Try it and get a free astrological report of yours 🎁",
      syn_partner: "💞 Invite the other person: they cast their own chart and get an astrological report as a gift.",
      syn_locked_h: "Detailed compatibility is Premium", syn_locked: "Premium members see compatibility on two levels, plus a PDF report:",
      syn_locked_list: ["Full reading of each dimension: attraction, communication, values, stability, friction", "Strongest contacts, the houses each person activates, and the composite chart", "Vedic Ashtakoota (36 points) with doshas and Manglik", "Detailed compatibility PDF report (30 a month)"],
      syn_tab_s: "Summary", syn_dims: "Relationship dimensions", syn_signs: "Sun, Moon, Venus and Mars", syn_contacts: "Strongest contacts",
      syn_balance: "Elements and modalities", syn_composite: "Composite chart", syn_policy: "Gender-neutral: directional kootas are computed both ways and averaged.",
      syn_dosha_h: "Doshas and mitigations (school-dependent)", syn_moon_h: "Moon-sign relation and Tara",
      syn_tab_w: "Western", syn_tab_v: "Vedic", syn_themes: "Relationship themes", syn_soft: "Harmonious", syn_hard: "Tense", syn_intense: "Intense",
      syn_overlays: "Houses each person activates", syn_ov_line: "{b}'s planets in {a}'s houses", syn_ov_none: "Needs an exact birth time",
      syn_ak: "Ashtakoota", syn_ak_note: "Classically the first person is read as the groom and the second as the bride.",
      syn_verdict: { excellent: "Excellent", good: "Good", average: "Acceptable", low: "Low" }, syn_manglik: "Manglik", syn_manglik_yes: "Manglik", syn_manglik_no: "Not Manglik",
      syn_mbal: "Balanced between both", syn_munbal: "Not balanced between both",
      syn_doshas: { nadi: "Nadi dosha", bhakoot: "Bhakoot dosha", gana: "Gana contrast" },
      syn_report: "📄 Compatibility report PDF", syn_report_left: "{n} of {m} left this month", syn_report_sent: "Compatibility report sent to your chat",
      syn_report_buy: "⭐ Extra report for {n} Stars", syn_report_quota: "This month's reports are used up. You can buy an extra one.", syn_report_paid: "Paid. Tap the report button again",
      ch_why_h: "What you get", ch_why: ["Free daily content posted automatically at your time and language", "Times in posts are converted to your audience's zone", "A steady daily post keeps your channel engaged", "💰 20% of the Stars spent by everyone who joins through your link, for 3 months, paid by Telegram to your balance"],
      ch_aff_h: "How to earn the 20%", ch_aff_steps: ["Open the bot's profile in Telegram → Affiliate program (or Settings → My Stars → Earn Stars)", "Join with your channel and copy the referral link", "Paste it here in the channel settings so every daily post carries it"],
      ch_ref: "Your referral link (t.me/…?start=_tgr_…)", ch_ref_bad: "Use the bot's Telegram referral link",
      prem_contact: "💬 Contact the team", prem_or_invite: "Or earn Premium days for free: each active friend = 3 days", interp_h: "Interpretation database", interp_n: "entries loaded", interp_up: "Upload a database (interpretations, compatibility, astrocartography or transits and dashas: .sqlite, .json or .json.gz); detected automatically", compat_db: "Compatibility database", acg_db: "Astrocartography database", acg_on: "«Your best places» is on for all Premium users (untick to hide it from them)", interp_ok: "Imported: {n} entries", send: "Send to chat", sent: "Chart sent to your chat with the bot",
      share: "Share", del: "Delete", deleted: "Chart deleted",
      delc_h: "Delete chart", delc_body: "The chart “{n}” will be permanently removed from your charts.", delc_main: "This is “My chart”; after deleting, your oldest remaining chart becomes your chart and your daily horoscope follows it. That counts as one of your two changes this month.",
      delc_main0: "You’ve already changed “My chart” twice this month, so you won’t have one until {d}.",
      pl_title: "Your places map", pl_sub: "Where in the world the planets of “My chart” are strongest: for love, career and home. Western astrology (astrocartography).",
      pl_soon: "The places map is coming soon.", pl_lock_prem: "The places map and best cities are for Premium members, for “My chart” only.",
      pl_lock_main: "Set “My chart” first (your own chart), then your map appears.", pl_lock_time: "The map needs the birth time to the minute, and “My chart” has none. Add your chart with the time and make it “My chart”.",
      pl_get_prem: "⭐ Get Premium", pl_go_chart: "Go to charts", pl_all: "All", pl_mine: "“My chart”",
      pl_l_mc: "Midheaven", pl_l_ic: "Lower heaven", pl_l_asc: "Rising", pl_l_dsc: "Setting", pl_tap: "Tap any line to read what it means. The gold dot is where you were born.",
      pl_no_texts: "The line interpretations are still being prepared; for now you see the line names only.",
      pl_best_h: "Your best cities", pl_th_overall: "Overall", pl_th_love: "Love", pl_th_career: "Career", pl_th_home: "Home",
      pl_best_none: "No big city sits near a helpful line for this theme. Try another theme or read a city of your choice.",
      pl_city_h: "Read any city", pl_city_sub: "Pick a city to see the lines that reach it, and your relocated chart if you lived there.",
      pl_send: "Send the map to my chat", pl_sent: "Map sent to your chat with the bot", pl_share: "Share", pl_share_city: "✈️ Share this city with a friend", km: "km",
      pl_a_asc: "Rising", pl_a_dsc: "Setting", pl_a_mc: "Midheaven", pl_a_ic: "Lower heaven",
      pl_a_note_asc: "Rising line: here the planet shows in you, your presence and how people meet you.",
      pl_a_note_dsc: "Setting line: here the planet reaches you through other people: partners, relationships, love.",
      pl_a_note_mc: "Midheaven line: here the planet colours your career, reputation and ambitions.",
      pl_a_note_ic: "Lower-heaven line: here the planet colours home, family and belonging.",
      pl_near_h: "Lines that reach this city", pl_near_none: "No planet line comes near this city (over 800 km away), so its influence is calm and neutral.",
      pl_away: "{n} km away", pl_reloc_h: "Your relocated chart for this city", pl_reloc_sub: "See how your Ascendant and your planets' houses change if you live here, with what each change means.", pl_reloc_btn: "🧭 See my relocated chart ({n} of {m} left)", pl_reloc_open: "🧭 See my relocated chart", pl_reloc_ask_h: "A new relocated chart", pl_reloc_ask: "We'll cast “My chart” for {c}. You can see relocated charts for {m} different cities every 30 days; opening the same city again doesn't count twice.", pl_reloc_left: "You have {n} cities left for now.", pl_reloc_last: "This is your last city for now.", pl_reloc_yes: "Cast it", pl_reloc_lim_h: "No new cities left for now", pl_reloc_lim: "You've opened relocated charts for {m} cities in the last 30 days. You can reopen any of them, and a new city becomes available on {d}.", pl_both_h: "🌗 Both charts together", pl_reloc_moved_h: "Planets that change house", pl_reloc_same: "Stay in the same house", pl_reloc_quota: "{n} of {m} new cities left in this 30-day window.",
      pl_reloc_asc: "Your ascendant becomes {s} (at birth: {h}).", pl_reloc_mc: "Your midheaven becomes {s} (at birth: {h}).",
      pl_moved: "moves from house {a} to house {b}", pl_moved_none: "Every planet stays in the same house here.",
      pl_reloc_none: "This city is close to the pole, where houses can't be worked out.",
      pl_entry: "🌍 Your places map: where in the world are you luckiest?", pl_perk_b: "🌍 Places map and best cities", pl_perk_s: "The planet lines of “My chart” across the world, a reading for any city, your relocated chart for 15 cities a month, and your best cities for love, career and home, to share with friends",
      mc_h: "Change “My chart”", mc_body: "You can change “My chart” only twice a month (30 days), because your daily horoscope, transits and personal features are worked out from it. Keep it for your own chart.",
      mc_left2: "You have 2 changes left this month.", mc_left1: "This is your last change this month.", mc_ok: "Confirm change", mc_admin: "You’re an admin, so there’s no limit for you.",
      mc_limit_h: "No changes left this month", mc_limit: "You’ve changed “My chart” twice in the last 30 days. You can change it again from {d}.", mc_okay: "OK",
      mc_mine_off: "You can’t make this “My chart” right now because you’ve changed it twice this month. You can again from {d}.",
      mc_locked: "Chart saved, but it isn’t “My chart” yet because you’ve changed it twice this month. You can make it yours from {d}.", saved_charts: "Your charts",
      limit: "Free plan keeps {n} charts. This one was calculated but not saved.",
      need_city: "Choose a city from the list", need_date: "Invalid date",
      big_sun: "Sun", big_moon: "Moon", big_asc: "Rising",
      planets: "Planets", sign: "Sign", house: "House", aspects: "Aspects", elements: "Elements", modes: "Modalities",
      nak: "Nakshatra", lagna: "Lagna", moon_nak: "Moon nakshatra", dasha: "Current dasha (Vimshottari)",
      maha: "Mahadasha", antar: "Antardasha", until: "until", timeline: "Dasha timeline", full_text: "Full text",
      applying: "applying", separating: "separating", retro: "retrograde",
      varga_note: "Signs and houses here are for the selected divisional chart (houses counted from its own lagna). Degrees, nakshatras, dasha and the full text come from the Rashi chart (D1).",
      varga: "Divisional chart", varga_lock: "Divisional charts D2–D60 are for Premium members (D9 is free).",
      syn_title: "Compatibility of two charts", syn_sub: "Pick two saved charts. The basic reading is free for a short video ad; the detailed one (Western + Vedic) is Premium.",
      syn_need: "You need two saved charts. Add the other person's chart in My chart.",
      syn_a: "First person", syn_b: "Second person", syn_go_ad: "Watch an ad and compare", syn_go: "Compare charts",
      syn_same: "Pick two different people", ad_loading: "Loading the ad…", ad_closed: "The ad was closed early. Try again.",
      ad_limit: "Daily limit reached. Try tomorrow or go Premium.", ad_paused: "Ad rewards are paused on your account for a day because the activity looks automated. If that's wrong, tell us from the About tab.",
      ad_expired: "The ad took too long. Try again.", ad_fast: "The ad ended too early. Try again.", score: "Compatibility score",
      levels: {},
      sky_title: "Today's sky", sky_moon: "Moon in", sky_retro: "Retrograde now", sky_none: "No planet retrograde",
      daily_title: "Your horoscope, daily, on your time", daily_sub: "A daily message from the bot at the time you choose.",
      daily_on: "Send me my horoscope every day", today_h: "Today's reading", today_none: "Today's reading isn't out yet; try again shortly.", tz_note: "Times shown in:",
      mo_title: "Monthly forecast", mo_sub: "Your sign this month: love, money and work, week by week", mo_none: "This month's forecast isn't out yet; try again shortly.",
      mo_yours: "your sign", mo_advice: "Advice of the month", mo_sky: "The month's general atmosphere",
      mo_cta_h: "Got a question about your sign?", mo_cta_sub: "Follow us on Instagram and leave your question as a comment on our reels; we answer in the comments or in a new reel.",
      mt_title: "My weekly forecast", mt_sub: "Planets moving over “My chart” and your dasha, every week on the day you were born", mt_on: "Send it to my chat every week",
      mt_when: "Arrives every {day} at your daily horoscope time", mt_west: "🌍 Transits", mt_vedic: "🕉 Vedic", mt_quiet: "A quiet week with no strong transits to your chart.",
      mt_soon: "Personal weekly forecasts are coming soon.", mt_nomain: "The forecast is worked out from “My chart”. Add your chart and mark it with the star.",
      mt_locked: "The full forecast, with each transit's dates and advice and your current dasha, is for Premium members.", mt_teaser: "Your strongest transit this week",
      mt_notime: "Your birth time isn't saved, so houses, angles and the dasha are left out.", mt_advice: "Advice",
      weekdays: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
      timing_db: "Transits and dashas database", transits_on: "Personal weekly forecasts are on for everyone (off: admins only)", transits_test: "Send me my forecast now", transits_sent: "Sent your forecast ({n} items)",
      week_title: "Weekly electional picks", week_sub: "Best windows for beginnings, contracts and travel, in your time", week_none: "No picks published for this week yet.",
      week_locked: "Weekly picks are for Premium members: the week's best windows for beginnings, contracts and travel, plus times to avoid, in your time zone.",
      week_tz: "Times shown in: ", go_premium: "Go Premium", send_time: "Send at", tz: "Time zone", sign_pick: "Sign",
      sign_auto: "From “My chart”", save: "Save", saved: "Settings saved",
      ch_title: "Daily horoscopes for your channel or group",
      ch_sub: "Add the bot and it posts all 12 signs every day at the time you choose. Completely free.",
      add_channel: "Add to a channel", add_group: "Add to a group",
      ch_steps: "In channels the bot must be an admin allowed to post. After adding, it appears here and you can set the time.",
      my_chats: "Your channels and groups", no_chats: "You haven't added the bot anywhere yet.", post_lang: "Post language", active: "Posting on",
      about_title: "About The Alchemist",
      about_body: "The Alchemist astrology bot, developed by The Alchemist. Calculations use the Swiss Ephemeris; content is for reflection and entertainment.",
      follow: "Follow us on Instagram", follow_main_sub: "The Alchemist's official page", follow_partner_sub: "Partner page",
      suggest_title: "Suggest an improvement", suggest_sub: "Your idea goes straight to the developer's account.",
      suggest_ph: "What would you like to see? What didn't work?", suggest_send: "Send suggestion",
      suggest_ok: "Your suggestion reached the developer. Thanks", source: "Source code", source_sub: "Open source under AGPL-3.0", ui_lang: "Interface language",
      prem_title: "Alchemist Premium", prem_sub: "A monthly Stars subscription that unlocks every advanced feature.",
      prem_active: "Your subscription is active until ", prem_buy: "Subscribe for {n} Stars a month",
      pl_m1: "Monthly", pl_per_m: "a month", pl_m1_note: "Renews automatically every month; cancel any time",
      pl_m6: "6 months", pl_y1: "1 year", pl_best: "Best value", pl_save: "Save {n}%", pl_eq: "{n} Stars a month",
      pl_once: "one payment, no auto-renewal", pl_extend: "added after your current subscription ends",
      pl_stop_note: "If you buy 6 months or a year, we stop your monthly auto-renewal so you aren't charged twice.",
      pl_refund: "6-month and 1-year plans are refundable within 21 days of purchase via /paysupport; after that, only if the service didn't work. You can stop the monthly renewal any time; a paid month is refunded only if something didn't work.", prem_paid: "You're Premium now ✨",
      prem_perks: [["Divisional charts D2–D60", "Hora, Drekkana, Navamsha, Dashamsha and the full Shodashavarga"],
        ["Detailed compatibility, no ads", "Western and Vedic (36-point Ashtakoota) with 30 compatibility PDF reports a month (5 in the founders' free month)"],
        ["Unlimited profiles", "Save family and friends without a limit"],
        ["Detailed astrological report PDF", "10 a month (3 in the founders' free month): full Western and Vedic interpretation with yogas and dashas"],
        ["Coming for members", "Weekly electional picks tailored to your chart, personal daily transits and their alerts, advanced Vedic strength (Shadbala, Ashtakavarga)"]],
      mt_perk_b: "🔭 Personal weekly forecast", mt_perk_s: "Transits and dashas on “My chart”, every week on the weekday you were born",
      prem_manual: "No Telegram Stars, or can't buy them?",
      pm_btn: "💳 Other payment methods", pm_title: "Other payment methods",
      pm_sub: "Telegram only allows digital services to be paid with Telegram Stars ⭐. These buttons take you to <b>Stars resellers</b>: buy Stars from them with a method that suits you, they land in your account, then come back and pay here as usual.",
      pm_sy: "🇸🇾 Inside Syria", pm_intl: "🌍 Visa, Mastercard and more", pm_official: "official",
      pm_warn: "⚠️ Resellers are independent and not affiliated with us, so we can't guarantee them. Start small and never share your password or login code; a reseller only needs your @username.",
      pm_contact: "💬 Didn't work? Contact the team",
      priv_h: "Privacy & your data", priv_link: "Privacy policy", priv_sub: "What we collect, why, and how to delete it",
      del_btn: "🗑 Delete my data", del_h: "Delete all your data",
      del_body: "This immediately and permanently deletes your account, all your charts, daily horoscope settings, invites, messages and usage history. Only payment records (for refunds) and an encrypted fingerprint that blocks repeat gifts remain.",
      del_prem: "Your active Premium will end and is not refunded.", del_type: "To confirm, type: DELETE", del_word: "DELETE",
      del_go: "Delete permanently", del_done: "Your data has been deleted ✨",
      err: "Error: ", e_net: "No internet connection. Check your network and try again.", e_timeout: "The server is taking longer than usual. Try again.",
      e_server: "Something went wrong on our side, not yours. Try again shortly.", e_busy: "Too many requests in a row. Wait a minute and try again.", e_auth: "Your session expired. Close the app and open it again.",
      e_generic: "That didn't work. Try again.", e_too_fast: "Slow down a little, wait a few seconds and try again.", e_daily_limit: "You've used today's tries. They come back tomorrow.",
      e_unknown_city: "We couldn't find that city. Try another spelling.", e_invalid_date: "That date isn't valid. Please check it.", e_report_unavailable: "Reports aren't available right now. Try again shortly.",
      e_title: "We couldn't load this page", retry: "Try again", waking: "Waking the server, one moment…", slow: "Still working on it, one moment…", open_in_tg: "Open the app from inside Telegram via the bot.",
      months: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
      signs: ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"],
      el: { fire: "Fire", earth: "Earth", air: "Air", water: "Water" }, md: { cardinal: "Cardinal", fixed: "Fixed", mutable: "Mutable" },
      ad_overview: "Overview", ad_users: "Users", ad_msg: "Messages", ad_content: "Content", ad_fb: "Feedback", ad_chats: "Channels",
      k_users: "Users", k_new: "New today", k_active: "Active 7 days", k_daily: "Daily subscribers", k_chats: "Channels & groups",
      k_charts: "Charts cast", k_syn: "Synastries", k_prem: "Premium now", k_stars: "Stars paid", k_blocked: "Blocked the bot",
      k_series: "Last 14 days", k_newusers: "New users", k_ads: "Ads (30 days)", k_adflags: "Accounts with paused rewards", k_adfast: "Always at the minimum time (watch only)", ad_unpause: "Restore rewards", ad_until: "until", k_req: "requests", k_geo: "Birth countries",
      k_tz: "Time zones", k_founders: "Founders", k_inv: "Invites", k_inv_act: "Active invites", k_reports: "Astrological reports", k_syn_reports: "Compatibility reports", syn_price: "Extra compatibility report price (Stars)", k_lang: "Languages", k_src: "Sources", geo_note: "Current location is unknown; this is the birth country of the main chart.",
      st: { completed: "completed", nofill: "no fill", skipped: "skipped", rejected_fast: "rejected (too fast)" },
      search_user: "Search by id, name or @username", premium_until: "Premium until", upgrade: "Upgrade", days: "days", revoke: "Revoke premium",
      note: "Note (e.g. paid another way)", granted: "Upgraded", revoked: "Premium revoked", message_user: "Message",
      msg_to: "To", msg_one: "One user (id)", msg_text: "Message (supports <b>, <i>, <a>)", msg_send: "Send", msg_queued: "Queued: {n}",
      segs: { all: "Everyone", ar: "Arabic", en: "English", daily: "Daily subscribers", premium: "Premium", free: "Free", inactive7: "Inactive 7 days" },
      daily_url: "Daily horoscope file (Arabic)", weekly_url: "Weekly picks file (Arabic)", daily_url_en: "Daily horoscope file (English)", weekly_url_en: "Weekly picks file (English)", price: "Subscription price (Stars)",
      rs_h: "Stars resellers (other payment methods)", rs_sub: "JSON list: region = sy or intl; links must start with https. Save an empty list to restore the defaults.", rs_reset: "Defaults",
      bk_h: "Backup", bk_sub: "Every day at 03:07 Damascus time you get a copy of the user data in the bot chat.", bk_now: "Send me a backup now", bk_ok: "Backup sent ({n} users)",
      fetch_now: "Fetch now", today_ok: "Today's horoscopes are in", today_missing: "Today's horoscopes are missing", fetched_days: "Latest fetched days",
      reply: "Reply", no_items: "Nothing yet", confirm_send: "Send to “{n}”? Confirm?",
    },
  };
  const GLYPHS = [..."♈♉♊♋♌♍♎♏♐♑♒♓"].map((g) => g + "︎");
  const PL = {
    sun: ["☉", "الشمس", "Sun"], moon: ["☽", "القمر", "Moon"], mercury: ["☿", "عطارد", "Mercury"], venus: ["♀", "الزهرة", "Venus"],
    mars: ["♂", "المريخ", "Mars"], jupiter: ["♃", "المشتري", "Jupiter"], saturn: ["♄", "زحل", "Saturn"], uranus: ["♅", "أورانوس", "Uranus"],
    neptune: ["♆", "نبتون", "Neptune"], pluto: ["♇", "بلوتو", "Pluto"], mean_north_lunar_node: ["☊", "العقدة الشمالية", "N. Node"],
    mean_south_lunar_node: ["☋", "كيتو", "Ketu"], chiron: ["⚷", "كايرون", "Chiron"], ascendant: ["AC", "الطالع", "Asc"], medium_coeli: ["MC", "وسط السماء", "MC"],
  };
  const VNAME = { mean_north_lunar_node: ["راهو", "Rahu"], mean_south_lunar_node: ["كيتو", "Ketu"] };
  const ASP = { conjunction: ["☌", "اقتران", "Conjunction"], opposition: ["☍", "مقابلة", "Opposition"], trine: ["△", "تثليث", "Trine"],
    square: ["□", "تربيع", "Square"], sextile: ["⚹", "تسديس", "Sextile"] };
  const DASHA = { ketu: ["كيتو", "Ketu"], venus: ["الزهرة", "Venus"], sun: ["الشمس", "Sun"], moon: ["القمر", "Moon"], mars: ["المريخ", "Mars"],
    rahu: ["راهو", "Rahu"], jupiter: ["المشتري", "Jupiter"], saturn: ["زحل", "Saturn"], mercury: ["عطارد", "Mercury"] };
  const PHASES = { "New Moon": "محاق", "Waxing Crescent": "هلال متزايد", "First Quarter": "تربيع أول", "Waxing Gibbous": "أحدب متزايد",
    "Full Moon": "بدر", "Waning Gibbous": "أحدب متناقص", "Last Quarter": "تربيع أخير", "Third Quarter": "تربيع أخير", "Waning Crescent": "هلال متناقص" };

  const S = { lang: "ar", theme: "dark", session: null, tab: "chart", chart: null, profileId: null, system: "western", style: "north",
              form: {}, editing: false, varga: 1, vargaSvg: null, vargas: null, adminTab: "overview" };
  const $ = (sel, el = document) => el.querySelector(sel);
  const T = (k) => I18N[S.lang][k] ?? I18N.ar[k] ?? k;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const haptic = (t = "light") => { try { tg.HapticFeedback.impactOccurred(t); } catch (e) {} };
  const pn = (k) => (PL[k] ? PL[k][S.lang === "ar" ? 1 : 2] : k);
  const vn = (k) => (VNAME[k] ? VNAME[k][S.lang === "ar" ? 0 : 1] : pn(k));
  const sn = (i) => T("signs")[i];
  const deg = (d) => { let a = Math.floor(d), m = Math.round((d - a) * 60); if (m === 60) { a += 1; m = 0; } return `<span class="num">${a}°${String(m).padStart(2, "0")}′</span>`; };
  const fmtNum = (n) => Number(n || 0).toLocaleString("en-US");

  function toast(msg) {
    const el = $("#toast"); el.textContent = msg; el.classList.add("show");
    clearTimeout(toast._t); toast._t = setTimeout(() => el.classList.remove("show"), 2800);
  }

  /* Network: every request ends (timeout), errors carry a kind, and a slow request shows a hint. */
  let pending = 0, slowT = null;
  function slowHint(on) {
    let el = $("#slow");
    if (!el) { el = document.createElement("div"); el.id = "slow"; el.setAttribute("role", "status"); el.setAttribute("aria-live", "polite"); document.body.appendChild(el); }
    if (on) { el.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${T(S.warm ? "slow" : "waking")}`; el.classList.add("show"); }
    else el.classList.remove("show");
  }
  function netErr(kind, status, detail) {
    const e = new Error(detail || (status ? String(status) : kind)); e.kind = kind; e.status = status || 0; return e;
  }
  async function api(path, opts = {}) {
    const headers = { "Content-Type": "application/json" };
    if (DEV) headers.Authorization = "dev " + DEV;
    else if (tg && tg.initData) headers.Authorization = "tma " + tg.initData;
    const { timeout = 60000, ...rest } = opts;
    const ctl = new AbortController();
    const kill = setTimeout(() => ctl.abort(), timeout);
    if (pending++ === 0) slowT = setTimeout(() => slowHint(true), 4000);
    try {
      let r;
      try { r = await fetch(path, { ...rest, signal: ctl.signal, headers: { ...headers, ...(rest.headers || {}) } }); }
      catch (e) { throw netErr(ctl.signal.aborted ? "timeout" : "net"); }
      if (!r.ok) {
        let d = ""; try { d = (await r.json()).detail; } catch (e) {}
        throw netErr("http", r.status, typeof d === "string" ? d : "");
      }
      S.warm = true;
      try { return await r.json(); } catch (e) { throw netErr(ctl.signal.aborted ? "timeout" : "net"); }
    } finally {
      clearTimeout(kill);
      if (--pending === 0) { clearTimeout(slowT); slowHint(false); }
    }
  }
  /* A sentence the reader can act on, never a raw code. */
  function friendlyErr(e) {
    if (!e) return T("e_generic");
    if (e.kind === "net" || (typeof navigator !== "undefined" && navigator.onLine === false)) return T("e_net");
    if (e.kind === "timeout") return T("e_timeout");
    const code = String(e.message || "").split(":")[0].trim().replace(/\s+/g, "_");
    const own = I18N[S.lang]["e_" + code] || I18N.ar["e_" + code];
    if (own && typeof own === "string") return own;
    const st = e.status || 0;
    if (st === 401 || /initdata|init data|auth/i.test(e.message || "")) return T("e_auth");
    if (st === 429) return T("e_busy");
    if (st >= 500) return T("e_server");
    return T("e_generic");
  }
  function errorCard(e, withRetry = true) {
    const code = e && e.status ? `<small class="muted num" dir="ltr">${esc(e.status)}${e.message && e.message !== String(e.status) ? " · " + esc(e.message) : ""}</small>` : "";
    return `<div class="errcard" role="alert"><p class="errcard-t">${T("e_title")}</p><p class="small">${esc(friendlyErr(e))}</p>${code}
      ${withRetry ? `<button class="btn small" data-retry>${T("retry")}</button>` : ""}</div>`;
  }
  function renderErr(el, e, retry) {
    if (!el) return;
    el.innerHTML = errorCard(e, !!retry);
    const b = el.querySelector("[data-retry]");
    if (b && retry) b.onclick = () => { haptic(); b.disabled = true; retry(); };
  }
  const post = (path, body) => api(path, { method: "POST", body: JSON.stringify(body || {}) });

  function openLink(url) { if (tg && tg.openLink) tg.openLink(url); else window.open(url, "_blank"); }
  function openTg(url) { if (tg && tg.openTelegramLink) tg.openTelegramLink(url); else window.open(url, "_blank"); }
  function countryName(iso) { try { return new Intl.DisplayNames([S.lang], { type: "region" }).of(iso); } catch (e) { return iso; } }
  const skeleton = (n = 3) => `<div class="skel" aria-hidden="true">${"<div></div>".repeat(n)}</div>`;

  function applyLang() {
    document.documentElement.lang = S.lang;
    document.documentElement.dir = S.lang === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-t]").forEach((el) => { el.innerHTML = T(el.dataset.t); });
  }

  /* ───────────── tabs ───────────── */
  const VIEWS = {};
  const isPrem = () => !!(S.session && (S.session.premium || S.session.is_admin));
  document.addEventListener("click", (e) => {           // in-view shortcuts to other screens
    const b = e.target.closest("[data-nav]");
    if (b && !b.closest(".sheet")) { e.preventDefault(); haptic(); setTab(b.dataset.nav); }
  });

  /* Back stack: tab bar starts fresh, inner moves remember where you came from. Telegram's BackButton follows it. */
  S.hist = [];
  function setTab(tab, how) {
    if (!VIEWS[tab]) tab = "chart";
    if (how === "root") S.hist = [];
    else if (how !== "back" && S.tab && S.tab !== tab) { S.hist.push(S.tab); if (S.hist.length > 20) S.hist.shift(); }
    S.tab = tab;
    document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
    $("#prem-btn").classList.toggle("on", tab === "premium");
    const v = $("#view"); v.classList.remove("enter"); void v.offsetWidth; v.classList.add("enter");
    const fail = (e) => { if (S.tab === tab) renderErr($("#view"), e, () => setTab(tab, "back")); };
    try { const p = VIEWS[tab](); if (p && p.catch) p.catch(fail); } catch (e) { fail(e); }
    window.scrollTo(0, 0);
    syncBack();
    if (tab === "synastry" || tab === "premium" || tab === "chart") refreshSession().then(() => {
      const was = S._prem; S._prem = isPrem();
      if (was !== undefined && was !== S._prem && S.tab === tab) { const p = VIEWS[tab](); if (p && p.catch) p.catch(fail); }
    }).catch(() => {});
  }
  function goBack(fallback) {
    const sh = document.querySelector(".sheet-back");
    if (sh) {                                             // an open sheet closes first
      sh.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      if (sh.isConnected) sh.remove();
      syncBack(); return;
    }
    haptic();
    if (S.hist.length) setTab(S.hist.pop(), "back");
    else if (fallback) setTab(fallback, "back");
  }
  function syncBack() {
    const bb = tg && tg.BackButton; if (!bb) return;
    try { (S.hist.length || document.querySelector(".sheet-back")) ? bb.show() : bb.hide(); } catch (e) {}
  }
  try { if (tg && tg.BackButton) tg.BackButton.onClick(() => goBack()); } catch (e) {}
  new MutationObserver(syncBack).observe(document.body, { childList: true });

  /* ───────────── chart tab ───────────── */
  function zodiacRing() {
    const items = GLYPHS.map((g, i) => {
      const a = (i * 30 - 75) * Math.PI / 180, r = 96;
      return `<text x="${120 + r * Math.cos(a)}" y="${120 + r * Math.sin(a) + 5}" text-anchor="middle">${g}</text>`;
    }).join("");
    const ticks = Array.from({ length: 12 }, (_, i) => {
      const a = (i * 30 - 60) * Math.PI / 180;
      return `<line x1="${120 + 82 * Math.cos(a)}" y1="${120 + 82 * Math.sin(a)}" x2="${120 + 110 * Math.cos(a)}" y2="${120 + 110 * Math.sin(a)}"/>`;
    }).join("");
    return `<div class="hero-ring"><svg viewBox="0 0 240 240" aria-hidden="true" fill="none" stroke="var(--brass)" stroke-width="1">
      <circle cx="120" cy="120" r="110"/><circle cx="120" cy="120" r="82"/><circle cx="120" cy="120" r="40" stroke="var(--verdigris)"/>
      <g opacity=".5">${ticks}</g><g stroke="none">${items}</g></svg></div>`;
  }

  function profileChips() {
    const ps = S.session.profiles;
    if (!ps.length) return "";
    return `<div class="chips">${ps.map((p) =>
      `<button class="chip ${p.is_main ? "mine" : ""}" data-pid="${p.id}" aria-pressed="${p.id === S.profileId && !S.editing}">${p.is_main ? `<span aria-label="${T("my_chart")}">⭐</span> ` : ""}${esc(p.name)}</button>`).join("")}
      <button class="chip add" data-new aria-pressed="${S.editing}">+ ${T("new_chart")}</button></div>`;
  }

  VIEWS.chart = function renderChart() {
    const v = $("#view");
    const showForm = S.editing || !S.chart;
    const first = !S.session.profiles.length;
    v.innerHTML = `${profileChips()}${foundersBanner()}
      ${S.chart && !S.editing ? chartView() : ""}
      ${showForm ? (first ? `${zodiacRing()}<h2 class="hero-title">${T("hero_title")}</h2><p class="muted center">${T("hero_sub")}</p>` : "") + formView() : ""}`;
    v.querySelectorAll("[data-pid]").forEach((b) => b.onclick = () => loadProfile(+b.dataset.pid));
    const nb = v.querySelector("[data-new]"); if (nb) nb.onclick = () => { S.editing = true; VIEWS.chart(); };
    if (showForm) bindForm(); else bindChart();
    bindFounders();
  };

  function mainName() { const p = S.session.profiles.find((x) => x.is_main); return p ? p.name : ""; }

  /* ───────────── founding members ───────────── */
  function foundersBanner() {
    const f = S.session.founders;
    if (!f || f.claimed || S.session.is_admin) return "";
    if (!f.started) {
      const d = new Date(f.start).toLocaleDateString(S.lang === "ar" ? "ar-SY" : "en-GB", { day: "numeric", month: "long" });
      return `<section class="card founders soon"><b>🌟 ${T("fd_title")}</b><p class="small">${T("fd_soon").replace("{n}", f.total).replace("{d}", d)}</p></section>`;
    }
    if (!f.open) return "";
    const pct = Math.round((f.taken / f.total) * 100);
    return `<section class="card founders"><div class="row between"><b>🌟 ${T("fd_title")}</b><span class="num fd-left">${T("fd_left").replace("{n}", f.left).replace("{t}", f.total)}</span></div>
      <p class="small">${T("fd_sub").replace("{n}", f.total).replace("{d}", f.days)}</p>
      <div class="tbar"><span style="width:${Math.max(3, pct)}%"></span></div>
      <button class="btn block" data-founder>${f.has_chart ? T("fd_claim") : T("fd_claim_chart")}</button></section>`;
  }

  function bindFounders() {
    document.querySelectorAll("[data-founder]").forEach((b) => b.onclick = async () => {
      const f = S.session.founders;
      if (!f.has_chart) { S.editing = true; setTab("chart"); toast(T("fd_need_chart")); return; }
      b.disabled = true; b.innerHTML = `<span class="spinner"></span>`;
      try {
        const r = await post("/api/founders/claim");
        await refreshSession(); S._prem = isPrem(); haptic("heavy");
        toast(T("fd_done").replace("{n}", r.number)); VIEWS[S.tab]();
      } catch (e) {
        const m = { full: T("fd_full"), already: T("fd_already"), need_chart: T("fd_need_chart"), not_started: T("fd_not_started") }[e.message];
        toast(m || friendlyErr(e)); await refreshSession(); VIEWS[S.tab]();
      }
    });
  }

  function quotaLine(kind) {
    const q = (S.session.quota || {})[kind];
    if (!q || !q.tier || q.tier === "admin") return "";
    return `<p class="muted small center">${T(kind === "natal" ? "q_natal" : "q_syn").replace("{n}", q.left + q.credits).replace("{m}", q.limit)}</p>`;
  }

  async function buyExtra(kind) {
    const url = kind === "natal" ? "/api/report/invoice" : "/api/synastry/report/invoice";
    try {
      const { link } = await post(url);
      const done = async (status) => { if (status === "paid") { toast(T("extra_paid")); await refreshSession(); VIEWS[S.tab](); } };
      if (tg && tg.openInvoice) tg.openInvoice(link, done); else openTg(link);
    } catch (e) { toast(friendlyErr(e)); }
  }

  function askBuyExtra(kind) {
    const q = (S.session.quota || {})[kind] || {};
    const guest = !q.tier;
    const box = document.createElement("div");
    box.className = "sheet-back";
    box.innerHTML = guest
      ? `<div class="sheet" role="dialog" aria-modal="true"><h3>${T("guest_h")}</h3>
      <p class="muted small">${T(kind === "natal" ? "guest_natal" : "guest_syn")}</p>
      <button class="btn block" data-b="1">${T("guest_buy").replace("{n}", q.price || 100)}</button>
      <p class="small mt16">${T("guest_tip").replace("{p}", q.premium_price || "").replace("{r}", q.premium_reports || "").replace("{m}", q.member_price || 50)}</p>
      <button class="btn ghost block" data-b="prem">${T("guest_prem")}</button>
      <button class="btn ghost block" data-b="">${T("cancel")}</button></div>`
      : `<div class="sheet" role="dialog" aria-modal="true"><h3>${T("extra_h")}</h3>
      <p class="muted small">${T(kind === "natal" ? "extra_natal" : "extra_syn").replace("{m}", q.limit || "")}</p>
      <button class="btn block" data-b="1">${T("extra_buy").replace("{n}", q.price || 50)}</button>
      <button class="btn ghost block" data-b="">${T("cancel")}</button></div>`;
    box.addEventListener("click", (e) => {
      const b = e.target.closest("[data-b]");
      if (!b && e.target !== box) return;
      box.remove();
      if (b && b.dataset.b === "1") buyExtra(kind);
      else if (b && b.dataset.b === "prem") setTab("premium");
    });
    document.body.appendChild(box);
  }

  function formView() {
    const f = S.form; const y = new Date().getFullYear();
    const opts = (from, to, sel, labels, pad) => Array.from({ length: to - from + 1 }, (_, i) => from + i)
      .map((n) => `<option value="${n}" ${n == sel ? "selected" : ""}>${labels ? labels[n - 1] : pad ? String(n).padStart(2, "0") : n}</option>`).join("");
    return `<form id="cf" class="card form" novalidate>
      <label for="f-name">${T("name")}</label><input id="f-name" maxlength="60" placeholder="${T("name_ph")}" value="${esc(f.name || (S.session.profiles.length ? "" : S.session.user.first_name) || "")}">
      <label>${T("date")}</label>
      <div class="grid3">
        <select id="f-day" aria-label="${T("day")}">${opts(1, 31, f.day || 1)}</select>
        <select id="f-month" aria-label="${T("month")}">${opts(1, 12, f.month || 1, T("months"))}</select>
        <select id="f-year" aria-label="${T("year")}">${Array.from({ length: y - 1899 }, (_, i) => y - i).map((n) => `<option value="${n}" ${n == (f.year || 1995) ? "selected" : ""}>${n}</option>`).join("")}</select>
      </div>
      <label>${T("time")}</label>
      <div class="grid2" id="time-row" ${f.unknown ? "hidden" : ""}>
        <select id="f-hour" aria-label="${T("hour")}">${opts(0, 23, f.hour ?? 12, null, true)}</select>
        <select id="f-min" aria-label="${T("minute")}">${opts(0, 59, f.minute ?? 0, null, true)}</select>
      </div>
      <label class="switch"><input type="checkbox" id="f-unknown" ${f.unknown ? "checked" : ""}> ${T("unknown_time")}</label>
      <p class="muted small" id="unknown-note" ${f.unknown ? "" : "hidden"}>${T("unknown_note")}</p>
      <label>${T("place")}</label>
      <div class="grid2">
        <select id="f-cont" aria-label="${T("continent")}"><option value="">${T("continent")}</option></select>
        <select id="f-country" aria-label="${T("country")}" disabled><option value="">${T("country")}</option></select>
      </div>
      <input id="f-city" placeholder="${T("city_ph")}" autocomplete="off" disabled class="mt8">
      <div class="cities" id="cities" role="listbox"></div>
      <label>${T("indian_style")}</label>
      <div class="seg" id="f-style"><button type="button" data-v="north" aria-pressed="${S.style === "north"}">${T("north")}</button><button type="button" data-v="south" aria-pressed="${S.style === "south"}">${T("south")}</button></div>
      <label class="switch mt8"><input type="checkbox" id="f-mine" ${mainBlocked() ? "disabled" : S.session.profiles.some((p) => p.is_main) ? "" : "checked"}> ${T("is_mine")}</label>
      <p class="muted small">${mainBlocked() ? T("mc_mine_off").replace("{d}", mainDay(mainQ().next_at)) : T("is_mine_note")}</p>
      <button class="btn block" id="f-go">${T("calc")}</button>
    </form>`;
  }

  async function bindForm() {
    const f = S.form;
    const unk = $("#f-unknown");
    unk.onchange = () => { $("#time-row").hidden = unk.checked; $("#unknown-note").hidden = !unk.checked; };
    $("#f-style").onclick = (e) => {
      const b = e.target.closest("button"); if (!b) return;
      S.style = b.dataset.v; $("#f-style").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    };
    const cont = $("#f-cont"), country = $("#f-country"), city = $("#f-city"), list = $("#cities");
    const conts = await api(`/api/geo/continents?lang=${S.lang}`);
    cont.innerHTML += conts.map((c) => `<option value="${c.code}">${esc(c.name)}</option>`).join("");
    let cityTimer;
    const loadCities = async () => {
      if (!country.value) return;
      const rows = await api(`/api/geo/cities?country=${country.value}&q=${encodeURIComponent(city.value.trim())}`);
      list.innerHTML = rows.map((c) => `<button type="button" role="option" data-id="${c.id}" aria-selected="${c.id === f.city_id}">
        <span>${esc(S.lang === "ar" && c.ar ? c.ar : c.name)}</span><small>${S.lang === "ar" && c.ar ? esc(c.name) : ""}</small></button>`).join("");
      list.classList.toggle("open", rows.length > 0);
    };
    cont.onchange = async () => {
      country.disabled = !cont.value; city.disabled = true; list.innerHTML = ""; list.classList.remove("open");
      if (!cont.value) return;
      const cs = await api(`/api/geo/countries?continent=${cont.value}`);
      cs.forEach((c) => c.local = countryName(c.iso));
      cs.sort((a, b) => a.local.localeCompare(b.local, S.lang));
      country.innerHTML = `<option value="">${T("country")}</option>` + cs.map((c) => `<option value="${c.iso}">${esc(c.local)}</option>`).join("");
    };
    country.onchange = () => { f.city_id = null; city.value = ""; city.disabled = !country.value; loadCities(); };
    city.oninput = () => { f.city_id = null; clearTimeout(cityTimer); cityTimer = setTimeout(loadCities, 250); };
    city.onfocus = () => { if (country.value && !f.city_id) loadCities(); };
    list.onclick = (e) => {
      const b = e.target.closest("button[data-id]"); if (!b) return;
      f.city_id = +b.dataset.id; f.country = country.value;
      city.value = b.querySelector("span").textContent;
      list.querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", x === b));
      list.classList.remove("open"); haptic();
    };
    $("#cf").onsubmit = async (e) => {
      e.preventDefault();
      Object.assign(f, { name: $("#f-name").value.trim(), day: +$("#f-day").value, month: +$("#f-month").value, year: +$("#f-year").value,
        hour: +$("#f-hour").value, minute: +$("#f-min").value, unknown: unk.checked });
      const d = new Date(f.year, f.month - 1, f.day);
      if (d.getMonth() !== f.month - 1) return toast(T("need_date"));
      if (!f.city_id) return toast(T("need_city"));
      if ($("#f-mine").checked) return confirmMain(send);
      send();
    };
    async function send() {
      const go = $("#f-go"); go.disabled = true; go.innerHTML = `<span class="spinner"></span> ${T("calculating")}`;
      try {
        const res = await post("/api/chart", { name: f.name, day: f.day, month: f.month, year: f.year, hour: f.hour, minute: f.minute,
          time_known: !f.unknown, country: f.country, city_id: f.city_id, indian_style: S.style, theme: S.theme, lang: S.lang, save: true,
          is_mine: $("#f-mine").checked });
        if (S.session.meta.chart_ad && !isPrem() && window.Ads) {
          try { await window.Ads.watch("chart", S.session.meta.ads || {}, api); } catch (e) { /* the chart is free either way */ }
        }
        S.chart = res; S.profileId = res.profile_id; S.editing = false; S.system = "western"; S.varga = 1; S.vargaSvg = null; S.vargaData = null; S.form = {};
        if (res.profile_limit_hit) toast(T("limit").replace("{n}", S.session.meta.free_profiles));
        await refreshSession(); haptic("medium");
        if (S.matchToken) return setTab("match");
        VIEWS.chart();
        if (res.main_locked != null) sheet(`<p class="small">${T("mc_locked").replace("{d}", mainDay(res.main_locked))}</p>
          <button class="btn block" data-close>${T("mc_okay")}</button>`, (e, close) => { if (e.target.closest("[data-close]")) close(); });
        else if (res.profile_id && (S.session.profiles.find((p) => p.id === res.profile_id) || {}).is_main) toast(T("main_set"));
      } catch (err) { toast(friendlyErr(err)); go.disabled = false; go.textContent = T("calc"); }
    }
  }

  function mainBadge() {
    if (!S.profileId) return "";
    const p = S.session.profiles.find((x) => x.id === S.profileId);
    if (!p) return "";
    return p.is_main ? `<p class="mine-badge">⭐ ${T("my_chart")}</p>`
      : `<button class="btn small ghost mine-set" id="set-main">⭐ ${T("make_main")}</button>`;
  }

  /* «خارطتي» may change twice per 30 days (server: app/mainchart.py) */
  const mainQ = () => (S.session && S.session.main_quota) || { limit: 2, left: 2, next_at: null, exempt: false };
  const mainDay = (iso) => { try { return new Date(iso).toLocaleDateString(S.lang === "ar" ? "ar-SY" : "en-GB", { day: "numeric", month: "long" }); } catch (e) { return ""; } };
  const mainBlocked = () => { const q = mainQ(); return !q.exempt && q.left <= 0; };
  function mainLimitSheet(iso) {
    sheet(`<h3>${T("mc_limit_h")}</h3><p class="small">${T("mc_limit").replace("{d}", mainDay(iso || mainQ().next_at))}</p>
      <button class="btn block" data-close>${T("mc_okay")}</button>`, (e, close) => { if (e.target.closest("[data-close]")) close(); });
  }
  // Ask before a change that counts. The first ever "My chart" is free, so no question then.
  function confirmMain(onYes) {
    const q = mainQ();
    if (!S.session.profiles.some((p) => p.is_main) && q.left >= q.limit) return onYes();
    if (mainBlocked()) return mainLimitSheet(q.next_at);
    sheet(`<h3>${T("mc_h")}</h3><p class="small">${T("mc_body")}</p>
      <p class="small warn">${q.exempt ? T("mc_admin") : T(q.left >= 2 ? "mc_left2" : "mc_left1")}</p>
      <button class="btn block" data-go>${T("mc_ok")}</button>
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, (e, close) => {
      if (e.target.closest("[data-close]")) return close();
      if (e.target.closest("[data-go]")) { close(); onYes(); }
    });
  }

  function bigThree(c) {
    const w = c.western.points, items = [["big_sun", w.sun], ["big_moon", w.moon]];
    if (c.western.asc) items.push(["big_asc", c.western.asc]);
    return `<div class="big3">${items.map(([k, p]) => `<div><span class="g">${GLYPHS[p.sign]}</span><b>${sn(p.sign)}</b><small>${T(k)}</small></div>`).join("")}</div>`;
  }

  function bars(obj, labels) {
    return `<div class="bars">${Object.entries(obj).map(([k, v]) => `<div class="bar"><span>${labels[k]}</span><i style="--v:${v}%"></i><b class="num">${v}%</b></div>`).join("")}</div>`;
  }

  function westernDetails(c) {
    const w = c.western;
    const rows = Object.entries(w.points).map(([k, p]) => `<tr><td><span class="pg">${PL[k][0]}</span>${pn(k)}</td>
      <td>${GLYPHS[p.sign]} ${sn(p.sign)} ${deg(p.deg)}</td><td class="num">${p.house || "—"}</td><td>${p.retro && !k.includes("node") ? `<span class="rx" title="${T("retro")}">℞</span>` : ""}</td></tr>`).join("");
    const angles = w.asc ? `<tr class="angle"><td><span class="pg">AC</span>${pn("ascendant")}</td><td>${GLYPHS[w.asc.sign]} ${sn(w.asc.sign)} ${deg(w.asc.deg)}</td><td></td><td></td></tr>
      <tr class="angle"><td><span class="pg">MC</span>${pn("medium_coeli")}</td><td>${GLYPHS[w.mc.sign]} ${sn(w.mc.sign)} ${deg(w.mc.deg)}</td><td></td><td></td></tr>` : "";
    const asp = w.aspects.filter((a) => a.major).slice(0, 18).map((a) => `<li><span>${pn(a.p1)}</span><b class="ag ag-${a.type}">${ASP[a.type][0]}</b><span>${pn(a.p2)}</span>
      <small>${ASP[a.type][S.lang === "ar" ? 1 : 2]} · <span class="num">${a.orb.toFixed(1)}°</span> · ${a.applying ? T("applying") : T("separating")}</small></li>`).join("");
    const ph = w.moon_phase;
    return `<section class="card"><h3>${T("planets")}</h3><table class="tbl"><thead><tr><th></th><th>${T("sign")}</th><th>${T("house")}</th><th></th></tr></thead><tbody>${angles}${rows}</tbody></table></section>
      <section class="card"><h3>${T("aspects")}</h3><ul class="asp">${asp}</ul></section>
      <section class="card two"><div><h3>${T("elements")}</h3>${bars(w.elements, T("el"))}</div><div><h3>${T("modes")}</h3>${bars(w.qualities, T("md"))}</div></section>
      <p class="phase">${ph.emoji} ${S.lang === "ar" ? PHASES[ph.name] || ph.name : ph.name}</p>`;
  }

  function vedicDetails(c) {
    const v = c.vedic;
    const dn = (l) => DASHA[l][S.lang === "ar" ? 0 : 1];
    const nk = (n) => `${S.lang === "ar" ? n.name_ar : n.name} <small class="muted">· ${S.lang === "ar" ? "بادا" : "pada"} ${n.pada}</small>`;
    const rows = Object.entries(v.points).map(([k, p]) => `<tr><td>${vn(k)}</td><td>${GLYPHS[p.sign]} ${sn(p.sign)} ${deg(p.deg)}${p.retro && !k.includes("node") ? ' <span class="rx">℞</span>' : ""}</td>
      <td class="num">${p.house || "—"}</td><td>${nk(p.nakshatra)}</td></tr>`).join("");
    const lag = v.lagna ? `<tr class="angle"><td>${T("lagna")}</td><td>${GLYPHS[v.lagna.sign]} ${sn(v.lagna.sign)} ${deg(v.lagna.deg)}</td><td></td><td>${nk(v.lagna.nakshatra)}</td></tr>` : "";
    const vd = S.varga && S.varga !== 1 ? S.vargaData : null;
    let posCard;
    if (vd) {
      // divisional chart: signs in D-n and whole-sign houses counted from the D-n lagna
      const vinfo = (S.vargas || []).find((x) => x.n === S.varga) || {};
      const hs = (sg) => vd.lagna == null ? "—" : ((sg - vd.lagna + 12) % 12) + 1;
      const vrows = Object.entries(vd.points).map(([k, p]) => `<tr><td>${vn(k)}</td><td>${GLYPHS[p.sign]} ${sn(p.sign)}${p.retro && !k.includes("node") ? ' <span class="rx">℞</span>' : ""}</td><td class="num">${hs(p.sign)}</td></tr>`).join("");
      const vlag = vd.lagna != null ? `<tr class="angle"><td>${T("lagna")}</td><td>${GLYPHS[vd.lagna]} ${sn(vd.lagna)}</td><td></td></tr>` : "";
      posCard = `<section class="card"><h3>${T("planets")} · D${S.varga}${vinfo.name ? ` <small class="muted">${esc(S.lang === "ar" ? vinfo.ar : vinfo.name)}</small>` : ""}</h3>
        <div class="scrollx"><table class="tbl"><thead><tr><th></th><th>${T("sign")}</th><th>${T("house")}</th></tr></thead><tbody>${vlag}${vrows}</tbody></table></div>
        <p class="muted small">${T("varga_note")}</p></section>`;
    }
    const d = v.dasha, now = new Date().toISOString().slice(0, 10);
    const tl = d.timeline.slice(0, 9).map((p) => `<li class="${p.start <= now && now < p.end ? "now" : ""}"><b>${dn(p.lord)}</b><span class="num">${p.start.slice(0, 4)}–${p.end.slice(0, 4)}</span></li>`).join("");
    return `${posCard || `<section class="card"><h3>${T("planets")}</h3><div class="scrollx"><table class="tbl"><thead><tr><th></th><th>${T("sign")}</th><th>${T("house")}</th><th>${T("nak")}</th></tr></thead><tbody>${lag}${rows}</tbody></table></div></section>`}
      <section class="card dasha"><h3>${T("dasha")}</h3>
        <div class="dnow"><div><small>${T("maha")}</small><b>${dn(d.maha.lord)}</b><span class="muted small">${T("until")} <span class="num">${d.maha.end}</span></span></div>
        ${d.antar ? `<div><small>${T("antar")}</small><b>${dn(d.antar.lord)}</b><span class="muted small">${T("until")} <span class="num">${d.antar.end}</span></span></div>` : ""}</div>
        <h4>${T("timeline")}</h4><ol class="tl">${tl}</ol>
        <p class="muted small">${T("moon_nak")}: ${nk(v.moon_nakshatra)}</p></section>`;
  }

  function chartView() {
    const c = S.chart, m = c.meta;
    const place = [m.city, countryName(m.country)].filter(Boolean).join("، ");
    const warn = !m.time_known ? `<p class="warn">${T("unknown_note")}</p>` : "";
    const ved = S.system === "vedic";
    return `<section class="stage">
      <p class="name">${esc(m.name)}</p><p class="when"><span class="num">${esc(m.local)}</span> · ${esc(place)}</p>
      ${mainBadge()}
      ${S.session.places_on && m.time_known && (S.session.profiles.find((x) => x.id === S.profileId) || {}).is_main ? `<button class="card invite-cta places-cta" data-nav="places">${T("pl_entry")}</button>` : ""}
      ${bigThree(c)}
      <div class="row between">
        <div class="seg" id="sys"><button data-v="western" aria-pressed="${!ved}">${T("western")}</button><button data-v="vedic" aria-pressed="${ved}">${T("vedic")}</button></div>
        <div class="seg" id="sty" ${ved ? "" : "hidden"}><button data-v="north" aria-pressed="${S.style === "north"}">${T("north")}</button><button data-v="south" aria-pressed="${S.style === "south"}">${T("south")}</button></div>
      </div>
      ${ved && S.profileId ? `<select id="varga" class="mt8" aria-label="${T("varga")}">${vargaOptions()}</select>` : ""}
      <div id="svg" class="wheel">${ved ? (S.vargaSvg || c.svg.indian) : c.svg.western}</div>
    </section>
    ${warn}
    ${ved ? vedicDetails(c) : westernDetails(c)}
    <details class="card"><summary>${T("full_text")}</summary><div class="report">${ved ? c.text.vedic : c.text.western}</div></details>
    <div class="actions">
      ${S.profileId ? `<button class="btn" id="send">${T("send")}</button>` : ""}
      ${S.profileId ? (isPrem() ? `<button class="btn" id="report">${T("report")}</button>`
        : S.session.report_credits > 0 ? `<button class="btn gift" id="report">${T("report_gift")}</button>`
        : `<button class="btn ghost" id="report">🔒 ${T("report")}</button>`) : ""}
      <button class="btn ghost" id="share">${T("share")}</button>
      ${S.profileId ? `<button class="btn ghost danger" id="del">${T("del")}</button>` : ""}
    </div>
    ${S.profileId ? quotaLine("natal") : ""}
    ${S.profileId ? `<button class="card invite-cta" data-invite>${T("inv_cta")}</button>` : ""}`;
  }

  function vargaOptions() {
    const prem = isPrem();
    return (S.vargas || [{ n: 1, name: "Rashi", ar: "الراشي" }]).map((v) =>
      `<option value="${v.n}" ${v.n === S.varga ? "selected" : ""}>${v.n === 1 || v.n === 9 || prem ? "" : "🔒 "}D${v.n} · ${esc(S.lang === "ar" ? v.ar : v.name)}</option>`).join("");
  }

  async function loadVarga(n) {
    if (n === 1) { S.varga = 1; S.vargaSvg = null; S.vargaData = null; return VIEWS.chart(); }
    if (n !== 9 && !isPrem()) { toast(T("varga_lock")); $("#varga").value = String(S.varga); return; }
    try {
      const r = await api(`/api/profiles/${S.profileId}/varga/${n}?style=${S.style}&theme=${S.theme}&lang=${S.lang}`);
      S.varga = n; S.vargaSvg = r.svg; S.vargaData = { lagna: r.lagna, points: r.points }; VIEWS.chart();
    } catch (e) { toast(friendlyErr(e)); }
  }

  function bindChart() {
    const vs = $("#varga"); if (vs) vs.onchange = () => loadVarga(+vs.value);
    $("#sys").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; S.system = b.dataset.v; haptic(); VIEWS.chart(); };
    $("#sty").onclick = async (e) => {
      const b = e.target.closest("button"); if (!b || b.dataset.v === S.style) return;
      S.style = b.dataset.v; haptic(); if (S.profileId) await loadProfile(S.profileId, true);
    };
    const send = $("#send");
    if (send) send.onclick = async () => {
      send.disabled = true; send.innerHTML = `<span class="spinner"></span>`;
      try { await post(`/api/profiles/${S.profileId}/send`, { lang: S.lang, style: S.style }); toast(T("sent")); haptic("medium"); }
      catch (e) { toast(friendlyErr(e)); }
      send.disabled = false; send.textContent = T("send");
    };
    const rep = $("#report");
    if (rep) rep.onclick = async () => {
      if (!isPrem() && !(S.session.report_credits > 0)) return askBuyExtra("natal");
      const lang = await pickReportLang(); if (!lang) return;
      rep.disabled = true; rep.innerHTML = `<span class="spinner"></span>`; toast(T("report_wait"));
      try {
        const pr = S.session.profiles.find((x) => x.id === S.profileId) || {};
        let country_name = null; try { country_name = new Intl.DisplayNames([lang], { type: "region" }).of(pr.country); } catch (e) {}
        const r = await post(`/api/profiles/${S.profileId}/report`, { lang, style: S.style, country_name });
        toast(T("queued").replace("{n}", r.position)); haptic("heavy");
        await refreshSession(); VIEWS.chart(); return;
      }
      catch (e) {
        if (e.message === "report_quota" || e.message === "premium_required") askBuyExtra("natal");
        else toast(e.message === "premium_required" ? T("report_lock") : e.message === "report_in_progress" ? T("in_progress") : friendlyErr(e));
      }
      rep.disabled = false; rep.textContent = T("report");
    };
    document.querySelectorAll("[data-invite]").forEach((b) => b.onclick = () => setTab("invite"));
    const sm = $("#set-main");
    if (sm) sm.onclick = () => confirmMain(async () => {
      sm.disabled = true;
      try { await post(`/api/profiles/${S.profileId}/main`); await refreshSession(); haptic("medium"); toast(T("main_set")); VIEWS.chart(); }
      catch (e) {
        sm.disabled = false;
        if (e.message.startsWith("main_limit")) { await refreshSession(); return mainLimitSheet(e.message.split(":").slice(1).join(":")); }
        toast(friendlyErr(e));
      }
    });
    $("#share").onclick = () => {
      const url = `https://t.me/${S.session.meta.bot}`;
      const text = S.lang === "ar" ? "احسب خارطتك الفلكية الغربية والفيدية مجاناً مع بوت الخيميائي ✨" : "Cast your Western & Vedic birth chart for free ✨";
      openTg(`https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}`);
    };
    const del = $("#del");
    if (del) del.onclick = () => { haptic(); deleteChart(S.profileId); };
  }

  function deleteChart(pid) {
    const p = S.session.profiles.find((x) => x.id === pid) || {};
    sheet(`<h3>${T("delc_h")}</h3><p class="small">${T("delc_body").replace("{n}", esc(p.name || ""))}</p>
      ${p.is_main ? `<p class="small warn">${T("delc_main")}${mainBlocked() ? " " + T("delc_main0").replace("{d}", mainDay(mainQ().next_at)) : ""}</p>` : ""}
      <button class="btn solid-danger block" data-go>${T("del")}</button>
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, async (e, close) => {
      if (e.target.closest("[data-close]")) return close();
      const go = e.target.closest("[data-go]"); if (!go || go.disabled) return;
      go.disabled = true; go.innerHTML = `<span class="spinner"></span>`;
      try {
        await api(`/api/profiles/${pid}`, { method: "DELETE" });
        close(); haptic("medium"); toast(T("deleted"));
        S.chart = null; S.profileId = null; S.editing = false;
        await refreshSession();
        const next = S.session.profiles.find((x) => x.is_main) || S.session.profiles[0];
        if (next) loadProfile(next.id); else VIEWS.chart();
      } catch (err) { toast(friendlyErr(err)); go.disabled = false; go.textContent = T("del"); }
    });
  }

  async function loadProfile(pid, keepSystem) {
    try {
      if (!keepSystem) { S.profileId = pid; $("#view").innerHTML = profileChips() + skeleton(4); }
      const p = S.session.profiles.find((x) => x.id === pid);
      if (!keepSystem && p) S.style = p.indian_style;
      S.chart = await api(`/api/profiles/${pid}/chart?style=${S.style}&theme=${S.theme}&lang=${S.lang}`);
      S.profileId = pid; S.editing = false;
      if (!keepSystem) { S.system = "western"; S.varga = 1; S.vargaSvg = null; S.vargaData = null; }
      else if (S.varga && S.varga !== 1) { const n = S.varga; S.varga = 1; S.vargaSvg = null; S.vargaData = null; VIEWS.chart(); return loadVarga(n); }
      if (S.tab === "chart") VIEWS.chart();
    } catch (e) { toast(friendlyErr(e)); }
  }

  /* ───────────── synastry tab ───────────── */


  /* ───────────── «احجز قراءة شخصية معنا» (a chat with the owner through the bot) ───────────── */
  VIEWS.readings = async function renderReadings() {
    $("#view").innerHTML = skeleton(3);
    let d;
    try { d = await api("/api/booking/services"); } catch (e) { renderErr($("#view"), e, () => setTab(S.tab, "back")); return; }
    if (S.tab !== "readings") return;
    const go = (key) => { haptic("medium"); openTg(`https://t.me/${d.bot}?start=${key ? "book_" + key : "book"}`); if (tg && tg.close) setTimeout(() => tg.close(), 300); };
    $("#view").innerHTML = `<h2>${T("bo_title")}</h2><p class="muted">${T("bo_sub")}</p>
      ${d.services.map((s) => `<section class="card rd-svc"><b>${esc(s.title)}</b><p class="small">${esc(s.desc)}</p>
        <button class="btn block mt16" data-k="${esc(s.id)}">${T("bo_book")} · ${s.price}$</button></section>`).join("")}
      <button class="btn ghost block" data-k="">${T("bo_ask")}</button>
      <p class="small muted">${T("bo_note")} <a href="#" id="bk-terms">${T("bo_terms")}</a></p>`;
    $("#view").querySelectorAll("[data-k]").forEach((b) => b.onclick = () => go(b.dataset.k));
    $("#bk-terms").onclick = (e) => { e.preventDefault(); openLink(location.origin + "/terms"); };
  };

  /* ───────────── «شوف توافقك مع حدا» ───────────── */
  function matchCard(r) {
    const bars = (r.bars || []).map((b) => `<div class="mbar"><span>${esc(b.label)}</span><i><u style="width:${b.value}%"></u></i><b class="num">${b.value}%</b></div>`).join("");
    return `<section class="card match-res"><p class="muted small center">${esc(r.kind_label)}</p>
      <p class="name center">${esc(r.names[0])} ✦ ${esc(r.names[1])}</p>
      <div class="ring big" style="--p:${r.score}"><b class="num">${r.score}%</b></div>
      <p class="center muted small">${T("m_score")}</p><p class="center mhead">${esc(r.headline)}</p>
      ${bars ? `<div class="mbars">${bars}</div>` : ""}
      <button class="btn block mt16" id="m-rep" data-id="${r.id}">${T("m_report")}</button>
      <button class="btn ghost block" id="m-again">${T("m_again")}</button></section>`;
  }

  function bindMatchResult() {
    const rep = $("#m-rep");
    if (rep) rep.onclick = async () => {
      rep.disabled = true;
      try {
        const r = await post(`/api/match/${rep.dataset.id}/report`);
        if (r.status === "queued") { toast(T("m_rep_q")); haptic("heavy"); }
        else if (r.status === "sent_before") toast(T("m_rep_before"));
        else if (r.status === "invoice") {
          const done = (st) => { if (st === "paid") { toast(T("m_rep_paid")); haptic("heavy"); } rep.disabled = false; };
          if (tg && tg.openInvoice) return tg.openInvoice(r.link, done); openTg(r.link);
        }
      } catch (e) { toast(friendlyErr(e)); }
      rep.disabled = false;
    };
    const again = $("#m-again");
    if (again) again.onclick = () => { S.matchToken = null; S.matchResult = null; VIEWS.match(); };
  }

  VIEWS.match = async function renderMatch() {
    const ps = S.session.profiles;
    if (S.matchToken) return matchInvitee(S.matchToken);
    if (S.matchResult) { $("#view").innerHTML = `<h2>${T("m_title")}</h2>${matchCard(S.matchResult)}`; return bindMatchResult(); }
    if (!ps.length) {
      $("#view").innerHTML = `<h2>${T("m_title")}</h2><p class="muted">${T("m_sub")}</p><p>${T("m_need_chart")}</p>
        <button class="btn" id="m-mk">${T("m_make_chart")}</button>`;
      $("#m-mk").onclick = () => { S.editing = true; setTab("chart"); };
      return;
    }
    const kind = S.matchKind || "friend";
    const mainId = (ps.find((p) => p.is_main) || ps[0]).id;
    const kinds = T("m_kinds");
    $("#view").innerHTML = `<h2>${T("m_title")}</h2><p class="muted">${T("m_sub")}</p>
      <div class="card form"><label>${T("m_kind")}</label>
      <div class="seg three" id="m-kind">${Object.keys(kinds).map((k) => `<button data-k="${k}" aria-pressed="${k === kind}">${kinds[k]}</button>`).join("")}</div>
      <label for="m-prof">${T("m_mychart")}</label><select id="m-prof">${ps.map((p) => `<option value="${p.id}" ${p.id === (S.matchProf || mainId) ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
      <button class="btn block mt16" id="m-send">${T("m_send")}</button>
      <button class="btn ghost block" id="m-group">${T("m_group")}</button>
      <p class="muted small">${T("m_group_tip")}</p>
      <button class="btn ghost block" id="m-out">${T("m_out")}</button></div>`;
    $("#m-kind").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; S.matchKind = b.dataset.k; haptic(); VIEWS.match(); };
    $("#m-prof").onchange = (e) => { S.matchProf = +e.target.value; };
    const invite = (group) => post("/api/match/invite", { kind: S.matchKind || "friend", profile_id: +$("#m-prof").value, group });
    $("#m-send").onclick = async () => {
      try {
        const r = await invite(false); haptic("medium");
        if (r.prepared_id && tg && tg.shareMessage) return tg.shareMessage(r.prepared_id, () => {});
        openTg(`https://t.me/share/url?url=${encodeURIComponent(r.links.accept)}&text=${encodeURIComponent(r.share_text)}`);
      } catch (e) { toast(friendlyErr(e)); }
    };
    $("#m-group").onclick = async () => {
      try { const r = await invite(true); haptic("medium"); openTg(r.links.group); } catch (e) { toast(friendlyErr(e)); }
    };
    $("#m-out").onclick = async () => {
      try {
        const r = await invite(false);
        if (navigator.share) { try { await navigator.share({ text: r.share_text, url: r.links.accept }); return; } catch (e) { /* cancelled */ } }
        try { await navigator.clipboard.writeText(`${r.share_text} ${r.links.accept}`); toast(T("m_copied")); }
        catch (e) { prompt("", r.links.accept); }
      } catch (e) { toast(friendlyErr(e)); }
    };
  };

  async function matchInvitee(token) {
    $("#view").innerHTML = skeleton(3);
    let inv;
    try { inv = await api(`/api/match/invite/${encodeURIComponent(token)}`); }
    catch (e) { S.matchToken = null; $("#view").innerHTML = `<p class="warn">${T("m_expired")}</p>`; return; }
    if (inv.result) { S.matchToken = null; S.matchResult = inv.result; return VIEWS.match(); }
    if (inv.mine || inv.expired) {
      S.matchToken = null;
      $("#view").innerHTML = `<p class="warn">${T(inv.mine ? "m_mine" : "m_expired")}</p><button class="btn" id="m-new">${T("m_again")}</button>`;
      $("#m-new").onclick = () => VIEWS.match(); return;
    }
    const ps = S.session.profiles;
    const n = esc(inv.inviter || "");
    const mainId = ps.length ? (ps.find((p) => p.is_main) || ps[0]).id : null;
    $("#view").innerHTML = `<section class="card invite-card"><p class="muted small">${esc(inv.kind_label)}</p>
      <h2>💞 ${T("m_inv_h").replace("{n}", n)}</h2><p class="muted small">${T("m_inv_note").replace("{n}", n)}</p>
      ${inv.group ? `<p class="small">${T("m_inv_group").replace("{g}", esc(inv.chat_title || ""))}</p>` : ""}
      ${ps.length ? `<label for="m-mine">${T("m_pick")}</label><select id="m-mine">${ps.map((p) => `<option value="${p.id}" ${p.id === mainId ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
        <button class="btn block mt16" id="m-yes">${T("m_yes")}</button>`
        : `<p>${T("m_need_chart")}</p><button class="btn block" id="m-mk">${T("m_make_chart")}</button>`}
      ${inv.group ? "" : `<button class="btn ghost block" id="m-no">${T("m_no")}</button>`}</section>`;
    const mk = $("#m-mk"); if (mk) mk.onclick = () => { S.editing = true; setTab("chart"); };
    const no = $("#m-no"); if (no) no.onclick = async () => { try { await post("/api/match/decline", { token }); } catch (e) {} S.matchToken = null; $("#view").innerHTML = `<p class="muted">${T("m_no_done")}</p>`; };
    const yes = $("#m-yes");
    if (yes) yes.onclick = async () => {
      yes.disabled = true; yes.innerHTML = `<span class="spinner"></span>`;
      try {
        const r = await post("/api/match/accept", { token, profile_id: +$("#m-mine").value });
        S.matchToken = null; S.matchResult = r; haptic("heavy"); VIEWS.match(); toast(T("m_sent_both"));
      } catch (e) { toast(e.message === "self" ? T("m_self") : e.message === "expired" ? T("m_expired") : friendlyErr(e)); yes.disabled = false; yes.textContent = T("m_yes"); }
    };
  }

  VIEWS.synastry = function renderSynastry() {
    const ps = S.session.profiles;
    const matchEntry = S.session.match ? `<button class="card invite-cta match-cta" id="go-match">${T("m_entry")}</button>` : "";
    if (ps.length < 2) {
      $("#view").innerHTML = `${matchEntry}<h2>${T("syn_title")}</h2><p class="muted">${T("syn_need")}</p><button class="btn" id="go-chart">+ ${T("new_chart")}</button>
        <button class="card invite-cta mt16" data-invite>${T("syn_partner")}</button>`;
      if ($("#go-match")) $("#go-match").onclick = () => setTab("match");
      $("#go-chart").onclick = () => { S.editing = true; setTab("chart"); };
      document.querySelector("[data-invite]").onclick = () => setTab("invite");
      return;
    }
    const opt = (sel) => ps.map((p) => `<option value="${p.id}" ${p.id === sel ? "selected" : ""}>${esc(p.name)} · ${p.birth_date}</option>`).join("");
    const prem = isPrem();
    $("#view").innerHTML = `${matchEntry}<h2>${T("syn_title")}</h2>${prem ? "" : `<p class="muted">${T("syn_sub")}</p>`}
      <div class="card form"><label for="sa">${T("syn_a")}</label><select id="sa">${opt(S.synA || ps[0].id)}</select>
      <label for="sb">${T("syn_b")}</label><select id="sb">${opt(S.synB || ps[1].id)}</select>
      <button class="btn block" id="syn-go">${prem ? T("syn_go") : T("syn_go_ad")}</button></div>
      <div id="syn-out">${S.synResult ? synView(S.synResult) : ""}</div>`;
    $("#syn-go").onclick = runSynastry;
    if ($("#go-match")) $("#go-match").onclick = () => setTab("match");
    bindSynDetail();
  };

  function synView(r) {
    const pct = Math.min(100, Math.round((r.score.value / 20) * 100));
    const lvl = (T("levels") || {})[r.score.level] || r.score.level;
    const asp = r.aspects.slice(0, 16).map((a) => `<li><span>${pn(a.a)}</span><b class="ag ag-${a.type}">${ASP[a.type][0]}</b><span>${pn(a.b)}</span>
      <small>${ASP[a.type][S.lang === "ar" ? 1 : 2]} · <span class="num">${a.orb.toFixed(1)}°</span></small></li>`).join("");
    return `<section class="stage mt16"><p class="name">${esc(r.names[0])} · ${esc(r.names[1])}</p>
      <div class="scorebox"><div class="ring" style="--p:${pct}"><b class="num">${r.score.value}</b></div><div><b>${esc(lvl)}</b><small class="muted">${T("score")}</small></div></div>
      <div class="wheel">${r.svg}</div></section>
      <section class="card"><h3>${T("aspects")}</h3><ul class="asp">${asp}</ul></section>
      ${r.compat ? compatView(r) : r.detail ? synDetail(r) : ""}${r.locked ? (r.compat_teaser ? compatTeaser(r.compat_teaser) : "") + synGuestReport(r) + synLocked() : ""}
      <details class="card"><summary>${T("full_text")}</summary><div class="report">${r.text}</div></details>`;
  }

  const DIMS = { ar: { attraction: "الانجذاب", communication: "التواصل", values: "القيم", stability: "الاستقرار", friction: "الاحتكاك" },
                 en: { attraction: "Attraction", communication: "Communication", values: "Values", stability: "Stability", friction: "Friction" } };
  const LVL = { ar: { high: "مرتفع", mid: "متوسط", low: "منخفض" }, en: { high: "High", mid: "Medium", low: "Low" } };
  const ent = (d, open) => d ? `<details class="ent" ${open ? "open" : ""}><summary><b>${esc(d.title)}</b>${d.summary && d.summary !== d.title ? `<small>${esc(d.summary)}</small>` : ""}</summary>
      ${d.text ? `<div class="pre">${esc(d.text)}</div>` : ""}${d.advice ? `<p class="adv">${esc(d.advice)}</p>` : ""}</details>` : "";

  function compatTeaser(t) {
    const L = S.lang === "ar" ? "ar" : "en";
    return `<section class="card compat"><div class="akbox"><div class="ring" style="--p:${t.overall}"><b class="num">${t.overall}%</b></div>
      <div><b>${esc(t.band || "")}</b><small class="muted">${esc(t.summary || "")}</small></div></div>
      <div class="pills">${t.dimensions.map((d) => `<span class="pill">🔒 ${DIMS[L][d.key]}</span>`).join("")}</div></section>`;
  }

  function compatView(r) {
    const c = r.compat, L = S.lang === "ar" ? "ar" : "en", tab = S.synTab || "s", [A, B] = c.names.map(esc);
    const dims = c.dimensions.map((d) => `<div class="theme"><div class="row between"><b>${DIMS[L][d.key]}</b><small class="muted">${LVL[L][d.level]} · <span class="num">${Math.round(d.score)}</span></small></div>
        <div class="tbar ${d.key === "friction" ? "warm" : ""}"><span style="width:${Math.max(3, d.score)}%"></span></div>${d.entry ? `<small class="muted">${esc(d.entry.summary || "")}</small>` : ""}</div>`).join("");
    const ov = (list, a, b) => `<h3>${T("syn_ov_line").replace("{a}", a).replace("{b}", b)}</h3>${list ? list.map((o) => ent(o.entry)).join("") : `<p class="muted small">${T("syn_ov_none")}</p>`}`;
    let body;
    if (tab === "s") {
      body = `<div class="akbox"><div class="ring" style="--p:${c.overall}"><b class="num">${c.overall}%</b></div><div><b>${esc((c.overall_entry || {}).title || "")}</b>
          <small class="muted">${T("syn_tab_w")} <span class="num">${Math.round(c.western_score)}%</span> · ${T("syn_ak")} <span class="num">${c.ashtakoota_total}/36</span></small></div></div>
        ${ent(c.overall_entry, true)}<h3>${T("syn_dims")}</h3>${dims}`;
    } else if (tab === "w") {
      body = `<h3>${T("syn_signs")}</h3>${c.sign_pairs.map((p) => ent(p.entry)).join("")}
        <h3>${T("syn_contacts")}</h3>${c.aspects.slice(0, 12).map((x) => ent(x.entry)).join("")}
        ${ov(c.overlays.ab, A, B)}${ov(c.overlays.ba, B, A)}
        <h3>${T("syn_balance")}</h3>${c.balance.map((x) => ent(x.entry)).join("")}
        <h3>${T("syn_composite")}</h3>${c.composite.asc ? ent(c.composite.asc) : ""}${c.composite.planets.slice(0, 7).map((p) => ent(p.sign_entry)).join("")}`;
    } else {
      const v = c.vedic;
      body = `<div class="akbox"><div class="ring" style="--p:${Math.round(v.total / 36 * 100)}"><b class="num">${v.total}</b></div><div><b>${T("syn_ak")} · ${esc((v.score_band || {}).title || "")}</b><small class="muted">/ 36</small></div></div>
        ${ent(v.score_band)}
        <table class="ak">${v.kootas.map((k) => `<tr class="${k.points >= k.max ? "full" : k.points === 0 ? "zero" : ""}"><td><b>${esc((k.entry || {}).title || k.key)}</b><small class="muted">${esc((k.entry || {}).summary || "")}</small></td><td class="num">${k.points}/${k.max}</td></tr>`).join("")}</table>
        <p class="muted small">${T("syn_policy")}</p>
        ${v.doshas.length || v.yoni_pair ? `<h3>${T("syn_dosha_h")}</h3>${v.doshas.map((d) => ent(d)).join("")}${ent(v.yoni_pair)}${v.cancels.map((x) => ent(x)).join("")}` : ""}
        <h3>${T("syn_moon_h")}</h3>${ent(v.moon_relation)}${v.tara.map((x) => ent(x)).join("")}
        <h3>${T("syn_manglik")}</h3>${ent(v.manglik.entry)}${v.manglik.people.map((p, i) => p.is && p.entry ? ent({ ...p.entry, title: `${c.names[i]}: ${p.entry.title}` }) : "").join("")}`;
    }
    const q = r.report_quota, left = q ? (q.left ?? Math.max(0, q.limit - q.used)) : 0;
    const repBtn = q ? (left > 0 || q.credits > 0 || S.session.is_admin
      ? `<button class="btn block" id="syn-rep">${T("syn_report")}</button><p class="muted small center">${T("syn_report_left").replace("{n}", left + q.credits).replace("{m}", q.limit)}</p>`
      : `<p class="muted small">${T("syn_report_quota")}</p><button class="btn block" id="syn-buy">${T("syn_report_buy").replace("{n}", q.price)}</button>`) : "";
    return `<section class="card syn-detail compat"><div class="seg three" id="syn-tabs">
        <button data-v="s" aria-pressed="${tab === "s"}">${T("syn_tab_s")}</button><button data-v="w" aria-pressed="${tab === "w"}">${T("syn_tab_w")}</button><button data-v="v" aria-pressed="${tab === "v"}">${T("syn_tab_v")}</button></div>
      ${body}<div class="mt16">${repBtn}</div>${c.footer ? `<p class="footer-note">${esc(c.footer)}</p>` : ""}</section>`;
  }

  /* Report language is always the reader's explicit choice, never inferred. */
  function pickReportLang() {
    return new Promise((resolve) => {
      const box = document.createElement("div");
      box.className = "sheet-back";
      box.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="rl-h">
        <h3 id="rl-h">${T("rl_title")}</h3><p class="muted small">${T("rl_sub")}</p>
        <div class="grid2"><button class="btn" data-l="ar" lang="ar">العربية</button><button class="btn" data-l="en" lang="en">English</button></div>
        <button class="btn ghost block" data-l="">${T("cancel")}</button></div>`;
      const done = (v) => { box.remove(); resolve(v || null); };
      box.addEventListener("click", (e) => { const b = e.target.closest("[data-l]"); if (b) { haptic(); done(b.dataset.l); } else if (e.target === box) done(null); });
      document.addEventListener("keydown", function esc(e) { if (e.key === "Escape") { document.removeEventListener("keydown", esc); done(null); } });
      document.body.appendChild(box);
      box.querySelector("[data-l]").focus();
    });
  }

  function sheet(html, onClick) {
    const box = document.createElement("div");
    box.className = "sheet-back";
    box.innerHTML = `<div class="sheet" role="dialog" aria-modal="true">${html}</div>`;
    const close = () => { box.remove(); document.removeEventListener("keydown", esc); };
    function esc(e) { if (e.key === "Escape") close(); }
    box.addEventListener("click", (e) => { if (e.target === box) return close(); onClick && onClick(e, close, box); });
    document.addEventListener("keydown", esc);
    document.body.appendChild(box);
    const f = box.querySelector("button, input, a"); if (f) f.focus();
    return { box, close };
  }

  function payMethods(list) {
    const group = (region, title) => {
      const items = list.filter((i) => i.region === region);
      return items.length ? `<h4>${title}</h4>` + items.map((i) => `<a class="pm-item" href="#" data-url="${esc(i.url)}">
        <b>${esc(i.name)}${i.official ? ` <small class="pill">${T("pm_official")}</small>` : ""}</b><small class="muted">${esc(i.note)}</small></a>`).join("") : "";
    };
    sheet(`<h3>${T("pm_title")}</h3><p class="small">${T("pm_sub")}</p>
      <div class="pm-list">${group("sy", T("pm_sy"))}${group("intl", T("pm_intl"))}</div>
      <p class="small warn">${T("pm_warn")}</p>
      <button class="btn ghost block" data-contact>${T("pm_contact")}</button>
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, (e, close) => {
      const a = e.target.closest("[data-url]");
      if (a) { e.preventDefault(); haptic(); openLink(a.dataset.url); return; }
      if (e.target.closest("[data-contact]")) { haptic(); openTg(`https://t.me/${S.session.meta.bot}?start=pay`); close(); if (tg && tg.close) setTimeout(() => tg.close(), 300); return; }
      if (e.target.closest("[data-close]")) close();
    });
  }

  function deleteMyData() {
    const prem = S.session.premium && !S.session.is_admin;
    const { box } = sheet(`<h3>${T("del_h")}</h3><p class="small">${T("del_body")}</p>
      ${prem ? `<p class="small warn">⚠️ ${T("del_prem")}</p>` : ""}
      <label class="small" for="del-w">${T("del_type")}</label><input id="del-w" autocomplete="off" dir="auto">
      <button class="btn solid-danger block" data-go disabled>${T("del_go")}</button>
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, async (e, close) => {
      if (e.target.closest("[data-close]")) return close();
      const go = e.target.closest("[data-go]"); if (!go || go.disabled) return;
      go.disabled = true;
      try {
        await post("/api/me/delete", { confirm: "DELETE" });
        haptic("heavy"); close(); $("#view").innerHTML = `<section class="card"><h3>${T("del_done")}</h3></section>`;
        if (tg && tg.close) setTimeout(() => tg.close(), 1800);
      } catch (err) { toast(friendlyErr(err)); go.disabled = false; }
    });
    const inp = box.querySelector("#del-w"), go = box.querySelector("[data-go]");
    inp.oninput = () => { const v = inp.value.trim(); go.disabled = !(v === T("del_word") || v.toUpperCase() === "DELETE"); };
    inp.focus();
  }

  function synGuestReport(r) {
    const q = r.report_quota;
    if (!q) return "";
    if (q.credits > 0) return `<section class="card"><button class="btn block" id="syn-rep">${T("syn_report")}</button></section>`;
    return `<section class="card"><p class="small">${T("guest_syn_line")}</p>
      <button class="btn block" id="syn-buy">${T("guest_buy").replace("{n}", q.price)}</button>
      <p class="muted small mt16">${T("guest_tip").replace("{p}", q.premium_price || "").replace("{r}", q.premium_reports || "").replace("{m}", q.member_price || 50)}</p></section>`;
  }

  function synLocked() {
    return `<section class="card locked"><h3>✨ ${T("syn_locked_h")}</h3><p class="muted">${T("syn_locked")}</p>
      <ul class="plain checks">${T("syn_locked_list").map((x) => `<li>${x}</li>`).join("")}</ul>
      <button class="btn block" data-go-prem>${T("go_premium")}</button></section>`;
  }

  function synDetail(r) {
    const d = r.detail, w = d.western, v = d.vedic, ak = v.ashtakoota, ar = S.lang === "ar";
    const tab = S.synTab || "w", [A, B] = r.names.map(esc);
    const themes = w.themes.map((t) => `<div class="theme"><div class="row between"><b>${esc(ar ? t.ar : t.en)}</b>
        <small class="muted">${T("syn_soft")} ${t.soft} · ${T("syn_hard")} ${t.hard}${t.intense ? ` · ${T("syn_intense")} ${t.intense}` : ""}</small></div>
        ${t.score === null ? "" : `<div class="tbar"><span style="width:${Math.max(3, t.score)}%"></span></div>`}
        <small class="muted">${esc(ar ? t.about_ar : t.about_en)}</small></div>`).join("");
    const ov = (list, a, b) => `<div><h4>${T("syn_ov_line").replace("{a}", a).replace("{b}", b)}</h4>${list ? `<ul class="plain">${list.map((o) => `<li>${PL[o.planet][0]} ${pn(o.planet)} → ${S.lang === "ar" ? "البيت" : "House"} <span class="num">${o.house}</span></li>`).join("")}</ul>` : `<p class="muted small">${T("syn_ov_none")}</p>`}</div>`;
    const kootas = ak.kootas.map((k) => `<tr class="${k.points >= k.max ? "full" : k.points === 0 ? "zero" : ""}"><td><b>${esc(ar ? k.ar : k.en)}</b><small class="muted">${esc(ar ? k.about_ar : k.about_en)}</small></td><td class="num">${k.points}/${k.max}</td></tr>`).join("");
    const mg = v.manglik.map((m, i) => `<span class="pill ${m.is ? "warnp" : ""}">${[A, B][i]}: ${m.is ? T("syn_manglik_yes") : T("syn_manglik_no")}</span>`).join("");
    const q = r.report_quota;
    const left = q ? (q.left ?? Math.max(0, q.limit - q.used)) : 0;
    const repBtn = q ? (left > 0 || q.credits > 0 || S.session.is_admin
      ? `<button class="btn block" id="syn-rep">${T("syn_report")}</button><p class="muted small center">${T("syn_report_left").replace("{n}", left + q.credits).replace("{m}", q.limit)}</p>`
      : `<p class="muted small">${T("syn_report_quota")}</p><button class="btn block" id="syn-buy">${T("syn_report_buy").replace("{n}", q.price)}</button>`) : "";
    return `<section class="card syn-detail"><div class="seg" id="syn-tabs"><button data-v="w" aria-pressed="${tab === "w"}">${T("syn_tab_w")}</button><button data-v="v" aria-pressed="${tab === "v"}">${T("syn_tab_v")}</button></div>
      ${tab === "w" ? `<h3>${T("syn_themes")}</h3>${themes}<h3>${T("syn_overlays")}</h3><div class="grid2">${ov(w.overlays_ab, A, B)}${ov(w.overlays_ba, B, A)}</div>`
        : `<div class="akbox"><div class="ring" style="--p:${Math.round(ak.total / 36 * 100)}"><b class="num">${ak.total}</b></div><div><b>${T("syn_ak")} · ${(T("syn_verdict") || {})[ak.verdict] || ak.verdict}</b><small class="muted">/ 36</small></div></div>
           <table class="ak">${kootas}</table><p class="muted small">${T("syn_ak_note")}</p>
           ${ak.doshas.length ? `<div class="pills">${ak.doshas.map((x) => `<span class="pill warnp">${T("syn_doshas")[x]}</span>`).join("")}</div>` : ""}
           <h3>${T("syn_manglik")}</h3><div class="pills">${mg}</div><p class="muted small">${v.manglik_balanced ? T("syn_mbal") : T("syn_munbal")}</p>`}
      <div class="mt16">${repBtn}</div></section>`;
  }

  function bindSynDetail() {
    const tabs = $("#syn-tabs");
    if (tabs) tabs.onclick = (e) => { const b = e.target.closest("button"); if (!b) return; S.synTab = b.dataset.v; haptic(); VIEWS.synastry(); };
    document.querySelectorAll("[data-go-prem]").forEach((b) => b.onclick = () => setTab("premium"));
    const rep = $("#syn-rep");
    if (rep) rep.onclick = async () => {
      const lang = await pickReportLang(); if (!lang) return;
      rep.disabled = true; rep.innerHTML = `<span class="spinner"></span>`; toast(T("report_wait"));
      try {
        const r = await post("/api/synastry/report", { a: S.synResult.a, b: S.synResult.b, lang });
        S.synResult.report_quota = r.quota; toast(T("queued").replace("{n}", r.position)); haptic("heavy"); VIEWS.synastry();
      } catch (e) {
        if (e.message === "report_quota") { S.synResult.report_quota.left = 0; S.synResult.report_quota.credits = 0; VIEWS.synastry(); toast(T("syn_report_quota")); }
        else { toast(e.message === "report_in_progress" ? T("in_progress") : friendlyErr(e)); rep.disabled = false; rep.textContent = T("syn_report"); }
      }
    };
    const buy = $("#syn-buy");
    if (buy) buy.onclick = async () => {
      buy.disabled = true;
      try {
        const { link } = await post("/api/synastry/report/invoice");
        const done = (status) => { buy.disabled = false; if (status === "paid") { S.synResult.report_quota.credits = (S.synResult.report_quota.credits || 0) + 1; toast(T("syn_report_paid")); VIEWS.synastry(); } };
        if (tg && tg.openInvoice) tg.openInvoice(link, done); else { openTg(link); buy.disabled = false; }
      } catch (e) { toast(friendlyErr(e)); buy.disabled = false; }
    };
  }

  async function runSynastry() {
    const a = +$("#sa").value, b = +$("#sb").value;
    if (a === b) return toast(T("syn_same"));
    S.synA = a; S.synB = b;
    const btn = $("#syn-go"); btn.disabled = true;
    let ticket = null;
    try {
      await refreshSession().catch(() => {});
      if (!isPrem()) {
        btn.innerHTML = `<span class="spinner"></span> ${T("ad_loading")}`;
        const r = await window.Ads.watch("synastry", S.session.meta.ads || {}, api);
        if (!r.granted) throw new Error("ad");
        ticket = r.ticket;
      }
      btn.innerHTML = `<span class="spinner"></span> ${T("calculating")}`;
      S.synResult = await post("/api/synastry", { a, b, ticket, theme: S.theme, lang: S.lang });
      haptic("medium"); VIEWS.synastry();
      setTimeout(() => { const o = $("#syn-out"); if (o) o.scrollIntoView({ behavior: "smooth" }); }, 50);
    } catch (e) {
      const m = e && e.message;
      const msg = window.Ads && e instanceof window.Ads.AdSkipped ? T("ad_closed") : m === "ad_paused" ? T("ad_paused")
        : m === "ticket_expired" ? T("ad_expired") : m === "too_fast" ? T("ad_fast") : /limit/.test(m) ? T("ad_limit") : friendlyErr(e);
      toast(msg); btn.disabled = false; btn.textContent = isPrem() ? T("syn_go") : T("syn_go_ad");
    }
  }

  /* ───────────── today tab ───────────── */
  async function skyCard() {
    try {
      const s = await api("/api/sky");
      const m = s.points.moon, nk = s.moon_nakshatra;
      const retro = s.retrograde.length ? s.retrograde.map((k) => `<span class="pill">${PL[k][0]} ${pn(k)}</span>`).join("") : `<span class="muted small">${T("sky_none")}</span>`;
      return `<section class="card sky"><h3>${T("sky_title")}</h3>
        <div class="skyrow"><div class="moonbig" aria-hidden="true">${s.moon_phase.emoji}</div><div><small class="muted">${T("sky_moon")}</small>
        <b>${GLYPHS[m.sign]} ${sn(m.sign)} ${deg(m.deg)}</b><span class="muted small">${S.lang === "ar" ? PHASES[s.moon_phase.name] || "" : s.moon_phase.name} · ${S.lang === "ar" ? nk.name_ar : nk.name}</span></div></div>
        <small class="muted">${T("sky_retro")}</small><div class="pills">${retro}</div></section>`;
    } catch (e) { return ""; }
  }

  VIEWS.daily = async function renderDaily() {
    const d = S.session.daily || {};
    const tz = d.tz || Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Damascus";
    $("#view").innerHTML = skeleton(3);
    const [sky, tzs] = await Promise.all([skyCard(), api("/api/timezones")]);
    if (S.tab !== "daily") return;
    const tzOk = tzs.includes(tz) ? tz : "Asia/Damascus";
    const hasProfile = S.session.profiles.length > 0;
    $("#view").innerHTML = `${sky}<button class="card invite-cta match-cta" data-nav="readings">${T("rd_entry")}</button>
      <h2>${T("daily_title")}</h2><p class="muted">${T("daily_sub")}</p>
      <div class="card form"><label class="switch"><input type="checkbox" id="d-on" ${d.subscribed !== false ? "checked" : ""}> ${T("daily_on")}</label>
      <div class="grid2"><div><label for="d-time">${T("send_time")}</label><input type="time" id="d-time" value="${d.send_time || "08:00"}"></div>
      <div><label for="d-sign">${T("sign_pick")}</label><select id="d-sign">${hasProfile ? `<option value="" ${d.follow_main ? "selected" : ""}>${T("sign_auto")}${mainName() ? ` (⭐ ${esc(mainName())})` : ""}</option>` : ""}
        ${T("signs").map((s, i) => `<option value="${i}" ${d.sign === i && !d.follow_main ? "selected" : ""}>${GLYPHS[i]} ${s}</option>`).join("")}</select></div></div>
      <label for="d-tz">${T("tz")}</label><select id="d-tz">${tzs.map((z) => `<option ${z === tzOk ? "selected" : ""}>${z}</option>`).join("")}</select>
      <button class="btn block" id="d-save">${T("save")}</button></div>
      ${S.session.transits_on ? `<button class="card week-link" id="go-mt"><span class="wl-ic" aria-hidden="true">🔭</span><span><b>${T("mt_title")}</b><small class="muted">${T("mt_sub")}</small></span><span aria-hidden="true">‹</span></button>` : ""}
      <button class="card week-link" id="go-month"><span class="wl-ic" aria-hidden="true">🌙</span><span><b>${T("mo_title")}</b><small class="muted">${T("mo_sub")}</small></span><span aria-hidden="true">‹</span></button>
      <button class="card week-link" id="go-week"><span class="wl-ic" aria-hidden="true">🗓</span><span><b>${T("week_title")}</b><small class="muted">${T("week_sub")}</small></span><span aria-hidden="true">‹</span></button>
      <section class="card" id="today"><div class="row between"><h3>${T("today_h")}</h3>
        <select id="t-sign" aria-label="${T("sign_pick")}">${T("signs").map((s, i) => `<option value="${i}" ${(d.sign ?? 0) === i ? "selected" : ""}>${GLYPHS[i]} ${s}</option>`).join("")}</select></div>
        <div id="t-body" class="reading">${skeleton(2)}</div></section>`;
    const loadToday = async () => {
      try {
        const r = await api(`/api/daily/today?tz=${encodeURIComponent($("#d-tz").value)}&sign=${$("#t-sign").value}&lang=${S.lang}`);
        $("#t-body").innerHTML = r.available ? `${r.overview ? `<p class="muted small">${r.overview}</p>` : ""}<div>${r.html}</div><p class="muted small">${T("tz_note")} <span dir="ltr">${esc(r.tz)}</span></p>`
          : `<p class="muted">${T("today_none")}</p>`;
      } catch (e) { renderErr($("#t-body"), e, loadToday); }
    };
    $("#t-sign").onchange = loadToday; $("#d-tz").onchange = loadToday; loadToday();
    $("#go-week").onclick = () => setTab("weekly");
    if ($("#go-mt")) $("#go-mt").onclick = () => setTab("mytransits");
    $("#go-month").onclick = () => setTab("monthly");
    $("#d-save").onclick = async () => {
      const sign = $("#d-sign").value;
      try {
        S.session.daily = await post("/api/daily", { subscribed: $("#d-on").checked, send_time: $("#d-time").value || "08:00",
          tz: $("#d-tz").value, sign: sign === "" ? null : +sign });
        toast(T("saved")); haptic("medium");
      } catch (e) { toast(friendlyErr(e)); }
    };
  };

  /* ───────────── invite friends ───────────── */
  VIEWS.invite = async function renderInvite() {
    $("#view").innerHTML = skeleton(3);
    const st = await api("/api/invite");
    if (S.tab !== "invite") return;
    $("#view").innerHTML = `<section class="prem-hero"><div class="star" aria-hidden="true">🎁</div><h2>${T("inv_title")}</h2><p class="muted">${T("inv_sub")}</p></section>
      <div class="kpis three"><div class="kpi"><b class="num">${st.invited}</b><span>${T("inv_invited")}</span></div><div class="kpi"><b class="num">${st.active}</b><span>${T("inv_active")}</span></div><div class="kpi"><b class="num">${st.days}</b><span>${T("inv_days")}</span></div></div>
      <div class="card form"><label>${T("inv_link")}</label><div class="row"><input id="inv-link" dir="ltr" readonly value="${esc(st.link)}"><button class="btn small ghost" id="inv-copy">${T("inv_copy")}</button></div>
      <button class="btn block big mt8" id="inv-share">${T("inv_share")}</button><p class="muted small">${T("inv_how")}</p></div>`;
    $("#inv-share").onclick = () => { haptic(); openTg(`https://t.me/share/url?url=${encodeURIComponent(st.link)}&text=${encodeURIComponent(T("inv_share_text"))}`); };
    $("#inv-copy").onclick = async () => { try { await navigator.clipboard.writeText(st.link); } catch (e) { $("#inv-link").select(); document.execCommand("copy"); } toast(T("inv_copied")); };
  };

  /* ───────────── weekly electional picks (general picks: free for everyone) ───────────── */
  VIEWS.weekly = async function renderWeekly() {
    const tz = (S.session.daily && S.session.daily.tz) || Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Damascus";
    $("#view").innerHTML = skeleton(4);
    let w;
    try { w = await api(`/api/weekly?tz=${encodeURIComponent(tz)}&lang=${S.lang}`); } catch (e) { renderErr($("#view"), e, () => setTab(S.tab, "back")); return; }
    if (S.tab !== "weekly") return;
    const head = `<button class="link back" id="wk-back">› ${T("daily_title")}</button><h2>${T("week_title")}</h2>`;
    if (!w.available) { $("#view").innerHTML = `${head}<p class="muted">${T("week_none")}</p>`; bindBack(); return; }
    const range = `<p class="muted num">${w.week_start}${w.week_end ? " → " + w.week_end : ""}</p>`;
    if (w.locked) {
      $("#view").innerHTML = `${head}${range}<section class="card locked"><p>🔒 ${T("week_locked")}</p><button class="btn block" id="wk-prem">${T("go_premium")}</button></section>`;
      $("#wk-prem").onclick = () => setTab("premium"); bindBack(); return;
    }
    const sec = (s) => s.days
      ? `<h3 class="wk-h">${esc(s.title)}</h3>${s.days.map((d, i) => `<details class="card wk-day" ${i === 0 ? "open" : ""}><summary>${esc(d.title)}</summary>${d.html}</details>`).join("")}`
      : `<section class="card"><h3>${esc(s.title)}</h3>${s.html}</section>`;
    const order = (s) => (/أهم|top pick/i.test(s.title) ? 0 : /تجنب|avoid/i.test(s.title) ? 1 : /أبرز|main events|highlights/i.test(s.title) ? 2 : /تفصيل|day by day/i.test(s.title) ? 3 : 4);
    $("#view").innerHTML = `${head}${range}<p class="muted small">${T("week_tz")} <span dir="ltr">${esc(w.tz)}</span></p>
      <div class="protected" id="wk">${[...w.sections].sort((a, b) => order(a) - order(b)).map(sec).join("")}
      ${w.intro ? `<p class="muted small">${w.intro}</p>` : ""}</div>`;
    const box = $("#wk");
    ["copy", "cut", "contextmenu", "selectstart", "dragstart"].forEach((ev) => box.addEventListener(ev, (e) => e.preventDefault()));
    bindBack();
    function bindBack() { $("#wk-back").onclick = () => goBack("daily"); }
  };

  /* ───────────── my weekly forecast: transits + dashas (Premium; free users see a teaser) ───────────── */
  VIEWS.mytransits = async function renderMyTransits() {
    $("#view").innerHTML = skeleton(4);
    let r;
    try { r = await api(`/api/transits/me?lang=${S.lang}`); } catch (e) { renderErr($("#view"), e, () => setTab(S.tab, "back")); return; }
    if (S.tab !== "mytransits") return;
    const head = `<button class="link back" id="mt-back">› ${T("daily_title")}</button><h2>${T("mt_title")}</h2>`;
    const bindBack = () => { $("#mt-back").onclick = () => goBack("daily"); };
    if (r.state === "soon" || r.state === "no_main") {
      $("#view").innerHTML = `${head}<section class="card"><p class="muted">${T(r.state === "soon" ? "mt_soon" : "mt_nomain")}</p>
        ${r.state === "no_main" ? `<button class="btn block" id="mt-chart">${T("tab_chart")}</button>` : ""}</section>`;
      bindBack(); if ($("#mt-chart")) $("#mt-chart").onclick = () => setTab("chart"); return;
    }
    const dot = { supportive: "🟢", neutral: "🔵", challenging: "🟠" };
    const on = `<div class="card form"><label class="switch"><input type="checkbox" id="mt-on" ${r.enabled ? "checked" : ""}> ${T("mt_on")}</label>
      <p class="muted small">${T("mt_when").replace("{day}", T("weekdays")[r.weekday])}</p></div>`;
    const range = `<p class="muted">«${esc(r.name)}» · ${esc(r.range)}</p>`;
    if (r.state === "premium") {
      const t = r.teaser;
      $("#view").innerHTML = `${head}${range}${t ? `<section class="card"><small class="muted">${T("mt_teaser")}</small><h3>${dot[t.tone] || "🔵"} ${esc(t.title)}</h3><p>${esc(t.summary)}</p></section>` : ""}
        <section class="card locked"><p>🔒 ${T("mt_locked")}</p><button class="btn block" id="mt-prem">${T("go_premium")}</button></section>${on}`;
      $("#mt-prem").onclick = () => setTab("premium");
    } else {
      const card = (it, open) => `<details class="card wk-day mt-item" ${open ? "open" : ""}><summary>${dot[it.tone] || "🔵"} ${esc(it.title)}${it.when ? `<small class="muted mt-when">📅 ${esc(it.when)}</small>` : ""}</summary>
        ${it.summary ? `<p class="muted">${esc(it.summary)}</p>` : ""}<p>${esc(it.text)}</p>${it.note ? `<p class="muted small"><i>${esc(it.note)}</i></p>` : ""}
        ${it.advice ? `<p class="mt-adv">💡 <b>${T("mt_advice")}:</b> ${esc(it.advice)}</p>` : ""}</details>`;
      const west = r.items.filter((i) => i.group === "western"), ved = r.items.filter((i) => i.group === "vedic");
      $("#view").innerHTML = `${head}${range}<div class="protected" id="mt">
        <h3 class="wk-h">${T("mt_west")}</h3>${west.length ? west.map((it, i) => card(it, i === 0)).join("") : `<p class="muted">${T("mt_quiet")}</p>`}
        ${ved.length ? `<h3 class="wk-h">${T("mt_vedic")}</h3>${ved.map((it) => card(it, false)).join("")}` : ""}
        ${r.time_known === false ? `<p class="muted small">${T("mt_notime")}</p>` : ""}
        ${r.disclaimer ? `<p class="muted small">${esc(r.disclaimer)}</p>` : ""}</div>${on}`;
      const box = $("#mt");
      ["copy", "cut", "contextmenu", "selectstart", "dragstart"].forEach((ev) => box.addEventListener(ev, (e) => e.preventDefault()));
    }
    $("#mt-on").onchange = async (e) => {
      const v = e.target.checked;
      try { await post("/api/transits/toggle", { on: v }); toast(T("saved")); haptic(); }
      catch (err) { e.target.checked = !v; toast(friendlyErr(err)); }
    };
    bindBack();
  };

  /* ───────────── monthly forecast (free) ───────────── */
  VIEWS.monthly = async function renderMonthly(signArg) {
    $("#view").innerHTML = skeleton(4);
    let r;
    const q = Number.isInteger(signArg) ? `&sign=${signArg}` : "";
    try { r = await api(`/api/monthly?lang=${S.lang}${q}`); } catch (e) { renderErr($("#view"), e, () => setTab(S.tab, "back")); return; }
    if (S.tab !== "monthly") return;
    const head = `<button class="link back" id="mo-back">› ${T("daily_title")}</button>`;
    if (!r.available) { $("#view").innerHTML = `${head}<h2>${T("mo_title")}</h2><p class="muted">${T("mo_none")}</p>`; $("#mo-back").onclick = () => goBack("daily"); return; }
    const rd = r.reading, m = S.session.meta || {};
    const icon = { general: "✨", emotional: "💞", financial: "💰", career: "💼", note: "ℹ️" };
    const ig = `<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".6"/></svg>`;
    $("#view").innerHTML = `${head}<h2>${r.title}</h2>${r.period ? `<p class="muted small">${r.period}</p>` : ""}
      <div class="row between mo-pick"><label for="mo-sign">${T("sign_pick")}</label>
        <select id="mo-sign">${T("signs").map((s, i) => `<option value="${i}" ${r.sign === i ? "selected" : ""}>${GLYPHS[i]} ${s}${r.mine === i ? " ⭐" : ""}</option>`).join("")}</select></div>
      <section class="card mo-head"><div class="mo-glyph" aria-hidden="true">${GLYPHS[r.sign]}</div>
        <div><h3>${T("signs")[r.sign]}${r.mine === r.sign ? ` <small class="pill">${T("mo_yours")}</small>` : ""}</h3><p class="reading">${rd.overview}</p></div></section>
      ${rd.weeks.map((w, i) => `<details class="card mo-week" ${i === 0 ? "open" : ""}><summary><b>${w.title}</b></summary>
        ${w.parts.map((p) => `<div class="mo-part"><h4>${icon[p.k] || "•"} ${esc(p.label)}</h4><p class="reading">${p.text}</p></div>`).join("")}</details>`).join("")}
      ${rd.advice ? `<section class="card mo-advice"><h3>💡 ${T("mo_advice")}</h3><p class="reading">${rd.advice}</p></section>` : ""}
      <details class="card mo-week"><summary><b>🌌 ${T("mo_sky")}</b></summary><div class="reading">${r.overview}</div></details>
      ${r.notes.map((n) => `<p class="muted small">${n}</p>`).join("")}
      <section class="card mo-cta"><h3>${T("mo_cta_h")}</h3><p class="muted">${T("mo_cta_sub")}</p>
        <div class="follow">
        <a href="#" data-link="https://instagram.com/${esc(m.instagram_main)}">${ig}<span>@${esc(m.instagram_main)}<small>${T("follow_main_sub")}</small></span></a>
        ${m.instagram_partner ? `<a href="#" data-link="https://instagram.com/${esc(m.instagram_partner)}">${ig}<span>${esc(m.instagram_partner_label)} · @${esc(m.instagram_partner)}<small>${T("follow_partner_sub")}</small></span></a>` : ""}
        </div></section>`;
    $("#mo-back").onclick = () => goBack("daily");
    $("#mo-sign").onchange = () => { haptic(); VIEWS.monthly(+$("#mo-sign").value); };
    $("#view").querySelectorAll("[data-link]").forEach((a) => a.onclick = (e) => { e.preventDefault(); haptic(); openLink(a.dataset.link); });
  };

  /* ───────────── channels tab ───────────── */
  VIEWS.channels = async function renderChannels() {
    const m = S.session.meta;
    $("#view").innerHTML = `<section class="card promo"><h2>${T("ch_title")}</h2><p class="muted">${T("ch_sub")}</p>
      <div class="row"><button class="btn" id="c-add">📢 ${T("add_channel")}</button><button class="btn ghost" id="g-add">👥 ${T("add_group")}</button></div>
      <p class="muted small">${T("ch_steps")}</p></section>
      <section class="card"><h3>${T("ch_why_h")}</h3><ul class="plain checks">${T("ch_why").map((x) => `<li>${x}</li>`).join("")}</ul>
      <h3>${T("ch_aff_h")}</h3><ol class="steps">${T("ch_aff_steps").map((x) => `<li>${x}</li>`).join("")}</ol></section>
      <h3>${T("my_chats")}</h3><div class="list" id="chats">${skeleton(2)}</div>`;
    $("#c-add").onclick = () => openTg(m.add_channel);
    $("#g-add").onclick = () => openTg(m.add_group);
    const [chats, tzs] = await Promise.all([api("/api/channels"), api("/api/timezones")]);
    const box = $("#chats"); if (!box) return;
    if (!chats.length) { box.innerHTML = `<p class="muted">${T("no_chats")}</p>`; return; }
    box.innerHTML = chats.map((c) => `<div class="card" data-chat="${c.chat_id}"><h4>${esc(c.title || c.chat_id)}</h4>
      <div class="grid2"><input type="time" value="${c.send_time}" data-k="send_time" aria-label="${T("send_time")}">
      <select data-k="lang" aria-label="${T("post_lang")}"><option value="ar" ${c.lang === "ar" ? "selected" : ""}>العربية</option><option value="en" ${c.lang === "en" ? "selected" : ""}>English</option></select></div>
      <select data-k="tz" class="mt8" aria-label="${T("tz")}">${tzs.map((z) => `<option ${z === c.tz ? "selected" : ""}>${z}</option>`).join("")}</select>
      <label class="mt8 small">${T("ch_ref")}</label><input data-k="ref_link" dir="ltr" placeholder="https://t.me/${esc(m.bot)}?start=_tgr_…" value="${esc(c.ref_link || "")}">
      <label class="switch"><input type="checkbox" data-k="active" ${c.active ? "checked" : ""}> ${T("active")}</label>
      <button class="btn small mt8" data-save>${T("save")}</button></div>`).join("");
    box.querySelectorAll("[data-save]").forEach((b) => b.onclick = async () => {
      const it = b.closest("[data-chat]"), g = (k) => it.querySelector(`[data-k="${k}"]`);
      try { await post(`/api/channels/${it.dataset.chat}`, { send_time: g("send_time").value, tz: g("tz").value, lang: g("lang").value, active: g("active").checked, ref_link: g("ref_link").value.trim() || null }); toast(T("saved")); }
      catch (e) { toast(e.message === "bad_ref_link" ? T("ch_ref_bad") : friendlyErr(e)); }
    });
  };

  /* ───────────── about tab ───────────── */
  VIEWS.about = function renderAbout() {
    const m = S.session.meta;
    const ig = `<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".6"/></svg>`;
    const code = `<svg viewBox="0 0 24 24"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/></svg>`;
    $("#view").innerHTML = `<h2>${T("about_title")}</h2><p>${T("about_body")}</p>
      <h3>${T("follow")}</h3>
      <div class="follow">
        <a href="#" data-link="https://instagram.com/${m.instagram_main}">${ig}<span>@${esc(m.instagram_main)}<small>${T("follow_main_sub")}</small></span></a>
        ${m.instagram_partner ? `<a href="#" data-link="https://instagram.com/${m.instagram_partner}">${ig}<span>${esc(m.instagram_partner_label)} · @${esc(m.instagram_partner)}<small>${T("follow_partner_sub")}</small></span></a>` : ""}
      </div>
      <h3>${T("suggest_title")}</h3><p class="muted">${T("suggest_sub")}</p>
      <textarea id="fb" maxlength="3500" placeholder="${T("suggest_ph")}"></textarea>
      <button class="btn block" id="fb-send">${T("suggest_send")}</button>
      <h3>${T("source")}</h3>
      <div class="follow"><a href="#" data-link="${esc(m.source)}">${code}<span>GitHub<small>${T("source_sub")}</small></span></a></div>
      <h3>${T("priv_h")}</h3>
      <div class="follow"><a href="#" data-link="${location.origin}/privacy${S.lang === "en" ? "#en" : ""}"><svg viewBox="0 0 24 24"><path d="M12 3l7 3v6c0 4.5-3 7.7-7 9-4-1.3-7-4.5-7-9V6z"/></svg><span>${T("priv_link")}<small>${T("priv_sub")}</small></span></a></div>
      ${S.session.is_admin ? "" : `<button class="btn ghost block danger-text" id="del-me">${T("del_btn")}</button>`}
      <h3>${T("ui_lang")}</h3>
      <div class="seg" id="lang"><button data-v="ar" aria-pressed="${S.lang === "ar"}">العربية</button><button data-v="en" aria-pressed="${S.lang === "en"}">English</button></div>`;
    $("#view").querySelectorAll("[data-link]").forEach((a) => a.onclick = (e) => { e.preventDefault(); openLink(a.dataset.link); });
    if ($("#del-me")) $("#del-me").onclick = () => { haptic(); deleteMyData(); };
    $("#fb-send").onclick = async () => {
      const text = $("#fb").value.trim(); if (text.length < 3) return;
      const b = $("#fb-send"); b.disabled = true;
      try { await post("/api/feedback", { text }); $("#fb").value = ""; toast(T("suggest_ok")); haptic("medium"); }
      catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    };
    $("#lang").onclick = async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      S.lang = b.dataset.v; applyLang(); VIEWS.about();
      post("/api/lang", { lang: S.lang }).catch(() => {});
      if (S.profileId) api(`/api/profiles/${S.profileId}/chart?style=${S.style}&theme=${S.theme}&lang=${S.lang}`).then((c) => { S.chart = c; }).catch(() => {});
    };
  };

  /* ───────────── premium ───────────── */
  /* ───────────── places (astrocartography) ───────────── */
  const PL_ORDER = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"];
  const PL_COLOR = {
    dark: { sun: "#f2c14e", moon: "#d7dde8", mercury: "#9fd36b", venus: "#f59ac0", mars: "#ef6a5b", jupiter: "#b085f5",
            saturn: "#c9a27a", uranus: "#4fd6e0", neptune: "#5aa9f5", pluto: "#a3acc2" },
    light: { sun: "#c48a00", moon: "#6b7686", mercury: "#4f8a1f", venus: "#c2407a", mars: "#c62f22", jupiter: "#6c3fc4",
             saturn: "#8a5b2e", uranus: "#00838f", neptune: "#1565c0", pluto: "#59607a" },
  };
  const PL_DASH = { mc: "", ic: "3 2", asc: "", dsc: "1.2 1.6" };
  const plCol = (p) => PL_COLOR[S.theme === "light" ? "light" : "dark"][p];
  let worldLand = null;
  async function landPath() {
    if (!worldLand) worldLand = (await fetch("/static/world-land.json?v=1").then((r) => r.json())).d;
    return worldLand;
  }
  const plXY = (lat, lng) => [lng + 180, 80 - Math.max(-80, Math.min(80, lat))];

  function placesMap(d, land) {
    const P = S.pl, only = P.only;
    const lines = d.lines.filter((l) => !only || l.planet === only).map((l, i) =>
      `<path d="${l.d}" stroke="${plCol(l.planet)}" ${PL_DASH[l.angle] ? `stroke-dasharray="${PL_DASH[l.angle]}"` : ""} class="pl-line" data-i="${d.lines.indexOf(l)}"/>` +
      `<path d="${l.d}" class="pl-hit" data-i="${d.lines.indexOf(l)}"/>`).join("");
    const [hx, hy] = plXY(d.home.lat, d.home.lng);
    const pin = P.city ? (() => { const [x, y] = plXY(P.city.lat, P.city.lng); return `<circle cx="${x}" cy="${y}" r="1.8" class="pl-pin city"/>`; })() : "";
    return `<svg viewBox="${P.vb.join(" ")}" class="pl-map" id="pl-map" role="img" aria-label="${T("pl_title")}">
      <rect x="-360" y="-160" width="1080" height="480" class="pl-sea"/>
      <path d="${land}" class="pl-land"/>
      ${lines}
      <circle cx="${hx}" cy="${hy}" r="1.6" class="pl-pin"/>${pin}
    </svg>`;
  }

  function plLocked(why) {
    const k = { soon: "pl_soon", premium: "pl_lock_prem", no_main: "pl_lock_main", no_time: "pl_lock_time" }[why] || "pl_soon";
    const btn = why === "premium" ? `<button class="btn block" data-nav="premium">${T("pl_get_prem")}</button>
        <button class="card invite-cta" data-nav="invite">${T("prem_or_invite")}</button>`
      : why === "no_main" || why === "no_time" ? `<button class="btn block" data-nav="chart">${T("pl_go_chart")}</button>` : "";
    return `<section class="prem-hero"><div class="star" aria-hidden="true">🌍</div><h2>${T("pl_title")}</h2><p class="muted">${T("pl_sub")}</p></section>
      ${why === "premium" ? `<div class="pl-teaser" aria-hidden="true"><div class="pl-blur" id="pl-demo"></div></div>` : ""}
      <p class="warn">${T(k)}</p>${btn}`;
  }

  VIEWS.places = async function renderPlaces() {
    S.pl = S.pl || { theme: "overall", only: null, vb: [0, 0, 360, 160], city: null };
    $("#view").innerHTML = skeleton(4);
    let d;
    try { d = await api(`/api/places?lang=${S.lang}`); } catch (e) { renderErr($("#view"), e, () => setTab(S.tab, "back")); return; }
    if (S.tab !== "places") return;
    if (d.locked) {
      $("#view").innerHTML = plLocked(d.locked);
      const demo = $("#pl-demo");
      if (demo) landPath().then((land) => { demo.innerHTML = `<svg viewBox="0 0 360 160" class="pl-map"><rect width="360" height="160" class="pl-sea"/><path d="${land}" class="pl-land"/>
        ${PL_ORDER.map((p, i) => `<path d="M${20 + i * 34} 0L${20 + i * 34} 160" stroke="${plCol(p)}"/><path d="M${i * 30} 160C${60 + i * 30} 120 ${100 + i * 20} 30 ${180 + i * 15} 0" stroke="${plCol(p)}" fill="none" stroke-dasharray="${i % 2 ? "1.2 1.6" : ""}"/>`).join("")}</svg>`; }).catch(() => {});
      return;
    }
    S.plData = d;
    const land = await landPath();
    if (S.tab !== "places") return;
    const P = S.pl;
    const chips = `<button class="chip" data-only="" aria-pressed="${!P.only}">${T("pl_all")}</button>` +
      PL_ORDER.map((p) => `<button class="chip pl-chip" data-only="${p}" aria-pressed="${P.only === p}" style="--c:${plCol(p)}"><span>${PL[p][0]}</span> ${pn(p)}</button>`).join("");
    $("#view").innerHTML = `<section class="stage"><p class="name">🌍 ${T("pl_title")}</p><p class="when">${esc(d.name)} · ${T("pl_mine")}</p>
        <div class="pl-wrap">${placesMap(d, land)}
          <div class="pl-zoom"><button class="btn small ghost" data-z="in" aria-label="+">+</button><button class="btn small ghost" data-z="out" aria-label="−">−</button></div></div>
        <div class="chips" id="pl-only">${chips}</div>
        <p class="small muted pl-legend"><span class="ln"></span> ${T("pl_l_mc")} <span class="ln ic"></span> ${T("pl_l_ic")} <span class="ln"></span> ${T("pl_l_asc")} <span class="ln dsc"></span> ${T("pl_l_dsc")}</p>
        <p class="small muted">${T("pl_tap")}</p>
      </section>
      ${d.texts ? "" : `<p class="small warn">${T("pl_no_texts")}</p>`}
      <section class="card"><h3>${T("pl_best_h")}</h3>
        <div class="seg pl-themes" id="pl-theme">${d.themes.map((t) => `<button data-v="${t}" aria-pressed="${P.theme === t}">${T("pl_th_" + t)}</button>`).join("")}</div>
        <div id="pl-best" class="mt8">${skeleton(3)}</div></section>
      <section class="card form"><h3>${T("pl_city_h")}</h3><p class="small muted">${T("pl_city_sub")}</p>
        <div class="grid2"><select id="pl-cont" aria-label="${T("continent")}"><option value="">${T("continent")}</option></select>
          <select id="pl-country" aria-label="${T("country")}" disabled><option value="">${T("country")}</option></select></div>
        <input id="pl-city" placeholder="${T("city_ph")}" autocomplete="off" disabled class="mt8">
        <div class="cities" id="pl-cities" role="listbox"></div></section>
      <div id="pl-reading"></div>
      <button class="btn ghost block" id="pl-send">${T("pl_send")}</button>`;
    bindPlaces(d, land);
    plBest();
  };

  function plRedrawMap() {
    const box = $(".pl-wrap"); if (!box || !S.plData) return;
    landPath().then((land) => { box.querySelector("svg").outerHTML = placesMap(S.plData, land); bindMap(); });
  }

  function bindMap() {
    const svg = $("#pl-map"); if (!svg) return;
    const P = S.pl;
    svg.onclick = (e) => {
      const hit = e.target.closest("[data-i]"); if (!hit) return;
      const l = S.plData.lines[+hit.dataset.i]; haptic(); plLineSheet(l.planet, l.angle);
    };
    // drag to pan when zoomed in
    let start = null;
    svg.onpointerdown = (e) => { if (P.vb[2] >= 360) return; start = { x: e.clientX, y: e.clientY, vb: P.vb.slice() }; };
    svg.onpointermove = (e) => {
      if (!start) return;
      const k = P.vb[2] / svg.clientWidth;
      P.vb[0] = Math.max(0, Math.min(360 - P.vb[2], start.vb[0] - (e.clientX - start.x) * k));
      P.vb[1] = Math.max(0, Math.min(160 - P.vb[3], start.vb[1] - (e.clientY - start.y) * k));
      svg.setAttribute("viewBox", P.vb.join(" "));
    };
    svg.onpointerup = svg.onpointerleave = () => { start = null; };
  }

  function plZoom(dir, cx, cy) {
    const P = S.pl, w = dir === "in" ? Math.max(60, P.vb[2] / 2) : Math.min(360, P.vb[2] * 2), h = w * 160 / 360;
    const mx = cx ?? P.vb[0] + P.vb[2] / 2, my = cy ?? P.vb[1] + P.vb[3] / 2;
    P.vb = [Math.max(0, Math.min(360 - w, mx - w / 2)), Math.max(0, Math.min(160 - h, my - h / 2)), w, h];
    const svg = $("#pl-map"); if (svg) svg.setAttribute("viewBox", P.vb.join(" "));
  }

  function plLineSheet(planet, angle) {
    const row = (S.plLineTexts || {})[S.lang + planet + angle];
    const show = (t) => sheet(`<h3><span style="color:${plCol(planet)}">${PL[planet][0]}</span> ${pn(planet)} · ${T("pl_a_" + angle)}</h3>
      ${t ? `${t.summary ? `<p><b>${esc(t.summary)}</b></p>` : ""}${t.text ? `<p class="small">${esc(t.text)}</p>` : ""}${t.advice ? `<p class="small warn">${esc(t.advice)}</p>` : ""}`
        : `<p class="small muted">${T("pl_a_note_" + angle)}</p>`}
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, (e, close) => { if (e.target.closest("[data-close]")) close(); });
    if (row !== undefined) return show(row);
    api(`/api/places/line?planet=${planet}&angle=${angle}&lang=${S.lang}`).then((r) => {
      S.plLineTexts = S.plLineTexts || {}; S.plLineTexts[S.lang + planet + angle] = r.text; show(r.text);
    }).catch(() => show(null));
  }

  async function plBest() {
    const box = $("#pl-best"); if (!box) return;
    box.innerHTML = skeleton(3);
    try {
      const r = await api(`/api/places/best?theme=${S.pl.theme}&lang=${S.lang}`);
      if (S.tab !== "places" || r.theme !== S.pl.theme) return;
      S.plBestRows = r.cities;
      box.innerHTML = r.cities.length ? `<ol class="pl-best">${r.cities.map((c, i) => `<li>
          <button class="pl-city" data-ci="${i}"><b>${esc(c.name)}</b> <small class="muted">${esc(countryName(c.cc))}</small>
            <span class="pl-tags">${c.lines.map((l) => `<span class="pill" style="--c:${plCol(l.planet)}">${PL[l.planet][0]} ${T("pl_a_" + l.angle)} · <span class="num">${fmtNum(l.km)}</span> ${T("km")}</span>`).join("")}</span></button>
          <button class="btn small ghost pl-share" data-share="${i}" aria-label="${T("pl_share")}">${T("pl_share")}</button></li>`).join("")}</ol>`
        : `<p class="small muted">${T("pl_best_none")}</p>`;
    } catch (e) { box.innerHTML = errorCard(e, false); }
  }

  async function plShare(c) {
    try {
      const r = await post("/api/places/share", { country: c.cc, city_id: c.id, lang: S.lang }); haptic("medium");
      if (r.prepared_id && tg && tg.shareMessage) return tg.shareMessage(r.prepared_id, () => {});
      openTg(`https://t.me/share/url?url=${encodeURIComponent(r.link)}&text=${encodeURIComponent(r.text)}`);
    } catch (e) { toast(friendlyErr(e)); }
  }

  const plRQ = () => (S.plData && S.plData.reloc) || { limit: 15, left: 15, opened: [], exempt: false, window_days: 30 };
  const plSeen = (c) => plRQ().opened.includes(`${String(c.cc).toUpperCase()}:${c.id}`);
  function plRelocLabel(c) {
    const q = plRQ();
    if (q.exempt || plSeen(c)) return T("pl_reloc_open");
    return T("pl_reloc_btn").replace("{n}", q.left).replace("{m}", q.limit);
  }
  function plRelocLimit(iso) {
    sheet(`<h3>${T("pl_reloc_lim_h")}</h3><p class="small">${T("pl_reloc_lim").replace("{m}", plRQ().limit).replace("{d}", mainDay(iso || plRQ().next_at))}</p>
      <button class="btn block" data-close>${T("mc_okay")}</button>`, (e, close) => { if (e.target.closest("[data-close]")) close(); });
  }
  function plRelocAsk(c) {
    const q = plRQ();
    if (q.exempt || plSeen(c)) return plRelocated(c);
    if (q.left <= 0) return plRelocLimit(q.next_at);
    sheet(`<h3>${T("pl_reloc_ask_h")}</h3><p class="small">${T("pl_reloc_ask").replace("{c}", esc(c.name)).replace("{m}", q.limit)}</p>
      <p class="small warn">${T(q.left === 1 ? "pl_reloc_last" : "pl_reloc_left").replace("{n}", q.left)}</p>
      <button class="btn block" data-go>${T("pl_reloc_yes")}</button>
      <button class="btn ghost block" data-close>${T("cancel")}</button>`, (e, close) => {
      if (e.target.closest("[data-close]")) return close();
      if (e.target.closest("[data-go]")) { close(); plRelocated(c); }
    });
  }
  async function plRelocated(c) {
    const box = $("#pl-reloc-box"); if (!box) return;
    const go = $("#pl-reloc-go"); if (go) go.disabled = true;
    box.innerHTML = skeleton(4);
    try {
      const r = await api(`/api/places/relocated?country=${c.cc}&city_id=${c.id}&lang=${S.lang}&theme=${S.theme}`);
      if (r.quota && S.plData) S.plData.reloc = r.quota;
      if (go) { go.textContent = plRelocLabel(c); go.hidden = true; }
      const tx = (t) => t && (t.summary || t.text) ? `<br><small class="muted">${esc(t.summary || t.text)}</small>` : "";
      const moved = r.planets.filter((x) => x.moved), same = r.planets.filter((x) => !x.moved);
      box.innerHTML = `<div class="pl-both mt8"><b>${T("pl_both_h")}</b><p class="small">${esc(r.both)}</p></div>
        <div class="wheel">${r.wheel}</div>
        <p class="small mt8">${T("pl_reloc_asc").replace("{s}", `${GLYPHS[r.asc.sign]} ${esc(r.asc.name)}`).replace("{h}", esc(r.asc.home_name))}${tx(r.asc.text)}</p>
        <p class="small">${T("pl_reloc_mc").replace("{s}", `${GLYPHS[r.mc.sign]} ${esc(r.mc.name)}`).replace("{h}", esc(r.mc.home_name))}</p>
        <h4>${T("pl_reloc_moved_h")}</h4>
        ${moved.length ? `<ul class="pl-moved">${moved.map((m) => `<li><b>${PL[m.planet][0]} ${esc(m.name)}</b>: ${T("pl_moved").replace("{a}", m.from).replace("{b}", m.to)}${tx(m.text)}</li>`).join("")}</ul>`
          : `<p class="small muted">${T("pl_moved_none")}</p>`}
        ${same.length ? `<p class="small muted">${T("pl_reloc_same")}: ${same.map((m) => `${PL[m.planet][0]} ${esc(m.name)}`).join(S.lang === "ar" ? "، " : ", ")}</p>` : ""}
        ${plRQ().exempt ? "" : `<p class="small muted">${T("pl_reloc_quota").replace("{n}", plRQ().left).replace("{m}", plRQ().limit)}</p>`}`;
    } catch (e) {
      if (go) go.disabled = false;
      const m = /^reloc_limit:(.*)$/.exec(e.message);
      if (m) { box.innerHTML = ""; return plRelocLimit(m[1]); }
      box.innerHTML = errorCard(e, false);
    }
  }
  async function plReading(cc, id) {
    const box = $("#pl-reading"); if (!box) return;
    box.innerHTML = skeleton(4); box.scrollIntoView({ behavior: "smooth", block: "start" });
    try {
      const r = await api(`/api/places/city?country=${cc}&city_id=${id}&lang=${S.lang}`);
      S.pl.city = r.city; plRedrawMap();
      const near = r.near.length ? r.near.map((l) => `<details class="pl-near"><summary><span class="dot" style="background:${plCol(l.planet)}"></span>
          <b>${PL[l.planet][0]} ${esc(l.name)}</b> <small class="muted">${T("pl_away").replace("{n}", fmtNum(l.km))}</small></summary>
          ${l.text ? `${l.text.summary ? `<p><b>${esc(l.text.summary)}</b></p>` : ""}${l.text.text ? `<p class="small">${esc(l.text.text)}</p>` : ""}${l.text.advice ? `<p class="small warn">${esc(l.text.advice)}</p>` : ""}`
            : `<p class="small muted">${T("pl_a_note_" + l.angle)}</p>`}</details>`).join("")
        : `<p class="small muted">${T("pl_near_none")}</p>`;
      const reloc = r.polar ? `<p class="small muted">${T("pl_reloc_none")}</p>`
        : `<h4>${T("pl_reloc_h")}</h4><p class="small">${T("pl_reloc_sub")}</p>
          <button class="btn small block mt8" id="pl-reloc-go">${plRelocLabel(r.city)}</button><div id="pl-reloc-box"></div>`;
      box.innerHTML = `<section class="card"><h3>📍 ${esc(r.city.name)} <small class="muted">${esc(countryName(r.city.cc))}</small></h3>
        <h4>${T("pl_near_h")}</h4>${near}${reloc}
        <button class="btn small ghost mt8" id="pl-share-city">${T("pl_share_city")}</button></section>`;
      $("#pl-share-city").onclick = () => plShare({ cc: r.city.cc, id: r.city.id });
      const go = $("#pl-reloc-go"); if (go) go.onclick = () => { haptic(); plRelocAsk(r.city); };
    } catch (e) {
      box.innerHTML = errorCard(e, false);
    }
  }

  async function bindPlaces(d) {
    bindMap();
    $("#pl-only").onclick = (e) => {
      const b = e.target.closest("[data-only]"); if (!b) return; haptic();
      S.pl.only = b.dataset.only || null;
      $("#pl-only").querySelectorAll("[data-only]").forEach((x) => x.setAttribute("aria-pressed", x === b));
      plRedrawMap();
    };
    document.querySelector(".pl-zoom").onclick = (e) => { const b = e.target.closest("[data-z]"); if (b) { haptic(); plZoom(b.dataset.z); } };
    $("#pl-theme").onclick = (e) => {
      const b = e.target.closest("button[data-v]"); if (!b) return; haptic();
      S.pl.theme = b.dataset.v; $("#pl-theme").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      plBest();
    };
    $("#pl-best").onclick = (e) => {
      const sh = e.target.closest("[data-share]");
      if (sh) { haptic(); return plShare(S.plBestRows[+sh.dataset.share]); }
      const c = e.target.closest("[data-ci]");
      if (c) { haptic(); const row = S.plBestRows[+c.dataset.ci]; plReading(row.cc, row.id); }
    };
    $("#pl-send").onclick = async () => {
      const b = $("#pl-send"); b.disabled = true;
      try { await post("/api/places/send", { lang: S.lang, theme: S.pl.theme, planets: S.pl.only ? [S.pl.only] : [] }); haptic("medium"); toast(T("pl_sent")); }
      catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    };
    // city picker (same geo endpoints as the chart form)
    const cont = $("#pl-cont"), country = $("#pl-country"), city = $("#pl-city"), list = $("#pl-cities");
    try {
      const conts = await api(`/api/geo/continents?lang=${S.lang}`);
      cont.innerHTML += conts.map((c) => `<option value="${c.code}">${esc(c.name)}</option>`).join("");
    } catch (e) { return; }
    let timer;
    const load = async () => {
      if (!country.value) return;
      const rows = await api(`/api/geo/cities?country=${country.value}&q=${encodeURIComponent(city.value.trim())}`);
      list.innerHTML = rows.map((c) => `<button type="button" data-id="${c.id}"><span>${esc(S.lang === "ar" && c.ar ? c.ar : c.name)}</span><small class="num">${fmtNum(c.pop)}</small></button>`).join("");
      list.classList.toggle("open", rows.length > 0);
    };
    cont.onchange = async () => {
      country.disabled = !cont.value; city.disabled = true; city.value = ""; list.innerHTML = ""; list.classList.remove("open");
      if (!cont.value) return;
      const cs = (await api(`/api/geo/countries?continent=${cont.value}`)).map((c) => ({ ...c, local: countryName(c.iso) })).sort((a, b) => a.local.localeCompare(b.local, S.lang));
      country.innerHTML = `<option value="">${T("country")}</option>` + cs.map((c) => `<option value="${c.iso}">${esc(c.local)}</option>`).join("");
    };
    country.onchange = () => { city.value = ""; city.disabled = !country.value; load(); };
    city.oninput = () => { clearTimeout(timer); timer = setTimeout(load, 250); };
    city.onfocus = () => { if (country.value) load(); };
    list.onclick = (e) => {
      const b = e.target.closest("button[data-id]"); if (!b) return; haptic();
      city.value = b.querySelector("span").textContent; list.classList.remove("open");
      plReading(country.value, +b.dataset.id);
    };
  }

  VIEWS.premium = async function renderPremium() {
    $("#view").innerHTML = skeleton(4);
    const info = await api("/api/premium");
    if (S.tab !== "premium") return;
    const list = T("prem_perks").slice(), soon = list.pop();
    if (S.session.places_on) list.push([T("pl_perk_b"), T("pl_perk_s")]);
    if (S.session.transits_on) list.push([T("mt_perk_b"), T("mt_perk_s")]);
    const perks = list.map(([b, s]) => `<li><b>${b}</b><span>${s}</span></li>`).join("")
      + `<li class="soon"><b>${soon[0]}</b><span>${soon[1]}</span></li>`;
    const fd = S.session.founders || {};
    $("#view").innerHTML = `<section class="prem-hero"><div class="star" aria-hidden="true">✦</div><h2>${T("prem_title")}</h2><p class="muted">${T("prem_sub")}</p>
      ${fd.claimed ? `<p class="pill gold">🌟 ${T("fd_badge").replace("{n}", fd.number)}</p>` : ""}</section>${foundersBanner()}
      <ul class="perks">${perks}</ul>
      ${info.active ? `<p class="warn ok">${T("prem_active")}<span class="num">${info.until.slice(0, 10)}</span></p>` : ""}
      <div class="plans" role="list">
        ${info.active ? "" : `<button class="plan" role="listitem" data-plan="m1"><span class="plan-name">${T("pl_m1")}</span>
          <span class="plan-price">⭐ <b class="num">${info.stars}</b> <small>${T("pl_per_m")}</small></span><small class="muted">${T("pl_m1_note")}</small></button>`}
        ${(info.plans || []).map((p) => `<button class="plan${p.id === "y1" ? " best" : ""}" role="listitem" data-plan="${p.id}">
          ${p.id === "y1" ? `<span class="pill gold">${T("pl_best")}</span>` : ""}
          <span class="plan-name">${T("pl_" + p.id)}</span>
          <span class="plan-price">⭐ <b class="num">${p.stars}</b>${p.save > 0 ? ` <small class="save">${T("pl_save").replace("{n}", p.save)}</small>` : ""}</span>
          <small class="muted">${T("pl_eq").replace("{n}", p.per_month)} · ${T(info.active ? "pl_extend" : "pl_once")}</small></button>`).join("")}
      </div>
      ${info.recurring ? `<p class="small muted">${T("pl_stop_note")}</p>` : ""}
      <p class="small muted">${T("pl_refund")}</p>
      <div class="card manual mt16"><p class="small">${T("prem_manual")}</p><button class="btn ghost block" id="other-pay">${T("pm_btn")}</button></div>
      <button class="card invite-cta" data-invite>${T("prem_or_invite")}</button>`;
    $("#other-pay").onclick = () => { haptic(); payMethods(info.resellers || []); };
    document.querySelector("[data-invite]").onclick = () => setTab("invite");
    bindFounders();
    document.querySelectorAll("[data-plan]").forEach((buy) => buy.onclick = async () => {
      haptic();
      buy.disabled = true;
      try {
        const { link } = await post("/api/premium/invoice", { plan: buy.dataset.plan });
        const done = (status) => {
          buy.disabled = false;
          if (status === "paid") { toast(T("prem_paid")); haptic("heavy"); setTimeout(async () => { await refreshSession(); VIEWS.premium(); }, 1500); }
        };
        if (tg && tg.openInvoice) tg.openInvoice(link, done); else { openTg(link); buy.disabled = false; }
      } catch (e) { toast(friendlyErr(e)); buy.disabled = false; }
    });
  };

  /* ───────────── admin dashboard ───────────── */
  const ADMIN_TABS = ["overview", "users", "msg", "content", "fb", "chats"];
  VIEWS.admin = function renderAdmin() {
    if (!S.session.is_admin) return setTab("chart");
    $("#view").innerHTML = `<div class="subnav">${ADMIN_TABS.map((t) => `<button data-a="${t}" aria-pressed="${S.adminTab === t}">${T("ad_" + t)}</button>`).join("")}</div><div id="admin">${skeleton(4)}</div>`;
    $("#view").querySelectorAll("[data-a]").forEach((b) => b.onclick = () => { S.adminTab = b.dataset.a; haptic(); VIEWS.admin(); });
    ({ overview: adOverview, users: adUsers, msg: adMsg, content: adContent, fb: adFeedback, chats: adChats })[S.adminTab]()
      .catch((e) => { renderErr($("#admin"), e, () => setTab("admin", "back")); });
  };

  const kpi = (n, label) => `<div class="kpi"><b class="num">${fmtNum(n)}</b><small>${label}</small></div>`;
  function listBars(rows, key, labelFn) {
    const max = Math.max(1, ...rows.map((r) => r.n));
    return rows.length ? `<div class="bars">${rows.map((r) => `<div class="bar"><span>${esc(labelFn ? labelFn(r[key]) : r[key])}</span><i style="--v:${(r.n / max) * 100}%"></i><b class="num">${r.n}</b></div>`).join("")}</div>`
      : `<p class="muted small">${T("no_items")}</p>`;
  }
  function seriesChart(series) {
    const W = 320, H = 122, max = Math.max(1, ...series.map((d) => d.users)), bw = W / series.length;
    const rects = series.map((d, i) => { const h = (d.users / max) * (H - 38);
      return `<rect x="${i * bw + 3}" y="${H - 18 - h}" width="${bw - 6}" height="${Math.max(h, 1.5)}" rx="3"><title>${d.day}: ${d.users}</title></rect>
        ${d.users ? `<text x="${i * bw + bw / 2}" y="${H - 22 - h}" text-anchor="middle" class="v">${d.users}</text>` : ""}`; }).join("");
    const labels = [0, series.length - 1].map((i) => `<text x="${i * bw + bw / 2}" y="${H - 3}" text-anchor="middle">${series[i].day.slice(5)}</text>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" class="spark" role="img" aria-label="${T("k_newusers")}">${rects}<g class="axis">${labels}</g></svg>`;
  }

  function adFlagsCard(f) {
    const who = (r) => `${esc(r.first_name || "")}${r.username ? " @" + esc(r.username) : ""} <span class="muted num">${r.user_id}</span>`;
    const flags = f.flags.length ? `<ul class="flags">${f.flags.map((r) => `<li>${who(r)}<br><small class="muted">${esc(r.reason)} · ${esc(r.detail || "")}${r.active ? ` · ${T("ad_until")} ${esc(r.paused_until.slice(0, 16).replace("T", " "))}` : ""}</small>
      ${r.active ? `<button class="btn small ghost" data-unpause="${r.user_id}">${T("ad_unpause")}</button>` : ""}</li>`).join("")}</ul>` : `<p class="muted small">${T("no_items")}</p>`;
    const fast = f.fast.length ? `<h4>${T("k_adfast")}</h4><ul class="flags">${f.fast.map((r) => `<li>${who(r)} <small class="muted num">${r.n} · ${r.avg_secs}s</small></li>`).join("")}</ul>` : "";
    return `<section class="card" id="adflags"><h3>${T("k_adflags")}</h3>${flags}${fast}</section>`;
  }

  async function adOverview() {
    const [o, f] = await Promise.all([api("/api/admin/overview"), api("/api/admin/ad_flags").catch(() => ({ flags: [], fast: [] }))]);
    const adRows = {}; o.ads.forEach((r) => { (adRows[r.provider] = adRows[r.provider] || {})[r.status] = r.n; });
    const sts = ["completed", "nofill", "skipped"];
    const adTable = Object.keys(adRows).length ? `<table class="tbl"><thead><tr><th></th>${sts.map((s) => `<th>${T("st")[s]}</th>`).join("")}</tr></thead><tbody>
      ${Object.entries(adRows).map(([p, v]) => `<tr><td>${esc(p === "none" ? "—" : p)}</td>${sts.map((s) => `<td class="num">${v[s] || 0}</td>`).join("")}</tr>`).join("")}</tbody></table>`
      : `<p class="muted small">${T("no_items")}</p>`;
    $("#admin").innerHTML = `<div class="kpis">${kpi(o.users, T("k_users"))}${kpi(o.new_today, T("k_new"))}${kpi(o.active7, T("k_active"))}
      ${kpi(o.daily_subs, T("k_daily"))}${kpi(o.chats, T("k_chats"))}${kpi(o.charts, T("k_charts"))}${kpi(o.synastry, T("k_syn"))}
      ${kpi(o.premium, T("k_prem"))}${kpi(o.stars, "⭐ " + T("k_stars"))}${kpi(o.blocked, T("k_blocked"))}
      ${kpi(o.founders, "🌟 " + T("k_founders"))}${kpi(o.invited, T("k_inv"))}${kpi(o.invited_active, T("k_inv_act"))}${kpi(o.reports, T("k_reports"))}${kpi(o.syn_reports, T("k_syn_reports"))}</div>
      <section class="card"><h3>${T("k_newusers")} · ${T("k_series")}</h3>${seriesChart(o.series)}</section>
      <section class="card"><h3>${T("k_ads")}</h3><p class="muted small">${T("k_req")}: <span class="num">${o.ads_requested}</span></p>${adTable}</section>
      ${adFlagsCard(f)}
      <section class="card"><h3>${T("k_geo")}</h3><p class="muted small">${T("geo_note")}</p>${listBars(o.countries, "country", countryName)}</section>
      <section class="card two"><div><h3>${T("k_lang")}</h3>${listBars(o.langs, "lang")}</div><div><h3>${T("k_src")}</h3>${listBars(o.sources, "src")}</div></section>
      <section class="card"><h3>${T("k_tz")}</h3>${listBars(o.timezones, "tz")}</section>`;
    document.querySelectorAll("#adflags [data-unpause]").forEach((b) => { b.onclick = async () => {
      b.disabled = true;
      try { await post("/api/admin/ad_flags/clear", { user_id: +b.dataset.unpause }); b.remove(); }
      catch (e) { toast(friendlyErr(e)); b.disabled = false; }
    }; });
  }

  async function adUsers(q = "") {
    const rows = await api(`/api/admin/users?q=${encodeURIComponent(q)}`);
    const a = $("#admin"); if (!a) return;
    a.innerHTML = `<input id="uq" placeholder="${T("search_user")}" value="${esc(q)}">
      <div class="list mt8">${rows.map((u) => `<div class="card user" data-uid="${u.id}">
        <div class="row between"><div><b>${esc(u.first_name || "—")}</b> ${u.username ? `<span class="muted" dir="ltr">@${esc(u.username)}</span>` : ""}
          <div class="muted small num">${u.id} · ${u.lang} · ${u.last_seen.slice(0, 10)}${u.blocked ? " · ⛔" : ""}</div></div>
          ${u.premium_until ? `<span class="pill gold">✨ ${T("premium_until")} <span class="num">${u.premium_until.slice(0, 10)}</span></span>` : ""}</div>
        <div class="row"><select data-days class="w-auto"><option value="30">30 ${T("days")}</option><option value="90">90 ${T("days")}</option><option value="180">180 ${T("days")}</option><option value="365">365 ${T("days")}</option></select>
          <button class="btn small" data-grant>${T("upgrade")}</button>
          ${u.premium_until ? `<button class="btn small ghost" data-revoke>${T("revoke")}</button>` : ""}
          <button class="btn small ghost" data-msg>${T("message_user")}</button></div>
        <input data-note placeholder="${T("note")}" class="mt8"></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
    let t; $("#uq").oninput = (e) => { clearTimeout(t); t = setTimeout(() => adUsers(e.target.value).then(() => { const i = $("#uq"); if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); } }), 350); };
    a.querySelectorAll("[data-uid]").forEach((card) => {
      const uid = +card.dataset.uid;
      card.querySelector("[data-grant]").onclick = async () => {
        try { await post("/api/admin/grant", { user_id: uid, days: +card.querySelector("[data-days]").value, note: card.querySelector("[data-note]").value }); toast(T("granted")); adUsers($("#uq").value); }
        catch (e) { toast(friendlyErr(e)); }
      };
      const rv = card.querySelector("[data-revoke]");
      if (rv) rv.onclick = async () => { await post("/api/admin/revoke", { user_id: uid }); toast(T("revoked")); adUsers($("#uq").value); };
      card.querySelector("[data-msg]").onclick = () => { S.adminTab = "msg"; S.msgTo = uid; VIEWS.admin(); };
    });
  }

  async function adMsg() {
    const segs = T("segs");
    $("#admin").innerHTML = `<div class="card form"><label for="mt">${T("msg_to")}</label>
      <select id="mt"><option value="user" ${S.msgTo ? "selected" : ""}>${T("msg_one")}</option>${Object.entries(segs).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
      <input id="mu" class="mt8" inputmode="numeric" dir="ltr" placeholder="user id" value="${S.msgTo || ""}">
      <label for="mx">${T("msg_text")}</label><textarea id="mx" maxlength="4000"></textarea>
      <button class="btn block" id="ms">${T("msg_send")}</button></div>`;
    const mt = $("#mt"), mu = $("#mu"); mu.hidden = mt.value !== "user";
    mt.onchange = () => { mu.hidden = mt.value !== "user"; };
    const ms = $("#ms");
    ms.onclick = async () => {
      const text = $("#mx").value.trim(); if (!text) return;
      const body = mt.value === "user" ? { text, user_id: +mu.value } : { text, segment: mt.value };
      if (mt.value !== "user" && ms.dataset.armed !== "1") {
        ms.dataset.armed = "1"; ms.textContent = T("confirm_send").replace("{n}", segs[mt.value]);
        setTimeout(() => { ms.dataset.armed = ""; ms.textContent = T("msg_send"); }, 4000); return;
      }
      ms.dataset.armed = ""; ms.disabled = true;
      try { const r = await post("/api/admin/message", body); toast(T("msg_queued").replace("{n}", r.queued)); $("#mx").value = ""; S.msgTo = null; }
      catch (e) { toast(friendlyErr(e)); }
      ms.disabled = false; ms.textContent = T("msg_send");
    };
  }

  async function adContent() {
    const c = await api("/api/admin/content");
    const ip = await api("/api/admin/interp").catch(() => ({ entries: 0 }));
    const rs = await api("/api/admin/resellers").catch(() => ({ items: [], default: [] }));
    $("#admin").innerHTML = `<section class="card form"><h3>${T("interp_h")}</h3>
      <p class="${ip.entries ? "" : "warn"}"><b class="num">${ip.entries}</b> ${T("interp_n")}${ip.version ? ` · <span class="num">v${esc(ip.version)}</span>` : ""}</p>
      <p class="${ip.compat && ip.compat.entries ? "" : "warn"}">${T("compat_db")}: <b class="num">${(ip.compat || {}).entries || 0}</b> ${T("interp_n")}${ip.compat && ip.compat.version ? ` · <span class="num">v${esc(ip.compat.version)}</span>` : ""}</p>
      <p class="${ip.acg && ip.acg.entries ? "" : "warn"}">${T("acg_db")}: <b class="num">${(ip.acg || {}).entries || 0}</b> ${T("interp_n")}${ip.acg && ip.acg.version ? ` · <span class="num">v${esc(ip.acg.version)}</span>` : ""}</p>
      <label class="switch mt8"><input type="checkbox" id="acgon" ${ip.acg_on ? "checked" : ""}> ${T("acg_on")}</label>
      <p class="${ip.timing && ip.timing.entries ? "" : "warn"}">${T("timing_db")}: <b class="num">${(ip.timing || {}).entries || 0}</b> ${T("interp_n")}${ip.timing && ip.timing.version ? ` · <span class="num">v${esc(ip.timing.version)}</span>` : ""}</p>
      <label class="switch mt8"><input type="checkbox" id="trson" ${ip.transits_on ? "checked" : ""}> ${T("transits_on")}</label>
      <button class="btn ghost mt8" id="trtest" ${ip.timing && ip.timing.entries ? "" : "disabled"}>${T("transits_test")}</button>
      <label for="ipf">${T("interp_up")}</label><input id="ipf" type="file" accept=".sqlite,.db,.json,.gz">
      <button class="btn mt8" id="ipu">${T("save")}</button></section>
      <p class="warn ${c.has_today ? "ok" : ""}">${c.has_today ? "✅ " + T("today_ok") : "⚠️ " + T("today_missing")}</p>
      <div class="card form"><label for="du">${T("daily_url")}</label><input id="du" dir="ltr" value="${esc(c.daily_url)}">
      <label for="wu">${T("weekly_url")}</label><input id="wu" dir="ltr" value="${esc(c.weekly_url)}">
      <label for="due">${T("daily_url_en")}</label><input id="due" dir="ltr" value="${esc(c.daily_url_en || "")}">
      <label for="wue">${T("weekly_url_en")}</label><input id="wue" dir="ltr" value="${esc(c.weekly_url_en || "")}">
      <label for="pr">${T("price")}</label><input id="pr" type="number" min="1" max="10000" value="${c.premium_stars}">
      <label for="spr">${T("syn_price")}</label><input id="spr" type="number" min="1" max="10000" value="${c.syn_report_stars}">
      <div class="row mt8"><button class="btn" id="cs">${T("save")}</button><button class="btn ghost" id="cf2">${T("fetch_now")}</button></div></div>
      <section class="card form"><h3>${T("rs_h")}</h3><p class="muted small">${T("rs_sub")}</p>
      <textarea id="rsj" dir="ltr" rows="10" spellcheck="false">${esc(JSON.stringify(rs.items, null, 1))}</textarea>
      <div class="row mt8"><button class="btn" id="rss">${T("save")}</button><button class="btn ghost" id="rsd">${T("rs_reset")}</button></div></section>
      <section class="card"><h3>${T("bk_h")}</h3><p class="muted small">${T("bk_sub")}</p><button class="btn ghost" id="bkn">${T("bk_now")}</button></section>
      <section class="card"><h3>${T("fetched_days")}</h3>${c.days.length ? `<ul class="plain">${c.days.map((d) => `<li class="num">${d.day} <small class="muted">· ${d.fetched_at.slice(0, 16).replace("T", " ")}</small></li>`).join("")}</ul>` : `<p class="muted small">${T("no_items")}</p>`}</section>`;
    $("#cs").onclick = async () => {
      try { await post("/api/admin/settings", { daily_url: $("#du").value, weekly_url: $("#wu").value, daily_url_en: $("#due").value, weekly_url_en: $("#wue").value, premium_stars: +$("#pr").value, syn_report_stars: +$("#spr").value }); toast(T("saved")); }
      catch (e) { toast(friendlyErr(e)); }
    };
    $("#ipu").onclick = async () => {
      const f = $("#ipf").files[0]; if (!f) return;
      const b = $("#ipu"); b.disabled = true; b.innerHTML = `<span class="spinner"></span>`;
      const fd = new FormData(); fd.append("file", f, f.name);
      const headers = {}; if (DEV) headers.Authorization = "dev " + DEV; else if (tg && tg.initData) headers.Authorization = "tma " + tg.initData;
      try {
        const r = await fetch("/api/admin/interp/upload", { method: "POST", body: fd, headers });
        const d = await r.json(); if (!r.ok) throw new Error(d.detail || r.status);
        toast(T("interp_ok").replace("{n}", d.imported) + (d.kind === "compat" ? " · " + T("compat_db") : d.kind === "acg" ? " · " + T("acg_db") : d.kind === "timing" ? " · " + T("timing_db") : "")); adContent();
      } catch (e) { toast(friendlyErr(e)); b.disabled = false; b.textContent = T("save"); }
    };
    $("#acgon").onchange = async (e) => {
      const on = e.target.checked;
      try { await post("/api/admin/places/public", { on }); toast(T("saved")); }
      catch (err) { e.target.checked = !on; toast(friendlyErr(err)); }
    };
    $("#trson").onchange = async (e) => {
      const on = e.target.checked;
      try { await post("/api/admin/transits/public", { on }); toast(T("saved")); }
      catch (err) { e.target.checked = !on; toast(friendlyErr(err)); }
    };
    $("#trtest").onclick = async () => {
      const b = $("#trtest"); b.disabled = true; b.innerHTML = `<span class="spinner"></span>`;
      try { const r = await post("/api/admin/transits/test"); toast(T("transits_sent").replace("{n}", r.items)); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false; b.textContent = T("transits_test");
    };
    $("#rss").onclick = async () => {
      try { const r = await post("/api/admin/resellers", { items: JSON.parse($("#rsj").value) }); $("#rsj").value = JSON.stringify(r.items, null, 1); toast(T("saved")); }
      catch (e) { toast(friendlyErr(e)); }
    };
    $("#rsd").onclick = () => { $("#rsj").value = JSON.stringify(rs.default, null, 1); };
    $("#bkn").onclick = async () => {
      const b = $("#bkn"); b.disabled = true;
      try { const r = await api("/api/admin/backup", { method: "POST", body: "{}", timeout: 180000 }); toast(T("bk_ok").replace("{n}", r.counts.users)); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    };
    $("#cf2").onclick = async () => { const r = await post("/api/admin/fetch"); toast(`daily: ${r.daily} · weekly: ${r.weekly}`); adContent(); };
  }

  async function adFeedback() {
    const rows = await api("/api/admin/feedback");
    $("#admin").innerHTML = `<div class="list">${rows.map((f) => `<div class="card"><div class="row between"><b>${esc(f.first_name || "—")} ${f.username ? `<span class="muted" dir="ltr">@${esc(f.username)}</span>` : ""}</b>
      <small class="muted num">${f.created_at.slice(0, 16).replace("T", " ")}</small></div><p class="pre">${esc(f.text)}</p>
      <button class="btn small ghost" data-reply="${f.user_id}">${T("reply")}</button></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
    $("#admin").querySelectorAll("[data-reply]").forEach((b) => b.onclick = () => { S.adminTab = "msg"; S.msgTo = +b.dataset.reply; VIEWS.admin(); });
  }

  async function adChats() {
    const rows = await api("/api/admin/chats");
    $("#admin").innerHTML = `<div class="list">${rows.map((c) => `<div class="card"><div class="row between"><b>${esc(c.title || c.chat_id)}</b>
      <span class="pill ${c.active ? "" : "off"}">${c.kind} · ${c.active ? "✓" : "✕"}</span></div>
      <p class="muted small num">${c.send_time} ${esc(c.tz)} · ${c.lang} · ${c.last_sent || "—"} · ${esc(c.owner || "")} ${c.owner_username ? "@" + esc(c.owner_username) : ""}</p></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
  }

  async function refreshSession() { S.session = await api("/api/session", { method: "POST" }); }

  /* ───────────── boot ───────────── */
  async function boot() {
    if (tg) {
      tg.ready(); tg.expand();
      S.theme = tg.colorScheme === "light" ? "light" : "dark";
      try { const c = S.theme === "light" ? "#eef1ec" : "#141a33"; tg.setHeaderColor(c); tg.setBackgroundColor(c); } catch (e) {}
    }
    if (qs.get("theme") === "light") S.theme = "light";
    document.documentElement.classList.toggle("light", S.theme === "light");
    const code = (tg && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || navigator.language || "ar";
    S.lang = code.startsWith("ar") ? "ar" : "en";
    applyLang();
    document.querySelectorAll(".tabs button").forEach((b) => b.onclick = () => { haptic(); setTab(b.dataset.tab, "root"); });
    $("#prem-btn").onclick = () => { haptic(); setTab("premium"); };
    if (!DEV && !(tg && tg.initData)) { $("#view").innerHTML = `<p class="warn">${T("open_in_tg")}</p>`; return; }
    $("#view").innerHTML = skeleton(5);
    try {
      await refreshSession(); S._prem = isPrem();
      S.lang = S.session.user.lang || S.lang; applyLang();
      if (S.session.is_admin) { $("#tab-admin").hidden = false; document.querySelector(".tabs").classList.add("six"); }
      api("/api/vargas").then((v) => { S.vargas = v; }).catch(() => {});
      // Telegram puts tgWebAppData in the hash; only plain words are our own tab links (#daily, #channels…)
      let h = location.hash.replace("#", "");
      const mt = /^match=([A-Za-z0-9]{6,32})/.exec(h) || /^m([A-Za-z0-9]{6,32})$/.exec((tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || "");
      if (mt) { S.matchToken = mt[1]; h = "match"; }
      const start = (/^[a-z]+$/.test(h) && h) || (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || "chart";
      const main = S.session.profiles[0];
      if (main && start === "chart") { S.style = main.indian_style; setTab("chart", "root"); await loadProfile(main.id); }
      else setTab(VIEWS[start] ? start : "chart", "root");
    } catch (e) {
      renderErr($("#view"), e, () => { $("#view").innerHTML = skeleton(5); boot(); });
    }
  }
  boot();
})();
