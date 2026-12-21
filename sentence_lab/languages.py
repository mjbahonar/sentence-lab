"""The languages the app can practise, and the two languages of each database.

A database has a practice language ("target") and a translation language ("" = none), kept in its
`meta` table (`lang_target`, `lang_trans`). A database without them is from the time when the app was
only for Norwegian: Norwegian with English. The columns of `sentences` keep their first names:
`norwegian` holds the practice language and `english` the translation, whatever the languages are.
"""
from .errors import ApiError

DEFAULT = ("no", "en")
RTL = {"ar", "ckb", "fa", "he", "ps", "ur"}
NO_SPACES = {"zh-CN", "zh-TW", "yue", "ja", "th", "km", "lo", "my"}     # written without spaces between words

# code, English name, own name, does Google Translate speak it, Edge voices ("locale-Name:f|m", without the
# ending "Neural"; the first one is the default). Voices were read from edge-tts in December 2026.
LANGUAGES = [
    ("af", "Afrikaans", "Afrikaans", True, "af-ZA-Adri:f af-ZA-Willem:m"),
    ("sq", "Albanian", "Shqip", True, "sq-AL-Anila:f sq-AL-Ilir:m"),
    ("am", "Amharic", "አማርኛ", True, "am-ET-Ameha:m am-ET-Mekdes:f"),
    ("ar", "Arabic", "العربية", True,
     "ar-SA-Zariyah:f ar-SA-Hamed:m ar-EG-Salma:f ar-EG-Shakir:m ar-AE-Fatima:f ar-AE-Hamdan:m ar-BH-Ali:m "
     "ar-BH-Laila:f ar-DZ-Amina:f ar-DZ-Ismael:m ar-IQ-Bassel:m ar-IQ-Rana:f ar-JO-Sana:f ar-JO-Taim:m "
     "ar-KW-Fahed:m ar-KW-Noura:f ar-LB-Layla:f ar-LB-Rami:m ar-LY-Iman:f ar-LY-Omar:m ar-MA-Jamal:m "
     "ar-MA-Mouna:f ar-OM-Abdullah:m ar-OM-Aysha:f ar-QA-Amal:f ar-QA-Moaz:m ar-SY-Amany:f ar-SY-Laith:m "
     "ar-TN-Hedi:m ar-TN-Reem:f ar-YE-Maryam:f ar-YE-Saleh:m"),
    ("hy", "Armenian", "Հայերեն", False, ""),
    ("az", "Azerbaijani", "Azərbaycanca", False, "az-AZ-Babek:m az-AZ-Banu:f"),
    ("eu", "Basque", "Euskara", True, ""),
    ("be", "Belarusian", "Беларуская", False, ""),
    ("bn", "Bengali", "বাংলা", True, "bn-BD-Nabanita:f bn-BD-Pradeep:m bn-IN-Bashkar:m bn-IN-Tanishaa:f"),
    ("bs", "Bosnian", "Bosanski", True, "bs-BA-Goran:m bs-BA-Vesna:f"),
    ("bg", "Bulgarian", "Български", True, "bg-BG-Borislav:m bg-BG-Kalina:f"),
    ("my", "Burmese", "မြန်မာ", True, "my-MM-Nilar:f my-MM-Thiha:m"),
    ("yue", "Cantonese", "粵語", True, "zh-HK-HiuGaai:f zh-HK-HiuMaan:f zh-HK-WanLung:m"),
    ("ca", "Catalan", "Català", True, "ca-ES-Enric:m ca-ES-Joana:f"),
    ("zh-CN", "Chinese (Simplified)", "简体中文", True,
     "zh-CN-Xiaoxiao:f zh-CN-Xiaoyi:f zh-CN-Yunjian:m zh-CN-Yunxi:m zh-CN-Yunxia:m zh-CN-Yunyang:m "
     "zh-CN-liaoning-Xiaobei:f zh-CN-shaanxi-Xiaoni:f"),
    ("zh-TW", "Chinese (Traditional)", "繁體中文", True, "zh-TW-HsiaoChen:f zh-TW-HsiaoYu:f zh-TW-YunJhe:m"),
    ("hr", "Croatian", "Hrvatski", True, "hr-HR-Gabrijela:f hr-HR-Srecko:m"),
    ("cs", "Czech", "Čeština", True, "cs-CZ-Antonin:m cs-CZ-Vlasta:f"),
    ("da", "Danish", "Dansk", True, "da-DK-Christel:f da-DK-Jeppe:m"),
    ("nl", "Dutch", "Nederlands", True,
     "nl-NL-Colette:f nl-NL-Fenna:f nl-NL-Maarten:m nl-BE-Arnaud:m nl-BE-Dena:f"),
    ("en", "English", "English", True,
     "en-GB-Sonia:f en-GB-Hollie:f en-GB-Oliver:m en-GB-Ryan:m en-US-Ana:f en-US-AndrewMultilingual:m "
     "en-US-Andrew:m en-US-Aria:f en-US-AvaMultilingual:f en-US-Ava:f en-US-BrianMultilingual:m en-US-Brian:m "
     "en-US-Christopher:m en-US-EmmaMultilingual:f en-US-Emma:f en-US-Eric:m en-US-Guy:m en-US-Jenny:f "
     "en-US-Michelle:f en-US-Roger:m en-US-Steffan:m en-AU-Natasha:f en-AU-WilliamMultilingual:m en-CA-Clara:f "
     "en-CA-Liam:m en-HK-Sam:m en-HK-Yan:f en-IE-Connor:m en-IE-Emily:f en-IN-NeerjaExpressive:f "
     "en-IN-Neerja:f en-IN-Prabhat:m en-KE-Asilia:f en-KE-Chilemba:m en-NG-Abeo:m en-NG-Ezinne:f "
     "en-NZ-Mitchell:m en-NZ-Molly:f en-PH-James:m en-PH-Rosa:f en-SG-Luna:f en-SG-Wayne:m en-TZ-Elimu:m "
     "en-TZ-Imani:f en-ZA-Leah:f en-ZA-Luke:m"),
    ("eo", "Esperanto", "Esperanto", False, ""),
    ("et", "Estonian", "Eesti", True, "et-EE-Anu:f et-EE-Kert:m"),
    ("fil", "Filipino", "Filipino", True, "fil-PH-Angelo:m fil-PH-Blessica:f"),
    ("fi", "Finnish", "Suomi", True, "fi-FI-Harri:m fi-FI-Noora:f"),
    ("fr", "French", "Français", True,
     "fr-FR-Yvette:f fr-FR-Yves:m fr-BE-Charline:f fr-BE-Gerard:m fr-CA-Antoine:m fr-CA-Jean:m fr-CA-Sylvie:f "
     "fr-CA-Thierry:m fr-CH-Ariane:f fr-CH-Fabrice:m"),
    ("gl", "Galician", "Galego", True, "gl-ES-Roi:m gl-ES-Sabela:f"),
    ("ka", "Georgian", "ქართული", False, "ka-GE-Eka:f ka-GE-Giorgi:m"),
    ("de", "German", "Deutsch", True,
     "de-DE-Tanja:f de-DE-Christoph:m de-AT-Ingrid:f de-AT-Jonas:m de-CH-Jan:m de-CH-Leni:f"),
    ("el", "Greek", "Ελληνικά", True, "el-GR-Athina:f el-GR-Nestoras:m"),
    ("gu", "Gujarati", "ગુજરાતી", True, "gu-IN-Dhwani:f gu-IN-Niranjan:m"),
    ("he", "Hebrew", "עברית", True, "he-IL-Avri:m he-IL-Hila:f"),
    ("hi", "Hindi", "हिन्दी", True, "hi-IN-Madhur:m hi-IN-Swara:f"),
    ("hu", "Hungarian", "Magyar", True, "hu-HU-Noemi:f hu-HU-Tamas:m"),
    ("is", "Icelandic", "Íslenska", True, "is-IS-Gudrun:f is-IS-Gunnar:m"),
    ("id", "Indonesian", "Bahasa Indonesia", True, "id-ID-Ardi:m id-ID-Gadis:f"),
    ("ga", "Irish", "Gaeilge", False, "ga-IE-Colm:m ga-IE-Orla:f"),
    ("it", "Italian", "Italiano", True, "it-IT-Isabella:f it-IT-Diego:m"),
    ("ja", "Japanese", "日本語", True, "ja-JP-Keita:m ja-JP-Nanami:f"),
    ("jv", "Javanese", "Basa Jawa", True, "jv-ID-Dimas:m jv-ID-Siti:f"),
    ("kn", "Kannada", "ಕನ್ನಡ", True, "kn-IN-Gagan:m kn-IN-Sapna:f"),
    ("kk", "Kazakh", "Қазақша", False, "kk-KZ-Aigul:f kk-KZ-Daulet:m"),
    ("km", "Khmer", "ខ្មែរ", True, "km-KH-Piseth:m km-KH-Sreymom:f"),
    ("ko", "Korean", "한국어", True, "ko-KR-HyunsuMultilingual:m ko-KR-InJoon:m ko-KR-SunHi:f"),
    ("ckb", "Kurdish (Sorani)", "کوردیی ناوەندی", False, ""),
    ("ku", "Kurdish (Kurmanji)", "Kurdî", False, ""),
    ("ky", "Kyrgyz", "Кыргызча", False, ""),
    ("lo", "Lao", "ລາວ", False, "lo-LA-Chanthavong:m lo-LA-Keomany:f"),
    ("la", "Latin", "Latina", True, ""),
    ("lv", "Latvian", "Latviešu", True, "lv-LV-Everita:f lv-LV-Nils:m"),
    ("lt", "Lithuanian", "Lietuvių", True, "lt-LT-Leonas:m lt-LT-Ona:f"),
    ("lb", "Luxembourgish", "Lëtzebuergesch", False, ""),
    ("mk", "Macedonian", "Македонски", False, "mk-MK-Aleksandar:m mk-MK-Marija:f"),
    ("ms", "Malay", "Bahasa Melayu", True, "ms-MY-Osman:m ms-MY-Yasmin:f"),
    ("ml", "Malayalam", "മലയാളം", True, "ml-IN-Midhun:m ml-IN-Sobhana:f"),
    ("mt", "Maltese", "Malti", False, "mt-MT-Grace:f mt-MT-Joseph:m"),
    ("mr", "Marathi", "मराठी", True, "mr-IN-Aarohi:f mr-IN-Manohar:m"),
    ("mn", "Mongolian", "Монгол", False, "mn-MN-Bataa:m mn-MN-Yesui:f"),
    ("ne", "Nepali", "नेपाली", True, "ne-NP-Hemkala:f ne-NP-Sagar:m"),
    ("no", "Norwegian", "Norsk", True, ""),
    ("ps", "Pashto", "پښتو", False, "ps-AF-GulNawaz:m ps-AF-Latifa:f"),
    ("fa", "Persian", "فارسی", False, "fa-IR-Dilara:f fa-IR-Farid:m"),
    ("pl", "Polish", "Polski", True, "pl-PL-Marek:m pl-PL-Zofia:f"),
    ("pt", "Portuguese", "Português", True, "pt-BR-Francisca:f pt-BR-Antonio:m pt-PT-Duarte:m pt-PT-Raquel:f"),
    ("pa", "Punjabi", "ਪੰਜਾਬੀ", True, ""),
    ("ro", "Romanian", "Română", True, "ro-RO-Alina:f ro-RO-Emil:m"),
    ("ru", "Russian", "Русский", True, "ru-RU-Svetlana:f ru-RU-Dmitry:m"),
    ("sr", "Serbian", "Српски", True, "sr-RS-Nicholas:m sr-RS-Sophie:f"),
    ("si", "Sinhala", "සිංහල", True, "si-LK-Sameera:m si-LK-Thilini:f"),
    ("sk", "Slovak", "Slovenčina", True, "sk-SK-Lukas:m sk-SK-Viktoria:f"),
    ("sl", "Slovenian", "Slovenščina", False, "sl-SI-Petra:f sl-SI-Rok:m"),
    ("so", "Somali", "Soomaali", False, "so-SO-Muuse:m so-SO-Ubax:f"),
    ("es", "Spanish", "Español", True,
     "es-ES-Elvira:f es-ES-Alvaro:m es-ES-Ximena:f es-MX-Dalia:f es-MX-Jorge:m es-AR-Elena:f es-AR-Tomas:m "
     "es-BO-Marcelo:m es-BO-Sofia:f es-CL-Catalina:f es-CL-Lorenzo:m es-CO-Gonzalo:m es-CO-Salome:f "
     "es-CR-Juan:m es-CR-Maria:f es-CU-Belkys:f es-CU-Manuel:m es-DO-Emilio:m es-DO-Ramona:f es-EC-Andrea:f "
     "es-EC-Luis:m es-GQ-Javier:m es-GQ-Teresa:f es-GT-Andres:m es-GT-Marta:f es-HN-Carlos:m es-HN-Karla:f "
     "es-NI-Federico:m es-NI-Yolanda:f es-PA-Margarita:f es-PA-Roberto:m es-PE-Alex:m es-PE-Camila:f "
     "es-PR-Karina:f es-PR-Victor:m es-PY-Mario:m es-PY-Tania:f es-SV-Lorena:f es-SV-Rodrigo:m es-US-Alonso:m "
     "es-US-Paloma:f es-UY-Mateo:m es-UY-Valentina:f es-VE-Paola:f es-VE-Sebastian:m"),
    ("su", "Sundanese", "Basa Sunda", True, "su-ID-Jajang:m su-ID-Tuti:f"),
    ("sw", "Swahili", "Kiswahili", True, "sw-KE-Rafiki:m sw-KE-Zuri:f sw-TZ-Daudi:m sw-TZ-Rehema:f"),
    ("sv", "Swedish", "Svenska", True, "sv-SE-Mattias:m sv-SE-Sofie:f"),
    ("tg", "Tajik", "Тоҷикӣ", False, ""),
    ("ta", "Tamil", "தமிழ்", True,
     "ta-IN-Pallavi:f ta-IN-Valluvar:m ta-LK-Kumar:m ta-LK-Saranya:f ta-MY-Kani:f ta-MY-Surya:m ta-SG-Anbu:m "
     "ta-SG-Venba:f"),
    ("te", "Telugu", "తెలుగు", True, "te-IN-Mohan:m te-IN-Shruti:f"),
    ("th", "Thai", "ไทย", True, "th-TH-Niwat:m th-TH-Premwadee:f"),
    ("tr", "Turkish", "Türkçe", True, "tr-TR-Ahmet:m tr-TR-Emel:f"),
    ("uk", "Ukrainian", "Українська", True, "uk-UA-Ostap:m uk-UA-Polina:f"),
    ("ur", "Urdu", "اردو", True, "ur-PK-Asad:m ur-PK-Uzma:f ur-IN-Gul:f ur-IN-Salman:m"),
    ("uz", "Uzbek", "Oʻzbekcha", False, "uz-UZ-Madina:f uz-UZ-Sardor:m"),
    ("vi", "Vietnamese", "Tiếng Việt", True, "vi-VN-HoaiMy:f vi-VN-NamMinh:m"),
    ("cy", "Welsh", "Cymraeg", True, "cy-GB-Aled:m cy-GB-Nia:f"),
    ("zu", "Zulu", "isiZulu", False, "zu-ZA-Thando:f zu-ZA-Themba:m"),
]

