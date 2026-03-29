from app.agents.base_agent import BaseAgent
from app.models.reminders import Reminder
from app.utils.notifications import notify_reminder_fired
from typing import Dict, Any
from datetime import datetime, timedelta, date
import re
import json
from pathlib import Path


# Load exam calendar from srmist_data.json for auto-reminders
def _load_exam_dates() -> list:
    json_path = Path(__file__).resolve().parent.parent.parent.parent / "data" / "scraped" / "srmist_data.json"
    try:
        data   = json.loads(json_path.read_text(encoding="utf-8"))
        events = []
        for item in data.get("academic_calendar", []):
            if item.get("category") in ["exam", "admin"]:
                events.append({
                    "name":  item.get("event", ""),
                    "date":  item.get("date") or item.get("date_start", ""),
                    "type":  item.get("category", ""),
                })
        return events
    except Exception:
        return [
            {"name": "Mid-Term Examinations",     "date": "2026-09-15", "type": "exam"},
            {"name": "Internal Assessment 1",     "date": "2026-08-15", "type": "exam"},
            {"name": "Internal Assessment 2",     "date": "2026-10-10", "type": "exam"},
            {"name": "End Semester Examinations", "date": "2026-11-20", "type": "exam"},
            {"name": "Last Date for Fee Payment", "date": "2026-07-31", "type": "admin"},
        ]


EXAM_DATES = _load_exam_dates()


