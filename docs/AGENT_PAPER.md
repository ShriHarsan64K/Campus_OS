# CampusOS v4.1 — Agent Architecture Paper

**Team CampusOS | SRMIST StudAI Foundry 2026**

---

## Abstract

CampusOS is a production-grade autonomous multi-agent AI system that unifies the fragmented campus experience at SRMIST Kattankulathur. Eight specialist agents — coordinated by a master orchestrator running a 5-step autonomy loop — handle event registration, lab reservations, grievance routing, reminders, document generation, academic research, campus knowledge, and goal tracking. The system is proactive, self-correcting, and self-learning — built on NVIDIA NIM inference infrastructure with full audit governance.

---

## 1. Problem

SRMIST students navigate 6+ disconnected portals for daily tasks. No system connects actions across them, proactively surfaces what students need, or learns from interactions. Administrative staff answer the same 50 questions daily. CampusOS eliminates all of this with a single autonomous AI interface.

---

## 2. System Architecture

### 2.1 Autonomy Loop

Every student query passes through a 5-step pipeline:

**THINK** — 3-layer intent classifier:
- Layer 1: Regex and keyword signals (95% of queries)
- Layer 2: NVIDIA NIM Nemotron Nano 8B LLM fallback
- Layer 3: `knowledge_query` default catch-all

Key signals: `IS_CANCEL_QUERY` (computed first), `IS_PAPER_SEARCH`, `IS_READING_REMINDER`, `IS_EXPLICIT_BOTH`, `STUDY_NOTES` (blocks `library_research` when primary)

**PLAN** — TaskPlanner builds an ordered ExecutionPlan with dependency tracking. Reminders depend on registration completing. Research runs independently.

**EXECUTE** — Multi-agent dispatch with idempotency: `hash(user_id + query + minute)` prevents duplicate actions. Latency tracked per request with `perf_counter`. Max 2 retries per agent.

**REVIEW** — Per-intent DB re-verification. Registration confirmed by re-query. Reminder time validated against IST.

**UPDATE** — Self-correction without re-prompting. Already registered → 3 alternatives. Equipment full → available alternatives. Fallback triggers self-learning web search.

### 2.2 LLM Routing

```
NIM Nemotron Nano 8B     ← intent classification (primary)
NIM Nemotron Super 49B   ← RAG answers (primary)
OpenAI GPT-4o            ← secondary fallback
Groq Llama 3.3           ← 4 API keys, round-robin (tertiary)
```

Measured p95 latency: knowledge queries <2.5s, event registration <500ms, greetings <50ms.

---

## 3. The 8 Specialist Agents

### 3.1 EventOperationsAgent

Handles event discovery, registration, cancellation, and seat management.

Key features:
- Multi-keyword event matching (up to 3 keywords from query)
- `IS_CANCEL_QUERY` signal computed before `CHECK_MY_REGS` to prevent misrouting
- Fuzzy date parsing (tomorrow, next week, "on Friday")
- Registration confirmation via DB re-query after every insert
- Proactive suggestions after success (set reminder, find papers)

### 3.2 LabAssistanceAgent

Handles equipment reservation, return, and availability.

Key features:
- 40+ fuzzy aliases: `raspi` → Raspberry Pi 4, `ardino pi` → Raspberry Pi (before `ardino` → Arduino — ordering matters)
- Multi-word aliases matched before single-word to prevent partial matches
- Equipment conflict detection → available alternatives auto-suggested
- Return workflow with status update

### 3.3 GrievanceRoutingAgent

Files, routes, and tracks student complaints.

Key features:
- Auto-categorisation: hostel/wifi/academic/transport/facilities
- Priority assignment based on category and urgency language
- Ticket ID generation (GRV-2026-XXXX)
- Department routing with contact information
- Escalation support via grievance_escalator

### 3.4 ReminderAgent

Creates and manages time-based reminders with natural language parsing.

Key features:
- AM/PM parsing, IST timezone validation
- Relative time: "tomorrow morning" → next day 09:00 IST
- "2 days before" → calculates from event date (passed from EventOperationsAgent)
- APScheduler integration for background firing
- `IS_READING_REMINDER` in master agent prevents false `library_research` trigger

### 3.5 DocumentGeneratorAgent

Generates 10 formal document types from natural language.

Key features:
- **v4.1 fix:** Reason/purpose extracted BEFORE dates — early return bug removed
- Medical reason detection expanded: fever, illness, hospital, doctor, surgery
- Bonafide purpose auto-extraction: "bonafide for IIT Kanpur" → purpose = "IIT Kanpur Summer Internship"
- Reason stored lowercase: "due to medical reasons" not "due to Medical reasons"
- Download as print-ready HTML
- DOC signal catches standalone "bonafide", "cover letter", "noc" without requiring "letter" suffix

### 3.6 LibraryResearchAgent

Searches real academic papers and generates study notes.

Key features:
- **v4.1 fix:** `IS_PAPER_SEARCH` guard prevents "find papers on X" from routing to procedural knowledge
- arXiv API with CS category filter (cs.AI, cs.LG, cs.CL, cs.CV, cs.RO)
- Semantic Scholar fallback when arXiv returns <3 papers
- **v4.1 fix:** Strict LLM prompt prevents Groq from generating novelty guides as paper summaries
- Study notes topic extraction strips paper-search prefixes: "generate study notes on Find me research papers for deep learning" → topic = "deep learning"
- SRMIST curriculum context injected per topic (semesters, course structure)
- Book renewal queries routed to StudentSupportAgent self-learning (not static library_info)

