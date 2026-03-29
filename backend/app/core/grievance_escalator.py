"""
CampusOS Grievance Escalator — U1
===================================
Runs every 6 hours. Auto-escalates unresolved grievances without being asked.
high=24h, medium=48h, low=120h thresholds.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict

logger = logging.getLogger("campusos.escalator")

ESCALATION_HOURS = {"high": 24, "medium": 48, "low": 120}


class GrievanceEscalator:
    def __init__(self):
        self._escalations_done = 0
        self._last_run = None

    def start(self):
        try:
            from app.core.scheduler import get_scheduler
            scheduler = get_scheduler()
            if scheduler:
                scheduler.add_job(self._run, trigger="date",
                    run_date=datetime.now() + timedelta(seconds=15),
                    id="escalator_startup", replace_existing=True)
                scheduler.add_job(self._run, trigger="interval",
                    hours=6, id="escalator_interval", replace_existing=True)
                logger.info("✅ Grievance Escalator started (every 6h)")
        except Exception as e:
            logger.warning(f"Escalator start failed: {e}")

    def _run(self):
        logger.info("🔍 Grievance Escalator: checking overdue tickets...")
        self._last_run = datetime.now()
        escalated = 0
        try:
            from app.core.database import db
            from app.models.grievances import Grievance
            now = datetime.now()
            with db.get_session() as session:
                open_tickets = session.query(Grievance).filter(
                    Grievance.status.in_(["open", "in_progress"])).all()
                for ticket in open_tickets:
                    hours_threshold = ESCALATION_HOURS.get(ticket.priority or "medium", 48)
                    created_at = ticket.created_at or now
                    hours_open = (now - created_at).total_seconds() / 3600
                    if hours_open >= hours_threshold and ticket.status == "open":
                        self._escalate(ticket, hours_open)
                        escalated += 1
            self._escalations_done += escalated
            if escalated:
                logger.info(f"✅ Auto-escalated {escalated} grievance(s)")
        except Exception as e:
            logger.error(f"Escalator run failed: {e}")

    def _escalate(self, ticket, hours_open: float):
        try:
            from app.core.database import db
            from app.models.grievances import Grievance
            from app.utils.notifications import notify_grievance_escalated
            from app.core.campus_monitor import campus_monitor
            with db.get_session() as session:
                t = session.query(Grievance).filter_by(
                    grievance_id=ticket.grievance_id).first()
                if t:
                    t.status = "in_progress"
                    t.updated_at = datetime.now()
            logger.info(f"Escalated {ticket.ticket_id} ({hours_open:.1f}h open)")
            notify_grievance_escalated(
                student_name=ticket.user_id,
                student_email=ticket.user_id if "@" in (ticket.user_id or "") else None,
                ticket_id=ticket.ticket_id,
                assigned_to="Senior Management",
                days_open=round(hours_open / 24, 1),
            )
            campus_monitor._save_alert(ticket.user_id, {
                "type": "grievance", "priority": "high",
                "title": f"Ticket {ticket.ticket_id} auto-escalated",
                "message": f"Your {ticket.category} complaint was escalated after {hours_open:.0f}h",
                "action": f"Track ticket {ticket.ticket_id}",
                "action_label": "View Status", "icon": "⚠️",
                "data": {"ticket_id": ticket.ticket_id},
            })
        except Exception as e:
            logger.error(f"Escalation of {ticket.ticket_id} failed: {e}")

    def stats(self) -> Dict:
        return {"escalations_done": self._escalations_done,
                "last_run": str(self._last_run)[:16] if self._last_run else "not yet",
                "thresholds": ESCALATION_HOURS}


grievance_escalator = GrievanceEscalator()
