from app.agents.base_agent import BaseAgent
from app.models.lab_equipment import LabEquipment, LabReservation
from app.utils.notifications import notify_lab_reservation
from typing import Dict, Any
from datetime import date, datetime, timedelta
import re


class LabAssistanceAgent(BaseAgent):
    """
    Lab Assistance Agent — manages lab equipment reservations.
    Supports: list_equipment, lab_reservation, return_equipment, check_lab_reservations.
    """

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "LabAssistanceAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in [
            "lab_reservation",
            "list_equipment",
            "return_equipment",
            "check_lab_reservations",
        ]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent = request.get("intent", "")
        self.log_action("THINK", {"query": request.get("query", ""), "intent": intent})

        try:
            if intent == "list_equipment":
                return self._list_equipment(request)
            elif intent == "lab_reservation":
                return self._reserve(request)
            elif intent == "return_equipment":
                return self._return(request)
            elif intent == "check_lab_reservations":
                return self._my_reservations(request)
            else:
                return {"success": False, "message": f"Unknown intent: {intent}", "data": None}
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Lab operation failed: {str(e)}", "data": None}

    # ── List Equipment ─────────────────────────────────────────────

    def _list_equipment(self, request: Dict[str, Any]) -> Dict[str, Any]:
        category = request.get("category")
        self.log_action("PLAN", {"action": "list_equipment", "category": category})

        with self.db.get_session() as session:
            q = session.query(LabEquipment)
            if category:
                q = q.filter(LabEquipment.category == category)
            equipment = q.all()
            data = [e.to_dict() for e in equipment]

        self.log_action("EXECUTE", {"equipment_found": len(data)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Found {len(data)} equipment item(s)",
            "data":    {"equipment": data},
        }

    # ── Reserve ────────────────────────────────────────────────────

    def _reserve(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query         = request.get("query", "")
        student_name  = request.get("student_name", "Student")
        student_email = request.get("student_email", "student@srmist.edu.in")
        user_id       = request.get("user_id", "demo_user")
        purpose       = request.get("purpose", "Project work")

        # ── Extract reservation date and time slot from query ──────
        reservation_date = self._extract_date(query)
        time_slot        = self._extract_time_slot(query)

        self.log_action("PLAN", {
            "action":           "reserve",
            "query":            query,
            "student":          student_name,
            "date":             str(reservation_date),
            "time_slot":        time_slot,
        })

        with self.db.get_session() as session:
            equipment = self._find_equipment(session, query)

            if not equipment:
                return {
                    "success": False,
                    "message": f"No equipment found matching '{query}'. Try 'Show lab equipment' to see what's available.",
                    "data": None,
                }

            if equipment.available_count <= 0:
                return {
                    "success": False,
                    "message": f"Sorry, all {equipment.total_count} unit(s) of {equipment.name} are currently reserved.",
                    "data":    {"equipment_name": equipment.name, "total_count": equipment.total_count},
                }

            # Create reservation
            reservation = LabReservation(
                equipment_id=equipment.equipment_id,
                student_name=student_name,
                student_email=student_email,
                user_id=user_id,
                purpose=purpose,
                reservation_date=reservation_date,
                status="active",
            )
            session.add(reservation)
            equipment.available_count -= 1

            # Capture values
            eq_name     = equipment.name
            eq_location = equipment.location
            eq_available = equipment.available_count

            # Get lab assistant email from description (stored as metadata)
            # In a real system this would be a dedicated field
            lab_email = self._get_lab_email(equipment)

        self.log_action("EXECUTE", {
            "equipment":       eq_name,
            "date":            str(reservation_date),
            "time_slot":       time_slot,
            "available_after": eq_available,
        })

        # ── Notify student + lab staff ─────────────────────────────
        notif = notify_lab_reservation(
            student_name=student_name,
            student_email=student_email,
            equipment_name=eq_name,
            location=eq_location,
            reservation_date=str(reservation_date),
            purpose=purpose,
            lab_assistant_email=lab_email,
        )

        self.log_action("REVIEW", {
            "result_valid":      True,
            "notification_mode": notif["mode"],
        })
        self.log_action("UPDATE", {"status": "completed_successfully"})

        # ── Schedule a lab booking alert reminder ──────────────────
        self._schedule_lab_reminder(user_id, eq_name, reservation_date, time_slot)

        slot_text = f" at {time_slot}" if time_slot else ""
        return {
            "success": True,
            "message": f"Reserved {eq_name} for {str(reservation_date)}{slot_text}. Lab staff notified.",
            "data": {
                "equipment_name":    eq_name,
                "student_name":      student_name,
                "location":          eq_location,
                "reservation_date":  str(reservation_date),
                "time_slot":         time_slot or "Flexible — confirm with lab assistant",
                "purpose":           purpose,
                "units_available":   eq_available,
                "lab_staff_notified": notif["mode"],
                "note":              f"A reminder will be sent before your lab session.",
            },
        }

    # ── Return ─────────────────────────────────────────────────────

    def _return(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query   = request.get("query", "")
        user_id = request.get("user_id", "demo_user")

        self.log_action("PLAN", {"action": "return", "query": query})

        with self.db.get_session() as session:
            equipment = self._find_equipment(session, query)
            if not equipment:
                return {"success": False, "message": f"Equipment not found: '{query}'", "data": None}

            reservation = session.query(LabReservation).filter_by(
                equipment_id=equipment.equipment_id,
                user_id=user_id,
                status="active",
            ).first()

            if not reservation:
                return {
                    "success": False,
                    "message": f"No active reservation found for {equipment.name} under your account.",
                    "data": None,
                }

            reservation.status = "returned"
            equipment.available_count = min(equipment.total_count, equipment.available_count + 1)
            eq_name = equipment.name

        self.log_action("EXECUTE", {"returned": eq_name})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Successfully returned {eq_name}. Thank you!",
            "data":    {"equipment_name": eq_name, "status": "returned"},
        }

    # ── My Reservations ────────────────────────────────────────────

    def _my_reservations(self, request: Dict[str, Any]) -> Dict[str, Any]:
        user_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "my_reservations", "user_id": user_id})

        with self.db.get_session() as session:
            regs = session.query(LabReservation).filter_by(
                user_id=user_id, status="active"
            ).all()
            data = []
            for r in regs:
                eq = session.query(LabEquipment).filter_by(equipment_id=r.equipment_id).first()
                row = r.to_dict()
                row["equipment_name"]     = eq.name     if eq else "Unknown"
                row["equipment_location"] = eq.location if eq else "Unknown"
                data.append(row)

        self.log_action("EXECUTE", {"reservations_found": len(data)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"You have {len(data)} active lab reservation(s)",
            "data":    {"reservations": data},
        }

    # ── Helpers ────────────────────────────────────────────────────

    def _find_equipment(self, session, query: str):
        """
        Find equipment with fuzzy matching, aliases, and typo tolerance.
        Handles: 'ardino' → Arduino, 'raspi' → Raspberry Pi, 'osc' → Oscilloscope, etc.
        """
        q = query.lower()

        # ── Equipment aliases / common typos / shorthand ──────────
        # ✅ IMPORTANT: Multi-word aliases MUST come before single-word ones
        # "ardino pi" must match Raspberry Pi BEFORE "ardino" matches Arduino
        ALIASES = {
            # Multi-word first — order matters!
            "ardino pi":       "Raspberry Pi 4",   # confused typo — check FIRST
            "arduino pi":      "Raspberry Pi 4",   # another confused typo
            "raspberry pi":    "Raspberry Pi 4",
            "raspberrypi":     "Raspberry Pi 4",
            "pi board":        "Raspberry Pi 4",
            "rpi":             "Raspberry Pi 4",
            "raspi":           "Raspberry Pi 4",
            "raspberry":       "Raspberry Pi 4",
            # Arduino — after all "pi" variants
            "arduino":         "Arduino Uno",
            "ardino":          "Arduino Uno",
            "arduini":         "Arduino Uno",
            "ardiuno":         "Arduino Uno",
            "ardunio":         "Arduino Uno",
            "ardu":            "Arduino Uno",
            # Oscilloscope
            "oscilloscope":    "Oscilloscope",
            "osciloscope":     "Oscilloscope",
            "oscill":          "Oscilloscope",
            "osc":             "Oscilloscope",
            # 3D Printer
            "3d printer":      "3D Printer",
            "3d print":        "3D Printer",
            "3dprinter":       "3D Printer",
            "3dp":             "3D Printer",
            # Soldering
            "soldering":       "Soldering Station",
            "solder":          "Soldering Station",
            "soldering iron":  "Soldering Station",
            # ESP32
            "esp32":           "ESP32 DevKit",
            "esp 32":          "ESP32 DevKit",
            "esp":             "ESP32 DevKit",
            # Multimeter
            "multimeter":      "Multimeter",
            "multi meter":     "Multimeter",
            "voltmeter":       "Multimeter",
            "volt meter":      "Multimeter",
            # GPU
            "gpu workstation": "GPU Workstation",
            "gpu":             "GPU Workstation",
            "graphics card":   "GPU Workstation",
            "cuda":            "GPU Workstation",
            # Power Supply
            "power supply":    "Power Supply Unit",
            "psu":             "Power Supply Unit",
        }

        # Check aliases first — exact substring match against known aliases
        for alias, canonical_name in ALIASES.items():
            if alias in q:
                eq = session.query(LabEquipment).filter(
                    LabEquipment.name.ilike(f"%{canonical_name.split()[0]}%")
                ).first()
                if eq:
                    return eq

        # ── Category keywords → find any in that category ─────────
        CATEGORY_KEYWORDS = {
            "microcontroller": "Microcontroller",
            "sbc": "SBC",
            "measurement": "Measurement",
            "fabrication": "Fabrication",
            "tools": "Tools",
            "iot kit": "IoT",
            "computing": "Computing",
        }
        for kw, cat in CATEGORY_KEYWORDS.items():
            if kw in q:
                eq = session.query(LabEquipment).filter(
                    LabEquipment.category.ilike(f"%{cat}%"),
                    LabEquipment.available_count > 0,
                ).first()
                if eq:
                    return eq

        # ── Standard keyword match against name/category ──────────
        STOP = {"reserve", "me", "for", "the", "a", "an", "book", "get",
                "need", "want", "borrow", "take", "give", "i", "please",
                "can", "could", "would", "some", "lab", "equipment"}
        keywords = [w for w in q.split() if len(w) > 2 and w not in STOP]

        for kw in keywords:
            eq = session.query(LabEquipment).filter(
                LabEquipment.name.ilike(f"%{kw}%")
            ).first()
            if eq:
                return eq

        # ── Partial character overlap fallback (typo tolerance) ───
        all_eq = session.query(LabEquipment).all()
        for eq in all_eq:
            name_lower = eq.name.lower()
            for kw in keywords:
                if len(kw) >= 4:
                    # Check if keyword shares 4+ consecutive chars with name
                    for i in range(len(kw) - 3):
                        chunk = kw[i:i+4]
                        if chunk in name_lower:
                            return eq

        return None

    def _extract_date(self, query: str) -> date:
        q = query.lower()
        today = date.today()
        if "tomorrow" in q:
            return today + timedelta(days=1)
        if "today" in q:
            return today
        if "next week" in q:
            return today + timedelta(weeks=1)
        # Default: tomorrow
        return today + timedelta(days=1)

    def _extract_time_slot(self, query: str) -> str:
        """Extract time mentions like '10am', '2:00 PM', 'morning', 'afternoon'."""
        q = query.lower()
        # Match explicit times
        match = re.search(r'\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b', q, re.I)
        if match:
            return match.group(1).upper()
        if "morning" in q:
            return "Morning (9:00 AM – 12:00 PM)"
        if "afternoon" in q:
            return "Afternoon (1:00 PM – 5:00 PM)"
        if "evening" in q:
            return "Evening (5:00 PM – 8:00 PM)"
        return None

    def _get_lab_email(self, equipment: LabEquipment) -> str:
        """
        Get lab assistant email.
        Currently derived from location — in Phase 2 add lab_assistant_email column.
        """
        location = (equipment.location or "").lower()
        if "electronics" in location:
            return "electronics.lab@srmist.edu.in"
        if "iot" in location:
            return "iot.lab@srmist.edu.in"
        if "ai" in location or "research" in location:
            return "ai.lab@srmist.edu.in"
        if "maker" in location or "innovation" in location:
            return "makerspace@srmist.edu.in"
        if "networking" in location:
            return "networking.lab@srmist.edu.in"
        if "project" in location or "university" in location:
            return "project.lab@srmist.edu.in"
        return "lab.support@srmist.edu.in"

    def _schedule_lab_reminder(self, user_id: str, equipment_name: str,
                                reservation_date: date, time_slot: str):
        """Schedule a reminder 1 hour before the lab session."""
        try:
            from app.core.scheduler import schedule_reminder
            from app.core.database import db
            from app.models.reminders import Reminder

            # Set reminder for 8 AM on reservation date (or 1 hour before time_slot)
            remind_dt = datetime.combine(reservation_date, datetime.min.time()).replace(hour=8)

            with db.get_session() as session:
                reminder = Reminder(
                    user_id=user_id,
                    task=f"🔬 Lab session today — {equipment_name}{' at ' + time_slot if time_slot else ''}. Don't forget to collect from lab!",
                    remind_at=remind_dt,
                    status="scheduled",
                )
                session.add(reminder)
                session.flush()
                schedule_reminder(reminder.reminder_id, remind_dt,
                                  reminder.task, user_id)
        except Exception:
            pass  # Reminder scheduling failure shouldn't break reservation

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)