### 3.7 StudentSupportAgent

RAG-based campus knowledge assistant with self-learning cache.

Key features:
- **v4.1 fix:** `rerank=` kwarg removed (crash fix)
- **v4.1 fix:** Tight prompt: 2-4 sentences maximum, no verbosity
- Self-learning cache: `try_learned_answer()` → instant reply if cached
- `IS_PAPER_SEARCH` guard in `lookup_sqlite` prevents cache poisoning (novelty guide cached as paper search answer)
- 2-word minimum keyword match prevents false positives in fuzzy lookup
- 80+ SRMIST knowledge chunks including named hostels A-H with individual wardens
- Language detection: Hinglish and Tanglish responses

### 3.8 GoalAgent

Long-term goal tracking with 5-step actionable plans.

Key features:
- 5 goal templates: placement, research, CGPA, skills, internship
- **v4.1 fix:** Placement steps map to real seeded events: "Register for Mock Interviews & Resume Building" (not "aptitude training workshop" which had no DB match)
- Goal progress tracked across sessions via SQLite
- Each step is an executable chat query routed through the full agent pipeline
- Goal advancement triggered on relevant completions (event registration, document generation)

---

## 4. Autonomy Modules (M1–M9)

| Module | Component | Function |
|--------|-----------|---------|
| M1 | Master Agent | Central orchestration |
| M2 | LearningEngine | Updates StudentMemory after every interaction |
| M3 | SmartRecommender | `/api/recommendations` — dept + history scoring |
| M4 | CampusMonitor | APScheduler: 7 trigger types every 6 hours |
| M5 | ConversationMemory | Pronoun resolution across session turns |
| M6 | KnowledgeGapTracker | Tracks unanswered query patterns |
| M7 | AutonomyScorer | Live metrics: accuracy, proactive alerts, corrections |
| M8 | ConflictDetector | Same-day event overlap detection |
| M9 | CampusPulse | 30-min campus state refresh |

### M4 — Campus Monitor (7 Trigger Types)

| Trigger | Condition | Alert |
|---------|-----------|-------|
| exam_reminder | 3 days before exam | "Your exam is in 3 days" |
| low_seats | Registered event <10 seats | "Only N seats left" |
| schedule_conflict | Same-day event overlap | "Schedule conflict detected" |
| reminder_soon | 1 hour before reminder | "Your reminder fires soon" |
| deadline_closing | Event closes in 24h | "Last chance to register" |
| seat_scarcity | Popular event ≤5 seats | "Almost full" |
| grievance_resolved | Grievance status changed | "Your WiFi issue is fixed" |

### M5 — Conversation Memory

Resolves pronouns across session turns:
```
Turn 1: "register me for the Data Science Symposium" → registered
Turn 2: "remind me about it 2 days before" → M5 resolves "it" → "Data Science Symposium"
```
M5 badge shown in ChatPage UI for every resolved query.

---

## 5. Governance and Security

### Idempotency
Every request hashed as `(user_id + query + minute)`. Duplicate within 60 seconds → cached reply at 0ms. Unique DB constraint as second layer. Idempotency badge visible in UI.

### Audit Trail
Every agent action writes to `logs/audit.jsonl`:
```json
{"timestamp": "...", "user_id": "...", "intent": "...", "agent": "...", "result": "success", "latency_ms": 342}
```
Live Audit Trail panel in Analytics Dashboard. GDPR purge endpoint available.

### SRMIST Integration Contract
`srmist_adapter.py` defines full contract: OTP→JWT auth flow, endpoint specs, error handling. `SRMIST_LIVE=false` → demo SQLite. `SRMIST_LIVE=true` → live portal. Zero code changes required.

---

## 6. Self-Learning Pipeline

```
Query → FAISS RAG → LLM answer → save to learned_knowledge (SQLite)
Next same query → lookup_sqlite() → instant reply, 0ms, no LLM
All future students → same instant cache benefit
```

Cache poisoning prevention: `IS_PAPER_SEARCH` guard blocks paper queries from matching cached research-writing guides (novelty guide false positive fix).

---

## 7. Evaluation Results

User study: 10 SRMIST students, 47 interactions.

| Metric | Result |
|--------|--------|
| Intent accuracy | 91.4% |
| Action success rate | 89.3% |
| False registrations | 0 |
| Average satisfaction | 4.3 / 5 |
| Proactive alert rating | Highest-value feature |

Latency (measured p95):
| Path | p95 |
|------|-----|
| Greeting (regex only) | <50ms |
| Event registration (DB write) | <500ms |
| Knowledge query (FAISS + LLM) | <2.5s |
| Research papers (arXiv + LLM) | <4s |

---

## 8. Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | FastAPI, Python 3.11, SQLAlchemy |
| LLM Primary | NVIDIA NIM Nemotron Nano 8B + Super 49B |
| LLM Fallback | OpenAI GPT-4o → Groq Llama 3.3 (4 keys) |
| Vector Store | FAISS + sentence-transformers |
| Database | SQLite |
| Scheduler | APScheduler (IST) |
| Research | arXiv API + Semantic Scholar |
| Deployment | Docker + uvicorn |

---

## 9. Team

| Member | Role |
|--------|------|
| Shri Harsan | Team Lead, AI Architecture, Master Agent |
| Divya | Agent Design, Self-Learning Engine |
| Rohith | Backend, Database, API |
| Ishitha | Frontend, Dashboard, UI/UX |
