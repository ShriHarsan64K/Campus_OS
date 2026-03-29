"""
CampusOS Self-Learning Engine
==============================
When RAG confidence is low, this engine:
  1. Searches the web (srmist.edu.in, DuckDuckGo, Internshala, YouTube)
  2. Extracts a clean answer
  3. For sensitive data (fees, exams) → saves as PENDING for admin review
  4. For general queries → saves directly and serves immediately
  5. Persists to both SQLite (exact match) and FAISS (semantic)

So the NEXT student who asks gets an instant answer from memory.
"""

import json
import logging
import re
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Tuple

logger = logging.getLogger("campusos.self_learning")

# ── Sensitivity classifier ─────────────────────────────────────────
SENSITIVE_KEYWORDS = {
    "fee", "fees", "tuition", "cost", "price", "charges", "amount",
    "exam", "examination", "schedule", "timetable", "semester", "CIA",
    "scholarship", "stipend", "hostel fee", "mess fee", "transport fee",
    "fine", "penalty", "dues", "payment",
}

GENERAL_KEYWORDS = {
    "club", "event", "placement", "internship", "job", "skill",
    "library", "timing", "contact", "location", "address", "faculty",
    "department", "course", "syllabus", "book", "tutorial",
}


def is_sensitive_query(query: str) -> bool:
    q = query.lower()
    return any(kw in q for kw in SENSITIVE_KEYWORDS)


