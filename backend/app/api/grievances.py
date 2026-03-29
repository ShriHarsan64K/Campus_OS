from fastapi import APIRouter, Request
from app.core.database import db
from app.models.grievances import Grievance

router = APIRouter()


@router.post("/grievances/submit")
def submit_grievance(body: dict, request: Request):
    master = request.app.state.master_agent
    result = master.execute({
        "query":         body.get("description", "submit grievance"),
        "user_id":       body.get("user_id", "demo_user"),
        "student_name":  body.get("student_name", "Student"),
        "student_email": body.get("student_email", "student@srmist.edu.in"),
        "description":   body.get("description", ""),
        "category":      body.get("category"),
    })
    return result


@router.get("/grievances/track/{ticket_id}")
def track_grievance(ticket_id: str, request: Request):
    master = request.app.state.master_agent
    result = master.execute({
        "query":     f"track ticket {ticket_id}",
        "user_id":   "system",
        "ticket_id": ticket_id,
    })
    return result


@router.get("/grievances/my-grievances")
def my_grievances(user_id: str = "demo_user"):
    with db.get_session() as session:
        grievances = session.query(Grievance).filter_by(user_id=user_id).order_by(Grievance.created_at.desc()).all()
        result = []
        for g in grievances:
            result.append({
                "ticket_id":   g.ticket_id,
                "category":    g.category,
                "priority":    g.priority,
                "status":      g.status,
                "assigned_to": g.assigned_to,
                "created_at":  str(g.created_at)[:16] if g.created_at else "",
                "description": g.description,
            })
    return {
        "success": True,
        "message": f"Found {len(result)} grievance(s)",
        "data":    {"grievances": result},
    }


@router.patch("/grievances/resolve/{ticket_id}")
def resolve_grievance(ticket_id: str):
    with db.get_session() as session:
        g = session.query(Grievance).filter_by(ticket_id=ticket_id).first()
        if not g:
            return {"success": False, "message": f"Ticket {ticket_id} not found"}
        g.status = "resolved"
    return {"success": True, "message": f"Ticket {ticket_id} resolved", "data": {"ticket_id": ticket_id, "status": "resolved"}}


@router.delete("/grievances/delete/{ticket_id}")
def delete_grievance(ticket_id: str, user_id: str = "demo_user"):
    with db.get_session() as session:
        g = session.query(Grievance).filter_by(ticket_id=ticket_id, user_id=user_id).first()
        if not g:
            return {"success": False, "message": f"Ticket {ticket_id} not found"}
        session.delete(g)
    return {"success": True, "message": f"Ticket {ticket_id} deleted"}