BY_CODE = {r[0]: r for r in LANGUAGES}
# Norwegian voices keep the short names they had in the first versions (they are part of saved audio names).
NO_VOICES = {"pernille": "nb-NO-PernilleNeural", "finn": "nb-NO-FinnNeural", "iselin": "nb-NO-IselinNeural"}
VOICES = {r[0]: [v.split(":")[0] + "Neural" for v in r[4].split()] for r in LANGUAGES}
VOICES["no"] = list(NO_VOICES)


def name(code):
    return BY_CODE[code][1] if code in BY_CODE else code


def google(code):
    return code in BY_CODE and BY_CODE[code][3]


def voice_for(code, voice=""):
    """The voice to use for a language. `voice` is what the browser sends: one voice, or several separated
    by commas (one per language); the first that belongs to this language counts, else the default ("" = none)."""
    have = VOICES.get(code) or []
    return next((v for v in str(voice or "").split(",") if v in have), have[0] if have else "")


def edge_name(voice):
    return NO_VOICES.get(voice, voice)


def locale(code):
    v = VOICES.get(code)
    return "-".join(edge_name(v[0]).split("-")[:2]) if v else code


def table():
    """What the page needs to know about every language."""
    out = {}
    for code, label, own, goog, voices in LANGUAGES:
        vs = [[v.split(":")[0] + "Neural", v.split(":")[1]] for v in voices.split()]
        if code == "no":
            vs = [["pernille", "f"], ["finn", "m"]]      # "iselin" is still accepted, but the service no longer offers it
        out[code] = {"name": label, "own": own, "rtl": code in RTL, "spaces": code not in NO_SPACES,
                     "locale": locale(code), "google": goog, "voices": vs}
    return out


