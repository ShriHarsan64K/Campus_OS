"""
CampusOS Campus Pulse — M9
============================
Runs every 30 minutes. Maintains a live snapshot of campus state.
Gets injected into every StudentSupportAgent LLM prompt as context.

Makes responses feel live and current instead of stale.

Example injection into RAG prompt:
  "Current campus state (as of 10:30 AM):
   - Events closing today: DataQuest Hackathon (12 seats left)
   - Lab availability: Arduino Kits (3/5 available), RPi (0/4 — fully reserved)
   - Active grievances this week: 3 wifi issues, 1 hostel maintenance
   - Popular queries today: exam schedule, library timings"

Usage:
    from app.core.campus_pulse import campus_pulse
    context = campus_pulse.get_context_for_prompt()
    # Inject into StudentSupportAgent system prompt
"""

import logging
from datetime import datetime, date, timedelta
from typing import Dict, List

logger = logging.getLogger("campusos.pulse")


class CampusPulse:
    """
    Live campus state snapshot — refreshed every 30 minutes.
    Injected into LLM prompts to make answers feel current.
    """

    def __init__(self):
        self._state       = {}
        self._last_refresh = None
        self._refresh_secs = 1800   # 30 minutes

    def start(self):
        """Start the background refresh job."""
        try:
            from app.core.scheduler import get_scheduler
            scheduler = get_scheduler()
            if scheduler:
                # Refresh immediately
                scheduler.add_job(
                    self.refresh,
                    trigger="date",
                    run_date=datetime.now() + timedelta(seconds=8),
                    id="pulse_startup",
                    replace_existing=True,
                )
                # Then every 30 minutes
                scheduler.add_job(
                    self.refresh,
                    trigger="interval",
                    minutes=30,
                    id="pulse_interval",
                    replace_existing=True,
                )
                logger.info("✅ Campus Pulse started (refreshes every 30 min)")
        except Exception as e:
            logger.warning(f"Campus Pulse scheduler failed: {e}")

    def refresh(self):
        """Refresh the campus state snapshot."""
        logger.info("🌐 Campus Pulse: refreshing state...")
        try:
            self._state = {
                "events_closing_today":    self._events_closing_today(),
                "events_tomorrow":         self._events_tomorrow(),
                "lab_availability":        self._lab_availability(),
                "open_grievances_summary": self._grievance_summary(),
                "popular_queries_today":   self._popular_queries(),
                "active_reminders_count":  self._active_reminders_count(),
            }
            self._last_refresh = datetime.now()
            logger.info(f"✅ Campus Pulse refreshed at {self._last_refresh.strftime('%H:%M')}")
        except Exception as e:
            logger.error(f"Campus Pulse refresh failed: {e}")

    def get_context_for_prompt(self) -> str:
        """
        Returns a formatted string injected into StudentSupportAgent prompts.
        Makes the LLM aware of current campus state.
        """
        if not self._state:
            return ""

        now_str = (
            self._last_refresh.strftime("%I:%M %p")
            if self._last_refresh else "recently"
        )

        lines = [f"[Current campus state as of {now_str}]"]

        # Events closing today
        closing = self._state.get("events_closing_today", [])
        if closing:
            titles = ", ".join(f"{e['title']} ({e['seats_left']} seats)" for e in closing[:3])
            lines.append(f"Events closing today: {titles}")

        # Events tomorrow
        tomorrow_events = self._state.get("events_tomorrow", [])
        if tomorrow_events:
            titles = ", ".join(e["title"] for e in tomorrow_events[:3])
            lines.append(f"Events tomorrow: {titles}")

        # Lab availability
        lab = self._state.get("lab_availability", [])
        if lab:
            available = [e for e in lab if e.get("available", 0) > 0]
            unavailable = [e for e in lab if e.get("available", 0) == 0]
            if available:
                names = ", ".join(f"{e['name']} ({e['available']}/{e['total']})" for e in available[:3])
                lines.append(f"Lab equipment available: {names}")
            if unavailable:
                names = ", ".join(e["name"] for e in unavailable[:2])
                lines.append(f"Fully reserved: {names}")

        # Grievance summary
        grv = self._state.get("open_grievances_summary", {})
        if grv:
            summary_parts = [f"{k.replace('_', ' ')}: {v}" for k, v in grv.items() if v > 0]
            if summary_parts:
                lines.append(f"Open issues: {', '.join(summary_parts[:3])}")

        # Active reminders
        rem_count = self._state.get("active_reminders_count", 0)
        if rem_count > 0:
            lines.append(f"Active reminders across campus: {rem_count}")

        if len(lines) == 1:
            return ""  # Only header, nothing useful

        return "\n".join(lines)

    def get_state(self) -> Dict:
        """Full state dict for API endpoint."""
        return {
            **self._state,
            "last_refresh": str(self._last_refresh)[:16] if self._last_refresh else None,
            "next_refresh":  str(
                self._last_refresh + timedelta(seconds=self._refresh_secs)
            )[:16] if self._last_refresh else None,
        }

    # ── Data collectors ────────────────────────────────────────────────────────

    def _events_closing_today(self) -> List[Dict]:
        try:
            from app.core.database import db
            from app.models.events import Event
            today = str(date.today())
            with db.get_session() as session:
                events = session.query(Event).filter(
                    Event.date == today,
                    Event.seats_booked < Event.seats_total,
                ).all()
                return [
                    {
                        "title":      e.title,
                        "seats_left": e.seats_total - e.seats_booked,
                        "event_id":   e.event_id,
                    }
                    for e in events
                ]
        except Exception:
            return []

    def _events_tomorrow(self) -> List[Dict]:
        try:
            from app.core.database import db
            from app.models.events import Event
            tomorrow = str(date.today() + timedelta(days=1))
            with db.get_session() as session:
                events = session.query(Event).filter(
                    Event.date == tomorrow,
                    Event.seats_booked < Event.seats_total,
                ).limit(5).all()
                return [{"title": e.title, "time": e.time, "venue": e.venue} for e in events]
        except Exception:
            return []

    def _lab_availability(self) -> List[Dict]:
        try:
            from app.core.database import db
            from app.models.lab_equipment import LabEquipment
            with db.get_session() as session:
                equipment = session.query(LabEquipment).all()
                return [
                    {
                        "name":      e.name,
                        "available": e.available_count,
                        "total":     e.total_count,
                    }
                    for e in equipment
                ]
        except Exception:
            return []

    def _grievance_summary(self) -> Dict:
        try:
            from app.core.database import db
            from app.models.grievances import Grievance
            from sqlalchemy import func
            with db.get_session() as session:
                results = session.query(
                    Grievance.category,
                    func.count(Grievance.grievance_id).label("count")
                ).filter(
                    Grievance.status == "open"
                ).group_by(Grievance.category).all()
                return {r.category: r.count for r in results}
        except Exception:
            return {}

    def _popular_queries(self) -> List[str]:
        """
        Most common intents from learning engine memory as proxy for popular queries.
        """
        try:
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel
            import json, collections

            intent_counter: collections.Counter = collections.Counter()
            with db.get_session() as session:
                records = session.query(StudentMemoryModel).all()
            for r in records:
                try:
                    patterns = json.loads(r.query_patterns or "{}")
                    last = patterns.get("last_intent", "")
                    if last:
                        intent_counter[last] += 1
                except Exception:
                    continue

            # Map intent → readable label
            INTENT_LABELS = {
                "list_events":       "event listings",
                "knowledge_query":   "campus info",
                "set_reminder":      "reminders",
                "submit_grievance":  "complaint filing",
                "lab_reservation":   "lab bookings",
                "library_research":  "research papers",
                "generate_document": "documents",
            }
            return [
                INTENT_LABELS.get(intent, intent)
                for intent, _ in intent_counter.most_common(4)
            ]
        except Exception:
            return []

    def _active_reminders_count(self) -> int:
        try:
            from app.core.database import db
            from app.models.reminders import Reminder
            with db.get_session() as session:
                return session.query(Reminder).filter_by(status="scheduled").count()
        except Exception:
            return 0


# ── Singleton ──────────────────────────────────────────────────────────────────
campus_pulse = CampusPulse()
