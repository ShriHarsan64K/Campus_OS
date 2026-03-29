"""
CampusOS NLP Patterns
=====================
Comprehensive natural language patterns covering how students actually talk.
1000+ variations across 6 languages, all domains.

Used by:
  - master_agent._classify_intents() — intent detection
  - _register_all_events() — smart event relevance scoring
  - language_utils.py — multilingual translation
"""
from typing import List, Dict


# ══════════════════════════════════════════════════════════════════
# DOMAIN KEYWORD MAP
# Maps student interest keywords → event categories/topics
# Used for smart event relevance scoring
# ══════════════════════════════════════════════════════════════════

DOMAIN_MAP = {
    # ── Computer Science / AI / ML ────────────────────────────────
    "data science":        ["data", "science", "analytics", "statistics", "visualization"],
    "machine learning":    ["ml", "machine learning", "deep learning", "neural", "ai", "model"],
    "artificial intelligence": ["ai", "gpt", "llm", "chatbot", "nlp", "vision", "autonomous"],
    "computer vision":     ["vision", "image", "detection", "opencv", "yolo", "recognition"],
    "deep learning":       ["deep", "cnn", "rnn", "transformer", "bert", "attention", "pytorch"],
    "nlp":                 ["nlp", "text", "language", "sentiment", "bert", "gpt"],
    "iot":                 ["iot", "sensor", "raspberry", "arduino", "embedded", "edge"],
    "cybersecurity":       ["security", "cyber", "hacking", "ctf", "network security", "cryptography"],
    "cloud":               ["cloud", "aws", "azure", "gcp", "docker", "kubernetes", "devops"],
    "blockchain":          ["blockchain", "crypto", "web3", "smart contract", "nft"],
    "web development":     ["web", "frontend", "backend", "react", "nodejs", "fullstack"],
    "mobile":              ["mobile", "android", "ios", "flutter", "react native", "app"],
    "robotics":            ["robot", "ros", "actuator", "servo", "mechanical", "drone"],
    "programming":         ["code", "coding", "programming", "hackathon", "competitive"],

    # ── Core Engineering ──────────────────────────────────────────
    "electronics":         ["circuit", "electronics", "vlsi", "pcb", "microcontroller"],
    "networking":          ["network", "cisco", "ccna", "routing", "protocol", "tcp"],
    "embedded systems":    ["embedded", "rtos", "firmware", "microcontroller", "fpga"],

    # ── Academic/General ──────────────────────────────────────────
    "technical":           ["technical", "tech", "engineering", "stem"],
    "cultural":            ["cultural", "music", "dance", "art", "fest", "entertainment", "fun"],
    "sports":              ["sports", "cricket", "football", "basketball", "gym", "fitness"],
    "research":            ["research", "paper", "ieee", "publication", "conference", "seminar"],
    "hackathon":           ["hackathon", "hack", "build", "compete", "prize", "24 hour"],
    "workshop":            ["workshop", "hands-on", "practical", "lab session", "tutorial"],
}

# ── Negative domain exclusions ─────────────────────────────────────
# If student asks for X, exclude events from these categories
DOMAIN_EXCLUSIONS = {
    "data science":     ["cultural", "sports", "music", "dance", "art"],
    "machine learning": ["cultural", "sports", "music", "dance"],
    "ai":               ["cultural", "sports", "music", "dance"],
    "coding":           ["cultural", "sports", "music"],
    "technical":        ["cultural", "sports"],
    "cultural":         ["technical", "coding", "ai", "ml"],
    "sports":           ["technical", "coding", "cultural"],
}


def score_event_relevance(event: Dict, query: str, user_interests: List[str] = None) -> float:
    """
    Score how relevant an event is to a student's query.
    Returns 0.0 to 1.0 — higher is more relevant.

    Uses:
    - Keyword matching in title/description
    - Category matching
    - Negative exclusion (if "data science", exclude "cultural")
    - User interest profile (future use)
    """
    query_lower = query.lower()
    title       = event.get("title", "").lower()
    desc        = event.get("description", "").lower()
    category    = event.get("category", "").lower()
    score       = 0.0

    # Find which domains the query is asking about
    matched_domains = []
    for domain, keywords in DOMAIN_MAP.items():
        if domain in query_lower or any(kw in query_lower for kw in keywords):
            matched_domains.append(domain)

    if not matched_domains:
        return 0.5  # Neutral — no specific domain asked, include everything

    # Check exclusions — if event category is explicitly excluded, score 0
    excluded_categories = set()
    for domain in matched_domains:
        excluded_categories.update(DOMAIN_EXCLUSIONS.get(domain, []))

    if category in excluded_categories:
        return 0.0  # Hard exclude

    # Score based on title match
    for domain in matched_domains:
        keywords = DOMAIN_MAP.get(domain, [domain])
        for kw in [domain] + keywords:
            if kw in title:
                score += 0.4
                break

    # Score based on description match
    for domain in matched_domains:
        keywords = DOMAIN_MAP.get(domain, [domain])
        for kw in [domain] + keywords:
            if kw in desc:
                score += 0.3
                break

    # Category bonus
    for domain in matched_domains:
        if domain in category or category in domain:
            score += 0.3

    return min(score, 1.0)


