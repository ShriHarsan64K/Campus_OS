# Student Support Agent — v4.1 Specification

**File:** `backend/app/agents/student_support.py`
**Role:** RAG-based campus knowledge assistant with self-learning cache

---

## Overview

The StudentSupportAgent answers any campus-related question using FAISS vector search over 80+ SRMIST knowledge chunks. It also powers the self-learning pipeline — after answering a query, it caches the answer permanently so future identical queries are served instantly with no LLM call.

**New in v4.1:** Self-learning cache wired in (`try_learned_answer` → instant reply), tight RAG prompt (2-4 sentences, no verbosity), rerank kwarg removed (crash fix), borrow/renew/return queries now routed here instead of library_info.

---

## Handled Intents

| Intent | Description |
|--------|-------------|
| `knowledge_query` | General campus questions |
| `academic_info` | Academic rules, attendance, grading |
| `general_question` | Anything not handled by other agents |
| `campus_info` | Facilities, locations, timings |

**Now also handles (v4.1):**
- "how do i renew a library book" — answers from FAISS + caches
- "library book renewal" — instant cache hit on second ask
- "how to borrow a book from library" — procedural knowledge_query

---

## Self-Learning Pipeline (v4.1)

```python
def execute(self, request):
    # 1. Check self-learning cache first
    learned_answer = self_learning_engine.try_learned_answer(query, self.db)
    if learned_answer:
        # Instant reply — no FAISS, no LLM
        return {
            "success": True,
            "message": "Answered via self-learning",
            "data": {"answer": learned_answer, "source": "learned_cache"}
        }

    # 2. FAISS RAG search
    docs = self.vector_store.search(query, top_k=4)

    # 3. LLM with tight prompt (2-4 sentences)
    answer = self.llm_manager.query(prompt, task_type="rag", temperature=0.2, max_tokens=600)

    # 4. If low confidence → trigger self-learning web search
    if confidence < 0.65:
        learn_result = self_learning_engine.learn_and_answer(query, ...)
        # Saves to SQLite learned_knowledge + FAISS
```

---

## Self-Learning Cache (lookup_sqlite)

```python
def lookup_sqlite(self, query, db):
    # 1. Exact match
    row = session.execute("SELECT answer FROM learned_knowledge WHERE question=:q")
    if row: return row[0]

    # 2. Smart keyword match (2-word minimum — prevents false positives)
    # IS_PAPER_SEARCH guard: never match paper queries to cached research writing guides
    IS_PAPER_SEARCH = any(w in query.lower() for w in [
        "find paper", "papers on", "find research", "research paper", "research on"
    ])
    if IS_PAPER_SEARCH:
        return None  # Force fresh arXiv lookup

    # 3. Two-word overlap match for non-paper queries
    words = [w for w in query.lower().split() if len(w) > 3]
    for i in range(len(words) - 1):
        pattern = f"%{words[i]}%{words[i+1]}%"
        row = session.execute("SELECT answer FROM learned_knowledge WHERE question LIKE :p")
        if row: return row[0]
```

---

## RAG Pipeline

```
Student Query
    ↓
Self-learning cache check (instant if hit)
    ↓ (cache miss)
FAISS Vector Search (top_k=4 chunks)
    ↓
Category Filter (hostel / library / exam / dept / placement)
    ↓
Tight LLM Prompt (2-4 sentences, specific facts only)
    ↓
Answer returned + confidence scored
    ↓ (if confidence < 0.65)
Self-learning web search → learn_and_answer → cached
```

### Tight RAG Prompt (v4.1 Fix)
```
You are a concise SRMIST campus assistant.
Answer the student's question using ONLY the campus information below.
Be specific and include dates, times, locations, contacts when available.
Keep your answer to 2-4 sentences maximum. No preamble, no padding.

Campus Information: {retrieved_chunks}
Student Question: {query}
Answer:
```

---

## Knowledge Base (80+ chunks)

| Category | Topics |
|----------|--------|
| Academic | Grading (O=91-100, A+=81-90...), attendance (75% min), exam schedule |
| Hostel A–H | Individual warden contacts, fees, facilities per hostel |
| Hostel D (Yamuna) | Warden: Mr. Vignesh Rajan, hosteld@srmist.edu.in, Ext. 2104 |
| Library | Timings, borrowing (3 books/14 days), renewal procedure, IEEE/Springer |
| Library Renewal | Portal: library.srmist.edu.in → My Account → Borrowed Books → Renew |
| Transport | Bus routes, passes (₹8,000/semester), timings |
| Bonafide | Admin Block, Ground Floor, ₹50 fee, 2 working days |
| Scholarships | Merit scholarship, criteria, application process |
| Clubs | ISTE, IEEE, NSS, Sports, Cultural — contacts |
| Health Center | Location, timings, emergency contacts |
| Departments | DCT, DSBS, AIML, NWC — HOD contacts, rooms |
| Placements | TPO contact, placement process, company registration |

---

## Named Hostel Data (v4.1 Addition)

```
Hostel A — Cauvery   | Warden: Mr. Arun Kumar    | hostela@srmist.edu.in | Ext. 2101
Hostel B — Godavari  | Warden: Mr. Suresh Babu   | hostelb@srmist.edu.in | Ext. 2102
Hostel C — Krishna   | Warden: Mr. Prakash Rao   | hostelc@srmist.edu.in | Ext. 2103
Hostel D — Yamuna    | Warden: Mr. Vignesh Rajan | hosteld@srmist.edu.in | Ext. 2104
Hostel E — Brahmaputra | Warden: Mr. Senthil Kumar | hostele@srmist.edu.in | Ext. 2105
Hostel F — Saraswati | Warden: Ms. Priya Nair    | hostelf@srmist.edu.in | Ext. 2106
Hostel G — Lakshmi   | Warden: Ms. Deepa Krishnan | hostelg@srmist.edu.in | Ext. 2107
Hostel H — Parvathi  | Warden: Ms. Anitha Devi   | hostelh@srmist.edu.in | Ext. 2108
```

---

## Language Detection

```python
# Hindi detected → Hinglish response
# Tamil detected → Tanglish response
# English → standard response

# Examples:
"attendance kitna chahiye" → "75% attendance required hai..."
"events sollu" → "Upcoming events: AI/ML Bootcamp..."
```

---

## Confidence Scoring

| FAISS Score | Confidence | Action |
|-------------|-----------|--------|
| > 0.85 | 0.95 | Direct answer from knowledge base |
| > 0.70 | 0.85 | High confidence answer |
| > 0.50 | 0.75 | Answer with mild uncertainty |
| < 0.65 | triggers | Self-learning web search → learn_and_answer |

---

## Response Format

```json
{
  "success": true,
  "message": "Knowledge query answered",
  "data": {
    "answer": "To renew a library book at SRMIST: log into the library portal at library.srmist.edu.in, go to My Account, click Borrowed Books, then click Renew. Maximum 2 renewals per book, 7 days each.",
    "sources": ["SRMIST Library Procedures 2026"],
    "confidence": 0.92,
    "rag_mode": "faiss",
    "language": "english",
    "from_learning": false
  }
}
```

When served from self-learning cache:
```json
{
  "data": {
    "answer": "...",
    "source": "learned_cache",
    "from_learning": true
  }
}
```
