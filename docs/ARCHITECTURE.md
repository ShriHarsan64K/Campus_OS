# CampusOS v4.1 — Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      Frontend (React + Vite)                     │
│  Chat · Dashboard · Events · Lab · Library · Analytics · Goals  │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API (25+ endpoints)
┌────────────────────────────▼────────────────────────────────────┐
│                        FastAPI Backend                           │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                    Master Agent                           │   │
│  │         THINK → PLAN → EXECUTE → REVIEW → UPDATE         │   │
│  │  + Idempotency cache + Audit trail + Latency tracking    │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │ routes to                           │
│  ┌─────────────────────────▼────────────────────────────────┐   │
│  │                  8 Specialist Agents                      │   │
│  │  🎓 Student  🎫 Events  🔬 Lab   📋 Grievance            │   │
│  │  ⏰ Reminder  📄 Docs   📚 Library  🎯 Goal              │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │                                     │
│  ┌─────────────────────────▼────────────────────────────────┐   │
│  │                   Autonomy Modules                        │   │
│  │  M2: LearningEngine    M3: SmartRecommender              │   │
│  │  M4: CampusMonitor     M5: ConversationMemory            │   │
│  │  M7: AutonomyScorer    M9: CampusPulse                   │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │                                     │
│  ┌─────────────────────────▼────────────────────────────────┐   │
│  │                    Core Services                          │   │
│  │  LLM Manager (NIM→GPT4o→Groq) · FAISS · APScheduler     │   │
│  │  SQLite DB · Self-Learning Engine · SRMIST Adapter       │   │
│  │  Audit Logger · Conflict Detector · Task Planner         │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## LLM Routing

```
Query arrives
    ↓
NIM Nemotron Nano 8B  ← intent classification (primary)
    ↓ (if NIM down)
OpenAI GPT-4o         ← secondary
    ↓ (if GPT-4o down)
Groq Llama 3.3        ← 4 API keys, round-robin fallback

RAG answers → NIM Nemotron Super 49B
Creative/Docs → NIM meta/llama-3.3-70b-instruct
```

---

## Autonomy Loop Detail

### THINK
- 3-layer classifier: regex → NIM Nano 8B LLM → knowledge_query default
- 30+ intent types supported
- IS_CANCEL_QUERY, IS_PAPER_SEARCH, IS_READING_REMINDER, IS_EXPLICIT_BOTH signals
- Handles English, Hindi, Tamil, typos, GenZ slang
- M5 pronoun resolution runs BEFORE classification

### PLAN
- TaskPlanner creates ExecutionPlan with ordered steps
- Dependency tracking — reminders depend on registrations
- Complexity: simple / moderate / complex
- IS_EXPLICIT_BOTH allows both library_research + generate_study_notes

### EXECUTE
- Multi-intent sequential execution
- Max 2 retries per agent
- Idempotency: hash(user_id + query + minute) → cached reply at 0ms
- Latency tracked with perf_counter per request

### REVIEW
- Intent-specific validation per agent
- DB re-query after every write
- Duplicate detection and blocking

### UPDATE
- Self-correction without re-prompting
- Already registered → shows alternatives
- Equipment full → shows available
- Self-learning hook fires on fallback results

---

## Proactive Intelligence (M4 — Campus Monitor)

APScheduler runs 7 trigger checks every 6 hours per student:

| Trigger | Condition | Alert Type |
|---------|-----------|------------|
| Exam reminder | 3 days before exam | exam_reminder |
| Low event seats | Registered event < 10 seats | low_seats |
| Schedule conflict | Same-day event overlap | schedule_conflict |
| Reminder soon | 1 hour before reminder fires | reminder_soon |
| Deadline closing | Event closes in 24h, not registered | deadline_closing |
| Seat scarcity | Popular event ≤ 5 seats left | seat_scarcity |
| Grievance resolved | Grievance status changed to resolved | grievance_resolved |

---

## Self-Learning Pipeline

```
Student sends query
    ↓
M5: resolve_query() — resolves "it"/"that" to last entity
    ↓
Master Agent executes
    ↓
M2: update_after_query() — saves topic/time/intent to StudentMemory
    ↓
M5: conv_mem.add() — saves turn for future pronoun resolution
    ↓
Self-learning: answer cached in SQLite learned_knowledge table
    ↓
Next identical query → instant cache hit, no LLM call
```

---

## Integration Architecture

```
SRMIST Adapter (srmist_adapter.py)
    ↓
SRMIST_LIVE=false → SQLite (demo)
SRMIST_LIVE=true  → Live SRMIST ERP via OTP→JWT auth

Auth flow:
  POST /api/srmist/otp          → send OTP to student phone
  POST /api/srmist/verify       → verify OTP → get JWT token
  GET  /api/srmist/student/{id} → fetch live student data
  POST /api/srmist/action       → execute portal action
```

---

## Data Flow Example

```
User: "register me for the AI/ML Bootcamp and remind me about it 2 days before"

M5:    resolves nothing (no pronoun yet)
THINK: [event_registration, set_reminder]
PLAN:  Step1→EventOps (register), Step2→ReminderAgent (depends on Step1)
EXEC:  EventOps registers → gets event date 2026-03-31
       ReminderAgent sets reminder for 2026-03-29 09:00 AM IST
REVIEW: DB re-query confirms registration exists ✅
        Reminder time is in future ✅
UPDATE: status=completed_successfully
M2:    saves {topic: bootcamp, intent: event_registration} to StudentMemory
M5:    saves turn — next "it" resolves to "AI/ML Bootcamp"
Audit: writes {user, intent, result, latency_ms} to logs/audit.jsonl
```

---

## Audit and Governance

Every agent action writes to `logs/audit.jsonl`:
```json
{
  "timestamp": "2026-03-28T14:32:10",
  "user_id": "RA2512052010001",
  "intent": "event_registration",
  "agent": "EventOperationsAgent",
  "result": "success",
  "latency_ms": 342,
  "query_hash": "a3f9..."
}
```

GDPR purge: `DELETE /api/audit/purge?user_id=X`
Consent tracking: stored per session in SQLite
