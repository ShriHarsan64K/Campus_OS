from fastapi import APIRouter, Request
from app.core.database import db
from app.models.lab_equipment import LabEquipment, LabReservation
from datetime import date, datetime, timedelta

router = APIRouter()


@router.get("/lab/equipment")
def list_equipment():
    with db.get_session() as session:
        equipment = session.query(LabEquipment).all()
        return {
            "success": True,
            "message": f"Found {len(equipment)} equipment",
            "data": {"equipment": [e.to_dict() for e in equipment]},
        }


@router.post("/lab/reserve")
def reserve_equipment(body: dict, request: Request):
    equipment_name = body.get("equipment_name", "")
    equipment_id   = body.get("equipment_id")
    user_id        = body.get("user_id", "demo_user")
    student_name   = body.get("student_name", "Student")
    student_email  = body.get("student_email", "student@srmist.edu.in")
    purpose        = body.get("purpose", "Project work")

    with db.get_session() as session:
        if equipment_id:
            eq = session.query(LabEquipment).filter_by(equipment_id=equipment_id).first()
        else:
            eq = session.query(LabEquipment).filter(
                LabEquipment.name.ilike(f"%{equipment_name}%")
            ).first()

        if not eq:
            return {"success": False, "message": f"Equipment not found: {equipment_name}"}
        if eq.available_count <= 0:
            return {"success": False, "message": f"{eq.name} is fully reserved"}

        existing = session.query(LabReservation).filter_by(
            equipment_id=eq.equipment_id, user_id=user_id, status="active"
        ).first()
        if existing:
            return {"success": False, "message": f"You already have {eq.name} reserved"}

        reservation = LabReservation(
            equipment_id=eq.equipment_id,
            student_name=student_name,
            student_email=student_email,
            user_id=user_id,
            purpose=purpose,
            reservation_date=date.today(),
            status="active",
        )
        session.add(reservation)
        eq.available_count -= 1
        eq_name   = eq.name
        eq_loc    = eq.location

    # ✅ Set a reminder via master agent (same as before)
    try:
        master = request.app.state.master_agent
        remind_at = (datetime.now() + timedelta(hours=8)).replace(
            hour=8, minute=0, second=0, microsecond=0
        )
        master.execute({
            "query":        f"remind me about {eq_name} lab session",
            "user_id":      user_id,
            "student_name": student_name,
            "intent":       "set_reminder",
            "task":         f"🔬 Lab session today — {eq_name}. Don't forget to collect from lab!",
            "remind_at":    remind_at.strftime("%Y-%m-%d %H:%M:%S"),
        })
    except Exception:
        pass  # Reminder failure should not block reservation

    return {
        "success": True,
        "message": f"Successfully reserved {eq_name}!",
        "data": {
            "equipment_name": eq_name,
            "location":       eq_loc,
            "purpose":        purpose,
            "status":         "active",
        },
    }


@router.get("/lab/my-reservations")
def my_reservations(user_id: str = "demo_user"):
    with db.get_session() as session:
        reservations = session.query(LabReservation).filter_by(
            user_id=user_id, status="active"
        ).all()
        result = []
        for r in reservations:
            eq = session.query(LabEquipment).filter_by(equipment_id=r.equipment_id).first()
            result.append({
                "reservation_id": r.reservation_id,
                "equipment_id":   r.equipment_id,
                "equipment_name": eq.name if eq else "Unknown",
                "user_id":        r.user_id,
                "purpose":        r.purpose,
                "status":         r.status,
                "reserved_at":    str(r.created_at)[:16] if r.created_at else "",
            })
    return {
        "success": True,
        "message": f"You have {len(result)} active lab reservation(s)",
        "data":    {"reservations": result},
    }


@router.post("/lab/return")
def return_equipment(body: dict):
    reservation_id = body.get("reservation_id")
    user_id        = body.get("user_id", "demo_user")

    with db.get_session() as session:
        reservation = session.query(LabReservation).filter_by(
            reservation_id=reservation_id, user_id=user_id
        ).first()
        if not reservation:
            return {"success": False, "message": "Reservation not found"}
        eq = session.query(LabEquipment).filter_by(
            equipment_id=reservation.equipment_id
        ).first()
        reservation.status = "returned"
        if eq:
            eq.available_count = min(eq.available_count + 1, eq.total_count)

    return {
        "success": True,
        "message": "Equipment returned successfully",
        "data":    {"reservation_id": reservation_id, "status": "returned"},
    }
