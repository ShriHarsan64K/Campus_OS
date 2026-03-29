"""
CampusOS Vector Store — Real RAG Implementation
================================================
Uses sentence-transformers (local, free, no API key) to embed documents.
Uses FAISS for fast similarity search.

Startup flow:
  1. Load srmist_data.json
  2. Split into chunks
  3. Embed each chunk with sentence-transformers
  4. Store in FAISS index
  5. On query: embed query → find top-k similar chunks → return to LLM

Install (run once):
  pip install faiss-cpu sentence-transformers
"""

import json
import pickle
import logging
from pathlib import Path
from typing import List, Dict, Any

logger = logging.getLogger("campusos.vector_store")

# Paths
DATA_DIR   = Path(__file__).resolve().parent.parent.parent / "data"
INDEX_PATH = DATA_DIR / "faiss_index.pkl"
JSON_PATH  = DATA_DIR / "scraped" / "srmist_data.json"


class VectorStore:
    """
    Real vector store using FAISS + sentence-transformers.
    Falls back to keyword search if dependencies not installed.
    """

    def __init__(self):
        self._index     = None      # FAISS index
        self._chunks    = []        # list of {"text": str, "metadata": dict}
        self._encoder   = None      # sentence-transformers model
        self._ready     = False
        self._mode      = "uninitialized"
        self._build()

    # ─── Public API ────────────────────────────────────────────────

    def search(self, query: str, top_k: int = 3, filter: dict = None) -> List[Dict]:
        """
        Search for most relevant documents.
        Returns list of { text, score, metadata }.
        """
        if not self._ready or not self._chunks:
            return self._keyword_fallback(query, top_k)

        if self._mode == "faiss":
            return self._faiss_search(query, top_k, filter)
        else:
            return self._keyword_fallback(query, top_k)

    def upsert(self, id: str, embedding: list, metadata: dict, text: str):
        """Add a document (used by populate scripts)."""
        self._chunks.append({"id": id, "text": text, "metadata": metadata})

    def add_documents(self, docs: list):
        """
        Add new documents to FAISS index at runtime.
        Used by self_learning_engine to persist learned knowledge.
        Each doc: {"text": str, "metadata": dict}
        """
        if not docs:
            return
        for doc in docs:
            self._chunks.append({
                "text":     doc.get("text", ""),
                "metadata": doc.get("metadata", {}),
            })
        # Rebuild FAISS index if running in FAISS mode
        if self._mode == "faiss" and self._encoder is not None:
            try:
                import faiss, numpy as np
                new_texts = [doc.get("text", "") for doc in docs]
                new_embs  = self._encoder.encode(new_texts, show_progress_bar=False)
                new_embs  = np.array(new_embs, dtype="float32")
                faiss.normalize_L2(new_embs)
                self._index.add(new_embs)
                self._save_cached_index()
                logger.info(f"add_documents: added {len(docs)} docs to FAISS — total {len(self._chunks)}")
            except Exception as e:
                logger.warning(f"add_documents FAISS rebuild failed: {e} — chunks added, index not updated")
        else:
            logger.info(f"add_documents: {len(docs)} docs added to keyword store")

    def get_stats(self) -> dict:
        return {
            "mode":        self._mode,
            "ready":       self._ready,
            "total_chunks": len(self._chunks),
        }

    # ─── Build Index ───────────────────────────────────────────────

    def _build(self):
        """Build the vector index on startup."""
        # Try to load cached index first
        if INDEX_PATH.exists():
            if self._load_cached_index():
                return

        # Build from srmist_data.json
        chunks = self._load_chunks_from_json()
        if not chunks:
            logger.warning("⚠️  No data to index. VectorStore in keyword-only mode.")
            self._mode  = "keyword"
            self._ready = True
            return

        self._chunks = chunks

        # Try FAISS
        if self._try_build_faiss(chunks):
            return

        # Fallback: keyword only
        logger.info("📝 VectorStore running in keyword-search mode (install faiss-cpu + sentence-transformers for full RAG)")
        self._mode  = "keyword"
        self._ready = True

    def _try_build_faiss(self, chunks: List[Dict]) -> bool:
        """Attempt to build FAISS index. Returns True if successful."""
        try:
            import faiss
            from sentence_transformers import SentenceTransformer
            import numpy as np

            logger.info("🔧 Building FAISS index with sentence-transformers...")

            # Load encoder (downloads once, cached locally)
            self._encoder = SentenceTransformer("all-MiniLM-L6-v2")

            # Embed all chunks
            texts      = [c["text"] for c in chunks]
            embeddings = self._encoder.encode(texts, show_progress_bar=False)
            embeddings = np.array(embeddings, dtype="float32")

            # Normalise for cosine similarity
            faiss.normalize_L2(embeddings)

            # Build flat index (exact search — good for our dataset size)
            dim          = embeddings.shape[1]
            self._index  = faiss.IndexFlatIP(dim)   # Inner Product = cosine after normalisation
            self._index.add(embeddings)

            # Cache to disk
            self._save_cached_index()

            self._mode  = "faiss"
            self._ready = True
            logger.info(f"✅ FAISS index built: {len(chunks)} chunks, dim={dim}")
            return True

        except ImportError as e:
            logger.warning(f"⚠️  FAISS/sentence-transformers not installed ({e}). Run: pip install faiss-cpu sentence-transformers")
            return False
        except Exception as e:
            logger.error(f"❌ FAISS build failed: {e}")
            return False

    # ─── FAISS Search ──────────────────────────────────────────────

    def _faiss_search(self, query: str, top_k: int, filter: dict = None) -> List[Dict]:
        """Vector similarity search using FAISS."""
        try:
            import numpy as np
            import faiss

            # Embed query
            q_emb = self._encoder.encode([query], show_progress_bar=False)
            q_emb = np.array(q_emb, dtype="float32")
            faiss.normalize_L2(q_emb)

            # Search
            k = min(top_k * 3, len(self._chunks))   # fetch more, then filter
            scores, indices = self._index.search(q_emb, k)

            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self._chunks):
                    continue
                chunk = self._chunks[idx]

                # Apply metadata filter if provided
                if filter:
                    meta = chunk.get("metadata", {})
                    if not all(meta.get(k) == v for k, v in filter.items()):
                        continue

                results.append({
                    "text":     chunk["text"],
                    "score":    float(score),
                    "metadata": chunk.get("metadata", {}),
                })

                if len(results) >= top_k:
                    break

            return results

        except Exception as e:
            logger.error(f"FAISS search failed: {e}")
            return self._keyword_fallback(query, top_k)

    # ─── Keyword Fallback ──────────────────────────────────────────

    def _keyword_fallback(self, query: str, top_k: int) -> List[Dict]:
        """Simple keyword-based search when FAISS unavailable."""
        if not self._chunks:
            return []

        query_words = set(query.lower().split())
        scored = []

        for chunk in self._chunks:
            text_words = set(chunk["text"].lower().split())
            overlap    = len(query_words & text_words)
            if overlap > 0:
                scored.append((overlap, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {"text": c["text"], "score": s / 10.0, "metadata": c.get("metadata", {})}
            for s, c in scored[:top_k]
        ]

    # ─── Load JSON Data ────────────────────────────────────────────

    def _load_chunks_from_json(self) -> List[Dict]:
        """Convert srmist_data.json into indexable text chunks."""
        if not JSON_PATH.exists():
            logger.warning(f"⚠️  {JSON_PATH} not found")
            return []

        try:
            data   = json.loads(JSON_PATH.read_text(encoding="utf-8"))
            chunks = []

            # Academic calendar
            for event in data.get("academic_calendar", []):
                name     = event.get("event", "")
                date_str = event.get("date") or event.get("date_start", "")
                date_end = event.get("date_end", "")
                text     = f"{name} is scheduled for {date_str}"
                if date_end:
                    text += f" to {date_end}"
                text += "."
                chunks.append({"text": text, "metadata": {"category": "academic_calendar", "source": "Academic Calendar 2026"}})

            # Departments
            for dept in data.get("departments", []):
                text = (
                    f"{dept.get('name')} ({dept.get('code')}) is located at {dept.get('location')}. "
                    f"Contact email: {dept.get('contact_email')}. "
                    f"Programs offered: {', '.join(dept.get('programs', []))}."
                )
                chunks.append({"text": text, "metadata": {"category": "department", "source": "Department Directory"}})

            # Hostel rules
            hostel = data.get("hostel_rules", {})
            if hostel:
                chunks.append({"text": f"Hostel visiting hours: {hostel.get('visiting_hours')}. {hostel.get('visitor_policy', '')}", "metadata": {"category": "hostel", "source": "Hostel Guidelines"}})
                chunks.append({"text": f"Hostel gate timings: {hostel.get('gate_timings', '')}", "metadata": {"category": "hostel", "source": "Hostel Guidelines"}})
                mess = hostel.get("mess_timings", {})
                chunks.append({"text": f"Mess timings — Breakfast: {mess.get('breakfast')}, Lunch: {mess.get('lunch')}, Dinner: {mess.get('dinner')}.", "metadata": {"category": "hostel", "source": "Hostel Guidelines"}})
                chunks.append({"text": f"Prohibited items in hostel: {hostel.get('prohibited_items', '')}. Warden contact: {hostel.get('warden_contact', '')}", "metadata": {"category": "hostel", "source": "Hostel Guidelines"}})

            # Examination rules
            exam = data.get("examination_rules", {})
            if exam:
                chunks.append({"text": f"Attendance requirement: {exam.get('attendance_requirement', '')} Detention: {exam.get('detention_threshold', '')}", "metadata": {"category": "exam", "source": "Examination Regulations"}})
                chunks.append({"text": f"Supplementary exam: {exam.get('supplementary_exam', '')} Schedule: {exam.get('supplementary_schedule', '')}", "metadata": {"category": "exam", "source": "Examination Regulations"}})
                chunks.append({"text": f"Hall ticket: {exam.get('hall_ticket', '')} Grace marks: {exam.get('grace_marks', '')}", "metadata": {"category": "exam", "source": "Examination Regulations"}})

            # Library
            lib = data.get("library", {})
            if lib:
                timings = lib.get("timings", {})
                chunks.append({"text": f"Library timings: Weekdays {timings.get('weekdays')}, Saturday {timings.get('saturday')}, Sunday {timings.get('sunday')}. Books: {lib.get('physical_books')}.", "metadata": {"category": "library", "source": "Library Handbook"}})
                chunks.append({"text": f"Library e-resources: {', '.join(lib.get('digital_resources', []))}. Access: {lib.get('ebook_access')}", "metadata": {"category": "library", "source": "Library Handbook"}})
                chunks.append({"text": f"Library rules: Loan period {lib.get('book_loan_period')}. Max books: {lib.get('max_books')}. Fine: {lib.get('fine')}.", "metadata": {"category": "library", "source": "Library Handbook"}})

            # Placements
            place = data.get("placements", {})
            if place:
                chunks.append({"text": f"Placement cell contact: {place.get('tpo_contact')}, located at {place.get('location')}. Minimum CGPA required: {place.get('minimum_cgpa')}. Drive season: {place.get('drive_season')}.", "metadata": {"category": "placement", "source": "Placement Cell"}})
                chunks.append({"text": f"Top recruiters at SRMIST: {', '.join(place.get('top_recruiters', []))}.", "metadata": {"category": "placement", "source": "Placement Cell"}})

            # Facilities
            fac = data.get("facilities", {})
            sports = fac.get("sports", {})
            if sports:
                chunks.append({"text": f"Sports facilities at SRMIST: {', '.join(sports.get('facilities', []))}. Open {sports.get('timings')}.", "metadata": {"category": "facilities", "source": "Campus Facilities"}})
            medical = fac.get("medical", {})
            if medical:
                chunks.append({"text": f"Health center: {medical.get('location')}. Timings: {medical.get('timings')}. Emergency: {medical.get('emergency')}. Contact: {medical.get('contact')}", "metadata": {"category": "facilities", "source": "Campus Facilities"}})
            wifi = fac.get("wifi", {})
            if wifi:
                chunks.append({"text": f"Campus WiFi network: {wifi.get('network_name')}. Login with {wifi.get('login')}. Coverage: {wifi.get('coverage')}. IT support: {wifi.get('issues_contact')}", "metadata": {"category": "facilities", "source": "Campus Facilities"}})
            canteen = fac.get("canteen", {})
            if canteen:
                chunks.append({"text": f"Canteen: {canteen.get('options')}. Main canteen timings: {canteen.get('main_canteen_timings')}.", "metadata": {"category": "facilities", "source": "Campus Facilities"}})

            # Fee structure
            fee = data.get("fee_structure", {})
            if fee:
                chunks.append({"text": f"Fee payment deadline: Odd semester by {fee.get('payment_deadline_odd')}, Even semester by {fee.get('payment_deadline_even')}. Late fine: {fee.get('late_fine')}. Payment modes: {fee.get('payment_modes')}.", "metadata": {"category": "fee", "source": "Fee Structure"}})

            # Scholarships
            scholar = data.get("scholarships", {})
            if scholar:
                chunks.append({"text": f"Merit scholarship: {scholar.get('merit_scholarship')}. Application: {scholar.get('application')}. Sports quota: {scholar.get('sports_quota')}.", "metadata": {"category": "scholarship", "source": "Scholarships"}})

            # Static important chunks
            chunks.append({"text": "Semester registration opens 2 weeks before the start of each semester via the student portal. Odd semester registration: June. Even semester registration: December. Portal: https://www.srmist.edu.in/portal", "metadata": {"category": "academic", "source": "Academic Calendar"}})
            chunks.append({"text": "CGPA is calculated on a 10-point scale. Minimum CGPA of 5.0 required to continue enrollment. Each subject carries credit points.", "metadata": {"category": "academic", "source": "Academic Regulations"}})

            # ── EXPANDED SRMIST KNOWLEDGE BASE ──────────────────────
            # Academic policies
            chunks += [
                {"text": "Internal assessment marks: Each subject has 3 internal assessments. Internal 1 covers units 1-2, Internal 2 covers units 3-4, Internal 3 covers unit 5. Best 2 out of 3 are considered. Internal marks contribute 40% to total.", "metadata": {"category": "academic", "source": "Assessment Policy"}},
                {"text": "Model exam is conducted before end semester exams. It is mandatory to attend model exam. Students must score minimum 35% in model exam to appear for end semester exams.", "metadata": {"category": "exam", "source": "Examination Policy"}},
                {"text": "Re-totalling and revaluation: Students can apply for re-totalling within 2 weeks of result publication. Fee: Rs 500 per subject. Revaluation: Rs 1000 per subject. Apply through student portal.", "metadata": {"category": "exam", "source": "Examination Policy"}},
                {"text": "Arrear clearance: Students with arrears must clear them within 2 years. More than 4 arrears may result in academic probation. Arrear exams are conducted in January and July.", "metadata": {"category": "exam", "source": "Examination Policy"}},
                {"text": "Project work: Final year students must submit project proposal by August. Mid-term review in October. Final submission and viva in April. Project carries 6 credits.", "metadata": {"category": "academic", "source": "Project Guidelines"}},
                {"text": "Internship: 3rd year students must complete 45-day internship during summer vacation (May-June). Internship report to be submitted by July 15. 2 credits awarded.", "metadata": {"category": "academic", "source": "Internship Policy"}},
                {"text": "Certificate courses: SRMIST offers value-added certificate courses through NPTEL, Coursera. Students can earn up to 2 extra credits. Registration via student portal.", "metadata": {"category": "academic", "source": "Certificate Courses"}},
            ]

            # Hostel detailed
            chunks += [
                {"text": "Hostel block allocation: Boys hostels - Himalaya, Aravali, Vindhya blocks. Girls hostels - Nilgiri, Sahyadri, Cauvery blocks. Room allocation done before semester start.", "metadata": {"category": "hostel", "source": "Hostel Manual"}},
                {"text": "Hostel fees: Single occupancy Rs 120,000/year. Double occupancy Rs 85,000/year. Fees include accommodation and mess. Payment due by June 30 (odd semester) and December 31 (even semester).", "metadata": {"category": "hostel", "source": "Hostel Fee Structure"}},
                {"text": "Hostel leave process: Day scholars can visit 8am-8pm. Outpass for students: available from warden office for approved visits. Night out requires parent consent.", "metadata": {"category": "hostel", "source": "Hostel Guidelines"}},
                {"text": "Hostel complaints: For maintenance issues (water, electricity, furniture), submit request at hostel office or call warden. Emergency maintenance: 044-2745-2000. Response time: 24-48 hours.", "metadata": {"category": "hostel", "source": "Hostel Support"}},
            ]

            # Transport
            chunks += [
                {"text": "Bus routes: SRMIST operates 50+ bus routes covering Chennai, Kancheepuram, Chengalpattu. Route details at transport office, Block 1 Room 101.", "metadata": {"category": "transport", "source": "Transport Office"}},
                {"text": "Bus pass: Semester bus pass available at transport office. Cost Rs 8,000-12,000 per semester depending on route. Apply 2 weeks before semester start. Required documents: ID card, address proof.", "metadata": {"category": "transport", "source": "Transport Office"}},
                {"text": "Transport complaints: Bus delays or route issues - contact transport coordinator at transport@srmist.edu.in or call 044-2745-2020. Emergency contact: 9840XXXXXX.", "metadata": {"category": "transport", "source": "Transport Support"}},
            ]

            # Student services
            chunks += [
                {"text": "Bonafide certificate: Available from student affairs office, Admin Block. Required documents: student ID. Processing time: 2 working days. Fee: Rs 50. Used for bank accounts, passport, etc.", "metadata": {"category": "documents", "source": "Student Affairs"}},
                {"text": "NOC (No Objection Certificate): Apply at Dean's office. Required for external competitions, internships, industrial visits. Submit application 1 week before event.", "metadata": {"category": "documents", "source": "Student Affairs"}},
                {"text": "Transfer certificate: Apply at registrar office on last day of study. Documents required: all semester mark sheets, ID card, fee clearance. Processing: 7 days.", "metadata": {"category": "documents", "source": "Registrar Office"}},
                {"text": "Student ID card: Lost ID can be replaced at Admin Block. Cost: Rs 200. Processing time: 3 days. Temporary ID valid for 1 week given immediately.", "metadata": {"category": "student_services", "source": "Admin Office"}},
            ]

            # Exams detailed
            chunks += [
                {"text": "End semester exam schedule: Theory exams conducted in November-December (odd semester) and April-May (even semester). Practical exams 1 week before theory. Schedule published 4 weeks in advance.", "metadata": {"category": "exam", "source": "Examination Schedule"}},
                {"text": "Mid-term exams (Internal Assessment): Internal 1 - August 15-20, 2026. Internal 2 - October 10-15, 2026. No separate hall ticket required. Attendance mandatory.", "metadata": {"category": "exam", "source": "Exam Calendar 2026"}},
                {"text": "End semester exams 2026: November 20 to November 30, 2026. Hall ticket available 1 week before exams via student portal. Minimum 75% attendance required to write exams.", "metadata": {"category": "exam", "source": "Exam Calendar 2026"}},
                {"text": "Grade system: O (Outstanding) 91-100, A+ (Excellent) 81-90, A (Very Good) 71-80, B+ (Good) 61-70, B (Above Average) 51-60, C (Average) 45-50, P (Pass) 40-44, F (Fail) below 40.", "metadata": {"category": "academic", "source": "Grading System"}},
            ]

            # Lab and facilities detailed
            chunks += [
                {"text": "Computer labs: Available in Tech Park floors 1-4. Open 8am-8pm on weekdays, 9am-5pm on weekends. Login with student ID and password. Lab booking for projects via lab assistant.", "metadata": {"category": "lab", "source": "Lab Manual"}},
                {"text": "Research labs: AI/ML lab (Room 401), IoT lab (Room 305), Cybersecurity lab (Room 203). Access requires faculty permission. Booking via department office.", "metadata": {"category": "lab", "source": "Lab Manual"}},
                {"text": "Equipment reservation policy: Maximum 3 items per student. Reservation period: 7 days. Late return fine: Rs 50/day. Damaged equipment: replacement cost charged.", "metadata": {"category": "lab", "source": "Lab Policy"}},
            ]

            # Clubs and activities
            chunks += [
                {"text": "Student clubs at SRMIST: 50+ active clubs including coding (CodeChef Chapter), robotics (SRM Robotics Club), cultural (Aaroha), entrepreneurship (E-Cell), IEEE Student Branch, ACM Chapter.", "metadata": {"category": "clubs", "source": "Student Activities"}},
                {"text": "Club membership: Join clubs at the beginning of each semester during club expo (first 2 weeks). Most clubs are free to join. Some technical clubs require skill assessment.", "metadata": {"category": "clubs", "source": "Student Activities"}},
                {"text": "Inter-college fest: Aaroha (cultural), TechXCellence (technical), SRM Model UN. Registration opens 1 month before event. Participants get certificates and prizes.", "metadata": {"category": "events", "source": "Student Activities"}},
            ]

            # Financial
            chunks += [
                {"text": "Tuition fee 2026: B.Tech Rs 2,50,000/year (approx, varies by program). M.Tech Rs 1,80,000/year. Payment modes: online portal, DD, NEFT. Fee structure varies by program.", "metadata": {"category": "fee", "source": "Fee Structure 2026"}},
                {"text": "Education loan: SRMIST has tie-ups with SBI, Indian Bank, Canara Bank for education loans. Contact SBI branch inside campus or student finance office at Admin Block.", "metadata": {"category": "fee", "source": "Finance Office"}},
                {"text": "Scholarship deadline: Merit scholarship applications open June 1, deadline July 15. SC/ST scholarship: government portal application required. Sports scholarship: apply to sports office.", "metadata": {"category": "scholarship", "source": "Scholarship Office"}},
            ]

            # Health and wellness
            chunks += [
                {"text": "Student counseling: Free counseling services available at Student Wellness Center, Ground Floor, Admin Block. Appointments: wellness@srmist.edu.in. Walk-in: Monday-Friday 10am-4pm.", "metadata": {"category": "wellness", "source": "Student Wellness"}},
                {"text": "Gym and fitness: Gymnasium open to all students. Timings 6am-8am and 5pm-8pm. Annual membership Rs 2000. Located near sports complex.", "metadata": {"category": "wellness", "source": "Sports Complex"}},
                {"text": "COVID/health protocols: Students with fever/illness should report to health center. Medical leave can be approved by health officer. Documents required for extended leave.", "metadata": {"category": "health", "source": "Health Center"}},
            ]

            logger.info(f"✅ Loaded {len(chunks)} chunks from srmist_data.json (expanded knowledge base)")
            return chunks

        except Exception as e:
            logger.error(f"Failed to load srmist_data.json: {e}")
            return []

    # ─── Cache ─────────────────────────────────────────────────────

    def _save_cached_index(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(INDEX_PATH, "wb") as f:
                pickle.dump({"chunks": self._chunks, "index": self._index}, f)
            logger.info(f"💾 FAISS index cached to {INDEX_PATH}")
        except Exception as e:
            logger.warning(f"Failed to cache index: {e}")

    def _load_cached_index(self) -> bool:
        try:
            import faiss
            from sentence_transformers import SentenceTransformer

            with open(INDEX_PATH, "rb") as f:
                cached = pickle.load(f)

            self._chunks  = cached["chunks"]
            self._index   = cached["index"]
            self._encoder = SentenceTransformer("all-MiniLM-L6-v2")
            self._mode    = "faiss"
            self._ready   = True
            logger.info(f"✅ FAISS index loaded from cache ({len(self._chunks)} chunks)")
            return True
        except Exception:
            return False


# Global singleton
vector_store = VectorStore()