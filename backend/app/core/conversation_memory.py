"""
CampusOS Conversation Memory — M5 (v2 — DB-backed)
====================================================
DB-persisted sessions survive hot-reloads.
Checks multiple field name variants for entity extraction.
"""

import re
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

logger = logging.getLogger("campusos.conversation_memory")

PRONOUN_PATTERNS = [
    r"\bit\b", r"\bthat\b", r"\bthis event\b", r"\bthe event\b",
    r"\bthe same\b", r"\bsame event\b", r"\bthat workshop\b",
    r"\bthe workshop\b", r"\bthat hackathon\b", r"\bthe seminar\b",
    r"\bthat equipment\b", r"\bthe equipment\b", r"\bthe kit\b", r"\bthat kit\b",
    r"\bthat topic\b", r"\bthe topic\b", r"\bmore about it\b", r"\bmore on it\b",
    r"\bthat ticket\b", r"\bthe ticket\b", r"\bmy ticket\b",
]
_PRONOUN_RE = re.compile("|".join(PRONOUN_PATTERNS), re.IGNORECASE)


class ConversationMemory:
    def __init__(self):
        self._sessions: Dict[str, List[Dict]] = {}

    def add(self, student_id: str, role: str, content: str,
            intent: str = None, data: Dict = None):
        if student_id not in self._sessions:
            self._sessions[student_id] = self._load_from_db(student_id)

        entities = self._extract_entities(data or {}, intent or "")

        self._sessions[student_id].append({
            "role":      role,
            "content":   str(content)[:300],
            "intent":    intent,
            "entities":  entities,
            "timestamp": datetime.now().isoformat()[:16],
        })
        self._sessions[student_id] = self._sessions[student_id][-10:]
        self._save_to_db(student_id)

    def resolve_query(self, student_id: str, query: str) -> str:
        if not _PRONOUN_RE.search(query):
            return query

        if student_id not in self._sessions:
            self._sessions[student_id] = self._load_from_db(student_id)

        history = self._sessions.get(student_id, [])
        if not history:
            return query

        last_event     = self._find_last_entity(history, "event_title")
        last_equipment = self._find_last_entity(history, "equipment_name")
        last_topic     = self._find_last_entity(history, "topic")
        last_ticket    = self._find_last_entity(history, "ticket_id")

        resolved = query
        q_lower  = query.lower()

        # Equipment takes priority over event for "it" when last action was lab
        if last_equipment and any(p in q_lower for p in
            ["it", "that equipment", "the equipment", "the kit", "that kit"]):
            resolved = re.sub(
                r"\b(it|that equipment|the equipment|the kit|that kit)\b",
                last_equipment, resolved, flags=re.IGNORECASE)
            logger.info(f"M5 resolved equipment: \'{query}\' -> \'{resolved}\'")

        elif last_event and any(p in q_lower for p in
            ["it", "that event", "this event", "the event", "the same",
             "same event", "that workshop", "the workshop", "that hackathon", "the seminar"]):
            resolved = re.sub(
                r"\b(it|that event|this event|the event|the same|same event|"
                r"that workshop|the workshop|that hackathon|the seminar)\b",
                last_event, resolved, flags=re.IGNORECASE)
            logger.info(f"M5 resolved event: \'{query}\' -> \'{resolved}\'")

        elif last_topic and any(p in q_lower for p in
            ["it", "that topic", "the topic", "more about it", "more on it"]):
            resolved = re.sub(
                r"\b(it|that topic|the topic)\b",
                last_topic, resolved, flags=re.IGNORECASE)

        elif last_ticket and any(p in q_lower for p in
            ["that ticket", "the ticket", "my ticket"]):
            resolved = re.sub(
                r"\b(that ticket|the ticket|my ticket)\b",
                last_ticket, resolved, flags=re.IGNORECASE)

        return resolved

    def get_context_for_nim(self, student_id: str, n: int = 3) -> List[Dict]:
        if student_id not in self._sessions:
            self._sessions[student_id] = self._load_from_db(student_id)
        history = self._sessions.get(student_id, [])
        recent  = history[-n:] if len(history) >= n else history
        return [{"role": m["role"], "content": m["content"]} for m in recent]

    def get_last_intent(self, student_id: str) -> Optional[str]:
        history = self._sessions.get(student_id, [])
        for msg in reversed(history):
            if msg.get("intent") and msg["role"] == "user":
                return msg["intent"]
        return None

    def get_session_summary(self, student_id: str) -> Dict:
        history = self._sessions.get(student_id, [])
        return {
            "message_count": len(history),
            "last_intent":   self.get_last_intent(student_id),
            "last_entities": self._get_all_recent_entities(student_id),
        }

    def clear_session(self, student_id: str):
        self._sessions.pop(student_id, None)
        self._clear_db(student_id)

    def _load_from_db(self, student_id: str) -> List[Dict]:
        try:
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel
            with db.get_session() as session:
                record = session.query(StudentMemoryModel).filter_by(
                    student_id=student_id).first()
                if record:
                    patterns = json.loads(record.query_patterns or "{}")
                    hist = patterns.get("_conv_history", [])
                    if hist:
                        logger.debug(f"M5 loaded {len(hist)} messages from DB for {student_id}")
                        return hist
        except Exception as e:
            logger.debug(f"Conv load from DB failed: {e}")
        return []

    def _save_to_db(self, student_id: str):
        try:
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel
            history = self._sessions.get(student_id, [])
            with db.get_session() as session:
                record = session.query(StudentMemoryModel).filter_by(
                    student_id=student_id).first()
                if record:
                    patterns = json.loads(record.query_patterns or "{}")
                    patterns["_conv_history"] = history
                    record.query_patterns = json.dumps(patterns)
                else:
                    session.add(StudentMemoryModel(
                        student_id=student_id,
                        query_patterns=json.dumps({"_conv_history": history})
                    ))
        except Exception as e:
            logger.debug(f"Conv save to DB failed: {e}")

    def _clear_db(self, student_id: str):
        try:
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel
            with db.get_session() as session:
                record = session.query(StudentMemoryModel).filter_by(
                    student_id=student_id).first()
                if record:
                    patterns = json.loads(record.query_patterns or "{}")
                    patterns.pop("_conv_history", None)
                    record.query_patterns = json.dumps(patterns)
        except Exception:
            pass

    def _extract_entities(self, data: Dict, intent: str) -> Dict:
        entities = {}
        if not data:
            return entities

        # Equipment — check all possible field names lab agent might use
        eq = (data.get("equipment_name")
              or data.get("equipment")
              or data.get("item_name")
              or (data.get("reservation") or {}).get("equipment_name"))
        if eq:
            entities["equipment_name"] = str(eq)

        # Event title — check registrations list too
        ev = data.get("event_title")
        if not ev and data.get("registrations"):
            regs = data["registrations"]
            if isinstance(regs, list) and regs:
                ev = regs[0].get("event_title")
        if ev and isinstance(ev, str):
            entities["event_title"] = ev

        # Topic
        topic = data.get("topic") or data.get("search_query")
        if topic and intent in ("library_research", "generate_study_notes"):
            entities["topic"] = str(topic)

        # Ticket
        ticket = data.get("ticket_id")
        if ticket:
            entities["ticket_id"] = str(ticket)

        return entities

    def _find_last_entity(self, history: List[Dict], key: str) -> Optional[str]:
        for msg in reversed(history):
            val = (msg.get("entities") or {}).get(key)
            if val:
                return val
        return None

    def _get_all_recent_entities(self, student_id: str) -> Dict:
        history = self._sessions.get(student_id, [])
        entities = {}
        for msg in history:
            entities.update(msg.get("entities") or {})
        return entities


conversation_memory = ConversationMemory()
