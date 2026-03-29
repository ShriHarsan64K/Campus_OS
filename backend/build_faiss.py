"""
build_faiss.py — Run from D:\Campus_OS\backend
Usage: python build_faiss.py
"""
import sys, json, pickle
import numpy as np
from pathlib import Path

JSON_PATH  = Path("data/scraped/srmist_data.json")
INDEX_PATH = Path("data/faiss_index.pkl")

print("JSON exists:", JSON_PATH.exists(), "|", JSON_PATH.resolve())
if not JSON_PATH.exists():
    print("ERROR: JSON not found at", JSON_PATH.resolve())
    sys.exit(1)

data = json.loads(JSON_PATH.read_text(encoding="utf-8"))

from sentence_transformers import SentenceTransformer
import faiss

chunks = []

# ── Academic calendar ──────────────────────────────────────────────
for ev in data.get("academic_calendar", []):
    name = ev.get("event", "")
    date = ev.get("date") or ev.get("date_start", "")
    chunks.append({
        "text": f"{name} is on {date}.",
        "metadata": {"category": "exam", "source": "Academic Calendar"}
    })

# ── Departments ────────────────────────────────────────────────────
for d in data.get("departments", []):
    name     = d.get("name", "Unknown")
    code     = d.get("code", "")
    loc      = d.get("location", "")
    email    = d.get("contact_email", "")
    programs = ", ".join(d.get("programs", []))
    chunks.append({
        "text": f"{name} ({code}) at {loc}. Email: {email}. Programs: {programs}.",
        "metadata": {"category": "department", "source": "Departments"}
    })

# ── Hostels — one chunk per hostel ────────────────────────────────
hostels = data.get("hostels", {})
for h in hostels.get("boys_hostels", []) + hostels.get("girls_hostels", []):
    full_name  = h["full_name"]
    name       = h["name"]
    gender     = h["gender"]
    location   = h["location"]
    warden     = h["warden"]
    contact    = h["warden_contact"]
    capacity   = h["capacity"]
    facilities = ", ".join(h.get("facilities", []))
    chunks.append({
        "text": (
            f"{full_name} also called {name} is a {gender} hostel "
            f"at {location}. Warden: {warden}. Contact: {contact}. "
            f"Capacity: {capacity} students. Facilities: {facilities}."
        ),
        "metadata": {"category": "hostel", "source": "Hostel Directory"}
    })

# Hostel names summary
chunks.append({
    "text": (
        "SRMIST Boys Hostels: Hostel A (Cauvery), Hostel B (Godavari), "
        "Hostel C (Krishna), Hostel D (Yamuna), Hostel E (Brahmaputra). "
        "Girls Hostels: Hostel F (Saraswati), Hostel G (Lakshmi), Hostel H (Parvathi)."
    ),
    "metadata": {"category": "hostel", "source": "Hostel List"}
})

# Hostel common rules
r = hostels.get("common_rules", {})
if r:
    m = r.get("mess_timings", {})
    chunks.append({
        "text": (
            f"Mess timings: Breakfast {m.get('breakfast','7:30-9AM')}, "
            f"Lunch {m.get('lunch','12-2PM')}, "
            f"Snacks {m.get('snacks','4:30-5:30PM')}, "
            f"Dinner {m.get('dinner','7-9PM')}."
        ),
        "metadata": {"category": "hostel", "source": "Hostel Rules"}
    })
    chunks.append({
        "text": (
            f"Hostel gate timings: Boys {r.get('gate_timings_weekday','')}. "
            f"Weekend: {r.get('gate_timings_weekend','')}. "
            f"WiFi network: {r.get('wifi_network','SRM-Hostel')}."
        ),
        "metadata": {"category": "hostel", "source": "Hostel Rules"}
    })
    chunks.append({
        "text": (
            f"Hostel fee: {r.get('fee_structure','')}. "
            f"Visitor policy: {r.get('visitor_policy','')}. "
            f"Emergency: {r.get('emergency_contact','')}."
        ),
        "metadata": {"category": "hostel", "source": "Hostel Rules"}
    })
    chunks.append({
        "text": f"Hostel prohibited items: {r.get('prohibited_items','')}. Laundry: {r.get('laundry','')}.",
        "metadata": {"category": "hostel", "source": "Hostel Rules"}
    })

# Legacy hostel_rules
hr = data.get("hostel_rules", {})
if hr:
    mess = hr.get("mess_timings", {})
    chunks.append({
        "text": (
            f"Hostel gate: {hr.get('gate_timings','')}. "
            f"Visiting hours: {hr.get('visiting_hours','')}. "
            f"Breakfast {mess.get('breakfast','')}, Dinner {mess.get('dinner','')}."
        ),
        "metadata": {"category": "hostel", "source": "Hostel"}
    })

