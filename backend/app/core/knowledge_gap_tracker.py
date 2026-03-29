"""
CampusOS Knowledge Gap Tracker — U4
======================================
Tracks when RAG fails to answer queries. Suggests knowledge gaps to admin.
Wired into StudentSupportAgent — when confidence < threshold, gap is logged.
"""
import json
import logging
from datetime import datetime
from typing import Dict, List

logger = logging.getLogger("campusos.knowledge_gaps")


class KnowledgeGapTracker:
    def __init__(self):
        self._gaps: List[Dict] = []

    def log_gap(self, query: str, student_id: str, confidence: float = 0.0):
        """Log a query that RAG couldn't answer well."""
        self._gaps.append({
            "query":      query,
            "student_id": student_id,
            "confidence": confidence,
            "logged_at":  datetime.now().isoformat()[:16],
        })
        self._gaps = self._gaps[-100:]  # keep last 100
        logger.info(f"Knowledge gap logged: '{query[:60]}' (conf={confidence:.2f})")
        self._save_to_db(query, student_id, confidence)

    def get_top_gaps(self, limit: int = 10) -> List[Dict]:
        """Return most common knowledge gaps — for admin review."""
        from collections import Counter
        counts = Counter(g["query"].lower()[:80] for g in self._gaps)
        return [{"query": q, "count": c} for q, c in counts.most_common(limit)]

    def _save_to_db(self, query: str, student_id: str, confidence: float):
        try:
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel
            with db.get_session() as session:
                record = session.query(StudentMemoryModel).filter_by(
                    student_id="__system__").first()
                if record:
                    patterns = json.loads(record.query_patterns or "{}")
                    gaps = patterns.get("_knowledge_gaps", [])
                    gaps.append({"query": query[:100], "confidence": confidence,
                                 "student_id": student_id, "at": datetime.now().isoformat()[:16]})
                    patterns["_knowledge_gaps"] = gaps[-50:]
                    record.query_patterns = json.dumps(patterns)
                else:
                    session.add(StudentMemoryModel(
                        student_id="__system__",
                        query_patterns=json.dumps({"_knowledge_gaps": [{
                            "query": query[:100], "confidence": confidence,
                            "student_id": student_id, "at": datetime.now().isoformat()[:16]
                        }]})
                    ))
        except Exception as e:
            logger.debug(f"Gap save failed: {e}")

    def generate_suggestion(self, query: str) -> str:
        """Generate a suggestion for what knowledge to add."""
        suggestions = {
            "fee": "Add fee structure and payment deadline information",
            "hostel": "Add hostel rules, warden contacts, and facility details",
            "bus": "Add bus routes, timings, and stops near campus",
            "canteen": "Add canteen timings, menu, and locations",
            "placement": "Add placement statistics, company visits, and drive dates",
            "scholarship": "Add scholarship eligibility criteria and application process",
            "wifi": "Add WiFi troubleshooting steps and IT support contacts",
        }
        q_lower = query.lower()
        for keyword, suggestion in suggestions.items():
            if keyword in q_lower:
                return suggestion
        return f"Consider adding more information about: {query[:60]}"


knowledge_gap_tracker = KnowledgeGapTracker()
