"""
CampusOS Conflict Detector — U3
"""
import logging
from datetime import datetime, date, timedelta
from typing import Optional

logger = logging.getLogger("campusos.conflict_detector")

EXAM_DATES = [
    {"name": "Mid-Term Examinations",     "date": "2026-09-15", "duration_days": 7},
    {"name": "Internal Assessment 2",     "date": "2026-10-10", "duration_days": 3},
    {"name": "End Semester Examinations", "date": "2026-11-20", "duration_days": 14},
    {"name": "Internal Assessment 1",     "date": "2026-08-15", "duration_days": 3},
]


class ConflictDetector:

    def check_event_registration(self, student_id: str, event_date: str, event_title: str) -> Optional[str]:
        if not event_date:
            return None
        try:
            ev_date = datetime.strptime(str(event_date)[:10], "%Y-%m-%d").date()
        except Exception:
            return None

        warnings = []
        exam_conflict = self._check_exam_conflict(ev_date)
        if exam_conflict: warnings.append(exam_conflict)
        same_day = self._check_same_day_events(student_id, ev_date, event_title)
        if same_day: warnings.append(same_day)
        lab_clash = self._check_lab_clash(student_id, ev_date)
        if lab_clash: warnings.append(lab_clash)

        return " | ".join(warnings) if warnings else None

    def _check_exam_conflict(self, ev_date: date) -> Optional[str]:
        for exam in EXAM_DATES:
            try:
                exam_start = datetime.strptime(exam["date"], "%Y-%m-%d").date()
                exam_end   = exam_start + timedelta(days=exam["duration_days"])
                if exam_start <= ev_date <= exam_end:
                    return (f"Conflict: {exam['name']} runs "
                            f"{exam_start.strftime('%d %b')}-{exam_end.strftime('%d %b')}. "
                            f"Are you sure you want to attend during exams?")
            except Exception:
                continue
        return None

    def _check_same_day_events(self, student_id: str, ev_date: date, event_title: str) -> Optional[str]:
        try:
            from app.core.database import db
            from app.models.events import Event, Registration
            with db.get_session() as session:
                my_regs = session.query(Registration).filter_by(user_id=student_id).all()
                reg_event_ids = {r.event_id for r in my_regs}
                same_day = session.query(Event).filter(
                    Event.event_id.in_(reg_event_ids), Event.date == str(ev_date)).all()
                conflicts = [e.title for e in same_day if e.title.lower() != event_title.lower()]
                if conflicts:
                    return f"Schedule clash: already registered for {conflicts[0]} on the same day."
        except Exception:
            pass
        return None

    def _check_lab_clash(self, student_id: str, ev_date: date) -> Optional[str]:
        try:
            from app.core.database import db
            from app.models.lab_equipment import LabReservation
            with db.get_session() as session:
                lab_res = session.query(LabReservation).filter(
                    LabReservation.user_id == student_id,
                    LabReservation.reservation_date == str(ev_date),
                    LabReservation.status == "active").first()
                if lab_res:
                    return "Lab clash: you have a lab reservation on this day."
        except Exception:
            pass
        return None

    def get_weekly_conflicts(self, student_id: str) -> list:
        conflicts = []
        today = date.today()
        try:
            from app.core.database import db
            from app.models.events import Event, Registration
            with db.get_session() as session:
                my_regs = session.query(Registration).filter_by(user_id=student_id).all()
                reg_ids = {r.event_id for r in my_regs}
                upcoming = session.query(Event).filter(
                    Event.event_id.in_(reg_ids),
                    Event.date >= str(today),
                    Event.date <= str(today + timedelta(days=7))).all()
            for event in upcoming:
                try:
                    ev_date = datetime.strptime(str(event.date)[:10], "%Y-%m-%d").date()
                    warning = self._check_exam_conflict(ev_date)
                    if warning:
                        conflicts.append({"event": event.title, "date": str(event.date), "warning": warning})
                except Exception:
                    continue
        except Exception:
            pass
        return conflicts


conflict_detector = ConflictDetector()