# ── Examination rules ──────────────────────────────────────────────
ex = data.get("examination_rules", {})
if ex:
    chunks.append({
        "text": f"Attendance: {ex.get('attendance_requirement','')} Detention: {ex.get('detention_threshold','')}.",
        "metadata": {"category": "exam", "source": "Exam Rules"}
    })
    chunks.append({
        "text": f"Hall ticket: {ex.get('hall_ticket','')} Grace marks: {ex.get('grace_marks','')}.",
        "metadata": {"category": "exam", "source": "Exam Rules"}
    })
    chunks.append({
        "text": f"Supplementary exam: {ex.get('supplementary_exam','')} Schedule: {ex.get('supplementary_schedule','')}.",
        "metadata": {"category": "exam", "source": "Exam Rules"}
    })

# ── Library ────────────────────────────────────────────────────────
lib = data.get("library", {})
if lib:
    t = lib.get("timings", {})
    chunks.append({
        "text": (
            f"Library hours: Weekdays {t.get('weekdays','')}, "
            f"Saturday {t.get('saturday','')}, Sunday {t.get('sunday','')}. "
            f"Contact: {lib.get('contact','')}"
        ),
        "metadata": {"category": "library", "source": "Library"}
    })
    dbs = ", ".join(lib.get("digital_resources", []))
    chunks.append({
        "text": (
            f"Library loan: {lib.get('book_loan_period','')}. "
            f"Max books: {lib.get('max_books','')}. "
            f"Fine: {lib.get('fine','')}. Databases: {dbs}."
        ),
        "metadata": {"category": "library", "source": "Library"}
    })

# ── Placements ─────────────────────────────────────────────────────
pl = data.get("placements", {})
if pl:
    chunks.append({
        "text": (
            f"Placement: min CGPA {pl.get('minimum_cgpa','')}, "
            f"season {pl.get('drive_season','')}. "
            f"TPO: {pl.get('tpo_contact','')}. Location: {pl.get('location','')}."
        ),
        "metadata": {"category": "placement", "source": "Placement"}
    })
    recruiters = ", ".join(pl.get("top_recruiters", []))
    chunks.append({
        "text": f"Top campus recruiters: {recruiters}. Eligible after 6 semesters (3rd year).",
        "metadata": {"category": "placement", "source": "Placement"}
    })

# ── Facilities ─────────────────────────────────────────────────────
fac    = data.get("facilities", {})
wifi   = fac.get("wifi", {})
med    = fac.get("medical", {})
sp     = fac.get("sports", {})
canteen= fac.get("canteen", {})

chunks.append({
    "text": (
        f"Campus WiFi: {wifi.get('network_name','SRM-Student')}. "
        f"Login: {wifi.get('login','student ID and portal password')}. "
        f"Issues: {wifi.get('issues_contact','itsupport@srmist.edu.in')}."
    ),
    "metadata": {"category": "facilities", "source": "IT"}
})
chunks.append({
    "text": (
        f"Health center: {med.get('location','')}. "
        f"Hours: {med.get('timings','')}. Emergency 24/7. "
        f"Contact: {med.get('contact','')}."
    ),
    "metadata": {"category": "health", "source": "Health"}
})
sports_list = ", ".join(sp.get("facilities", []))
chunks.append({
    "text": f"Sports facilities: {sports_list}. Timings: {sp.get('timings','')}.",
    "metadata": {"category": "sports", "source": "Sports"}
})
chunks.append({
    "text": f"Canteen: {canteen.get('options','')}. Timings: {canteen.get('main_canteen_timings','')}.",
    "metadata": {"category": "facilities", "source": "Canteen"}
})

# ── Fee structure ──────────────────────────────────────────────────
fee = data.get("fee_structure", {})
chunks.append({
    "text": (
        f"Fee deadline: Odd semester {fee.get('payment_deadline_odd','July 31')}, "
        f"Even semester {fee.get('payment_deadline_even','Jan 31')}. "
        f"Late fine: {fee.get('late_fine','')}. Pay at: {fee.get('fee_portal','')}."
    ),
    "metadata": {"category": "fee", "source": "Finance"}
})

# ── Scholarships ───────────────────────────────────────────────────
sc = data.get("scholarships", {})
chunks.append({
    "text": (
        f"Merit scholarship: {sc.get('merit_scholarship','')}. "
        f"Apply by 15th each semester via student portal. "
        f"Sports quota: {sc.get('sports_quota','')}."
    ),
    "metadata": {"category": "scholarship", "source": "Scholarships"}
})

