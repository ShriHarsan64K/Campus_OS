"""
CampusOS Learning Engine — M2
==============================
Three components that work together to make the system genuinely self-learning:

  Part A — StudentMemory
    Tracks per-student preferences, query patterns, pain points.
    Stored in `student_memory` DB table. Updated after every interaction.

  Part B — FeedbackCollector
    Records thumbs up/down + optional intent correction per response.
    Stored in `response_feedback` DB table.

  Part C — AdaptiveRouter
    Reads feedback weekly, patches routing exceptions automatically.
    If an intent consistently gets rating < 2.0 → adds exception to override.

This closes the full autonomy loop:
  Student interacts → Feedback recorded → Learning engine reads →
  Routing improved → Better responses → Higher feedback → Repeat

Usage:
    from app.core.learning_engine import learning_engine

    # After each chat:
    learning_engine.update_after_query(student_id, query, intent, success)

    # After feedback received:
    learning_engine.record_feedback(student_id, query, intent, rating)

    # Get student memory for personalisation:
    memory = learning_engine.get_memory(student_id)

    # Run adaptation (called weekly by campus_monitor):
    learning_engine.adapt_routing()
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import Counter

logger = logging.getLogger("campusos.learning_engine")


# ── DB Table schemas (created in database.py startup) ─────────────────────────
# student_memory  : student_id, preferred_topics, query_patterns, pain_points,
#                   goals, interaction_count, satisfaction_avg, last_seen
# response_feedback: id, student_id, query, intent_used, rating,
#                    correct_intent, created_at
# routing_exceptions: query_pattern, wrong_intent, correct_intent, confidence,
#                     times_seen, created_at


class StudentMemory:
    """
    Tracks per-student preferences, patterns, and pain points.
    Uses the student_memory table or falls back to in-memory dict.
    """

    # In-memory fallback (used if DB table not yet created)
    _memory_cache: Dict[str, Dict] = {}

    def __init__(self, db=None):
        self._db = db

    def get(self, student_id: str) -> Dict:
        """Load student memory. Returns default if not found."""
        # Try cache first
        if student_id in self._memory_cache:
            return self._memory_cache[student_id]

        # Try DB
        if self._db:
            try:
                from app.models.student_memory import StudentMemoryModel
                with self._db.get_session() as session:
                    record = session.query(StudentMemoryModel).filter_by(
                        student_id=student_id
                    ).first()
                    if record:
                        mem = self._deserialise(record)
                        self._memory_cache[student_id] = mem
                        return mem
            except Exception as e:
                logger.debug(f"Memory DB read failed: {e}")

        return self._default_memory(student_id)

    def save(self, student_id: str, memory: Dict):
        """Persist student memory to DB and cache."""
        self._memory_cache[student_id] = memory

        if self._db:
            try:
                from app.models.student_memory import StudentMemoryModel
                with self._db.get_session() as session:
                    record = session.query(StudentMemoryModel).filter_by(
                        student_id=student_id
                    ).first()
                    if record:
                        record.preferred_topics    = json.dumps(memory.get("preferred_topics", []))
                        record.query_patterns      = json.dumps(memory.get("query_patterns", {}))
                        record.pain_points         = json.dumps(memory.get("pain_points", []))
                        record.goals               = json.dumps(memory.get("goals", []))
                        record.interaction_count   = memory.get("interaction_count", 0)
                        record.satisfaction_avg    = memory.get("satisfaction_avg", 0.0)
                        record.last_seen           = datetime.now()
                        record.updated_at          = datetime.now()
                    else:
                        session.add(StudentMemoryModel(
                            student_id=student_id,
                            preferred_topics  = json.dumps(memory.get("preferred_topics", [])),
                            query_patterns    = json.dumps(memory.get("query_patterns", {})),
                            pain_points       = json.dumps(memory.get("pain_points", [])),
                            goals             = json.dumps(memory.get("goals", [])),
                            interaction_count = memory.get("interaction_count", 0),
                            satisfaction_avg  = memory.get("satisfaction_avg", 0.0),
                            last_seen         = datetime.now(),
                            updated_at        = datetime.now(),
                        ))
            except Exception as e:
                logger.debug(f"Memory DB write failed: {e}")

    def update_after_query(
        self,
        student_id: str,
        query: str,
        intent: str,
        success: bool,
        response_score: float = 0.0,
    ):
        """Update student memory after every interaction."""
        memory = self.get(student_id)

        # Increment interaction count
        memory["interaction_count"] = memory.get("interaction_count", 0) + 1
        memory["last_seen"] = datetime.now().isoformat()[:16]

        # Track topic preferences from intent
        topic = self._extract_topic(query, intent)
        if topic:
            topics = memory.get("preferred_topics", [])
            # Keep a frequency-weighted list (most recent = higher weight)
            # Insert at front, deduplicate, keep top 10
            if topic in topics:
                topics.remove(topic)
            topics.insert(0, topic)
            memory["preferred_topics"] = topics[:10]

        # Track pain points (repeated grievances = pain point)
        if intent == "submit_grievance":
            pain = self._extract_grievance_category(query)
            pain_points = memory.get("pain_points", [])
            pain_points.append(pain)
            # Keep only unique, most recent 5
            seen = set()
            unique = []
            for p in pain_points:
                if p not in seen:
                    seen.add(p)
                    unique.append(p)
            memory["pain_points"] = unique[-5:]

        # Track query time patterns
        now = datetime.now()
        patterns = memory.get("query_patterns", {})
        hour = now.hour
        if hour < 6:    time_slot = "late_night"
        elif hour < 12: time_slot = "morning"
        elif hour < 17: time_slot = "afternoon"
        elif hour < 21: time_slot = "evening"
        else:           time_slot = "night"
        patterns["time_slot"] = time_slot
        patterns["last_intent"] = intent
        memory["query_patterns"] = patterns

        # Update running satisfaction average
        if response_score > 0:
            prev_avg   = memory.get("satisfaction_avg", 0.0)
            prev_count = memory.get("interaction_count", 1) - 1
            new_avg    = ((prev_avg * prev_count) + response_score) / memory["interaction_count"]
            memory["satisfaction_avg"] = round(new_avg, 3)

        self.save(student_id, memory)

    def _extract_topic(self, query: str, intent: str) -> Optional[str]:
        """Extract the main topic from a query for preference tracking."""
        import re
        q = query.lower()

        TOPIC_MAP = {
            "library_research":    r"(?:on|about|for)\s+(.{3,30})$",
            "generate_study_notes": r"(?:on|about|for)\s+(.{3,30})$",
            "knowledge_query":     None,
        }

        if intent == "event_registration":
            # Extract event keywords
            words = [w for w in q.split() if len(w) > 3 and w not in
                     {"register", "sign", "attend", "join", "enroll", "want", "book"}]
            return " ".join(words[:3]) if words else None

        if intent in ("library_research", "generate_study_notes"):
            m = re.search(r"(?:on|about|for|notes?)\s+([a-z\s]{3,30})", q)
            if m:
                return m.group(1).strip()

        # Department-based topics
        DEPT_TOPICS = {
            "lab_reservation":     "lab_work",
            "submit_grievance":    "campus_issues",
            "generate_document":   "admin_documents",
        }
        return DEPT_TOPICS.get(intent)

    def _extract_grievance_category(self, query: str) -> str:
        q = query.lower()
        if any(w in q for w in ["wifi", "internet", "network"]): return "wifi"
        if any(w in q for w in ["hostel", "room", "mess"]):       return "hostel"
        if any(w in q for w in ["bus", "transport"]):             return "transport"
        if any(w in q for w in ["exam", "grade", "marks"]):       return "academic"
        return "general"

    def _default_memory(self, student_id: str) -> Dict:
        return {
            "student_id":        student_id,
            "preferred_topics":  [],
            "query_patterns":    {},
            "pain_points":       [],
            "goals":             [],
            "interaction_count": 0,
            "satisfaction_avg":  0.0,
            "last_seen":         None,
        }

    def _deserialise(self, record) -> Dict:
        def safe_json(s):
            try: return json.loads(s or "[]")
            except: return []

        return {
            "student_id":        record.student_id,
            "preferred_topics":  safe_json(record.preferred_topics),
            "query_patterns":    safe_json(record.query_patterns) if isinstance(
                                     record.query_patterns, str) else (record.query_patterns or {}),
            "pain_points":       safe_json(record.pain_points),
            "goals":             safe_json(record.goals),
            "interaction_count": record.interaction_count or 0,
            "satisfaction_avg":  record.satisfaction_avg or 0.0,
            "last_seen":         str(record.last_seen)[:16] if record.last_seen else None,
        }


class FeedbackCollector:
    """
    Records thumbs up/down and optional intent corrections per response.
    Used by AdaptiveRouter to patch routing exceptions automatically.
    """

    def __init__(self, db=None):
        self._db = db
        # In-memory fallback
        self._feedback_store: List[Dict] = []

    def record(
        self,
        student_id: str,
        query: str,
        intent_used: str,
        rating: int,                    # 1-5 (1=bad, 5=great) or 1/5 for thumbs
        correct_intent: str = None,     # student's correction if wrong
        response_preview: str = None,
    ):
        """Record feedback after a chat response."""
        entry = {
            "student_id":     student_id,
            "query":          query[:500],
            "intent_used":    intent_used,
            "rating":         rating,
            "correct_intent": correct_intent,
            "response":       (response_preview or "")[:200],
            "created_at":     datetime.now().isoformat(),
        }

        # In-memory store (always)
        self._feedback_store.append(entry)
        if len(self._feedback_store) > 1000:
            self._feedback_store = self._feedback_store[-500:]  # keep last 500

        # Persist to DB
        if self._db:
            try:
                from app.models.feedback import ResponseFeedback
                with self._db.get_session() as session:
                    session.add(ResponseFeedback(
                        student_id     = student_id,
                        query          = query[:500],
                        intent_used    = intent_used,
                        rating         = rating,
                        correct_intent = correct_intent,
                        response       = (response_preview or "")[:200],
                        created_at     = datetime.now(),
                    ))
                logger.debug(f"Feedback recorded: {intent_used} → rating={rating}")
            except Exception as e:
                logger.debug(f"Feedback DB write failed: {e}")

    def get_intent_ratings(self, days: int = 7) -> Dict[str, float]:
        """
        Returns average rating per intent over the last N days.
        Used by AdaptiveRouter to identify weak intents.
        """
        cutoff = datetime.now() - timedelta(days=days)
        intent_scores: Dict[str, List[int]] = {}

        # From memory
        for entry in self._feedback_store:
            try:
                created = datetime.fromisoformat(entry["created_at"])
                if created < cutoff:
                    continue
            except Exception:
                pass
            intent = entry.get("intent_used", "")
            if intent:
                intent_scores.setdefault(intent, []).append(entry.get("rating", 3))

        # From DB
        if self._db:
            try:
                from app.models.feedback import ResponseFeedback
                with self._db.get_session() as session:
                    records = session.query(ResponseFeedback).filter(
                        ResponseFeedback.created_at >= cutoff
                    ).all()
                    for r in records:
                        intent_scores.setdefault(r.intent_used, []).append(r.rating)
            except Exception as e:
                logger.debug(f"Feedback DB read failed: {e}")

        return {
            intent: round(sum(scores) / len(scores), 2)
            for intent, scores in intent_scores.items()
            if scores
        }

    def get_misrouted_patterns(self, min_count: int = 3) -> List[Dict]:
        """
        Returns query patterns where students provided a correction.
        Used by AdaptiveRouter to add routing exceptions.
        """
        corrections: Dict[str, Dict] = {}

        all_feedback = list(self._feedback_store)

        # Load from DB too
        if self._db:
            try:
                from app.models.feedback import ResponseFeedback
                with self._db.get_session() as session:
                    records = session.query(ResponseFeedback).filter(
                        ResponseFeedback.correct_intent.isnot(None)
                    ).all()
                    for r in records:
                        all_feedback.append({
                            "query":          r.query,
                            "intent_used":    r.intent_used,
                            "correct_intent": r.correct_intent,
                            "rating":         r.rating,
                        })
            except Exception as e:
                logger.debug(f"Misrouted patterns DB read failed: {e}")

        for entry in all_feedback:
            if not entry.get("correct_intent"):
                continue
            key = f"{entry['intent_used']}→{entry['correct_intent']}"
            if key not in corrections:
                corrections[key] = {
                    "wrong_intent":   entry["intent_used"],
                    "correct_intent": entry["correct_intent"],
                    "queries":        [],
                    "count":          0,
                }
            corrections[key]["count"] += 1
            corrections[key]["queries"].append(entry["query"][:100])

        return [
            v for v in corrections.values()
            if v["count"] >= min_count
        ]

    def get_recent_stats(self, days: int = 1) -> Dict:
        """Quick stats for autonomy dashboard."""
        ratings = list(self.get_intent_ratings(days).values())
        return {
            "total_feedback":    len(self._feedback_store),
            "avg_rating":        round(sum(ratings) / len(ratings), 2) if ratings else 0,
            "intents_tracked":   len(ratings),
            "corrections_given": sum(
                1 for f in self._feedback_store if f.get("correct_intent")
            ),
        }


class AdaptiveRouter:
    """
    Reads feedback and automatically patches routing exceptions.
    If an intent consistently gets rating < 2.0 AND students provide
    corrections → adds an exception to the NIM classifier's fallback.

    Runs weekly (called by CampusMonitor) or can be triggered manually.
    """

    def __init__(self, feedback_collector: FeedbackCollector, db=None):
        self._feedback  = feedback_collector
        self._db        = db
        # In-memory exception store (also persisted to DB)
        self._exceptions: Dict[str, str] = {}  # query_pattern → correct_intent
        self._last_run:   Optional[datetime] = None
        self._corrections_applied = 0

    def adapt_routing(self) -> Dict:
        """
        Main adaptation loop. Should be called weekly.
        Returns summary of changes made.
        """
        self._last_run = datetime.now()
        changes = []

        # 1. Find intents with consistently low ratings
        intent_ratings = self._feedback.get_intent_ratings(days=7)
        weak_intents = {
            intent: avg
            for intent, avg in intent_ratings.items()
            if avg < 2.5
        }

        if weak_intents:
            logger.info(f"Weak intents detected: {weak_intents}")

        # 2. Find misrouted patterns (student provided corrections)
        misrouted = self._feedback.get_misrouted_patterns(min_count=3)

        for pattern in misrouted:
            wrong   = pattern["wrong_intent"]
            correct = pattern["correct_intent"]
            count   = pattern["count"]
            queries = pattern["queries"]

            if wrong in weak_intents or count >= 5:
                # Extract common keywords from misrouted queries
                keywords = self._extract_common_keywords(queries)
                if keywords:
                    key = " ".join(keywords[:3])
                    self._exceptions[key] = correct
                    self._corrections_applied += 1

                    # Persist to DB
                    self._save_exception(key, wrong, correct, count)

                    changes.append({
                        "action":          "routing_exception_added",
                        "trigger":         key,
                        "wrong_intent":    wrong,
                        "correct_intent":  correct,
                        "times_seen":      count,
                    })
                    logger.info(
                        f"Routing exception added: '{key}' → {correct} "
                        f"(was {wrong}, seen {count}x)"
                    )

        # 3. Update NIM classifier with new exceptions
        if changes:
            self._patch_nim_classifier(changes)

        return {
            "ran_at":            self._last_run.isoformat(),
            "weak_intents":      weak_intents,
            "exceptions_added":  len(changes),
            "total_exceptions":  len(self._exceptions),
            "total_corrections": self._corrections_applied,
            "changes":           changes,
        }

    def get_exception(self, query: str) -> Optional[str]:
        """
        Check if a query matches a known routing exception.
        Called before NIM classification as a fast override.
        """
        q = query.lower()
        for pattern, correct_intent in self._exceptions.items():
            if all(kw in q for kw in pattern.split()):
                logger.info(f"Routing exception matched: '{pattern}' → {correct_intent}")
                return correct_intent
        return None

    def _extract_common_keywords(self, queries: List[str]) -> List[str]:
        """Extract keywords that appear in most of the misrouted queries."""
        STOP = {
            "me", "my", "i", "the", "a", "an", "is", "for", "to",
            "and", "or", "in", "on", "at", "of", "with", "can", "please"
        }
        word_counts: Counter = Counter()
        for q in queries:
            words = [w for w in q.lower().split() if len(w) > 3 and w not in STOP]
            word_counts.update(words)

        # Keep words appearing in at least half the queries
        threshold = max(len(queries) // 2, 2)
        return [w for w, c in word_counts.most_common(5) if c >= threshold]

    def _patch_nim_classifier(self, changes: List[Dict]):
        """
        Notify NIM classifier of new routing exceptions.
        The exceptions are checked before NIM call for instant routing.
        """
        try:
            from app.core.nim_classifier import nim_classifier
            for change in changes:
                trigger = change["trigger"]
                correct = change["correct_intent"]
                nim_classifier._exceptions = getattr(
                    nim_classifier, "_exceptions", {}
                )
                nim_classifier._exceptions[trigger] = correct
            logger.info(
                f"NIM classifier patched with {len(changes)} new routing exceptions"
            )
        except Exception as e:
            logger.warning(f"Failed to patch NIM classifier: {e}")

    def _save_exception(self, pattern: str, wrong: str, correct: str, count: int):
        """Persist routing exception to DB for persistence across restarts."""
        if not self._db:
            return
        try:
            from app.models.routing_exception import RoutingException
            with self._db.get_session() as session:
                existing = session.query(RoutingException).filter_by(
                    query_pattern=pattern
                ).first()
                if existing:
                    existing.correct_intent = correct
                    existing.times_seen     = count
                    existing.updated_at     = datetime.now()
                else:
                    session.add(RoutingException(
                        query_pattern  = pattern,
                        wrong_intent   = wrong,
                        correct_intent = correct,
                        times_seen     = count,
                        created_at     = datetime.now(),
                        updated_at     = datetime.now(),
                    ))
        except Exception as e:
            logger.debug(f"Exception DB write failed: {e}")

    def load_exceptions(self):
        """Load saved routing exceptions from DB on startup."""
        if not self._db:
            return
        try:
            from app.models.routing_exception import RoutingException
            with self._db.get_session() as session:
                records = session.query(RoutingException).all()
                for r in records:
                    self._exceptions[r.query_pattern] = r.correct_intent
            if self._exceptions:
                logger.info(
                    f"Loaded {len(self._exceptions)} routing exceptions from DB"
                )
        except Exception as e:
            logger.debug(f"Exception DB load failed: {e}")


class LearningEngine:
    """
    Top-level coordinator for the self-learning system.
    Wires together StudentMemory, FeedbackCollector, and AdaptiveRouter.
    """

    def __init__(self, db=None, llm_manager=None):
        self._db          = db
        self._llm_manager = llm_manager
        self.memory       = StudentMemory(db)
        self.feedback     = FeedbackCollector(db)
        self.router       = AdaptiveRouter(self.feedback, db)

    def update_after_query(
        self,
        student_id: str,
        query: str,
        intent: str,
        success: bool,
        response: str = "",
        response_score: float = 0.0,
    ):
        """
        Called after every chat interaction.
        Updates student memory and optionally scores response quality via reward model.
        """
        # Score response using NIM reward model if available and no score provided
        if response and not response_score and self._llm_manager:
            try:
                response_score = self._llm_manager.score_response(
                    prompt=query,
                    response=response[:500],
                )
            except Exception:
                response_score = 0.75  # neutral fallback

        self.memory.update_after_query(
            student_id, query, intent, success, response_score
        )

    def record_feedback(
        self,
        student_id: str,
        query: str,
        intent_used: str,
        rating: int,
        correct_intent: str = None,
        response_preview: str = None,
    ):
        """Called when student gives thumbs up/down feedback."""
        self.feedback.record(
            student_id, query, intent_used, rating,
            correct_intent, response_preview
        )

        # If rating is very low (1), trigger immediate routing check
        if rating <= 1 and correct_intent:
            logger.info(
                f"Low rating received for {intent_used} → {correct_intent}. "
                f"Will check for routing exception next adaptation cycle."
            )

    def get_memory(self, student_id: str) -> Dict:
        """Get student memory for personalisation."""
        return self.memory.get(student_id)

    def adapt_routing(self) -> Dict:
        """Run the routing adaptation cycle (call weekly)."""
        result = self.router.adapt_routing()
        logger.info(
            f"Routing adaptation complete: "
            f"{result['exceptions_added']} new exceptions added"
        )
        return result

    def check_routing_exception(self, query: str) -> Optional[str]:
        """
        Fast pre-check before NIM classification.
        Returns a known correct intent if query matches an exception, else None.
        """
        return self.router.get_exception(query)

    def get_stats(self) -> Dict:
        """Stats for analytics dashboard."""
        feedback_stats = self.feedback.get_recent_stats(days=7)
        return {
            "feedback":           feedback_stats,
            "routing_exceptions": len(self.router._exceptions),
            "corrections_applied": self.router._corrections_applied,
            "last_adaptation":    str(self.router._last_run)[:16] if self.router._last_run else "never",
        }

    def startup(self):
        """Load persisted routing exceptions on startup."""
        self.router.load_exceptions()
        logger.info("Learning engine started")


# ── Singleton (wired up in main.py startup) ────────────────────────────────────
learning_engine = LearningEngine()
