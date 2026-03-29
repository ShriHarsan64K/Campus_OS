"""
CampusOS Language Utils
=======================
Translates common student phrases from Tamil, Telugu, Malayalam, Kannada, Hindi
into English intent signals so the NLP classifier works correctly.

SRM Chennai student population:
  - Tamil (majority)
  - Telugu
  - Malayalam
  - Kannada
  - Hindi
  - English (baseline)
"""

# ── Translation Map ────────────────────────────────────────────────
# Format: "native phrase" -> "english equivalent"

TRANSLATIONS = {
    # ── Tamil ──────────────────────────────────────────────────────
    "enna panlam":          "what can I do",
    "enna nadakuthu":       "what is happening",
    "events paarunga":      "show events",
    "events sollu":         "tell me events",
    "register panna":       "register me",
    "lab equipment":        "lab equipment",
    "equipment venum":      "I need equipment",
    "arduino venum":        "I need arduino",
    "complaint poda":       "file complaint",
    "problem report panna": "report problem",
    "wifi work aagala":     "wifi not working",
    "wifi slow aa iruku":   "wifi is slow",
    "net poga maaten":      "internet not working",
    "reminder set panna":   "set reminder",
    "reminder venum":       "I need reminder",
    "letter venum":         "I need letter",
    "leave letter":         "leave letter",
    "bonafide venum":       "I need bonafide",
    "attendance eppo":      "when is attendance",
    "exam schedule":        "exam schedule",
    "exam eppo":            "when is exam",
    "fees pay panna":       "pay fees",
    "library time":         "library timings",
    "notes venum":          "I need notes",
    "study notes":          "study notes",
    "paper search panna":   "search papers",
    "hostel problem":       "hostel problem",
    "mess food":            "mess food complaint",
    "thankyou":             "thank you",

    # ── Telugu ─────────────────────────────────────────────────────
    "events chupinchu":     "show events",
    "register cheyyandi":   "register me",
    "complaint ivvu":       "file complaint",
    "wifi pani cheyyatledu":"wifi not working",
    "reminder petti":       "set reminder",
    "letter ivvu":          "give me letter",
    "notes ivvu":           "give me notes",
    "exam eppudu":          "when is exam",
    "library time":         "library timings",
    "hostel problem":       "hostel problem",
    "bonafide kavali":      "I need bonafide",
    "equipment kavali":     "I need equipment",

    # ── Malayalam ──────────────────────────────────────────────────
    "events kaanikkuka":    "show events",
    "register cheyyuka":    "register me",
    "complaint tharuka":    "file complaint",
    "wifi panikkunilla":    "wifi not working",
    "reminder vekku":       "set reminder",
    "letter tharuka":       "give me letter",
    "notes tharuka":        "give me notes",
    "exam evide":           "when is exam",
    "hostel prashnam":      "hostel problem",
    "bonafide venam":       "I need bonafide",

    # ── Kannada ────────────────────────────────────────────────────
    "events tori":          "show events",
    "register madkoli":     "register me",
    "complaint kodo":       "file complaint",
    "wifi kelsalla":        "wifi not working",
    "reminder hako":        "set reminder",
    "letter kodo":          "give me letter",
    "notes kodo":           "give me notes",
    "exam yaavaga":         "when is exam",
    "hostel samssa":        "hostel problem",
    "bonafide beku":        "I need bonafide",

    # ── Hindi ──────────────────────────────────────────────────────
    "events dikhao":        "show events",
    "register karo":        "register me",
    "complaint dalo":       "file complaint",
    "wifi kaam nahi karta": "wifi not working",
    "wifi slow hai":        "wifi is slow",
    "internet nahi chal raha": "internet not working",
    "reminder lagao":       "set reminder",
    "mujhe reminder chahiye": "I need reminder",
    "letter chahiye":       "I need letter",
    "leave letter chahiye": "I need leave letter",
    "bonafide chahiye":     "I need bonafide",
    "notes chahiye":        "I need notes",
    "notes do":             "give me notes",
    "exam kab hai":         "when is exam",
    "attendance kitni chahiye": "what is attendance requirement",
    "fees kab bharna hai":  "when is fee deadline",
    "library kab khulta hai": "library timings",
    "hostel mein problem":  "hostel problem",
    "mess ka khana":        "mess food complaint",
    "equipment chahiye":    "I need equipment",
    "arduino chahiye":      "I need arduino",
    "kya hai":              "what is",
    "batao":                "tell me",
    "dikhao":               "show me",
    "kab":                  "when",
    "kaise":                "how",
    "kahan":                "where",
}

# ── Language Detection Patterns ────────────────────────────────────
LANG_PATTERNS = {
    "tamil": [
        "panna", "venum", "paarunga", "sollu", "iruku", "aagala",
        "eppo", "enna", "naan", "avaru", "intha", "antha"
    ],
    "hindi": [
        "hai", "karo", "chahiye", "kab", "kaise", "nahi", "mujhe",
        "dikhao", "batao", "dalo", "lagao", "kahan", "kyun", "hota"
    ],
    "telugu": [
        "chupinchu", "cheyyandi", "ivvu", "kavali", "eppudu",
        "ledu", "meeru", "naku", "anni"
    ],
    "malayalam": [
        "kaanikkuka", "cheyyuka", "tharuka", "vekku", "panikkunilla",
        "venam", "evide", "ente", "njan"
    ],
    "kannada": [
        "tori", "madkoli", "kodo", "hako", "kelsalla", "beku",
        "yaavaga", "nimma", "naanu"
    ],
}


def detect_language(text: str) -> str:
    """Detect language of input text."""
    t = text.lower()
    scores = {lang: 0 for lang in LANG_PATTERNS}
    for lang, keywords in LANG_PATTERNS.items():
        for kw in keywords:
            if kw in t:
                scores[lang] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "english"


def translate_to_english(text: str) -> str:
    """
    Translate native language phrases to English for intent classification.
    Preserves English words, only translates known phrases.
    """
    result = text.lower().strip()

    # Apply phrase translations (longest match first)
    sorted_phrases = sorted(TRANSLATIONS.keys(), key=len, reverse=True)
    for phrase in sorted_phrases:
        if phrase in result:
            result = result.replace(phrase, TRANSLATIONS[phrase])

    return result


def get_response_language_instruction(detected_lang: str) -> str:
    """
    Returns a language instruction to append to LLM prompts
    so responses are bilingual (native + English).
    """
    instructions = {
        "tamil":    "Respond in a mix of Tamil and English (Tanglish). Start with English answer, then add Tamil translation of key points.",
        "hindi":    "Respond in Hinglish (Hindi + English mix). Give the main answer in English, then key points in Hindi.",
        "telugu":   "Respond in Telugu-English mix. Main answer in English, key points in Telugu.",
        "malayalam":"Respond in Malayalam-English mix. Main answer in English, key points in Malayalam.",
        "kannada":  "Respond in Kannada-English mix. Main answer in English, key points in Kannada.",
        "english":  "",
    }
    return instructions.get(detected_lang, "")
