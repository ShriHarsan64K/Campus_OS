# Library Research Agent — v4.1 Specification

**File:** `backend/app/agents/library_research.py`
**Role:** Academic paper search, study note generation, article summarization, library info

---

## Overview

The LibraryResearchAgent handles all academic research needs. It searches real arXiv papers, generates comprehensive SRMIST-structured study notes, summarizes articles, and answers library procedure questions via FAISS RAG.

**New in v4.1:** IS_PAPER_SEARCH guard, strict LLM prompt preventing novelty guides, enhanced topic extraction stripping paper-search prefixes, borrow/renew routed to self-learning instead of static library_info.

---

## Handled Intents

| Intent | Description |
|--------|-------------|
| `library_research` | Search arXiv for real academic papers |
| `generate_study_notes` | Generate SRMIST exam-ready study notes |
| `summarize_article` | Summarize a URL or article topic |
| `library_info` | Library timings, fee, ebook access — NOT renewal procedures |
| `search_papers` | Alias for library_research |

**Note:** Book renewal, borrowing procedures → `knowledge_query` → StudentSupportAgent → self-learning cache. These are NOT routed to library_info.

---

## Execute Routing (v4.1 Fix)

```python
def execute(self, request):
    q_lower = query.lower()

    # IS_PAPER_SEARCH guard — always routes to _search_research
    # Prevents "find research papers on X" from returning novelty guide
    IS_PAPER_SEARCH = any(phrase in q_lower for phrase in [
        "find paper", "search paper", "get paper", "show paper",
        "find research", "search research", "recent paper",
        "papers on", "paper on", "research on", "arxiv",
        "find articles", "fetch paper", "gimme paper",
    ])

    if not IS_PAPER_SEARCH:
        IS_PROCEDURAL = any(phrase in q_lower for phrase in [
            "how to write", "how to format", "ieee format",
            "how to find novelty", "steps to write",
        ])
        if IS_PROCEDURAL:
            return self._procedural_knowledge(query, request)

    # Study notes check — only if NOT paper search
    if any(w in q_lower for w in ["note", "notes", "study", "explain"]):
        return self._generate_study_notes(query)

    return self._search_research(query)
```

---

## Paper Search (arXiv API)

### Topic Extraction
```python
topic = re.sub(
    r'\b(find|show|get|search|give me|fetch|papers on|research on|
         articles on|recent|latest|research|paper|papers|me|for)\b',
    ' ', query, flags=re.I
).strip()
# "find research papers on machine learning" → "machine learning"
# "search for papers on deep learning" → "deep learning"
```

### arXiv API Call
```python
# CS topics → category filter for precision
search_query = (
    f"(cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.CL+OR+cat:cs.CV+OR+cat:cs.RO)"
    f"+AND+abs:{encoded_topic}"
)
url = f"http://export.arxiv.org/api/query"
    f"?search_query={search_query}&max_results=10"
    f"&sortBy=submittedDate&sortOrder=descending"
```

### Semantic Scholar Fallback
If arXiv returns < 3 papers, Semantic Scholar API is queried automatically.

### Strict LLM Prompt (v4.1 Fix)
```
Write exactly 2 sentences:
1. What research area these papers cover and the main approach explored.
2. Why this matters for engineering students at SRMIST.

STRICT RULE: Do NOT write how-to guides, novelty explanations, or research tips.
Just describe what research exists on this topic. Be factual and brief.
```

This prevents Groq from generating novelty guides instead of paper summaries.

---

## Study Notes Generation (v4.1 Fix)

### Topic Extraction Fix
```python
# Strip paper-search prefixes that bleed in from M5 pronoun resolution
topic = re.sub(r'\b(generate|create|make|give|need|want|i need|i want)\b', '', query)
topic = re.sub(
    r'\b(find\s+(?:me\s+)?(?:research\s+)?papers?\s+(?:for|on|about)?|'
    r'search\s+(?:for\s+)?(?:research\s+)?papers?\s+(?:on|about)?|'
    r'get\s+(?:me\s+)?(?:research\s+)?papers?\s+(?:on|about)?)\b',
    '', topic
)
topic = re.sub(
    r'\b(study\s+notes?\s+(?:on|for|about)?|notes?\s+(?:on|for|about)?|on\b)\b',
    '', topic
)
# "generate study notes on Find me research papers for deep learning" → "deep learning"
```

### Study Notes Prompt
```
You are a senior professor at SRMIST generating comprehensive exam-ready
study notes for a B.Tech/M.Tech student.

Topic: {topic}
SRM Curriculum Context: {curriculum_context}

Format:
# {topic} — Complete Study Notes (SRMIST)
## 1. Introduction & Importance
## 2. Core Concepts & Theory
## 3. Key Algorithms / Methods
## 4. Real-world Applications
## 5. Common Exam Questions
## 6. Quick Revision Summary
```

### Curriculum Context
```python
CURRICULUM = {
    "machine learning":    "B.Tech CSE AI/ML — Semesters 5-7. Supervised, unsupervised, RL.",
    "deep learning":       "B.Tech CSE AI/ML — Semester 6. CNNs, RNNs, Transformers.",
    "data structures":     "B.Tech CSE — Semester 2. Arrays, trees, graphs, sorting.",
    "operating systems":   "B.Tech CSE — Semester 4. Process management, memory, scheduling.",
    "computer networks":   "B.Tech CSE/NWC — Semester 5. TCP/IP, routing, security.",
    "natural language processing": "B.Tech CSE AI/ML — Elective. Text processing, LLMs.",
    "autonomous agents":   "B.Tech CSE AI/ML — Research elective. Multi-agent systems.",
    ...
}
```

---

## Library Info (Static)

`library_info` intent only responds to direct info requests:
- "library timings", "library hours", "library open"
- "ebook access srmist", "digital resources"
- "library fee", "library fine"

**NOT handled here (→ StudentSupportAgent self-learning):**
- "how do i renew a library book" → knowledge_query
- "library book renewal" → knowledge_query (cache hit after first answer)
- "how to borrow a book" → knowledge_query

---

## Response Format

### Papers Found
```json
{
  "success": true,
  "message": "Found 7 recent paper(s) on deep learning",
  "data": {
    "query": "deep learning",
    "summary": "Research covers transformer architectures and vision models...",
    "papers": [
      {
        "title": "DeepFAN: A transformer-based deep learning model...",
        "authors": "Zhenchen Zhu, Ge Hu et al.",
        "year": 2026,
        "arxiv_url": "https://arxiv.org/abs/...",
        "source": "arXiv"
      }
    ],
    "year_filter": "2020–2025",
    "curriculum_note": "B.Tech CSE AI/ML — Semester 6"
  }
}
```

### Study Notes
```json
{
  "success": true,
  "message": "Study notes generated for: deep learning",
  "data": {
    "topic": "deep learning",
    "notes": "# Deep Learning — Complete Study Notes (SRMIST)\n\n## 1. Introduction...",
    "curriculum_note": "B.Tech CSE AI/ML — Semester 6",
    "word_count": 920
  }
}
```

---

## Self-Learning Cache Integration

Study notes and paper summaries feed into the self-learning engine:
- First query → arXiv call + LLM → answer
- Same query again → instant from `learned_knowledge` SQLite table
- All future students benefit from cached answers
