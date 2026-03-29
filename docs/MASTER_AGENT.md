# Master Agent — v4.1 Specification

**File:** `backend/app/agents/master_agent.py`
**Role:** Central orchestrator — routes all student queries through the full 5-step autonomy loop

---

## Overview

The Master Agent is the brain of CampusOS. Every chat message passes through it — no specialist agent is ever called directly. It classifies intent, resolves pronouns via M5, plans execution, delegates to the correct agents, validates results, and self-corrects on failure.

**New in v4.1:** Idempotency cache, latency instrumentation, M2/M5 wiring, audit trail, SRMIST adapter integration, IS_READING_REMINDER, IS_EXPLICIT_BOTH, IS_CANCEL_QUERY signals.

---

## Autonomy Loop

### 1. THINK — Intent Classification

```
Input:  Raw student query (after M5 pronoun resolution)
Output: List of intents

3-layer classifier:
  Layer 1: Regex + keyword signals (handles ~95% of queries)
  Layer 2: NIM Nemotron Nano 8B LLM fallback
  Layer 3: knowledge_query default (catch-all)
```

**Key signals computed before routing:**

| Signal | Purpose |
|--------|---------|
| `IS_CANCEL_QUERY` | Computed first — blocks event registration misroute |
| `IS_PAPER_SEARCH` | "find/search/papers on" → library_research only |
| `IS_READING_REMINDER` | "remind me to read papers" → set_reminder only, NOT library_research |
| `IS_EXPLICIT_BOTH` | "find papers AND study notes" → both intents allowed |
| `IS_ACTUAL_PAPER_SEARCH` | Blocks library_research when STUDY_NOTES is primary intent |
| `STUDY_NOTES` | Blocks library_research from being added when notes is primary |
| `DOC` | Includes bonafide/cover letter/NOC standalone keywords |

**30+ supported intents:**

| Intent | Triggers |
|--------|---------|
| `event_registration` | "register me for", "sign me up", "book for" |
| `event_cancellation` | "cancel my registration" — IS_CANCEL_QUERY computed FIRST |
| `check_registrations` | "my events", "what I registered" |
| `list_events` | "show events", "what's happening", "events aaj" |
| `lab_reservation` | "reserve raspi", "book arduino", "get microscope" |
| `return_equipment` | "return", "give back" equipment |
| `list_equipment` | "show lab equipment", "available devices" |
| `submit_grievance` | "complaint", "issue", "not working", "broken" |
| `list_grievances` | "my tickets", "my complaints" |
| `set_reminder` | "remind me", "reminder for" |
| `list_reminders` | "my reminders", "show reminders" |
| `generate_document` | "generate bonafide/NOC/leave letter" — includes standalone "bonafide" |
| `library_research` | "find papers on", "search research" — blocked when STUDY_NOTES primary |
| `generate_study_notes` | "study notes on", "notes for" — blocks library_research |
| `library_info` | "library timings", "library hours" — NOT borrow/renew (those→knowledge_query) |
| `knowledge_query` | Campus Q&A, hostel, attendance, renewal procedures |
| `goal_setting` | "i want to get placed", "i want to publish" |
| `check_goal` | "my goal", "goal progress" |

---

### 2. PLAN — TaskPlanner

```
Input:  List of intents
Output: ExecutionPlan with ordered PlanStep objects

Dependency rules:
  set_reminder   → depends on event_registration completing first
  library_research → independent (runs in parallel)
  generate_study_notes → independent

Complexity:
  1 step  → simple
  2-3     → moderate
  4+      → complex
```

---

### 3. EXECUTE — Multi-Agent Dispatch

```python
# Idempotency check (NEW in v4.1)
_idem_key = hash(f"{user_id}:{query}:{minute}")
if _idem_key in _idem_cache:
    return cached_response  # 0ms, no DB write

# Latency tracking (NEW in v4.1)
t0 = perf_counter()

for intent in intents:
    agent = self._get_agent(intent)
    agent.set_user_context(user_id, student_name, student_email)
    result = agent.execute(request)

latency_ms = int((perf_counter() - t0) * 1000)
```

---

### 4. REVIEW — Validation

Per-intent checks before returning response:
- `event_registration` — DB re-query confirms row exists
- `set_reminder` — time is in future IST
- `submit_grievance` — ticket ID generated, department assigned
- `generate_document` — document_id exists, file saved

---

### 5. UPDATE — Self-Correction

| Failure | Self-correction |
|---------|----------------|
| Already registered | Shows 3 alternative events |
| Equipment full | Shows available alternatives in same category |
| Event not found | Lists all upcoming events |
| Result failed + library_research intent | Triggers SelfLearningEngine web search |

**Proactive suggestions after success:**
- After event registration → "Set a reminder" + "Find research papers"
- After lab reservation → "View my reservations" + "Find tutorials"
- After library research → "Generate study notes" + "Set reminder to read"
- After document → "Generate bonafide certificate" + "Generate NOC letter"

---

## M2 + M5 Wiring (NEW in v4.1)

```python
# Before routing — M5 pronoun resolution
resolved_query = conv_mem.resolve_query(query, user_id)
meta["query_resolved"] = resolved_query  # shown as badge in UI

# After execution — M2 learning update
learning_engine.update_after_query(
    user_id=user_id,
    query=resolved_query,
    intent=intent,
    result=result,
)

# M5 conversation turn saved
conv_mem.add(user_id, role="user",    content=resolved_query)
conv_mem.add(user_id, role="assistant", content=final_message)
```

---

## Audit Trail (NEW in v4.1)

Every response writes to `logs/audit.jsonl`:
```json
{
  "timestamp": "2026-03-28T14:32:10",
  "user_id": "RA2512052010001",
  "query_hash": "a3f9c2...",
  "intent": "event_registration",
  "agent": "EventOperationsAgent",
  "result": "success",
  "latency_ms": 342,
  "idempotent_replay": false
}
```

---

## DOC Signal — Bonafide Fix (v4.1)

The DOC signal now catches all bonafide variants:
```python
DOC = (not _how_to) and (has_re([
    r"(generate|create|make|write|draft).{0,25}(letter|certificate|noc|schedule)",
    r"(generate|create|make).{0,30}(bonafide|bona fide|noc)",
    r"(bonafide|bona fide).{0,30}(for|from|iit|nit|company|internship)",
    r"\bbonafide\b|\bbona fide\b",   # standalone = always document
]) or has([
    "bonafide", "bona fide", "cover letter", "resume letter",
    "noc letter", "leave letter", "experience letter",
]))
```

---

## Autonomy Trace (UI Display)

```json
{
  "steps": [
    {"action": "THINK",   "details": {"intents": ["event_registration"], "confidence": 0.95}},
    {"action": "PLAN",    "details": {"plan_summary": "[SIMPLE] 1 step"}},
    {"action": "EXECUTE", "details": {"delegating_to": "EventOperationsAgent"}},
    {"action": "REVIEW",  "details": {"passed": true, "quality": "good"}},
    {"action": "UPDATE",  "details": {"status": "completed_successfully"}}
  ]
}
```
