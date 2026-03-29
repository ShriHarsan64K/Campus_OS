from app.agents.base_agent import BaseAgent
from app.models.grievances import Grievance
from app.utils.notifications import notify_grievance_submitted, notify_grievance_escalated
from typing import Dict, Any
from datetime import datetime, timedelta
import secrets
import re


# ── SRM Infrastructure Knowledge ──────────────────────────────────
SRM_INFRASTRUCTURE = {
    "hostels": {
        "mens": {
            "H1": {"name": "Hostel Block H1", "type": "men", "floors": 6, "warden": "hostel.h1@srmist.edu.in"},
            "H2": {"name": "Hostel Block H2", "type": "men", "floors": 6, "warden": "hostel.h2@srmist.edu.in"},
            "H3": {"name": "Hostel Block H3", "type": "men", "floors": 6, "warden": "hostel.h3@srmist.edu.in"},
            "H4": {"name": "Hostel Block H4", "type": "men", "floors": 6, "warden": "hostel.h4@srmist.edu.in"},
            "H5": {"name": "Hostel Block H5", "type": "men", "floors": 6, "warden": "hostel.h5@srmist.edu.in"},
            "A":  {"name": "Hostel Block A",  "type": "men", "floors": 5, "warden": "hostel.a@srmist.edu.in"},
            "B":  {"name": "Hostel Block B",  "type": "men", "floors": 5, "warden": "hostel.b@srmist.edu.in"},
            "C":  {"name": "Hostel Block C",  "type": "men", "floors": 5, "warden": "hostel.c@srmist.edu.in"},
        },
        "womens": {
            "GH1": {"name": "Girls Hostel GH1", "type": "women", "floors": 6, "warden": "hostel.gh1@srmist.edu.in"},
            "GH2": {"name": "Girls Hostel GH2", "type": "women", "floors": 6, "warden": "hostel.gh2@srmist.edu.in"},
            "GH3": {"name": "Girls Hostel GH3", "type": "women", "floors": 6, "warden": "hostel.gh3@srmist.edu.in"},
        },
    },
    "wifi": {
        "network":   "SRM-Student (main), SRM-Guest (visitor)",
        "coverage":  "All academic buildings, hostels, and common areas",
        "provider":  "BSNL Leased Line + Campus LAN",
        "speed":     "100 Mbps shared across campus",
        "it_support": "itsupport@srmist.edu.in | Extension: 1801",
        "common_issues": [
            "Hostel WiFi uses shared bandwidth per floor — peak hours (7-10 PM) may be slow",
            "Each room has a LAN port as alternative to WiFi",
            "WiFi login: portal username + password",
            "Disconnect limit: 3 devices per student",
        ],
    },
    "labs": {
        "electronics": "Tech Park Block A, Room 301",
        "computers":   "University Building, Rooms 101-110 (24 computers each)",
        "networking":  "Tech Park Block A, Room 203",
        "ai_research": "Tech Park Block B, Room 401",
        "maker_space": "Innovation Lab, Room 105",
    },
    "medical": {
        "location": "University Building, Ground Floor",
        "doctor_hours": "9 AM – 5 PM (weekdays)",
        "emergency":   "24/7 ambulance: 044-27417800 Ext. 999",
        "email":       "health@srmist.edu.in",
    },
    "departments": {
        "it_helpdesk":  "itsupport@srmist.edu.in | Extension: 1801",
        "maintenance":  "maintenance@srmist.edu.in | Extension: 1802",
        "transport":    "transport@srmist.edu.in  | Extension: 1803",
        "hostel_admin": "hostel@srmist.edu.in     | Extension: 1804",
        "academic":     "academic.affairs@srmist.edu.in",
        "library":      "library@srmist.edu.in    | Extension: 1234",
        "sports":       "sports@srmist.edu.in     | Extension: 1805",
    },
}

DEPARTMENT_MAP = {
    "hostel_maintenance": "Hostel Maintenance Department",
    "wifi_internet":      "IT Help Desk — Network Division",
    "academic":           "Academic Affairs Office",
    "it_support":         "IT Help Desk",
    "library":            "Central Library Administration",
    "transport":          "Transport Department",
    "medical":            "Health Center Administration",
    "mess_canteen":       "Hostel Mess Committee",
    "sports":             "Sports Department",
    "other":              "Student Affairs Office",
}