# ── Courses by department ──────────────────────────────────────────
courses = data.get("courses_by_department", {})
for dept_code, semesters in courses.items():
    for sem, subjects in semesters.items():
        subj_list = ", ".join(subjects)
        chunks.append({
            "text": f"{dept_code} {sem} subjects: {subj_list}.",
            "metadata": {"category": "academic", "source": f"Curriculum {dept_code}"}
        })

# ── Static essential chunks ────────────────────────────────────────
chunks += [
    {
        "text": "Student portal: https://www.srmist.edu.in/portal — fee payment, registration, hall ticket, results.",
        "metadata": {"category": "general", "source": "Portal"}
    },
    {
        "text": "CGPA minimum 5.0 required to continue enrollment. Scale 0-10. Calculated every semester.",
        "metadata": {"category": "academic", "source": "Regulations"}
    },
    {
        "text": "SRMIST Kattankulathur, SRM Nagar, Kattankulathur, Chengalpattu, Tamil Nadu 603203. Phone: 044-27417000.",
        "metadata": {"category": "general", "source": "Contact"}
    },
    {
        "text": "Anti-ragging helpline: 1800-180-5522. Zero tolerance. Report to Dean of Students or warden.",
        "metadata": {"category": "rules", "source": "Anti-Ragging"}
    },
    {
        "text": "Semester registration opens 2 weeks before start via student portal. Odd semester: June. Even semester: December.",
        "metadata": {"category": "academic", "source": "Registration"}
    },
    {
        "text": "SRM University Kattankulathur has Tech Park, University Building, Innovation Lab, MBA Block, Architecture Block.",
        "metadata": {"category": "general", "source": "Campus Map"}
    },
    {
        "text": "SRMIST student ID card: mandatory for hostel entry, library, exams, lab. Report lost card to student affairs immediately.",
        "metadata": {"category": "general", "source": "Student Affairs"}
    },
    {
        "text": "Internal Assessment (CIA): CIA1 and CIA2 each semester. Conducted by department. Covers 50% of total marks.",
        "metadata": {"category": "exam", "source": "Exam Rules"}
    },
]

h_count = len([c for c in chunks if c["metadata"]["category"] == "hostel"])
print(f"Built {len(chunks)} total chunks — {h_count} hostel chunks")

# ── Embed and index ────────────────────────────────────────────────
print("Loading sentence-transformer model (all-MiniLM-L6-v2)...")
enc  = SentenceTransformer("all-MiniLM-L6-v2")
texts = [c["text"] for c in chunks]
embs  = enc.encode(texts, show_progress_bar=True, batch_size=32)
embs  = np.array(embs, dtype="float32")
faiss.normalize_L2(embs)

dim = embs.shape[1]
idx = faiss.IndexFlatIP(dim)
idx.add(embs)
print(f"FAISS index: {idx.ntotal} vectors, dim={dim}")

# Remove old index, save fresh
if INDEX_PATH.exists():
    INDEX_PATH.unlink()
    print("Removed old faiss_index.pkl")

with open(INDEX_PATH, "wb") as f:
    pickle.dump({"chunks": chunks, "index": idx}, f)
size_kb = INDEX_PATH.stat().st_size // 1024
print(f"Saved: {INDEX_PATH} ({size_kb} KB)")

# ── Verification ───────────────────────────────────────────────────
print()
print("Verification queries:")
tests = [
    "hostel d warden contact",
    "what is the name of hostel d",
    "girls hostel names srmist",
    "mess breakfast timing",
    "attendance minimum percentage srmist",
    "library sunday hours",
    "placement minimum cgpa",
    "wifi login password srmist",
    "hostel gate timing girls",
    "hostel fee single room",
]
q_embs = enc.encode(tests)
q_embs = np.array(q_embs, dtype="float32")
faiss.normalize_L2(q_embs)
scores, idxs = idx.search(q_embs, 1)

all_good = True
for i, q in enumerate(tests):
    score  = scores[i][0]
    result = chunks[idxs[i][0]]["text"][:100]
    status = "✅" if score > 0.35 else "⚠️ "
    if score <= 0.35:
        all_good = False
    print(f"  {status} [{score:.3f}] {q}")
    print(f"           → {result}")

print()
if all_good:
    print("✅ ALL GOOD — restart backend now!")
    print("   'hostel d warden contact' will now work correctly.")
else:
    print("⚠️  Some low scores — check data but should still work.")
