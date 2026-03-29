from app.agents.base_agent import BaseAgent
from app.models.events import Event, Registration
from app.utils.notifications import notify_event_registration
from typing import Dict, Any
from datetime import datetime, date, timedelta
import secrets
import re


class EventOperationsAgent(BaseAgent):
    """
    Event Operations Agent — manages event discovery and registration.
    Supports: list_events, event_registration, event_cancellation, check_registrations.
    """

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "EventOperationsAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in [
            "event_registration",
            "list_events",
            "event_cancellation",
            "check_registrations",
        ]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent = request.get("intent", "")
        self.log_action("THINK", {"query": request.get("query", ""), "intent": intent})

        try:
            if intent == "list_events":
                return self._list_events(request)
            elif intent == "event_registration":
                return self._register(request)
            elif intent == "event_cancellation":
                return self._cancel(request)
            elif intent == "check_registrations":
                return self._my_registrations(request)
            else:
                return {"success": False, "message": f"Unknown intent: {intent}", "data": None}
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Event operation failed: {str(e)}", "data": None}

    # ── List Events ────────────────────────────────────────────────

    def _list_events(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query    = request.get("query", "")
        category = request.get("category")

        self.log_action("PLAN", {"action": "list_events", "category": category})

        # Check if query mentions "tomorrow" — filter by tomorrow's date
        target_date = self._extract_date_filter(query)

        with self.db.get_session() as session:
            q = session.query(Event).filter(Event.seats_booked < Event.seats_total)

            if target_date:
                q = q.filter(Event.date == target_date)
                self.log_action("EXECUTE", {"date_filter": str(target_date)})
            else:
                q = q.filter(Event.date >= date.today())

            if category:
                q = q.filter(Event.category == category)

            events = q.order_by(Event.date).all()
            data   = [e.to_dict() for e in events]

        self.log_action("REVIEW", {"events_found": len(data), "result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        date_label = f" on {target_date}" if target_date else ""
        return {
            "success": True,
            "message": f"Found {len(data)} available event(s){date_label}",
            "data":    {"events": data},
        }

    # ── Register ───────────────────────────────────────────────────

    def _register(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query         = request.get("query", "")
        student_name  = request.get("student_name", "Student")
        student_email = request.get("student_email", "student@srmist.edu.in")
        user_id       = request.get("user_id", "demo_user")

        self.log_action("PLAN", {"action": "register", "query": query, "student": student_name})

        with self.db.get_session() as session:
            # Find event — name match first, then date-aware fallback
            event = self._find_event(session, query)

            if not event:
                return {
                    "success": False,
                    "message": f"Couldn't find an event matching '{query}'. Try 'Show me events' to see what's available.",
                    "data": None,
                }

            # Check availability
            if event.seats_booked >= event.seats_total:
                alternatives = self._get_alternatives(session, event.category)
                return {
                    "success": False,
                    "message": f"Sorry, '{event.title}' is fully booked ({event.seats_total}/{event.seats_total} seats).",
                    "data":    {"alternatives": alternatives},
                }

            # Check duplicate
            existing = session.query(Registration).filter_by(
                event_id=event.event_id, user_id=user_id
            ).first()
            if existing:
                return {
                    "success": False,
                    "message": f"You're already registered for '{event.title}'. Your code: {existing.confirmation_code}",
                    "data":    {"confirmation_code": existing.confirmation_code},
                }

            # ── U3: Check for schedule/exam conflicts ──────────────
            conflict_warning = ""
            try:
                from app.core.conflict_detector import conflict_detector
                conflict_warning = conflict_detector.check_event_registration(
                    user_id, str(event.date), event.title
                ) or ""
            except Exception:
                pass

            # Register
            code = f"EVT-{datetime.now().year}-{secrets.token_hex(3).upper()}"
            reg  = Registration(
                event_id=event.event_id,
                student_name=student_name,
                student_email=student_email,
                user_id=user_id,
                confirmation_code=code,
            )
            session.add(reg)
            event.seats_booked += 1

            # Capture values before session closes
            ev_title  = event.title
            ev_date   = str(event.date)
            ev_time   = event.time
            ev_venue  = event.venue
            ev_seats  = event.seats_total - event.seats_booked

        self.log_action("EXECUTE", {"event": ev_title, "confirmation_code": code})

        # ── Send confirmation notification ─────────────────────────
        notif = notify_event_registration(
            student_name=student_name,
            student_email=student_email,
            event_title=ev_title,
            event_date=ev_date,
            event_time=ev_time,
            venue=ev_venue,
            confirmation_code=code,
        )
        self.log_action("REVIEW", {
            "result_valid":         True,
            "notification_sent":    notif["mode"],
            "seats_remaining":      ev_seats,
        })
        self.log_action("UPDATE", {"status": "completed_successfully"})

        msg = f"Successfully registered for '{ev_title}'! Confirmation sent to {student_email}."
        if conflict_warning:
            msg += f"\n\n⚠️ {conflict_warning}"

        return {
            "success": True,
            "message": msg,
            "data": {
                "event_title":       ev_title,
                "event_date":        ev_date,
                "event_time":        ev_time,
                "venue":             ev_venue,
                "confirmation_code": code,
                "seats_remaining":   ev_seats,
                "notification":      notif["mode"],
                "conflict_warning":  conflict_warning or None,
            },
        }

    # ── Cancel ─────────────────────────────────────────────────────

    def _cancel(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query   = request.get("query", "")
        user_id = request.get("user_id", "demo_user")

        self.log_action("PLAN", {"action": "cancel", "query": query})

        with self.db.get_session() as session:
            event = self._find_event(session, query)
            if not event:
                return {"success": False, "message": "Event not found.", "data": None}

            reg = session.query(Registration).filter_by(
                event_id=event.event_id, user_id=user_id
            ).first()
            if not reg:
                return {"success": False, "message": "No registration found for this event.", "data": None}

            code = reg.confirmation_code
            title = event.title
            session.delete(reg)
            event.seats_booked = max(0, event.seats_booked - 1)

        self.log_action("EXECUTE", {"cancelled": title, "code": code})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Registration for '{title}' cancelled. Code {code} is no longer valid.",
            "data":    {"event_title": title, "confirmation_code": code},
        }

    # ── My Registrations ───────────────────────────────────────────

    def _my_registrations(self, request: Dict[str, Any]) -> Dict[str, Any]:
        user_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "my_registrations", "user_id": user_id})

        with self.db.get_session() as session:
            regs = session.query(Registration).filter_by(user_id=user_id).all()
            result = []
            for r in regs:
                ev = session.query(Event).filter_by(event_id=r.event_id).first()
                row = r.to_dict()
                row["event"] = ev.to_dict() if ev else {}
                result.append(row)

        self.log_action("EXECUTE", {"registrations_found": len(result)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Found {len(result)} registration(s)",
            "data":    {"registrations": result},
        }

    # ── Helpers ────────────────────────────────────────────────────

    def _find_event(self, session, query: str):
        """
        Find event by keyword match, with date-awareness.
        - "AI workshop tomorrow" → filters by name + tomorrow's date
        - "AI workshop" → filters by name only
        """
        target_date = self._extract_date_filter(query)

        # Remove date words from query for name matching
        clean_query = re.sub(
            r'\b(tomorrow|today|next week|this week|on \w+day)\b', '', query, flags=re.I
        ).strip()

        # Skip common words that match too broadly
        STOP_WORDS = {"register", "me", "for", "the", "and", "attend", "join",
                      "want", "sign", "up", "book", "enroll", "put", "add",
                      "please", "can", "you", "would", "like", "going",
                      "all", "any", "some", "that", "this", "into", "with",
                      "from", "about", "its", "also", "then", "just"}
        # Note: "event", "workshop", "seminar" NOT in stop words — needed for matching

        keywords = [w for w in clean_query.lower().split()
                    if len(w) >= 2 and w not in STOP_WORDS]

        q = session.query(Event)
        if target_date:
            q = q.filter(Event.date == target_date)

        # Try multi-keyword match first (more specific)
        if len(keywords) >= 2:
            from sqlalchemy import and_
            multi_q = q
            for kw in keywords[:3]:  # Use up to 3 keywords
                multi_q = multi_q.filter(Event.title.ilike(f"%{kw}%"))
            event = multi_q.first()
            if event:
                return event

        # Fall back to single keyword match
        for keyword in keywords:
            event = q.filter(Event.title.ilike(f"%{keyword}%")).first()
            if event:
                return event

        # Broaden: try without date filter if date-filtered search failed
        if target_date:
            for keyword in keywords:
                event = session.query(Event).filter(
                    Event.title.ilike(f"%{keyword}%")
                ).filter(Event.date >= date.today()).first()
                if event:
                    return event

        return None

    def _extract_date_filter(self, query: str):
        """Extract a specific date from natural language query."""
        q = query.lower()
        today = date.today()

        if "tomorrow" in q:
            return today + timedelta(days=1)
        if "today" in q:
            return today
        if "next week" in q:
            return today + timedelta(weeks=1)

        # "on monday", "on friday" etc
        days = {"monday":0,"tuesday":1,"wednesday":2,"thursday":3,"friday":4,"saturday":5,"sunday":6}
        for day_name, day_num in days.items():
            if day_name in q:
                days_ahead = (day_num - today.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7
                return today + timedelta(days=days_ahead)

        return None

    def _get_alternatives(self, session, category: str, limit: int = 3) -> list:
        events = session.query(Event).filter(
            Event.category == category,
            Event.seats_booked < Event.seats_total,
            Event.date >= date.today(),
        ).limit(limit).all()
        return [{"title": e.title, "date": str(e.date), "seats_available": e.seats_total - e.seats_booked} for e in events]

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)
