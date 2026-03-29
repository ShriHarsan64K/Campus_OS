"""
CampusOS NIM Classifier — M1
=============================
Replaces 500 lines of brittle regex in master_agent._classify_intents()
with a single NIM call to nvidia/llama-3.1-nemotron-nano-8b-v1.

Why this is better:
  - Zero routing bugs: NIM understands "Robotics Challenge" ≠ "all events"
  - Multilingual: handles Tamil/Hindi/Telugu mix without translation layer
  - Context-aware: uses last 3 messages to resolve "it", "that event", "the same"
  - Structured output: always returns valid JSON with confidence score
  - Self-correcting: falls back to regex classifier if NIM returns invalid JSON

Usage:
    from app.core.nim_classifier import nim_classifier
    result = nim_classifier.classify("Register me for AI workshop tomorrow")
    # → {"intents": ["event_registration"], "is_specific_event": True,
    #    "event_name": "AI Workshop", "confidence": 0.97, ...}
"""

import json
import re
import logging
from typing import List, Dict, Any

logger = logging.getLogger("campusos.nim_classifier")

# ── All valid intents ──────────────────────────────────────────────────────────
VALID_INTENTS = [
    "list_events",
    "event_registration",
    "register_all_events",
    "event_cancellation",
    "check_registrations",
    "submit_grievance",
    "track_grievance",
    "list_grievances",
    "resolve_grievance",
    "delete_grievance",
    "lab_reservation",
    "list_equipment",
    "check_lab_reservations",
    "return_equipment",
    "set_reminder",
    "cancel_reminder",
    "list_reminders",
    "setup_exam_reminders",
    "generate_document",
    "list_templates",
    "library_research",
    "generate_study_notes",
    "library_info",
    "summarize_article",
    "knowledge_query",
    "set_event_reminders",
    "register_all_events",
    "set_goal",
    "check_goals",
]

# ── Intent descriptions for the LLM ───────────────────────────────────────────
INTENT_DESCRIPTIONS = """
list_events            → show/find upcoming campus events or workshops
event_registration     → register for a SPECIFIC named event ("the AI workshop", "Robotics Challenge")
register_all_events    → register for ALL/MULTIPLE events at once ("sign me up for all", "every event")
event_cancellation     → cancel/unregister from an event
check_registrations    → show MY registered events
submit_grievance       → file a complaint (wifi, hostel, academic, transport issue)
track_grievance        → check status of a complaint ticket (GRV-XXXX)
list_grievances        → show ALL my complaints/tickets
resolve_grievance      → mark a complaint as resolved
delete_grievance       → withdraw/delete a complaint
lab_reservation        → reserve specific lab equipment (arduino, oscilloscope, raspberry pi)
list_equipment         → show available lab equipment
check_lab_reservations → show MY active lab reservations
return_equipment       → return/cancel lab equipment reservation
set_reminder           → create a reminder for a specific time
cancel_reminder        → cancel/delete a reminder
list_reminders         → show MY scheduled reminders
setup_exam_reminders   → auto-create reminders for all upcoming exams
generate_document      → create a formal document (leave letter, NOC, bonafide certificate)
list_templates         → show available document templates
library_research       → find/search academic research papers on a topic
generate_study_notes   → create study notes or explanation for a topic
library_info           → library timings, ebook access, book renewal info
summarize_article      → summarize a URL or article
knowledge_query        → general campus question (attendance, fees, hostel rules, facilities)
set_event_reminders    → set reminders for registered events (used with register_all_events)
set_goal               → set a long-term goal ("I want to get placed", "improve CGPA")
check_goals            → check progress on active goals
"""

# ── System prompt for NIM classifier ──────────────────────────────────────────
SYSTEM_PROMPT = """You are an intent classifier for CampusOS, an AI assistant for SRMIST students.
Classify student queries into intents. Return ONLY valid JSON, no explanation, no markdown.

Key rules:
1. "register me for the AI workshop" → event_registration (specific event named)
2. "register me for all events" / "sign me up for every workshop" → register_all_events
3. "show my grievances" / "my tickets" → list_grievances (NOT submit_grievance)
4. "wifi not working" / "hostel problem" → submit_grievance
5. "my registrations" / "what events am I in" → check_registrations
6. "study notes on ML" → generate_study_notes (NOT library_research)
7. "find papers on ML" → library_research (NOT generate_study_notes)
8. Multiple intents allowed: "register + remind" → ["event_registration", "set_reminder"]
9. "it" / "that event" / "same" → resolve using conversation context provided

Always return this exact JSON structure:
{
  "intents": ["intent_name"],
  "is_specific_event": true/false,
  "event_name": "name or null",
  "topic": "topic for research/notes or null",
  "document_type": "leave_letter/noc/bonafide/etc or null",
  "is_all_events": true/false,
  "equipment_name": "equipment name or null",
  "confidence": 0.0-1.0
}"""