# ── Web search sources ─────────────────────────────────────────────
class WebSearcher:
    """Multi-source web searcher with domain targeting."""

    SRMIST_DOMAINS = [
        "site:srmist.edu.in",
        "site:srmuniversity.ac.in",
    ]

    def search_srmist(self, query: str) -> Optional[Dict]:
        """Search srmist.edu.in domain only — most trusted source."""
        try:
            search_q = urllib.parse.quote(f"{query} site:srmist.edu.in")
            url = f"https://html.duckduckgo.com/html/?q={search_q}"
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 CampusOS/1.0",
                "Accept": "text/html",
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            # Extract snippets from DuckDuckGo results
            snippets = re.findall(
                r'<a class="result__snippet"[^>]*>(.*?)</a>',
                html, re.DOTALL
            )
            snippets = [re.sub(r'<[^>]+>', '', s).strip() for s in snippets]
            snippets = [s for s in snippets if len(s) > 30][:3]

            if snippets:
                return {
                    "source": "srmist.edu.in",
                    "content": " ".join(snippets),
                    "trusted": True,
                }
        except Exception as e:
            logger.debug(f"SRMIST search failed: {e}")
        return None

    def search_duckduckgo(self, query: str, context: str = "SRMIST") -> Optional[Dict]:
        """General DuckDuckGo search with campus context."""
        try:
            search_q = urllib.parse.quote(f"{query} {context}")
            url = f"https://html.duckduckgo.com/html/?q={search_q}"
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 CampusOS/1.0",
                "Accept": "text/html",
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            snippets = re.findall(
                r'<a class="result__snippet"[^>]*>(.*?)</a>',
                html, re.DOTALL
            )
            snippets = [re.sub(r'<[^>]+>', '', s).strip() for s in snippets]
            snippets = [s for s in snippets if len(s) > 30][:3]

            if snippets:
                return {
                    "source": "web_search",
                    "content": " ".join(snippets),
                    "trusted": False,
                }
        except Exception as e:
            logger.debug(f"DuckDuckGo search failed: {e}")
        return None

    def search_internshala(self, query: str, department: str = "CSE") -> Optional[Dict]:
        """Search Internshala for internship/job opportunities."""
        try:
            search_q = urllib.parse.quote(f"{query} {department} internship site:internshala.com")
            url = f"https://html.duckduckgo.com/html/?q={search_q}"
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 CampusOS/1.0",
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            snippets = re.findall(
                r'<a class="result__snippet"[^>]*>(.*?)</a>',
                html, re.DOTALL
            )
            snippets = [re.sub(r'<[^>]+>', '', s).strip() for s in snippets]
            snippets = [s for s in snippets if len(s) > 20][:3]

            if snippets:
                return {
                    "source": "internshala.com",
                    "content": " ".join(snippets),
                    "trusted": False,
                    "type": "internship",
                }
        except Exception as e:
            logger.debug(f"Internshala search failed: {e}")
        return None

    def search_youtube(self, query: str) -> Optional[Dict]:
        """Find relevant tutorial videos on YouTube."""
        try:
            search_q = urllib.parse.quote(f"{query} tutorial SRMIST")
            url = f"https://html.duckduckgo.com/html/?q={search_q}+site:youtube.com"
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 CampusOS/1.0",
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            # Find YouTube links
            yt_links = re.findall(
                r'href="(https://www\.youtube\.com/watch\?v=[^"&]+)"',
                html
            )
            titles = re.findall(
                r'<a class="result__a"[^>]*>(.*?)</a>',
                html, re.DOTALL
            )
            titles = [re.sub(r'<[^>]+>', '', t).strip() for t in titles]
            titles = [t for t in titles if 'youtube' in t.lower() or len(t) > 10][:2]

            if yt_links:
                return {
                    "source": "youtube.com",
                    "content": f"Relevant tutorial: {titles[0] if titles else query}",
                    "url": yt_links[0],
                    "trusted": False,
                    "type": "video",
                }
        except Exception as e:
            logger.debug(f"YouTube search failed: {e}")
        return None

    def smart_search(self, query: str, student_info: Dict = None) -> List[Dict]:
        """
        Intelligent multi-source routing based on query type.
        Priority: srmist.edu.in > Internshala > YouTube > DuckDuckGo
        """
        results = []
        dept    = (student_info or {}).get("department", "CSE")
        program = (student_info or {}).get("program", "B.Tech")
        q_lower = query.lower()

        # ── Category detection ─────────────────────────────────────
        is_fee_exam    = any(w in q_lower for w in ["fee","fees","exam","schedule","timetable","cia","semester","payment","tuition","hostel fee"])
        is_internship  = any(w in q_lower for w in ["internship","job","placement","hiring","recruit","career","company"])
        is_tutorial    = any(w in q_lower for w in ["how to","tutorial","learn","youtube","course","video","explain"])
        is_contact     = any(w in q_lower for w in ["contact","email","phone","address","office","department head","hod","dean"])
        is_policy      = any(w in q_lower for w in ["policy","rule","regulation","allowed","permission","eligibility","criteria"])
        is_research    = any(w in q_lower for w in ["research","paper","journal","publication","conference"])
        is_general     = not any([is_fee_exam, is_internship, is_tutorial, is_contact, is_policy])

        # ── SRMIST official site — always try for campus queries ───
        srm = self.search_srmist(query)
        if srm:
            results.append(srm)

        # ── Internship sources ─────────────────────────────────────
        if is_internship:
            intern = self.search_internshala(query, dept)
            if intern:
                results.append(intern)
            # Also search LinkedIn via DuckDuckGo
            linkedin = self.search_duckduckgo(
                f"{query} {dept} {program}", "site:linkedin.com internship")
            if linkedin:
                linkedin["source"] = "linkedin.com"
                results.append(linkedin)

        # ── Tutorial / YouTube ─────────────────────────────────────
        if is_tutorial:
            yt = self.search_youtube(query)
            if yt:
                results.append(yt)

        # ── Research — Google Scholar via DuckDuckGo ───────────────
        if is_research:
            scholar = self.search_duckduckgo(query, "site:scholar.google.com OR site:researchgate.net")
            if scholar:
                scholar["source"] = "academic_search"
                results.append(scholar)

        # ── General web fallback ───────────────────────────────────
        if not results or (is_general and len(results) < 2):
            gen = self.search_duckduckgo(query, "SRMIST Kattankulathur campus")
            if gen:
                results.append(gen)

        # ── Log what was searched ──────────────────────────────────
        logger.info(f"Smart search: query='{query[:50]}' | "
                    f"categories=[{'fee' if is_fee_exam else ''}"
                    f"{'intern' if is_internship else ''}{'tut' if is_tutorial else ''}] | "
                    f"results={len(results)}")

        return results