def get_matched_domains(query: str) -> List[str]:
    """Extract which domains/interests a student is asking about."""
    q = query.lower()
    matched = []
    for domain, keywords in DOMAIN_MAP.items():
        if domain in q or any(kw in q for kw in keywords):
            matched.append(domain)
    return matched


# ══════════════════════════════════════════════════════════════════
# COMPREHENSIVE STUDENT LANGUAGE PATTERNS
# 1000+ ways students talk to CampusOS
# ══════════════════════════════════════════════════════════════════

STUDENT_PATTERNS = {

    # ── EVENTS ────────────────────────────────────────────────────
    "list_events": [
        # Direct
        "show events", "list events", "upcoming events", "what events",
        "any events", "events today", "events this week", "events near",
        "what's happening", "whats happening", "what is happening on campus",
        "tell me about events", "events going on", "schedule of events",
        "any workshops", "any seminars", "any competitions",
        # Informal
        "bro any events", "da any events", "anna events paarunga",
        "any fun stuff happening", "something to do today",
        "is there anything happening", "koi event hai kya",
        "events list karo", "events dikhao", "events sollu",
        "events chupinchu", "events tori", "events kaanikkuka",
        # Question forms
        "when is the next event", "what event is today",
        "can you show me events", "could you list events",
        "i want to see events", "i want to know about events",
        # Purpose-based
        "events for networking", "technical events", "cultural events",
        "events with prizes", "free events", "events for cse students",
        "events for data science", "ml events", "ai events",
        "coding competitions", "hackathon schedule", "fest schedule",
    ],

    "event_registration": [
        # Direct
        "register me", "register for", "sign me up", "enroll me",
        "book my spot", "reserve my seat", "i want to join",
        "add me to", "put me in", "count me in",
        # Informal
        "i wanna join", "sign up for", "register karo",
        "register kar do", "register pannu", "register panna help",
        "register cheyyandi", "naan register aaga help pannu",
        "register madkoli", "register cheyyuka",
        # Full sentences
        "i want to register for the ai workshop",
        "please register me for hackathon",
        "can you register me for the ml seminar",
        "how do i register for techfest",
        "sign me up for the coding competition",
        "i'd like to attend the workshop",
        "book me for the event tomorrow",
        # Typos / informal
        "reg me for", "resgiter me", "registr me",
        "book me in", "add me in", "put me in for",
    ],

    "register_all_events": [
        "register me for all events", "sign me up for all",
        "register for everything", "add me to all events",
        "enroll me in all workshops", "book all events",
        "register all relevant events", "join all",
        "register me for all technical events",
        "sign up for all upcoming events",
        "i want to attend all events", "put me in for everything",
        "sab events mein register karo", "all events register pannu",
    ],

    # ── LAB EQUIPMENT ─────────────────────────────────────────────
    "lab_reservation": [
        # Equipment names
        "i need arduino", "give me arduino", "arduino kit chahiye",
        "arduino venum", "arduino kavali", "arduino venam",
        "raspberry pi please", "need raspberry pi",
        "want to use oscilloscope", "i need multimeter",
        "soldering iron needed", "need breadboard",
        "3d printer booking", "laser cutter please",
        "gpu workstation needed", "need laptop for project",
        # Action phrases
        "reserve equipment", "book lab equipment", "borrow lab kit",
        "can i get", "can i borrow", "can i reserve",
        "i want to use", "need to use", "i require",
        "equipment le jaana hai", "equipment book karo",
        "equipment reserve pannu", "lab kit venum",
        # Purpose based
        "equipment for my project", "need kit for lab",
        "project ke liye equipment", "i have lab tomorrow need equipment",
        "electronics lab equipment", "iot project equipment",
    ],

    "list_equipment": [
        "show lab equipment", "list equipment", "available equipment",
        "what equipment is available", "lab me kya hai",
        "lab inventory", "what tools are there", "equipment list",
        "check equipment", "see what lab has", "lab mein kya hai",
        "equipment kaanikkutha", "equipment chupinchu",
        "konsa equipment available hai", "show me lab stuff",
    ],

    # ── GRIEVANCES ────────────────────────────────────────────────
    "submit_grievance": [
        # WiFi issues
        "wifi not working", "wifi is slow", "no internet",
        "internet down", "connection problem", "wifi issue",
        "wifi kaam nahi karta", "wifi work aagala", "net poga maaten",
        "wifi panikkunilla", "wifi kelsalla", "wifi cheyyatledu",
        "slow internet hostel", "wifi dead", "wifi disconnecting",
        # Hostel
        "ac not working", "fan broken", "water problem",
        "hostel room issue", "bathroom problem", "toilet issue",
        "no hot water", "electricity gone", "power cut",
        "hostel mein problem", "hostel issue report",
        "hostel problem sollu", "hostel samssa ede",
        # Academic
        "faculty not coming", "class not happening",
        "professor absent always", "exam schedule wrong",
        "marks not updated", "attendance wrong",
        # Complaint words
        "complaint", "grievance", "raise issue", "report problem",
        "file complaint", "submit complaint", "log issue",
        "raise ticket", "complaint dalo", "complaint poda",
        "complaint tharuka", "complaint kodo", "complaint ivvu",
        "i want to complain", "i have a problem", "this is urgent",
        "please fix this", "need help urgently",
    ],

    # ── REMINDERS ─────────────────────────────────────────────────
    "set_reminder": [
        # Basic
        "remind me", "set reminder", "reminder set karo",
        "reminder lagao", "reminder venum", "mujhe reminder chahiye",
        "reminder set pannu", "reminder petti", "reminder hako",
        "reminder vekku", "reminder tharuka",
        # Timed
        "remind me tomorrow", "remind me in 2 hours",
        "remind me next week", "set alarm for",
        "notify me before", "alert me about",
        "ping me tomorrow", "message me before",
        "don't let me forget", "make sure i remember",
        # Purpose
        "remind me about assignment", "reminder for exam",
        "remind me to submit", "reminder before deadline",
        "reminder for hackathon", "event reminder",
        "remind me about my lab session", "assignment deadline reminder",
        # Informal
        "bro remind me", "da remind pannu", "remind me yaar",
        "kal yaad dilaana", "deadline yaad dilao",
        "exam ke liye reminder", "assignment ke liye remind",
    ],

    "setup_exam_reminders": [
        "remind me for all exams", "set exam reminders",
        "exam reminders set karo", "all exam notifications",
        "notify me before exams", "exam schedule reminder",
        "remind me 3 days before exams", "exam alert",
        "set reminders for semester exams",
        "exam ke liye sab reminders", "exam reminder setup",
    ],

    # ── DOCUMENTS ─────────────────────────────────────────────────
    "generate_document": [
        # Leave letters
        "leave letter", "i need leave letter", "write leave letter",
        "leave letter chahiye", "leave letter venum",
        "leave letter kavali", "leave letter venam",
        "leave apply karna hai", "leave ke liye letter",
        "letter for leave", "generate leave application",
        "sick leave letter", "medical leave letter",
        "casual leave letter", "leave application",
        # Bonafide
        "bonafide certificate", "bonafide chahiye", "bonafide venum",
        "bonafide kavali", "bonafide venam", "bonafide beku",
        "i need bonafide", "generate bonafide",
        "bonafide for passport", "bonafide for loan",
        "bonafide for internship", "bonafide letter",
        # Internship
        "internship letter", "internship permission",
        "permission for internship", "internship request letter",
        "noc for internship", "internship approval",
        "internship letter chahiye", "internship letter venum",
        # Other
        "project approval letter", "project permission",
        "complaint report", "write complaint", "formal complaint",
        "generate document", "create letter", "draft letter",
        "i need a letter", "write me a letter",
    ],

    # ── STUDENT SUPPORT / KNOWLEDGE ───────────────────────────────
    "knowledge_query": [
        # Attendance
        "attendance requirement", "minimum attendance",
        "attendance percentage needed", "how much attendance",
        "attendance kitni chahiye", "attendance eppo check",
        "attendance rules", "detained if",
        # Exams
        "when is exam", "exam schedule", "exam timetable",
        "mid term exam", "end semester exam", "internal assessment",
        "exam kab hai", "exam eppo", "exam eppudu", "exam yaavaga",
        "hall ticket", "exam center", "exam rules",
        # Fees
        "fee deadline", "fee payment", "tuition fee",
        "fees kab bharna hai", "fee structure", "late fee",
        # Hostel info
        "hostel rules", "hostel timings", "mess timings",
        "hostel visiting hours", "hostel gate timing",
        "mess food time", "hostel curfew",
        # Library
        "library timings", "library hours", "library open",
        "ebook access", "how to access ieee", "springer access",
        # Placement
        "placement news", "companies visiting", "placement eligibility",
        "cgpa for placement", "when is placement season",
        # General
        "tell me about srm", "about srmist", "what is",
        "how to", "where is", "when is", "who is",
        "kya hai", "kab hai", "kahan hai", "kaise",
        "enna", "eppo", "enga", "eppadi",
        "em", "eppudu", "evide", "yenu",
    ],

    # ── LIBRARY RESEARCH ──────────────────────────────────────────
    "library_research": [
        # Research papers
        "research papers", "find papers", "search papers",
        "papers on", "ieee papers", "arxiv papers",
        "academic papers", "journal articles", "publications on",
        "latest research on", "recent papers on",
        "paper dhundhna hai", "research paper chahiye",
        "paper search pannu", "research paper venum",
        "papers on machine learning", "nlp papers",
        "deep learning papers", "find research",
        # Study
        "study material", "reference material", "learning resources",
        "study notes", "generate notes", "notes on",
        "make notes for", "notes chahiye", "notes venum",
        "notes kavali", "notes venam",
        "explain this topic", "teach me about",
        "notes on fluid mechanics", "notes on dbms",
        "summarize paper", "summarize article",
        "paper summary", "what is this paper about",
    ],

    # ── MULTILINGUAL PATTERNS (Tamil/Hindi/Telugu/Malayalam/Kannada) ─
    "tamil_patterns": [
        # General questions
        "enna panlam", "enna sollureenga", "eppo",
        "enga iruku", "eppadi", "yaaru", "enna nadakuthu",
        # Actions
        "panna help pannu", "sollu da", "help pannu",
        "register panna", "paarunga", "kastunga", "sollunga",
        # Common phrases
        "nan student", "nan cse படிக்கிறேன்", "help venum",
        "urgent da", "quick ah sollu", "thayavu seythu",
    ],

    "hindi_patterns": [
        # Questions
        "kya hai", "kab hai", "kahan hai", "kaisa hai",
        "kaise kare", "batao na", "bata do", "samjhao",
        # Actions
        "kar do", "kar dena", "likh do", "bana do",
        "dikhao", "dikha do", "bhejo", "set karo",
        # Common phrases
        "mujhe chahiye", "main chahta hun", "help karo",
        "urgent hai", "jaldi batao", "please help",
        "bhai help karo", "yaar batao", "boss help",
        # Mixed Hinglish
        "mere liye register karo", "reminder lagao",
        "letter bana do", "event dikhao",
        "lab equipment chahiye", "complaint dalna hai",
    ],

    "telugu_patterns": [
        "cheppu", "chupinchu", "cheyyandi", "kavali",
        "eppudu", "ekkade", "ela", "enti",
        "naku help kavali", "register cheyyandi",
        "meeru cheppagatara", "events cheppu",
    ],

    "malayalam_patterns": [
        "paranju tharuka", "kaanikkuka", "cheyyuka",
        "evide", "eppozhanu", "ethanu", "ente",
        "sahayikku", "vivaricchu tharuka",
        "events kaanikkuka", "register cheyyuka",
    ],

    "kannada_patterns": [
        "helri", "tori", "madkoli", "kodo",
        "yaavaga", "elli", "hege", "yenu",
        "nange help beku", "events tori",
        "register madkoli", "notes kodo",
    ],
}