class ReminderAgent(BaseAgent):
    """
    Smart Reminder Agent.
    - Set/list/cancel manual reminders
    - Auto-create exam schedule reminders
    - Lab booking alerts (called by LabAssistanceAgent)
    - Notification delivery via notifications.py
    """

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "ReminderAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in [
            "set_reminder",
            "list_reminders",
            "cancel_reminder",
            "set_event_reminders",
            "setup_exam_reminders",
        ]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent = request.get("intent", "")
        query  = request.get("query", "")
        self.log_action("THINK", {"query": query, "intent": intent})

        try:
            if intent == "set_reminder":
                return self._set_reminder(request)
            elif intent == "set_event_reminders":
                return self._set_event_reminders(request)
            elif intent == "list_reminders":
                return self._list_reminders(request)
            elif intent == "cancel_reminder":
                return self._cancel_reminder(request)
            elif intent == "setup_exam_reminders":
                return self._setup_exam_reminders(request)
            else:
                return {"success": False, "message": f"Unknown intent: {intent}", "data": None}
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Reminder failed: {str(e)}", "data": None}

    # ── Set Reminder ───────────────────────────────────────────────

    def _set_reminder(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query    = request.get("query", "")
        user_id  = request.get("user_id", "demo_user")
        task     = request.get("task") or self._extract_task(query)
        remind_at_raw = request.get("remind_at")

        if remind_at_raw and isinstance(remind_at_raw, datetime):
            remind_at = remind_at_raw
        elif remind_at_raw and isinstance(remind_at_raw, str):
            try:
                remind_at = datetime.fromisoformat(remind_at_raw)
            except ValueError:
                remind_at = self._parse_time(query)
        else:
            remind_at = self._parse_time(query)

        self.log_action("PLAN", {"action": "set_reminder", "task": task, "remind_at": str(remind_at)})

        if not remind_at:
            return {
                "success": False,
                "message": "I couldn't figure out when to remind you. Try: 'Remind me tomorrow', 'in 2 hours', or give a specific date.",
                "data": None,
            }

        reminder_id = self._save_reminder(user_id, task, remind_at)

        self.log_action("EXECUTE", {"reminder_id": reminder_id, "remind_at": str(remind_at)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Reminder set! I'll remind you about '{task}' on {remind_at.strftime('%B %d at %I:%M %p')}.",
            "data": {
                "reminder_id": reminder_id,
                "task":        task,
                "remind_at":   str(remind_at),
                "status":      "scheduled",
            },
        }

    # ── Set Event Reminders (multi) ────────────────────────────────

    def _set_event_reminders(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Create reminders for multiple events at once."""
        query        = request.get("query", "")
        user_id      = request.get("user_id", "demo_user")
        hours_before = self._extract_hours_before(query)
        days_before  = self._extract_days_before(query)
        events       = request.get("events", [])

        self.log_action("PLAN", {
            "action":       "set_event_reminders",
            "hours_before": hours_before,
            "days_before":  days_before,
            "events_count": len(events),
        })

        created = []
        for event in events:
            event_date = event.get("event_date") or event.get("date", "")
            event_time = event.get("event_time") or event.get("time", "09:00 AM")
            title      = event.get("event_title") or event.get("title", "Event")

            remind_at = self._calc_event_remind_at(event_date, event_time, hours_before, days_before)
            if remind_at and remind_at > datetime.now():
                reminder_id = self._save_reminder(
                    user_id,
                    f"📅 {title} starts soon!",
                    remind_at,
                )
                created.append({"event": title, "remind_at": str(remind_at), "reminder_id": reminder_id})

        self.log_action("EXECUTE", {"reminders_created": len(created)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        timing = f"{hours_before}h before" if hours_before else f"{days_before} day(s) before"
        return {
            "success": True,
            "message": f"Set {len(created)} reminder(s) — {timing} each event",
            "data":    {"reminders_created": created},
        }

    # ── Setup Exam Reminders ───────────────────────────────────────

    def _setup_exam_reminders(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Auto-create reminders for all upcoming exams from the academic calendar.
        Reminds 3 days before each exam.
        """
        user_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "setup_exam_reminders", "exam_count": len(EXAM_DATES)})

        today   = date.today()
        created = []

        for exam in EXAM_DATES:
            try:
                exam_date = datetime.strptime(exam["date"], "%Y-%m-%d").date()
                if exam_date <= today:
                    continue  # Skip past exams

                # Remind 3 days before
                remind_dt = datetime.combine(exam_date - timedelta(days=3),
                                             datetime.min.time().replace(hour=9))

                if remind_dt <= datetime.now():
                    # Less than 3 days away — remind 1 day before instead
                    remind_dt = datetime.combine(exam_date - timedelta(days=1),
                                                 datetime.min.time().replace(hour=9))

                if remind_dt <= datetime.now():
                    continue

                task        = f"📚 {exam['name']} is in 3 days — {exam_date.strftime('%B %d, %Y')}. Start revision!"
                reminder_id = self._save_reminder(user_id, task, remind_dt)
                created.append({
                    "exam":       exam["name"],
                    "exam_date":  str(exam_date),
                    "remind_at":  str(remind_dt),
                    "reminder_id": reminder_id,
                })
            except Exception:
                continue

        self.log_action("EXECUTE", {"exam_reminders_created": len(created)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Created {len(created)} exam reminder(s) — you'll be reminded 3 days before each exam!",
            "data":    {"reminders": created},
        }

    # ── List Reminders ─────────────────────────────────────────────

    def _list_reminders(self, request: Dict[str, Any]) -> Dict[str, Any]:
        user_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "list_reminders"})

        with self.db.get_session() as session:
            reminders = session.query(Reminder).filter_by(
                user_id=user_id, status="scheduled"
            ).order_by(Reminder.remind_at).all()
            data = [r.to_dict() for r in reminders]

        self.log_action("EXECUTE", {"count": len(data)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"You have {len(data)} upcoming reminder(s)",
            "data":    {"reminders": data},
        }

    # ── Cancel Reminder ────────────────────────────────────────────

    def _cancel_reminder(self, request: Dict[str, Any]) -> Dict[str, Any]:
        user_id     = request.get("user_id", "demo_user")
        reminder_id = request.get("reminder_id") or self._extract_id(request.get("query", ""))

        self.log_action("PLAN", {"action": "cancel", "reminder_id": reminder_id})

        with self.db.get_session() as session:
            q = session.query(Reminder).filter_by(user_id=user_id, status="scheduled")
            reminder = q.filter_by(reminder_id=reminder_id).first() if reminder_id else q.order_by(Reminder.created_at.desc()).first()

            if not reminder:
                return {"success": False, "message": "No scheduled reminder found.", "data": None}

            task = reminder.task
            reminder.status = "cancelled"

        # Also cancel from scheduler
        try:
            from app.core.scheduler import cancel_scheduled_reminder
            if reminder_id:
                cancel_scheduled_reminder(reminder_id)
        except Exception:
            pass

        self.log_action("EXECUTE", {"cancelled": task})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Reminder cancelled: '{task}'",
            "data":    {"task": task, "status": "cancelled"},
        }

    # ── Save Helper ────────────────────────────────────────────────

    def _save_reminder(self, user_id: str, task: str, remind_at: datetime) -> int:
        """Save reminder to DB and schedule it."""
        with self.db.get_session() as session:
            reminder = Reminder(user_id=user_id, task=task, remind_at=remind_at, status="scheduled")
            session.add(reminder)
            session.flush()
            rid = reminder.reminder_id

        # Schedule in APScheduler
        try:
            from app.core.scheduler import schedule_reminder
            schedule_reminder(rid, remind_at, task, user_id)
        except Exception:
            pass

        # Send notification when reminder fires (handled by scheduler)
        return rid

    # ── Time Parsers ───────────────────────────────────────────────

    def _extract_task(self, text: str) -> str:
        t = text.lower().strip()

        patterns = [
            # "for tomorrow's test remind me at 9 pm" → "Tomorrow's test"
            r"^for (.+?)\s+remind me",
            r"^for (.+?)\s+(?:remind|notify|ping|alert)",
            # "remind me at 3 pm about assignment" → "Assignment"
            r"remind me (?:at|by) [\d:]+\s*[ap]m (?:today|tomorrow|tonight)? ?(?:about |for |regarding )?(.+?)$",
            # "ping me at 7 am tomorrow about morning class" → "Morning class"
            r"(?:ping|notify|alert) me (?:at|by) [\d:]+\s*[ap]m.{0,15}(?:about |for |regarding )?(.+?)$",
            # "remind me tomorrow about my project" → "My project"
            r"remind me (?:tomorrow|today|tonight|next \w+) about (.+?)(?:\s+(?:at \d|on \d|in \d|by \d).*)?$",
            # "remind me about my project tomorrow" → "My project"
            r"remind me (?:to |about |for )(.+?)(?:\s+(?:tomorrow|today|in \d|at \d|on \d|by \d|next).*)?$",
            # "set a reminder for project submission" → "Project submission"
            r"set (?:a )?reminder (?:to |for |about )(.+?)(?:\s+(?:tomorrow|today|in \d|at \d|by \d).*)?$",
            # "ping me about assignment tomorrow" → "Assignment"
            r"(?:ping|notify|alert) me (?:about |for |regarding )?(.+?)(?:\s+(?:tomorrow|today|in \d|at \d|by \d).*)?$",
        ]

        for pattern in patterns:
            match = re.search(pattern, t)
            if match:
                task = match.group(1).strip()
                # Strip trailing time expressions
                task = re.sub(r'\s+(tomorrow|today|tonight|by \d.*|at \d.*|in \d.*)$', '', task).strip()
                # Strip leading prepositions
                task = re.sub(r'^(about|for|to|regarding|my)\s+', '', task, flags=re.I).strip()
                if task and len(task) > 2:
                    return task.capitalize()

        # Last resort: strip all reminder phrases and time words
        task = re.sub(r'\b(remind me|set reminder|reminder for|ping me|notify me|alert me)\b', '', t, flags=re.I)
        # Strip time expressions like "at 3 pm", "by 9 am", "at 3:30 pm" — must include the digit
        task = re.sub(r'\b(at|by)\s+\d[\d:]*\s*[ap]m\b', '', task, flags=re.I)
        task = re.sub(r'\b\d[\d:]*\s*[ap]m\b', '', task, flags=re.I)
        task = re.sub(r'\b(tomorrow|today|tonight|in \d+ \w+)\b', '', task, flags=re.I)
        task = re.sub(r'^(about|for|to|regarding)\s+', '', task.strip(), flags=re.I).strip()
        task = re.sub(r'\s+', ' ', task).strip()
        return task.capitalize() if len(task) > 2 else text.strip()

    def _parse_time(self, text: str) -> datetime:
        now = datetime.now()
        t   = text.lower()

        # ── Extract explicit time (9 pm, 9:30 am, 21:00) ──────────
        explicit_hour   = None
        explicit_minute = 0

        # "9 pm", "9pm", "9:30 pm"
        m = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)', t)
        if m:
            explicit_hour   = int(m.group(1))
            explicit_minute = int(m.group(2)) if m.group(2) else 0
            if m.group(3) == 'pm' and explicit_hour != 12:
                explicit_hour += 12
            elif m.group(3) == 'am' and explicit_hour == 12:
                explicit_hour = 0

        # "at 21:00" or "at 14:30" (24h)
        if explicit_hour is None:
            m = re.search(r'at (\d{1,2}):(\d{2})(?!\s*[ap]m)', t)
            if m:
                explicit_hour   = int(m.group(1))
                explicit_minute = int(m.group(2))

        # ── Parse the date part ────────────────────────────────────
        if "tomorrow" in t:
            base = (now + timedelta(days=1)).replace(
                hour   = explicit_hour   if explicit_hour is not None else 9,
                minute = explicit_minute,
                second = 0, microsecond = 0,
            )
            return base

        if "tonight" in t or "today" in t:
            base = now.replace(
                hour   = explicit_hour   if explicit_hour is not None else 20,
                minute = explicit_minute,
                second = 0, microsecond = 0,
            )
            return base

        # "in X hours"
        m = re.search(r"in (\d+)\s*hours?", t)
        if m: return now + timedelta(hours=int(m.group(1)))

        # "in X minutes"
        m = re.search(r"in (\d+)\s*minutes?", t)
        if m: return now + timedelta(minutes=int(m.group(1)))

        # "in X days"
        m = re.search(r"in (\d+)\s*days?", t)
        if m:
            h = explicit_hour if explicit_hour is not None else 9
            return (now + timedelta(days=int(m.group(1)))).replace(hour=h, minute=explicit_minute, second=0, microsecond=0)

        # "YYYY-MM-DD"
        m = re.search(r"(\d{4}-\d{2}-\d{2})", t)
        if m:
            try:
                h = explicit_hour if explicit_hour is not None else 9
                return datetime.strptime(m.group(1), "%Y-%m-%d").replace(hour=h, minute=explicit_minute)
            except ValueError: pass

        # Just a time given (no day) — use today if time hasn't passed, else tomorrow
        if explicit_hour is not None:
            candidate = now.replace(hour=explicit_hour, minute=explicit_minute, second=0, microsecond=0)
            if candidate > now:
                return candidate
            return candidate + timedelta(days=1)

        # Default: tomorrow 9 AM
        return (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)

    def _extract_hours_before(self, query: str) -> int:
        m = re.search(r"(\d+)\s*hour", query.lower())
        return int(m.group(1)) if m else 1

    def _extract_days_before(self, query: str) -> int:
        m = re.search(r"(\d+)\s*day", query.lower())
        return int(m.group(1)) if m else 0

    def _calc_event_remind_at(self, event_date: str, event_time: str,
                               hours_before: int, days_before: int) -> datetime:
        try:
            time_str = (event_time or "09:00 AM").strip()
            try:
                dt = datetime.strptime(f"{event_date} {time_str}", "%Y-%m-%d %I:%M %p")
            except ValueError:
                dt = datetime.strptime(event_date, "%Y-%m-%d").replace(hour=9)

            if hours_before:
                return dt - timedelta(hours=hours_before)
            elif days_before:
                return dt - timedelta(days=days_before)
            return dt - timedelta(hours=1)
        except Exception:
            return None

    def _extract_id(self, text: str) -> int:
        m = re.search(r"#?(\d+)", text or "")
        return int(m.group(1)) if m else None

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)