class NIMClassifier:
    """
    LLM-first intent classifier using NVIDIA NIM.
    Falls back to regex-based classifier if NIM unavailable or returns invalid JSON.
    """

    def __init__(self, llm_manager=None):
        self._llm_manager = llm_manager
        self._call_count   = 0
        self._error_count  = 0
        self._fallback_count = 0

    def set_llm_manager(self, llm_manager):
        """Wire up after LLM manager is initialised."""
        self._llm_manager = llm_manager

    def classify(
        self,
        query: str,
        context: List[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Classify a student query into one or more intents.

        Args:
            query   : The student's message
            context : Last N messages from ConversationMemory
                      [{"role": "user"|"assistant", "content": "..."}]

        Returns:
            {
              "intents":          ["event_registration"],
              "is_specific_event": True,
              "event_name":        "AI Workshop",
              "topic":             None,
              "document_type":     None,
              "is_all_events":     False,
              "equipment_name":    None,
              "confidence":        0.97,
              "source":            "nim" | "fallback"
            }
        """
        self._call_count += 1

        # Try NIM first
        if self._llm_manager and self._llm_manager._nim_client:
            result = self._classify_with_nim(query, context or [])
            if result:
                result["source"] = "nim"
                logger.info(
                    f"NIM classified '{query[:50]}' → {result['intents']} "
                    f"(conf={result.get('confidence', 0):.2f})"
                )
                return result

        # Fallback to regex
        self._fallback_count += 1
        intents = self._regex_fallback(query)
        logger.info(f"Regex fallback: '{query[:50]}' → {intents}")
        return {
            "intents":           intents,
            "is_specific_event": len(intents) == 1 and intents[0] == "event_registration",
            "event_name":        None,
            "topic":             None,
            "document_type":     None,
            "is_all_events":     "register_all_events" in intents,
            "equipment_name":    None,
            "confidence":        0.7,
            "source":            "fallback",
        }

    def classify_intents_only(
        self,
        query: str,
        context: List[Dict] = None,
    ) -> List[str]:
        """Convenience method — returns just the list of intents."""
        return self.classify(query, context).get("intents", ["knowledge_query"])

    # ── NIM Classification ─────────────────────────────────────────────────────

    def _classify_with_nim(
        self,
        query: str,
        context: List[Dict],
    ) -> Dict[str, Any]:
        """Call NIM with structured JSON prompt."""
        try:
            # Build context string
            ctx_str = ""
            if context:
                recent = context[-3:]  # last 3 messages
                ctx_lines = []
                for msg in recent:
                    role    = msg.get("role", "")
                    content = msg.get("content", "")[:150]
                    ctx_lines.append(f"{role}: {content}")
                ctx_str = "\nConversation context:\n" + "\n".join(ctx_lines) + "\n"

            user_prompt = (
                f"{ctx_str}"
                f"\nIntent descriptions:\n{INTENT_DESCRIPTIONS}"
                f"\nStudent query: \"{query}\"\n"
                f"\nReturn ONLY valid JSON:"
            )

            raw = self._llm_manager.query(
                prompt=user_prompt,
                system_prompt=SYSTEM_PROMPT,
                task_type="intent",
                temperature=0.0,      # deterministic
                max_tokens=200,
            )

            return self._parse_json(raw, query)

        except Exception as e:
            self._error_count += 1
            logger.warning(f"NIM classifier error: {e}")
            return None

    def _parse_json(self, raw: str, query: str) -> Dict[str, Any]:
        """Parse and validate NIM response JSON."""
        if not raw:
            return None

        # Strip markdown fences if present
        clean = raw.strip()
        clean = re.sub(r"^```(?:json)?\s*", "", clean, flags=re.MULTILINE)
        clean = re.sub(r"\s*```$",          "", clean, flags=re.MULTILINE)
        clean = clean.strip()

        try:
            data = json.loads(clean)
        except json.JSONDecodeError:
            # Try extracting JSON from within the response
            m = re.search(r"\{.*\}", clean, re.DOTALL)
            if m:
                try:
                    data = json.loads(m.group(0))
                except json.JSONDecodeError:
                    logger.warning(f"NIM returned invalid JSON: {clean[:200]}")
                    return None
            else:
                logger.warning(f"No JSON found in NIM response: {clean[:200]}")
                return None

        # Validate intents
        raw_intents = data.get("intents", [])
        if isinstance(raw_intents, str):
            raw_intents = [raw_intents]

        valid_intents = [i for i in raw_intents if i in VALID_INTENTS]
        if not valid_intents:
            logger.warning(f"NIM returned no valid intents: {raw_intents}")
            return None

        return {
            "intents":           valid_intents,
            "is_specific_event": bool(data.get("is_specific_event", False)),
            "event_name":        data.get("event_name"),
            "topic":             data.get("topic"),
            "document_type":     data.get("document_type"),
            "is_all_events":     bool(data.get("is_all_events", False)),
            "equipment_name":    data.get("equipment_name"),
            "confidence":        float(data.get("confidence", 0.85)),
        }

    # ── Regex Fallback ─────────────────────────────────────────────────────────

    def _regex_fallback(self, query: str) -> List[str]:
        """
        Lightweight regex fallback when NIM is unavailable.
        Covers the most common intents reliably.
        """
        q = query.lower().strip()

        def has(words): return any(w in q for w in words)
        def has_re(patterns): return any(re.search(p, q) for p in patterns)

        # Check list/track intents FIRST to avoid misrouting
        if has_re([r"(show|list|my).{0,20}(grievance|complaint|ticket)", r"my tickets"]):
            return ["list_grievances"]
        if has_re([r"grv-\d{4}", r"track.{0,20}(ticket|complaint)"]):
            return ["track_grievance"]
        if has_re([r"(show|list|my).{0,20}(registration|registered|enrolled)", r"my bookings"]):
            return ["check_registrations"]
        if has_re([r"(show|list|my).{0,20}(reservation|lab booking)"]):
            return ["check_lab_reservations"]
        if has_re([r"(show|list|my).{0,20}reminder"]):
            return ["list_reminders"]

        # Grievance submit
        if has(["wifi", "internet not", "hostel problem", "complaint", "grievance"]) or \
           has_re([r"(wifi|internet).{0,20}(not work|slow|down)", r"(hostel|room|mess).{0,20}(problem|issue)"]):
            return ["submit_grievance"]

        # Events
        if has_re([r"register.{0,30}all|all.{0,10}event|every.{0,10}event"]):
            intents = ["register_all_events"]
            if has(["remind", "reminder"]): intents.append("set_event_reminders")
            return intents

        if has_re([r"register.{0,30}(me|for)|sign up|enroll me|book me"]):
            intents = ["event_registration"]
            if has(["remind", "reminder"]): intents.append("set_reminder")
            return intents

        if has_re([r"(show|list|find|any|what).{0,20}event"]):
            return ["list_events"]

        # Lab
        if has(["arduino", "raspberry", "oscilloscope", "multimeter", "3d printer"]) or \
           has_re([r"(reserve|borrow|book).{0,20}(equipment|lab|kit)"]):
            return ["lab_reservation"]
        if has_re([r"(show|list|available).{0,20}(equipment|lab equipment)"]):
            return ["list_equipment"]
        if has_re([r"return.{0,20}(equipment|lab|arduino)"]):
            return ["return_equipment"]

        # Reminders
        if has_re([r"remind.{0,30}exam", r"exam.{0,20}remind"]):
            return ["setup_exam_reminders"]
        if has_re([r"cancel.{0,20}reminder"]):
            return ["cancel_reminder"]
        if has(["remind me", "set reminder", "reminder"]):
            return ["set_reminder"]

        # Documents
        if has_re([r"(leave|noc|bonafide|internship|medical leave|scholarship).{0,20}(letter|certificate|form)"]):
            return ["generate_document"]
        if has(["generate document", "create document", "write a letter"]):
            return ["generate_document"]
        if has(["study notes", "notes on", "make notes"]):
            return ["generate_study_notes"]

        # Library
        if has_re([r"(find|search|show).{0,20}(paper|research|journal)"]):
            return ["library_research"]
        if has(["library timing", "library hours", "library open"]):
            return ["library_info"]
        if has_re([r"summariz|summary of"]):
            return ["summarize_article"]

        # Cancel / return
        if has_re([r"cancel.{0,20}(registration|event)"]):
            return ["event_cancellation"]
        if has_re([r"(resolve|close).{0,20}(ticket|grv)"]):
            return ["resolve_grievance"]

        # Goals
        if has_re([r"i want to.{0,30}(get placed|improve cgpa|publish|research)"]):
            return ["set_goal"]

        # Default: campus knowledge
        return ["knowledge_query"]

    # ── Stats ──────────────────────────────────────────────────────────────────

    def stats(self) -> dict:
        total = self._call_count or 1
        return {
            "total_calls":       self._call_count,
            "nim_calls":         self._call_count - self._fallback_count,
            "fallback_calls":    self._fallback_count,
            "error_count":       self._error_count,
            "nim_success_rate":  round(
                (self._call_count - self._fallback_count - self._error_count) / total, 3
            ),
        }


# ── Singleton ──────────────────────────────────────────────────────────────────
nim_classifier = NIMClassifier()
