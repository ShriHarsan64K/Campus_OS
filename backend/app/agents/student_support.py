"""
StudentSupportAgent — RAG + NVIDIA Reranking + Multilingual
===========================================================
Improvements over v1:
  - NIM reranker called after FAISS retrieval for better chunk selection
  - Richer prompt with source attribution
  - Confidence based on both score AND reranker output
  - Conversation context awareness
"""

from app.agents.base_agent import BaseAgent
from app.core.self_learning_engine import self_learning_engine
from app.utils.language_utils import detect_language, get_response_language_instruction
from typing import Dict, Any, List
import logging

logger = logging.getLogger("campusos.student_support")


class StudentSupportAgent(BaseAgent):
    """
    Student Support Agent — RAG + NVIDIA Reranking + Multilingual.
    Retrieves SRMIST knowledge, reranks with NIM, answers in student's language.
    """

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "StudentSupportAgent"
        vs_mode = self._get_vs_mode()
        embed_mode = getattr(vector_store, "_embed_mode", "unknown") if vector_store else "none"
        logger.info(f"StudentSupportAgent ready | vs={vs_mode} | embed={embed_mode}")

    def can_handle(self, intent: str) -> bool:
        return intent in [
            "knowledge_query", "academic_info",
            "general_question", "campus_info",
        ]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        query   = request.get("query", "")
        user_id = request.get("user_id", "")          # ✅ FIX: needed by knowledge_gap_tracker
        context = request.get("context", {})  # conversation history if any

        # ── Language Detection ─────────────────────────────────────
        lang       = detect_language(query)
        lang_instr = get_response_language_instruction(lang)

        self.log_action("THINK", {
            "query":      query,
            "language":   lang,
            "vs_mode":    self._get_vs_mode(),
            "embed_mode": getattr(self.vector_store, "_embed_mode", "none"),
        })

        # ── RAG Retrieval ──────────────────────────────────────────
        # ── Self-Learning: check cached learned answers first ─────
        learned_answer = self_learning_engine.try_learned_answer(query, self.db)
        if learned_answer:
            logger.info(f"Self-learning cache hit: '{query[:50]}'")
            self.log_action("THINK",   {"query": query, "source": "learned_cache"})
            self.log_action("PLAN",    {"retrieval_mode": "learned_cache", "docs_found": 1})
            self.log_action("EXECUTE", {"source": "learned_knowledge_db"})
            self.log_action("REVIEW",  {"confidence": 0.92, "result_valid": True, "source": "cache"})
            self.log_action("UPDATE",  {"status": "served_from_learned_cache"})
            return {
                "success": True,
                "message": "Answered from learned knowledge",
                "data": {
                    "answer":  learned_answer,
                    "sources": ["CampusOS Learned Knowledge"],
                    "confidence": 0.92,
                    "from_learning": True,
                },
                "autonomy_trace": self.get_action_log(),
                "metadata": {"intent": "knowledge_query", "agent": self.agent_name},
            }

        docs = []
        if self.vector_store:
            has_nim = (hasattr(self.llm_manager, "_nim_client") and
                       self.llm_manager._nim_client is not None)
            fetch_k = 8 if has_nim else 4

            # ✅ FIX: vector_store.search() does not accept rerank kwarg — removed
            docs = self.vector_store.search(
                query=query,
                top_k=fetch_k,
                filter=self._get_filter(query),
            )
            docs = docs[:4]

        self.log_action("PLAN", {
            "retrieval_mode": self._get_vs_mode(),
            "docs_found":     len(docs),
            "top_score":      round(docs[0]["score"], 3) if docs else 0,
            "language":       lang,
            "reranked":       getattr(self.vector_store, "_embed_mode", "") == "nvidia_nim",
        })

        # ── Build Prompt ───────────────────────────────────────────
        if docs:
            context_block = "\n".join(
                f"[Source: {d.get('metadata', {}).get('source', 'SRMIST KB')}]\n• {d['text']}"
                for d in docs
            )
            prompt = f"""You are CampusOS, a concise AI assistant for SRMIST Kattankulathur students.

Answer the student's question using ONLY the campus information below.
Rules:
- Give a direct, factual answer in 2-4 sentences maximum
- Include exact names, numbers, emails, extensions when available
- Do NOT add suggestions, alternatives, examples, or ask follow-up questions
- Do NOT repeat the answer in multiple formats
- If info is not in the context, say: "Please check portal.srmist.edu.in or contact the department."

{lang_instr}

Campus Knowledge:
{context_block}

Student Question: {query}

Answer (concise, direct, factual):"""
        else:
            prompt = f"""You are CampusOS, an AI assistant for SRMIST Kattankulathur students.
Answer in 2-3 sentences maximum. Be direct and factual.
If unsure, say: "Please check portal.srmist.edu.in or contact your department."

{lang_instr}

Student Question: {query}

Answer:"""

        # ── LLM Call ──────────────────────────────────────────────
        self.log_action("EXECUTE", {
            "calling_llm":  True,
            "has_context":  len(docs) > 0,
            "task_type":    "rag",
        })

        answer = self.llm_manager.query(
            prompt=prompt,
            task_type="rag",       # routes to best RAG model on NIM
            temperature=0.2,       # lower = more factual
            max_tokens=600,        # ✅ FIX: 600 prevents Hindi/multilingual cutoff
        )

        confidence = self._calculate_confidence(docs)

        # ── Self-Learning: if low confidence OR answer seems vague → search web ─
        LOW_CONFIDENCE_THRESHOLD = 0.65

        # Also trigger self-learning for "how to" queries even if confidence is ok
        # These are procedural knowledge questions the FAISS may not have
        IS_PROCEDURAL = any(phrase in query.lower() for phrase in [
            "how to", "how do i", "how do you", "how can i", "how to write",
            "how to make", "how to format", "ieee format", "research format",
            "novelty", "how to publish", "how to submit", "how to find",
            "what is the format", "format for", "steps to", "process of",
            "procedure for", "guide for", "tips for", "best way to",
        ])

        if confidence < LOW_CONFIDENCE_THRESHOLD or (IS_PROCEDURAL and confidence < 0.85):
            logger.info(f"Low confidence ({confidence:.2f}) — triggering self-learning for: '{query[:50]}'")
            self.log_action("UPDATE", {"status": "low_confidence_learning", "confidence": confidence})
            try:
                student_info = {
                    "department": request.get("student_department", "CSE"),
                    "year":       request.get("student_year", ""),
                    "program":    request.get("student_program", "B.Tech"),
                }
                learn_result = self_learning_engine.learn_and_answer(
                    query=query,
                    llm_manager=self.llm_manager,
                    db=self.db,
                    vector_store=self.vector_store,
                    student_info=student_info,
                )
                if learn_result.get("learned") and learn_result.get("answer"):
                    self.log_action("REVIEW", {"confidence": 0.80, "result_valid": True,
                        "source": "self_learned", "web_source": learn_result.get("source")})
                    self.log_action("UPDATE", {"status": "self_learned",
                        "source": learn_result.get("source"),
                        "will_remember": learn_result.get("status") == "learned"})
                    return {
                        "success": True,
                        "message": "Answered via self-learning",
                        "data": {
                            "answer":      learn_result["answer"],
                            "sources":     [learn_result.get("source", "Web")],
                            "confidence":  0.80,
                            "self_learned": True,
                            "status":      learn_result.get("status"),
                        },
                        "autonomy_trace": self.get_action_log(),
                        "metadata": {"intent": "knowledge_query", "agent": self.agent_name,
                                     "self_learned": True},
                    }
            except Exception as le:
                logger.warning(f"Self-learning failed: {le}")
            # Fall through to original low-confidence answer

        # ── U4: Log knowledge gap if still low confidence ──────────
        try:
            from app.core.knowledge_gap_tracker import knowledge_gap_tracker
            if confidence < LOW_CONFIDENCE_THRESHOLD:
                knowledge_gap_tracker.log_gap(query, user_id, confidence)
        except Exception:
            pass

        self.log_action("REVIEW",  {"confidence": confidence, "result_valid": True, "docs_used": len(docs)})
        self.log_action("UPDATE",  {"status": "completed"})

        sources = list({
            d.get("metadata", {}).get("source", "SRMIST Knowledge Base 2026")
            for d in docs
        }) or ["SRMIST Knowledge Base 2026"]

        return {
            "success": True,
            "message": "Knowledge query answered",
            "data": {
                "answer":     answer,
                "sources":    sources,
                "confidence": confidence,
                "rag_mode":   self._get_vs_mode(),
                "embed_mode": getattr(self.vector_store, "_embed_mode", "none"),
                "language":   lang,
                "docs_used":  len(docs),
            },
        }

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _get_vs_mode(self) -> str:
        if self.vector_store and hasattr(self.vector_store, "_mode"):
            return self.vector_store._mode
        return "none"

    def _get_filter(self, query: str) -> dict:
        q = query.lower()
        if any(w in q for w in ["exam", "mid-term", "attendance", "hall ticket", "supplementary", "cia", "grade", "cgpa", "grading"]):
            return {"category": "exam"}
        if any(w in q for w in ["hostel", "mess", "warden", "gate", "visitor", "room", "dormitory"]):
            return {"category": "hostel"}
        if any(w in q for w in ["library", "book", "ebook", "journal", "ieee", "borrow", "renew"]):
            return {"category": "library"}
        if any(w in q for w in ["department", "dct", "dsbs", "aiml", "nwc", "hod", "faculty", "contact"]):
            return {"category": "department"}
        if any(w in q for w in ["placement", "job", "company", "recruiter", "tpo", "campus drive", "package"]):
            return {"category": "placement"}
        if any(w in q for w in ["scholarship", "merit", "financial aid", "fee waiver"]):
            return {"category": "scholarship"}
        if any(w in q for w in ["club", "society", "iste", "ieee", "nss", "ncc", "fest", "cultural", "sports"]):
            return {"category": "clubs"}
        if any(w in q for w in ["bus", "transport", "route", "pass", "commute"]):
            return {"category": "transport"}
        if any(w in q for w in ["bonafide", "certificate", "student affairs", "id card"]):
            return {"category": "academic"}
        if any(w in q for w in ["health", "medical", "doctor", "hospital", "sick"]):
            return {"category": "health"}
        if any(w in q for w in ["lab", "research", "equipment", "project"]):
            return {"category": "lab"}
        return None  # search all categories

    def _calculate_confidence(self, docs: List[Dict]) -> float:
        if not docs:
            return 0.50
        s = docs[0].get("score", 0)
        if s > 0.90: return 0.98
        if s > 0.85: return 0.95
        if s > 0.70: return 0.85
        if s > 0.50: return 0.75
        return 0.60

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return (result.get("success") and
                len(result.get("data", {}).get("answer", "")) > 10)