# ---------------------------------------------------------------- the languages of a database
def pair(con):
    """(practice language, translation language or "") of an open database."""
    m = {r[0]: r[1] for r in con.execute("SELECT key, value FROM meta WHERE key IN ('lang_target','lang_trans')")}
    if m.get("lang_target") not in BY_CODE:
        return DEFAULT
    trans = m.get("lang_trans", "")
    return m["lang_target"], trans if trans in BY_CODE else ""


def check(target, trans):
    target, trans = str(target or ""), str(trans or "")
    if target not in BY_CODE:
        raise ApiError(400, "Choose the language you want to practise.")
    if trans and trans not in BY_CODE:
        raise ApiError(400, "Unknown translation language.")
    if trans == target:
        raise ApiError(400, "The translation must be in another language. Choose “No translation” to use only one language.")
    return target, trans


def set_pair(con, target, trans):
    target, trans = check(target, trans)
    if (target, trans) == pair(con):
        return
    if con.execute("SELECT 1 FROM anki_decks WHERE last_export IS NOT NULL").fetchone():
        raise ApiError(409, "Sentences of this database were exported to Anki already, and those cards belong to its languages. "
                            "Make a new database for other languages.")
    con.executemany("INSERT OR REPLACE INTO meta(key, value) VALUES(?,?)", [("lang_target", target), ("lang_trans", trans)])


def of_db(db):
    """The pair of a database by name (the default when no database is given)."""
    if not db:
        return DEFAULT
    from .database import session
    with session(db) as con:
        return pair(con)
