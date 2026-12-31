"""User guide text in English. The other languages follow this one section by section (tests check it)."""

EN = {
    "brand": "The Alchemist",
    "kicker": "User guide",
    "tagline": "Your chart, your matches and your day, explained step by step for complete beginners.",
    "contents": "Contents",
    "premium": "Premium",
    "tip": "Good to know",
    "page": "page",
    "sections": [
        {
            "title": "Before you start",
            "lead": "The Alchemist is an astrology helper that lives inside Telegram. You don't need to know anything "
                    "about astrology or technology to use it: this guide takes you through every button.",
            "bullets": [
                "<b>What it does:</b> it draws your birth chart (a map of the sky at the moment you were born), "
                "explains it in plain words, compares you with other people, and sends you a horoscope every day.",
                "<b>What you need:</b> the Telegram app on your phone or computer, and the person's birth date, "
                "birth time and the city they were born in.",
                "<b>Where to find the birth time:</b> it's usually written on the birth certificate. You can also ask "
                "your parents or relatives. The closer to the exact minute, the more accurate the chart.",
                "<b>What it costs:</b> most things are free. Some advanced features need the Premium subscription, "
                "which you pay for with Telegram Stars (see the Premium section).",
            ],
            "notes": [
                "Your data stays private. The bot only keeps what it needs to draw your charts, and you can erase "
                "everything at any time (see the last sections).",
            ],
        },
        {
            "title": "Open the app",
            "lead": "Everything happens in a small app that opens inside Telegram. There is nothing to download or install.",
            "shots": ["chart_top"],
            "steps": [
                "Open Telegram and tap the search field at the top (the magnifying glass).",
                "Type {bot} and tap the bot with that exact name in the results.",
                "Tap <b>Start</b> at the bottom of the screen. The bot replies with a welcome message.",
                "Under the welcome message, tap <b>🌙 My sign today</b>. If Telegram asks for permission, tap <b>Open</b> or <b>Allow</b>.",
                "The app opens on top of the chat. To close it, swipe it down or tap <b>Close</b> at the top.",
                "Next time, tap the <b>🔭 الخيميائي</b> button next to the message box, or type <b>/app</b> and send it.",
            ],
            "bullets": [
                "<b>Today:</b> your sign, energy and forecasts.",
                "<b>My chart:</b> yours, family's and friends'.",
                "<b>Match:</b> compare two charts.",
                "<b>Readings:</b> book a personal reading.",
                "<b>More:</b> Premium, channels, language, settings.",
            ],
            "notes": [
                "The five tabs are at the bottom of the app. Tap one to switch. The Premium page is the first line "
                "in <b>More</b>.",
                "The app picks your Telegram language by itself. To change it, open <b>More</b> or send <b>/language</b> to the bot.",
            ],
        },
        {
            "title": "Astrology in two minutes",
            "lead": "You can use the app without learning any of this. These are the words you'll see most often.",
            "terms": [
                ("Birth chart", "A circle that shows where the Sun, the Moon and the planets were at the moment and place "
                                "of your birth. Everything else in the app starts from it."),
                ("Zodiac sign", "The sky is divided into 12 signs, from Aries to Pisces. “Your sign” usually means the sign "
                                "the Sun was in when you were born."),
                ("Planets", "Each planet stands for a part of life: the Moon for feelings, Venus for love, Mars for drive, "
                            "Mercury for thinking and talking, and so on."),
                ("Houses", "The chart is cut into 12 slices called houses. Each house is an area of life, such as money, "
                           "home, work or relationships."),
                ("Ascendant (Rising sign)", "The sign that was rising on the eastern horizon when you were born. It needs "
                                            "an exact birth time and describes how you come across to others."),
                ("Aspects", "The angles between planets. Some angles flow easily, others bring tension that pushes you to grow."),
                ("Western and Vedic", "Two schools of astrology. Western is the most common in Europe and America; Vedic "
                                      "comes from India. The app shows both."),
                ("Transits", "Where the planets are now, compared with your birth chart. They describe the mood of a week or a month."),
                ("Compatibility", "Comparing two charts to see where two people get along and where they clash."),
            ],
            "notes": [
                "The app explains every part of your chart in full sentences, so you never have to decode symbols yourself.",
            ],
        },
        {
            "title": "Cast your chart",
            "lead": "Your birth chart is the base for everything: your daily horoscope, your matches and your reports. "
                    "It takes about a minute.",
            "shots": ["new_chart"],
            "steps": [
                "Open the <b>My chart</b> tab and tap <b>+ New chart</b>.",
                "Type the name. It can be your first name or a nickname.",
                "Pick the birth date, then the birth time in 24-hour format (for example 14:30 for half past two in the afternoon).",
                "Choose the continent, then the country, then the city of birth. If the city isn't listed, pick the nearest big city.",
                "If it's your own chart, tick <b>This is my own chart</b>.",
                "Choose the Indian chart style (<b>North</b> or <b>South</b>; if unsure, keep the one already chosen) and tap <b>Calculate chart</b>.",
            ],
            "notes": [
                "<b>⭐ My chart</b> is the chart your daily horoscope, transits and personal forecasts follow. "
                "You can change it only twice every 30 days, so keep it for your own chart.",
                "Don't know the birth time? Tick <b>I don't know the birth time</b>. The chart is cast for noon, "
                "without the Ascendant and houses, and everything else still works.",
                "Made a mistake? Delete the chart at the bottom of its page and cast it again.",
            ],
        },
        {
            "title": "Read your chart",
            "lead": "At the top you see your three most important points: the Sun, the Moon and the Ascendant. "
                    "Scroll down to see the wheel and every detail.",
            "shots": ["chart_wheel", "vedic"],
            "bullets": [
                "<b>Sun, Moon, Ascendant:</b> your basic personality, your emotional side, and how others see you.",
                "<b>Western / Vedic:</b> switch between the two systems with one tap at the top.",
                "<b>The wheel:</b> the drawing of your chart. Each symbol is a planet, and the lines between them are aspects.",
                "<b>In Vedic:</b> the square Indian chart in North or South style, and divisional charts that zoom into one area "
                "of life. Navamsha D9 (marriage and inner strength) is free; D2 to D60 are Premium.",
                "<b>Below the wheel:</b> a table of planets, the aspects, elements and modalities, and <b>Full text</b>, "
                "which explains your whole chart in plain language.",
                "<b>Names at the top:</b> tap a name to switch between saved charts. The free plan keeps a few; Premium has no limit.",
            ],
            "notes": [
                "Start with <b>Full text</b>: it is the easiest way to understand your chart without any background.",
            ],
        },
        {
            "title": "Send, share, get your report",
            "lead": "The buttons at the end of a chart page take your chart out of the app.",
            "shots": ["chart_actions"],
            "bullets": [
                "<b>Send to chat:</b> the chart pictures and the full text arrive in your chat with the bot, so you can read them later.",
                "<b>📄 Astrological report PDF:</b> a long, printable reading (Western and Vedic) in the language you pick. "
                "It arrives in your chat with the bot in about a minute. Premium includes 10 a month, and anyone can "
                "buy a single report with Stars.",
                "<b>Share:</b> send the chart to a friend in Telegram.",
                "<b>Delete:</b> removes the chart from your list.",
            ],
            "notes": [
                "A PDF is a document file. Tap it in the chat to open it, and use your phone's share button to save or print it.",
                "<b>🎁 Invite a friend:</b> they get a free astrological report, and you get 3 Premium days for every friend "
                "who becomes active. Your personal link is in <b>/invite</b>.",
            ],
        },
        {
            "title": "Your places map",
            "premium": True,
            "lead": "Where in the world are you luckiest? The app draws the lines of your planets on the world map, "
                    "so you can see which places suit love, work or home.",
            "shots": ["places_map", "places_cities"],
            "steps": [
                "On your chart page, tap <b>🌍 Your places map</b>.",
                "Tap any line on the map to read what it means for you. The gold dot is where you were born.",
                "Scroll to <b>Your best cities</b>: cities ranked for overall luck, love, career and home. You can share any of them.",
                "In <b>Read any city</b>, choose a city to see how your chart would change if you lived there.",
            ],
            "notes": [
                "Premium, for “My chart” only, and the birth time must be known. You can open 15 new cities every 30 days; "
                "opening the same city again doesn't count.",
            ],
        },
        {
            "title": "Match",
            "lead": "Compare any two saved charts and see how two people fit together: a score in percent and each side "
                    "of the relationship.",
            "shots": ["match_pick", "match_wheel"],
            "steps": [
                "First cast both charts in the <b>My chart</b> tab (yours and the other person's).",
                "Open <b>Match</b> and pick the first person, then the second.",
                "Tap <b>Compare charts</b>.",
                "Read the summary and the score first, then scroll down for the details: attraction, feelings, communication, "
                "stability and more.",
            ],
            "bullets": [
                "The basic reading is free after a short ad.",
                "The detailed reading is Premium and ad-free: Western and Vedic (the Indian 36-point score), with a "
                "compatibility PDF.",
                "<b>💞 See your match with someone:</b> don't have their birth details? Send them an invite for friendship, "
                "romance or work, or post it in a group. When they accept and add their chart, you both get the result.",
            ],
            "notes": [
                "A low score doesn't mean a relationship can't work. It shows where two people need more patience with each other.",
            ],
        },
        {
            "title": "Today",
            "lead": "Your daily horoscope, today's sky, and forecasts for the week and the month.",
            "shots": ["today", "today_more"],
            "bullets": [
                "<b>Today's reading:</b> general mood, love, money, career and a piece of advice for your sign.",
                "<b>The three flasks:</b> your love, work and energy today out of 10, worked out from where the planets really are, the Moon most of all.",
                "<b>Share today's card:</b> a picture ready for a story, to send to a friend or to save.",
                "<b>Where the planets are today:</b> the sign every planet is in right now.",
                "<b>This week:</b> the best times this week to start something, sign a contract or travel, "
                "already shown in your own time.",
                "<b>This month:</b> your sign week by week. You can also send <b>/month</b> to the bot.",
                "<b>My weekly forecast</b> (Premium): a weekly forecast made from your own chart, not just your sign.",
                "<b>Today's sky:</b> the Moon's sign and phase, and which planets are retrograde (seem to move backwards).",
                "<b>Book a personal reading</b> with our astrologer from the <b>Readings</b> tab.",
            ],
            "notes": [
                "<b>Get your horoscope every day:</b> open <b>Daily horoscope message settings</b>, tick <b>Send me my horoscope "
                "every day</b>, choose your sign, the hour and your time zone, and tap <b>Save</b>. The bot then writes to you "
                "every day at that hour.",
            ],
        },
        {
            "title": "Channels",
            "lead": "Do you run a Telegram channel or group? The bot can post the horoscope for all 12 signs there every day, by itself and for free.",
            "shots": ["channels"],
            "steps": [
                "Open <b>More</b> → <b>Channels</b> and tap <b>Add to a channel</b> or <b>Add to a group</b>.",
                "Telegram shows your channels and groups. Pick one.",
                "For a channel, Telegram asks you to make the bot an admin. Keep <b>Post messages</b> switched on and confirm.",
                "Back in the tab, your channel now appears. Set the posting time, time zone and language, or pause posting whenever you like.",
            ],
            "notes": [
                "<b>💰 20% commission:</b> in Telegram, open the bot's profile → <b>Affiliate program</b>, join with your channel, "
                "and paste your link in the channel settings. You get 20% of the Stars spent by everyone who joins through "
                "your link, for 3 months.",
            ],
        },
        {
            "title": "Premium and payments",
            "premium": True,
            "lead": "Premium is a subscription that unlocks every advanced feature. You pay with Telegram Stars ⭐, "
                    "Telegram's own in-app currency. Prices are shown on the Premium page.",
            "shots": ["premium"],
            "bullets": [
                "Divisional charts D2 to D60.",
                "Detailed, ad-free compatibility with 30 compatibility PDFs a month.",
                "Unlimited saved charts.",
                "10 astrological PDF reports a month.",
                "The places map, best cities and relocated charts.",
                "A personal weekly forecast made from “My chart”.",
            ],
            "steps": [
                "Open <b>More</b> → <b>Alchemist Premium</b> and choose a plan.",
                "Telegram opens its own payment window with the price in Stars.",
                "If you don't have enough Stars, Telegram offers to buy them right there with your card or your phone's payment service.",
                "Confirm the payment. Premium turns on at once, and the bot sends you a confirmation.",
            ],
            "notes": [
                "<b>Plans:</b> monthly with automatic renewal (stop it any time in Telegram Settings → My Stars), 6 months, or a year. "
                "No Stars? <b>/pay</b> lists other ways through resellers. 6-month and yearly plans are refundable within 21 days "
                "through <b>/paysupport</b>.",
                "<b>For free:</b> every active friend you invite gives you 3 Premium days.",
            ],
        },
        {
            "title": "More and your settings",
            "lead": "Language, support, suggestions and your privacy, all in the <b>More</b> tab.",
            "shots": ["about"],
            "bullets": [
                "<b>Interface language:</b> العربية, English, Русский or Қазақша. Tap one and the whole app and bot switch.",
                "<b>Support the bot:</b> send a small gift in Stars to help the project grow. It's always optional. Or send <b>/donate</b>.",
                "<b>Suggest an improvement:</b> your idea goes straight to the developer. Or send <b>/suggest</b>.",
                "<b>Country you live in:</b> optional. Only the country is kept, never your city or location, and you can clear it.",
                "<b>Follow us on Instagram:</b> The Alchemist and our partner page.",
                "<b>Privacy:</b> what we keep and why, and <b>🗑 Delete my data</b> to erase everything. Or send <b>/deletemydata</b>.",
                "<b>📘 User guide:</b> sends you this file in your language.",
            ],
        },
        {
            "title": "Questions and quick fixes",
            "lead": "If something doesn't work as expected, the answer is probably here.",
            "faq": [
                ("The app doesn't open or shows an empty screen.",
                 "Update Telegram from your app store, then close the app and open it again from the <b>🔭 الخيميائي</b> button. "
                 "A weak internet connection can also slow it down."),
                ("The app says my session expired.",
                 "Close the app and open it again. This happens when it stays open in the background for a long time."),
                ("I typed the wrong birth details.",
                 "Delete the chart from the bottom of its page and cast it again with the right details."),
                ("My daily horoscope stopped coming.",
                 "Open <b>Today</b> → <b>Daily horoscope message settings</b> and check that <b>Send me my horoscope every day</b> "
                 "is ticked and the time zone is right. Also make sure you haven't blocked the bot."),
                ("I asked for a PDF report but nothing arrived.",
                 "Reports take about a minute. Look in your chat with the bot, not in the app. If it failed, the bot tells you, "
                 "and the report is not counted, so you can ask again."),
                ("How do I get a refund?",
                 "Send <b>/paysupport</b> to the bot and describe the problem. 6-month and yearly plans are refundable within 21 days."),
                ("How do I change the language?",
                 "Open <b>More</b> → <b>Interface language</b>, or send <b>/language</b> to the bot. Choosing Russian first asks "
                 "you to read and confirm a short notice."),
                ("How do I erase all my data?",
                 "Open <b>More</b> → <b>Delete my data</b>, or send <b>/deletemydata</b>. This can't be undone, "
                 "and active Premium ends without a refund."),
            ],
        },
    ],
    "commands_title": "Commands and shortcuts",
    "commands_lead": "A command is a short word starting with “/”. Type it in the bot chat and send it, or tap the menu button "
                     "next to the message box and pick it from the list.",
    "commands": [
        ("/start", "Start and welcome message"),
        ("/app", "Open the app"),
        ("/guide", "This user guide as a PDF"),
        ("/month", "Your sign's monthly forecast"),
        ("/invite", "Invite friends, earn Premium days"),
        ("/channel", "Horoscopes for your channel or group"),
        ("/language", "Change the language"),
        ("/donate", "Support the bot"),
        ("/suggest", "Suggest an improvement"),
        ("/pay", "Other ways to pay"),
        ("/paysupport", "Payment support and refunds"),
        ("/privacy", "Privacy policy"),
        ("/deletemydata", "Delete my data"),
        ("/about", "About and source code"),
    ],
    "inline_h": "In any chat",
    "inline": "Type {bot} followed by a space and your sign, “Moon in Leo” or “weekly picks”, then tap the result "
              "to send it to anyone without leaving the chat.",
    "disc": "Content is for reflection and entertainment, not a substitute for professional advice. "
            "Names and dates in the pictures are examples.",
    "follow": "Follow us",
}