DEPARTMENT_EMAILS = {
    "hostel_maintenance": "maintenance@srmist.edu.in",
    "wifi_internet":      "itsupport@srmist.edu.in",
    "academic":           "academic.affairs@srmist.edu.in",
    "it_support":         "itsupport@srmist.edu.in",
    "library":            "library@srmist.edu.in",
    "transport":          "transport@srmist.edu.in",
    "medical":            "health@srmist.edu.in",
    "mess_canteen":       "hostel@srmist.edu.in",
    "sports":             "sports@srmist.edu.in",
    "other":              "studentaffairs@srmist.edu.in",
}

ESCALATION_DAYS = {"high": 2, "medium": 5, "low": 10}

PRIORITY_KEYWORDS = {
    "high": ["urgent", "emergency", "immediately", "serious", "danger", "critical",
             "asap", "no water", "no electricity", "power cut", "flooding", "fire"],
    "low":  ["minor", "small", "suggestion", "feedback", "whenever", "low priority"],
}


class GrievanceRoutingAgent(BaseAgent):

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "GrievanceRoutingAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in ["submit_grievance", "track_grievance", "list_grievances"]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent = request.get("intent", "")
        self.log_action("THINK", {"query": request.get("query", ""), "intent": intent})
        try:
            if intent == "submit_grievance":
                return self._submit(request)
            elif intent == "track_grievance":
                return self._track(request)
            elif intent == "list_grievances":
                return self._list(request)
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Grievance failed: {str(e)}", "data": None}

    # ── Submit ─────────────────────────────────────────────────────

    def _submit(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query         = request.get("query", "")
        student_name  = request.get("student_name", "Student")
        student_email = request.get("student_email", "student@srmist.edu.in")
        user_id       = request.get("user_id", "demo_user")
        description   = request.get("description") or query
        category      = request.get("category") or self._detect_category(query)
        priority      = self._detect_priority(query)
        assigned_to   = DEPARTMENT_MAP.get(category, DEPARTMENT_MAP["other"])
        dept_email    = DEPARTMENT_EMAILS.get(category)

        # ── Extract location context ───────────────────────────────
        location_info = self._extract_location(query)
        if location_info:
            description = f"{description}\nLocation: {location_info}"

        # ── Add infrastructure context ─────────────────────────────
        infra_context = self._get_infra_context(query, category)

        self.log_action("PLAN", {
            "category":   category,
            "priority":   priority,
            "assigned_to": assigned_to,
            "location":   location_info,
        })

        ticket_id = f"GRV-{datetime.now().year}-{secrets.token_hex(3).upper()}"
        escalation_due = datetime.now() + timedelta(days=ESCALATION_DAYS.get(priority, 5))

        with self.db.get_session() as session:
            grievance = Grievance(
                ticket_id=ticket_id,
                student_name=student_name,
                student_email=student_email,
                user_id=user_id,
                category=category,
                description=description,
                priority=priority,
                status="open",
                assigned_to=assigned_to,
            )
            session.add(grievance)

        self.log_action("EXECUTE", {"ticket_id": ticket_id, "user_id": user_id})

        # Notify student
        notif = notify_grievance_submitted(
            student_name=student_name,
            student_email=student_email,
            ticket_id=ticket_id,
            category=category,
            assigned_to=assigned_to,
            priority=priority,
        )

        # Notify department
        from app.utils.notifications import send_notification
        if dept_email:
            send_notification(
                to_email=dept_email,
                subject=f"[{priority.upper()}] New Grievance — {ticket_id}",
                body=f"""New student grievance assigned to your department.

Ticket    : {ticket_id}
Student   : {student_name} ({user_id})
Category  : {category}
Priority  : {priority.upper()}
Location  : {location_info or 'Not specified'}
Description: {description}

Please respond within {ESCALATION_DAYS.get(priority, 5)} day(s) to avoid escalation.

CampusOS Automated Routing
""",
                notification_type="dept_notification",
            )

        # Schedule auto-escalation
        self._schedule_escalation(ticket_id, student_name, student_email,
                                  assigned_to, escalation_due, priority)

        self.log_action("REVIEW", {"result_valid": True, "notified": notif["mode"]})
        self.log_action("UPDATE", {"status": "completed_successfully"})

        response_msg = (
            f"Grievance submitted! Ticket ID: {ticket_id}. "
            f"{assigned_to} has been notified."
        )
        if infra_context:
            response_msg += f"\n\n💡 {infra_context}"

        return {
            "success": True,
            "message": response_msg,
            "data": {
                "ticket_id":         ticket_id,
                "category":          category,
                "priority":          priority,
                "assigned_to":       assigned_to,
                "status":            "open",
                "location":          location_info,
                "created_at":        datetime.now().strftime("%Y-%m-%d %H:%M"),
                "escalation_after":  f"{ESCALATION_DAYS.get(priority, 5)} days if unresolved",
                "infra_tip":         infra_context,
                "note":              "Track your ticket with the ID above.",
            },
        }

    # ── Track ──────────────────────────────────────────────────────

    def _track(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query     = request.get("query", "")
        ticket_id = request.get("ticket_id") or self._extract_ticket_id(query)
        self.log_action("PLAN", {"action": "track", "ticket_id": ticket_id})

        if not ticket_id:
            return {"success": False,
                    "message": "Please provide your ticket ID (format: GRV-YYYY-XXXXXX).",
                    "data": None}

        with self.db.get_session() as session:
            g = session.query(Grievance).filter_by(ticket_id=ticket_id).first()
            if not g:
                return {"success": False,
                        "message": f"Ticket '{ticket_id}' not found.", "data": None}
            self._check_and_escalate(g)
            data = g.to_dict()

        self.log_action("EXECUTE", {"status": data.get("status")})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "completed"})

        return {
            "success": True,
            "message": f"Ticket {ticket_id} — Status: {data['status'].upper()}",
            "data":    data,
        }

    # ── List ───────────────────────────────────────────────────────

    def _list(self, request: Dict[str, Any]) -> Dict[str, Any]:
        user_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "list", "user_id": user_id})

        with self.db.get_session() as session:
            grievances = session.query(Grievance)\
                .filter_by(user_id=user_id)\
                .order_by(Grievance.created_at.desc())\
                .all()
            for g in grievances:
                if g.status == "open":
                    self._check_and_escalate(g)
            data = [g.to_dict() for g in grievances]

        self.log_action("EXECUTE", {"count": len(data)})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "completed"})

        return {
            "success": True,
            "message": f"Found {len(data)} grievance(s)",
            "data":    {"grievances": data},
        }

    # ── Infrastructure Intelligence ─────────────────────────────────

    def _extract_location(self, query: str) -> str:
        """Extract hostel block, room, floor from query."""
        q = query.lower()
        parts = []

        # Hostel block
        hostel_match = re.search(
            r"hostel\s+(?:block\s+)?([a-z0-9gh]+(?:\d)?)|block\s+([a-z]{1,3}\d*)",
            q, re.I
        )
        if hostel_match:
            block = (hostel_match.group(1) or hostel_match.group(2) or "").upper()
            if block:
                parts.append(f"Hostel Block {block}")

        # Room number
        room_match = re.search(r"room\s+(?:no\.?\s*)?(\d+[a-z]?)|room\s+([a-z]\d+)", q)
        if room_match:
            parts.append(f"Room {room_match.group(1) or room_match.group(2)}")

        # Floor
        floor_match = re.search(r"(\d+)(?:st|nd|rd|th)?\s+floor|floor\s+(\d+)", q)
        if floor_match:
            parts.append(f"Floor {floor_match.group(1) or floor_match.group(2)}")

        # Building
        building_match = re.search(r"(tech park|university building|innovation lab|tp[\s-]?\d+|ub-\d+)", q, re.I)
        if building_match:
            parts.append(building_match.group(1).title())

        return ", ".join(parts) if parts else ""

    def _get_infra_context(self, query: str, category: str) -> str:
        """Return helpful infrastructure tip based on category and location."""
        q = query.lower()

        if category == "wifi_internet":
            tips = SRM_INFRASTRUCTURE["wifi"]["common_issues"]
            if "hostel" in q or "room" in q:
                return f"💡 WiFi tip: {tips[0]} Also try the LAN port in your room for faster connection. IT Support: {SRM_INFRASTRUCTURE['departments']['it_helpdesk']}"
            return f"IT Support: {SRM_INFRASTRUCTURE['departments']['it_helpdesk']}"

        if category == "hostel_maintenance":
            location = self._extract_location(query)
            if location:
                return f"Your warden has been notified. For urgent repairs, also call Maintenance: {SRM_INFRASTRUCTURE['departments']['maintenance']}"
            return f"Maintenance contact: {SRM_INFRASTRUCTURE['departments']['maintenance']}"

        if category == "medical":
            return f"Health Center: {SRM_INFRASTRUCTURE['medical']['location']}. Emergency: {SRM_INFRASTRUCTURE['medical']['emergency']}"

        if category == "transport":
            return f"Transport Department: {SRM_INFRASTRUCTURE['departments']['transport']}"

        return ""

    # ── Category & Priority Detection ──────────────────────────────

    def _detect_category(self, text: str) -> str:
        t = text.lower()
        if any(w in t for w in ["wifi", "internet", "network", "slow net", "no internet",
                                  "connection", "broadband", "lan", "hotspot"]):
            return "wifi_internet"
        if any(w in t for w in ["hostel", "room", "mess", "warden", "ac", "fan",
                                  "water", "plumbing", "toilet", "bathroom", "floor",
                                  "electricity", "power", "light", "switch"]):
            return "hostel_maintenance"
        if any(w in t for w in ["food", "canteen", "mess food", "quality", "hygiene"]):
            return "mess_canteen"
        if any(w in t for w in ["exam", "grade", "marks", "attendance", "professor",
                                  "faculty", "course", "assignment", "result"]):
            return "academic"
        if any(w in t for w in ["computer", "laptop", "system", "portal", "login",
                                  "software", "printer"]):
            return "it_support"
        if any(w in t for w in ["library", "book", "journal", "reading"]):
            return "library"
        if any(w in t for w in ["bus", "transport", "shuttle", "vehicle", "route"]):
            return "transport"
        if any(w in t for w in ["health", "sick", "doctor", "medical", "hospital",
                                  "ambulance", "medicine"]):
            return "medical"
        if any(w in t for w in ["sports", "gym", "ground", "court", "pool"]):
            return "sports"
        return "other"

    def _detect_priority(self, text: str) -> str:
        t = text.lower()
        if any(w in t for w in PRIORITY_KEYWORDS["high"]):
            return "high"
        if any(w in t for w in PRIORITY_KEYWORDS["low"]):
            return "low"
        return "medium"

    def _check_and_escalate(self, grievance: Grievance):
        if grievance.status != "open" or not grievance.created_at:
            return
        days_open = (datetime.now() - grievance.created_at).days
        threshold = ESCALATION_DAYS.get(grievance.priority, 5)
        if days_open >= threshold:
            grievance.status      = "in_progress"
            grievance.assigned_to = f"Senior Management — {grievance.assigned_to}"
            notify_grievance_escalated(
                student_name=grievance.student_name,
                student_email=grievance.student_email or "student@srmist.edu.in",
                ticket_id=grievance.ticket_id,
                assigned_to=grievance.assigned_to,
                days_open=days_open,
            )

    def _schedule_escalation(self, ticket_id, student_name, student_email,
                              assigned_to, escalation_due, priority):
        try:
            from app.core.scheduler import get_scheduler
            from app.core.database import db
            from app.models.grievances import Grievance as G

            scheduler = get_scheduler()
            if not scheduler:
                return

            def escalate():
                with db.get_session() as session:
                    g = session.query(G).filter_by(ticket_id=ticket_id).first()
                    if g and g.status == "open":
                        days = (datetime.now() - g.created_at).days
                        g.status      = "in_progress"
                        g.assigned_to = f"Senior Management — {assigned_to}"
                        notify_grievance_escalated(student_name, student_email,
                                                   ticket_id, g.assigned_to, days)

            scheduler.add_job(escalate, trigger="date", run_date=escalation_due,
                              id=f"esc_{ticket_id}", misfire_grace_time=86400)
        except Exception:
            pass

    def _generate_ticket_id(self) -> str:
        return f"GRV-{datetime.now().year}-{secrets.token_hex(3).upper()}"

    def _extract_ticket_id(self, text: str) -> str:
        m = re.search(r"GRV-\d{4}-[A-F0-9]{6}", text.upper())
        return m.group(0) if m else None

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)