# ── Knowledge persistence ──────────────────────────────────────────
class KnowledgePersistence:
    """Saves learned knowledge to both SQLite and FAISS."""

    def save_to_sqlite(self, question: str, answer: str,
                       source: str, trusted: bool, db) -> bool:
        """Save Q&A to SQLite for exact/fuzzy match lookup."""
        try:
            with db.get_session() as session:
                from sqlalchemy import text
                # Create table if not exists
                session.execute(text("""
                    CREATE TABLE IF NOT EXISTS learned_knowledge (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        question TEXT NOT NULL,
                        answer TEXT NOT NULL,
                        source TEXT,
                        trusted INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active',
                        query_count INTEGER DEFAULT 0,
                        created_at TEXT,
                        updated_at TEXT
                    )
                """))
                # Check duplicate
                existing = session.execute(text(
                    "SELECT id FROM learned_knowledge WHERE question = :q"
                ), {"q": question}).fetchone()

                if existing:
                    session.execute(text("""
                        UPDATE learned_knowledge
                        SET answer=:a, updated_at=:t, query_count=query_count+1
                        WHERE question=:q
                    """), {"a": answer, "t": datetime.now().isoformat(), "q": question})
                else:
                    session.execute(text("""
                        INSERT INTO learned_knowledge
                        (question, answer, source, trusted, status, query_count, created_at, updated_at)
                        VALUES (:q,:a,:s,:t,'active',1,:dt,:dt)
                    """), {
                        "q": question, "a": answer, "s": source,
                        "t": 1 if trusted else 0,
                        "dt": datetime.now().isoformat()
                    })
            logger.info(f"Saved to SQLite: '{question[:60]}'")
            return True
        except Exception as e:
            logger.error(f"SQLite save failed: {e}")
            return False

    def save_pending_sqlite(self, question: str, draft_answer: str,
                            source: str, db) -> bool:
        """Save sensitive answer as PENDING for admin review."""
        try:
            with db.get_session() as session:
                from sqlalchemy import text
                session.execute(text("""
                    CREATE TABLE IF NOT EXISTS learned_knowledge (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        question TEXT NOT NULL, answer TEXT NOT NULL,
                        source TEXT, trusted INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active',
                        query_count INTEGER DEFAULT 0,
                        created_at TEXT, updated_at TEXT
                    )
                """))
                session.execute(text("""
                    INSERT OR IGNORE INTO learned_knowledge
                    (question, answer, source, trusted, status, query_count, created_at, updated_at)
                    VALUES (:q,:a,:s,0,'pending',1,:dt,:dt)
                """), {
                    "q": question, "a": draft_answer, "s": source,
                    "dt": datetime.now().isoformat()
                })
            logger.info(f"Saved PENDING: '{question[:60]}'")
            return True
        except Exception as e:
            logger.error(f"Pending save failed: {e}")
            return False

    def save_to_faiss(self, question: str, answer: str,
                      source: str, vector_store) -> bool:
        """Save to FAISS so RAG retrieves it semantically next time."""
        try:
            if not vector_store:
                return False
            doc = {
                "text": f"Q: {question}\nA: {answer}",
                "metadata": {
                    "source": f"Learned_{source}",
                    "type": "learned_knowledge",
                    "question": question,
                    "learned_at": datetime.now().isoformat()[:10],
                }
            }
            if hasattr(vector_store, "add_documents"):
                vector_store.add_documents([doc])
            elif hasattr(vector_store, "add"):
                vector_store.add([doc])
            logger.info(f"Saved to FAISS: '{question[:60]}'")
            return True
        except Exception as e:
            logger.debug(f"FAISS save failed (non-critical): {e}")
            return False

    def lookup_sqlite(self, query: str, db) -> Optional[str]:
        """Fast exact/fuzzy lookup in learned knowledge."""
        try:
            with db.get_session() as session:
                from sqlalchemy import text

                # Exact match first
                row = session.execute(text("""
                    SELECT answer FROM learned_knowledge
                    WHERE status='active' AND question=:q LIMIT 1
                """), {"q": query}).fetchone()
                if row:
                    session.execute(text(
                        "UPDATE learned_knowledge SET query_count=query_count+1 WHERE question=:q"
                    ), {"q": query})
                    return row[0]

                # ✅ FIX: Smart keyword match — NEVER match paper-search queries to
                # research-writing / novelty guide answers (the poison case)
                # Only do keyword match if query is NOT asking for papers
                IS_PAPER_SEARCH = any(w in query.lower() for w in [
                    "find paper", "search paper", "papers on", "paper on",
                    "find research", "research paper", "research on",
                    "recent paper", "arxiv", "find articles",
                ])
                if IS_PAPER_SEARCH:
                    return None   # Force fresh arXiv lookup — never serve cached guide

                # For non-paper queries: keyword match with at least 2-word overlap
                # (stricter than single-word to avoid false positives)
                words = [w for w in query.lower().split() if len(w) > 3]
                if len(words) < 2:
                    return None

                # Require at least 2 significant words to match
                for i in range(len(words) - 1):
                    pattern = f"%{words[i]}%{words[i+1]}%"
                    row = session.execute(text("""
                        SELECT answer FROM learned_knowledge
                        WHERE status='active' AND lower(question) LIKE :pattern
                        ORDER BY query_count DESC LIMIT 1
                    """), {"pattern": pattern}).fetchone()
                    if row:
                        return row[0]

        except Exception:
            pass
        return None