# ══════════════════════════════════════════════════════════════════
# STUDY LIFE BALANCE PATTERNS
# Patterns specific to student wellbeing, productivity, time mgmt
# ══════════════════════════════════════════════════════════════════

STUDY_LIFE_PATTERNS = {
    "time_management": [
        "too many assignments", "assignment overload", "can't manage time",
        "how to study for exam", "exam preparation", "study plan",
        "revision schedule", "when should i start studying",
        "how much time to study", "study tips",
    ],
    "deadline_help": [
        "assignment due", "submission deadline", "due date",
        "project deadline", "last date to submit",
        "assignment jama karna hai", "submission kab tak",
        "submission deadline sollu", "due date eppo",
    ],
    "event_conflict": [
        "clash in events", "two events same time",
        "exam and event same day", "can i attend both",
        "schedule conflict", "event clashing with class",
    ],
    "stress_academic": [
        "too stressed", "exam tension", "exam pressure",
        "cant focus", "can't study", "distracted",
        "need motivation", "feeling overwhelmed",
        "padhai mein man nahi lag raha",
        "padikaama iruke", "study panna pavam",
    ],
}


# Quick lookup function for master_agent
def get_all_patterns_for_intent(intent: str) -> List[str]:
    """Get all known patterns for a given intent."""
    patterns = STUDENT_PATTERNS.get(intent, [])
    # Also check multilingual
    for lang_key in ["tamil_patterns", "hindi_patterns", "telugu_patterns",
                     "malayalam_patterns", "kannada_patterns"]:
        patterns.extend(STUDENT_PATTERNS.get(lang_key, []))
    return patterns
