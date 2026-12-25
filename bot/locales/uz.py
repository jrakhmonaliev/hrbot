"""Uzbek (O'zbekcha) localization for Intellect Uz & Sirius HR Bot."""

TEXTS: dict[str, object] = {
    # Language & Welcome
    "choose_language": (
        "<b>INTELLECT_UZ &amp; SIRIUS EDUCATION</b>\n"
        "HR bo'limi · Rasmiy bot\n\n"
        "Assalomu alaykum! Davom etish uchun tilni tanlang.\n"
        "Здравствуйте! Выберите язык для продолжения."
    ),
    "welcome_and_intro": (
        "<b>INTELLECT_UZ &amp; SIRIUS EDUCATION</b>\n"
        "────────────────────\n\n"
        "<b>Kompaniya haqida</b>\n"
        "Biz Farg'ona va Qo'qon shaharlarida zamonaviy xususiy maktablar "
        "(<b>Sirius Edu City</b>, <b>Sirius Intellect School</b>) hamda "
        "yetakchi o'quv markazlarini (<b>Intellect_uz</b>) birlashtirgan ta'lim tarmog'imiz.\n\n"
        "Biz kuchli, mas'uliyatli va rivojlanishga intiluvchi mutaxassislar "
        "bilan birga sifatli ta'lim yaratamiz.\n\n"
        "Anketa to'ldirish taxminan <b>5–7 daqiqa</b> vaqt oladi.\n"
        "Quyidan o'zingizga mos filialni tanlang:"
    ),
    "welcome_modern_only": (
        "<b>INTELLECT_UZ &amp; SIRIUS EDUCATION</b>\n"
        "────────────────────\n\n"
        "<b>Kompaniya haqida</b>\n"
        "Biz Farg'ona va Qo'qon shaharlarida zamonaviy xususiy maktablar "
        "(<b>Sirius Edu City</b>, <b>Sirius Intellect School</b>) hamda "
        "yetakchi o'quv markazlarini (<b>Intellect_uz</b>) birlashtirgan ta'lim tarmog'imiz.\n\n"
        "Tezkor anketa orqali ariza topshirish atigi <b>3–5 daqiqa</b> oladi — "
        "javoblaringiz avtomatik saqlanadi.\n\n"
        "Boshlash uchun quyidagi tugmani bosing:"
    ),
    "branch_selected": (
        "<b>Tanlangan filial</b>\n"
        "{branch}\n"
        "────────────────────\n\n"
        "Sizga ketma-ket bir nechta savollar beriladi. "
        "Har bir savolga aniq va samimiy javob bering.\n"
        "Istalgan bosqichda <b>← Orqaga</b> tugmasi orqali oldingi savolga qaytishingiz mumkin."
    ),
    "btn_open_miniapp": "Tezkor anketani ochish (Mini App)",
    "btn_start_survey": "Anketani boshlash",
    "btn_change_branch": "Filialni o'zgartirish",
    "btn_change_lang": "Tilni o'zgartirish",
    "btn_back": "← Orqaga",
    "btn_cancel": "Bekor qilish",
    "btn_other": "Boshqa (o'zim yozaman)",
    "btn_share_phone": "Telefon raqamni yuborish",
    "btn_confirm_submit": "Tasdiqlash va yuborish",
    "btn_restart": "Qaytadan to'ldirish",
    "cancelled": (
        "Anketa bekor qilindi.\n"
        "Qaytadan ariza topshirish uchun /start buyrug'ini bosing."
    ),
    "write_custom_answer": "Iltimos, javobingizni matn shaklida yozib yuboring:",

    # Progress header
    "progress_header": "Savol <b>{current}/{total}</b>   <code>{bar}</code>\n\n",

    # Questions (22 steps)
    "q_position": "<b>{branch}</b> da qaysi lavozimda ishlamoqchisiz?",
    "q_why_branch": "Nima uchun aynan <b>{branch}</b> da ishlashni xohlaysiz?",
    "q_full_name": "Ism-familiyangizni to'liq yozing:\n<i>Masalan: Aliyev Vali Karimovich</i>",
    "q_phone": "Telefon raqamingizni yuboring:\n<i>Pastdagi tugmani bosing yoki +998901234567 formatida yozing</i>",
    "q_address": "Doimiy yashash manzilingizni yozing (propiska):",
    "q_birth_date": "Tug'ilgan kuningizni <b>01.01.2000</b> formatda yozing:",
    "q_experience": "Oldin qaysi korxonalarda va qaysi lavozimda ishlagansiz?\n<i>Agar tajribangiz bo'lmasa, pastdagi tugmani bosing:</i>",
    "q_marital_status": "Oila qurganmisiz?",
    "q_family_voice": (
        "Ovozli xabarda oilangiz haqida <b>1 daqiqa ichida</b> gapirib yuboring.\n"
        "<i>Telegramdagi mikrofon tugmasini bosib ovozli xabar (voice) yozing.</i>"
    ),
    "q_russian_level": "Rus tilini qay darajada bilasiz?",
    "q_english_level": "Ingliz tilini qay darajada bilasiz?",
    "q_reference_consent": "Oxirgi ish joyingizdan siz haqingizda surishtirishimizga rozimisiz?",
    "q_reference_contact": (
        "Oxirgi ish joyingizdan kim sizga tavsiya xati bera oladi?\n"
        "<i>Ism-familiyasi, ishlash joyi, lavozimi va telefon raqamini yozing:</i>"
    ),
    "q_work_duration": "<b>{branch}</b> da qancha muddat ishlamoqchisiz?",
    "q_overtime": "<b>{branch}</b> da ishdan keyin ham qolib ishlash kerak bo'lib qolsa ishlaysizmi?",
    "q_health": "Sog'ligingizda muammo yo'qmi?",
    "q_why_late": "Sizningcha, nima uchun ayrim odamlar ishga kech kelishadi?",
    "q_why_steal": "Sizningcha, nima uchun ayrim insonlar o'g'rilik qilishadi?",
    "q_good_vs_bad_workers": "Nima uchun ayrim ishchilar yaxshi ishlashadi, ayrimlari yomon? Bunga sabab nima?",
    "q_prev_salary": "Oldingi ishxonangizda qancha maoshga ishlagansiz?",
    "q_expected_salary": "<b>{branch}</b> da qancha maoshga ishlamoqchisiz?",
    "q_courses": "Qanday kurslarda o'qigansiz?\n<i>Sertifikat yoki tugatgan kurslaringizni yozing:</i>",

    # Quick-reply option lists (clean, no emojis)
    "positions_school": [
        "O'qituvchi (Ustoz)",
        "Tarbiyachi / Asistent",
        "Administrator / Menejer",
        "Psixolog",
        "HR / Ofis xodimi",
        "IT / Texnik mutaxassis",
    ],
    "positions_center": [
        "Ingliz tili / IELTS o'qituvchisi",
        "Matematika / Aniq fanlar o'qituvchisi",
        "IT / Dasturlash o'qituvchisi",
        "Boshqa fan o'qituvchisi",
        "Administrator / Qabulxona",
        "Sotuv menejeri / Call-center",
        "SMM / Marketing",
    ],
    "opts_no_experience": ["Ish tajribam yo'q"],
    "opts_marital": [
        "Turmush qurganman",
        "Turmush qurmaganman",
    ],
    "opts_russian": [
        "Bilmayman",
        "Boshlang'ich (A1–A2)",
        "O'rtacha (B1–B2)",
        "Erkin (C1–C2 / Ona tili)",
    ],
    "opts_english": [
        "Bilmayman",
        "Boshlang'ich (A1–A2)",
        "O'rtacha (B1–B2)",
        "Yuqori (C1–C2 / IELTS 7.0+)",
    ],
    "opts_reference_consent": [
        "Ha, roziman",
        "Yo'q, rozi emasman",
        "Oldin ishlamaganman",
    ],
    "opts_no_reference": ["Yo'q / Tavsiya beruvchi yo'q"],
    "opts_work_duration": [
        "6 oygacha",
        "1 yil",
        "2–3 yil",
        "Uzoq muddat (3+ yil)",
    ],
    "opts_overtime": [
        "Ha, ishlayman",
        "Ba'zan, zarurat bo'lsa",
        "Yo'q",
    ],
    "opts_health": [
        "Yo'q, sog'ligim yaxshi",
    ],
    "opts_no_prev_salary": ["Oldin ishlamaganman"],
    "opts_no_courses": ["Kurslarda o'qimaganman"],

    # Validation errors
    "err_text_required": "Iltimos, javobni matn shaklida yuboring.",
    "err_too_short": "Javob juda qisqa. Iltimos, biroz batafsilroq yozing.",
    "err_phone": "Telefon raqami noto'g'ri formatda. Masalan: <code>+998901234567</code> yoki pastdagi tugmani bosing.",
    "err_birth_date": "Sana noto'g'ri formatda. Iltimos, <b>KK.OO.YYYY</b> formatida yozing (masalan: <code>01.01.2000</code>).",
    "err_voice_required": "Iltimos, matn emas, aynan <b>ovozli xabar (voice)</b> yuboring.",
    "err_voice_too_long": "Ovozli xabar 1 daqiqadan oshmasligi kerak (sizniki {duration} soniya). Iltimos, qisqaroq qilib qayta yuboring.",
    "err_voice_too_short": "Ovozli xabar juda qisqa. Iltimos, oilangiz haqida kamida bir necha soniya gapirib yuboring.",

    # Review & Submission
    "review_title": "<b>Anketangizni tekshiring</b>\n────────────────────",
    "review_footer": "\nHammasi to'g'rimi? Tasdiqlash uchun <b>Tasdiqlash va yuborish</b> tugmasini bosing.",
    "submitted_success": (
        "<b>Arizangiz muvaffaqiyatli qabul qilindi</b>\n"
        "────────────────────\n\n"
        "<b>Ariza raqami:</b> #{app_id}\n"
        "<b>Filial:</b> {branch}\n"
        "<b>Lavozim:</b> {position}\n\n"
        "HR bo'limimiz anketangizni ko'rib chiqib, tez orada siz bilan bog'lanadi. "
        "Qiziqish bildirganingiz uchun rahmat."
    ),

    # Status labels & Applicant notifications
    "status_new": "Yangi",
    "status_reviewed": "Ko'rib chiqildi",
    "status_interview": "Suhbatga chaqirildi",
    "status_reserve": "Zaxira",
    "status_hired": "Qabul qilindi",
    "status_rejected": "Rad etildi",

    "mode_modern": "Modern (Mini App)",
    "mode_traditional": "An'anaviy (Chat)",
    "mode_both": "Ikkalasi (Nomzod tanlaydi)",

    "notify_interview": (
        "<b>Suhbatga taklif</b>\n"
        "────────────────────\n\n"
        "<b>{branch}</b> filialiga topshirgan arizangiz (#{app_id}) ma'qullandi. "
        "HR menejerimiz tez orada suhbat vaqtini kelishish uchun siz bilan bog'lanadi."
    ),
    "notify_hired": (
        "<b>Jamoamizga xush kelibsiz</b>\n"
        "────────────────────\n\n"
        "<b>{branch}</b> filialiga topshirgan arizangiz (#{app_id}) bo'yicha "
        "siz ishga qabul qilindingiz. Tez orada HR bo'limimiz keyingi qadamlar haqida xabar beradi."
    ),
    "notify_rejected": (
        "Hurmatli nomzod,\n\n"
        "<b>{branch}</b> filialiga topshirgan arizangiz (#{app_id}) uchun rahmat. "
        "Afsuski, hozirgi bosqichda boshqa nomzodni tanlashga qaror qildik. "
        "Kelgusidagi faoliyatingizga omad tilaymiz."
    ),

    # Admin Panel
    "admin_denied": "Bu bo'lim faqat HR administratorlari uchun.",
    "admin_menu": (
        "<b>HR ADMIN PANELI</b>\n"
        "Intellect_uz &amp; Sirius Education\n"
        "────────────────────\n\n"
        "Jami arizalar: <b>{total}</b>\n"
        "Yangi: <b>{new_count}</b>  ·  Suhbat: <b>{interview_count}</b>  ·  Qabul: <b>{hired_count}</b>\n\n"
        "Kerakli bo'limni tanlang:"
    ),
}