# ── Main Self-Learning Engine ──────────────────────────────────────
class SelfLearningEngine:
    """
    Orchestrates the full self-learning pipeline:
    1. Check SQLite for exact match
    2. If miss → web search
    3. Sensitive → save as pending, tell student to verify
    4. General → save directly, serve immediately
    5. Save to FAISS so RAG learns it for next time
    """

    def __init__(self):
        self.searcher    = WebSearcher()
        self.persistence = KnowledgePersistence()

    def try_learned_answer(self, query: str, db) -> Optional[str]:
        """Check if we already learned this. Returns answer or None."""
        return self.persistence.lookup_sqlite(query, db)

    def learn_and_answer(
        self,
        query:        str,
        llm_manager,
        db,
        vector_store,
        student_info: Dict = None,
    ) -> Dict:
        """
        Full learning pipeline:
        - Search web for answer
        - Generate clean response with LLM
        - Persist appropriately
        - Return response to student
        """
        sensitive = is_sensitive_query(query)
        logger.info(f"Self-learning: '{query[:60]}' | sensitive={sensitive}")

        # ── Step 1: Web search ─────────────────────────────────────
        search_results = self.searcher.smart_search(query, student_info)

        if not search_results:
            return {
                "learned": False,
                "answer":  None,
                "message": "I couldn't find information about this. Please check portal.srmist.edu.in or contact your department directly.",
                "source":  "none",
            }

        # ── Step 2: Synthesise answer with LLM ────────────────────
        web_context = "\n\n".join([
            f"[{r['source']}]: {r['content']}"
            for r in search_results
            if r.get('content')
        ])

        # Check for video/internship results
        video_result  = next((r for r in search_results if r.get("type") == "video"),  None)
        intern_result = next((r for r in search_results if r.get("type") == "internship"), None)

        if sensitive:
            prompt = f"""You are CampusOS, an AI assistant for SRMIST students.
The student asked: "{query}"

Web search found this information from official/public sources:
{web_context}

Write a concise, helpful answer (2-4 sentences). 
Include specific numbers/amounts if found.
End with: "Please verify this at portal.srmist.edu.in or contact your department, as fees/schedules may have changed."
Answer:"""
        else:
            prompt = f"""You are CampusOS, an AI assistant for SRMIST students.
The student asked: "{query}"

Web search found this information:
{web_context}

Write a concise, helpful answer (2-4 sentences).
Be specific and actionable.
Answer:"""

        try:
            answer = llm_manager.query(
                prompt=prompt,
                task_type="groq",
                temperature=0.2,
                max_tokens=250,
            )
        except Exception as e:
            answer = web_context[:400]
            logger.warning(f"LLM synthesis failed, using raw web content: {e}")

        if not answer or len(answer) < 20:
            return {"learned": False, "answer": None, "message": "Could not generate a reliable answer.", "source": "none"}

        # ── Step 3: Persist ────────────────────────────────────────
        primary_source = search_results[0]["source"]
        trusted        = search_results[0].get("trusted", False)

        if sensitive:
            # Save as PENDING — admin must approve before it's served from cache
            self.persistence.save_pending_sqlite(query, answer, primary_source, db)
            status = "pending_review"
            suffix = "\n\n⚠️ Note: Please verify fee/exam details at portal.srmist.edu.in as they may have changed."
        else:
            # Save directly — serve from cache next time
            self.persistence.save_to_sqlite(query, answer, primary_source, trusted, db)
            self.persistence.save_to_faiss(query, answer, primary_source, vector_store)
            status = "learned"
            suffix = ""

        # Add video/internship extras
        extras = []
        if video_result:
            extras.append(f"\n\n📹 Related tutorial: {video_result.get('content', '')} — {video_result.get('url', '')}")
        if intern_result:
            extras.append(f"\n\n💼 Internship opportunities: {intern_result.get('content', '')}")

        full_answer = answer + suffix + "".join(extras)

        logger.info(f"Self-learned: status={status}, source={primary_source}")

        return {
            "learned": True,
            "answer":  full_answer,
            "source":  primary_source,
            "status":  status,
            "trusted": trusted,
            "message": full_answer,
        }

    def get_stats(self, db) -> Dict:
        """Return learning stats for the dashboard."""
        try:
            with db.get_session() as session:
                from sqlalchemy import text
                rows = session.execute(text("""
                    SELECT status, COUNT(*) as cnt
                    FROM learned_knowledge GROUP BY status
                """)).fetchall()
                counts = {r[0]: r[1] for r in rows}
                top = session.execute(text("""
                    SELECT question, query_count FROM learned_knowledge
                    WHERE status='active' ORDER BY query_count DESC LIMIT 5
                """)).fetchall()
                return {
                    "active":   counts.get("active", 0),
                    "pending":  counts.get("pending", 0),
                    "top_questions": [{"q": r[0][:60], "count": r[1]} for r in top],
                }
        except Exception:
            return {"active": 0, "pending": 0, "top_questions": []}

    def approve_pending(self, question: str, db, vector_store) -> bool:
        """Admin approves a pending answer — moves it to active + FAISS."""
        try:
            with db.get_session() as session:
                from sqlalchemy import text
                row = session.execute(text("""
                    SELECT answer, source FROM learned_knowledge
                    WHERE question=:q AND status='pending'
                """), {"q": question}).fetchone()
                if not row:
                    return False
                answer, source = row
                session.execute(text("""
                    UPDATE learned_knowledge SET status='active', updated_at=:t
                    WHERE question=:q
                """), {"t": datetime.now().isoformat(), "q": question})

            self.persistence.save_to_faiss(question, answer, source, vector_store)
            logger.info(f"Approved: '{question[:60]}'")
            return True
        except Exception as e:
            logger.error(f"Approve failed: {e}")
            return False


self_learning_engine = SelfLearningEngine()
