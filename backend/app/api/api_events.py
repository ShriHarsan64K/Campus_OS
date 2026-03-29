from fastapi import APIRouter, HTTPException
from app.models.events import Event, Registration
from app.core.database import db
from datetime import datetime
import secrets

router = APIRouter()


@router.get("/events")
def list_events():
    with db.get_session() as session:
        events = session.query(Event).filter(
            Event.seats_booked < Event.seats_total
        ).order_by(Event.date).all()
        return {
            "success": True,
            "message": f"Found {len(events)} events",
            "data":    {"events": [e.to_dict() for e in events]},
        }


@router.post("/events/register")
def register_event(body: dict):
    event_id      = body.get("event_id")
    student_name  = body.get("student_name", "Student")
    student_email = body.get("student_email", "student@srmist.edu.in")
    user_id       = body.get("user_id", "demo_user")

    with db.get_session() as session:
        event = session.query(Event).filter_by(event_id=event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        if event.seats_booked >= event.seats_total:
            raise HTTPException(status_code=400, detail="Event is full")

        existing = session.query(Registration).filter_by(
            event_id=event_id, user_id=user_id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="Already registered for this event")

        code = f"EVT-{datetime.now().year}-{secrets.token_hex(3).upper()}"
        reg  = Registration(
            event_id=event_id,
            student_name=student_name,
            student_email=student_email,
            user_id=user_id,
            confirmation_code=code,
        )
        session.add(reg)
        event.seats_booked += 1

    return {
        "success": True,
        "message": f"Successfully registered for '{event.title}'",
        "data": {
            "event_title":       event.title,
            "confirmation_code": code,
        },
    }


@router.get("/events/my-registrations")
def my_registrations(user_id: str = "demo_user"):
    with db.get_session() as session:
        regs = session.query(Registration).filter_by(user_id=user_id).all()
        result = []
        for r in regs:
            ev  = session.query(Event).filter_by(event_id=r.event_id).first()
            row = r.to_dict()
            row["event"] = ev.to_dict() if ev else {}
            result.append(row)
    return {
        "success": True,
        "message": f"Found {len(result)} registrations",
        "data":    {"registrations": result},
    }


# ✅ NEW — cancel registration (called by api.js cancelRegistration)
@router.delete("/events/cancel/{event_id}")
def cancel_registration(event_id: int, user_id: str = "demo_user"):
    with db.get_session() as session:
        reg = session.query(Registration).filter_by(
            event_id=event_id, user_id=user_id
        ).first()
        if not reg:
            return {"success": False, "message": "Registration not found"}

        event = session.query(Event).filter_by(event_id=event_id).first()
        session.delete(reg)
        if event:
            event.seats_booked = max(0, event.seats_booked - 1)

    return {
        "success": True,
        "message": "Registration cancelled successfully",
        "data":    {"event_id": event_id, "user_id": user_id},
    }
