from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/reminders/create")
def create_reminder(body: dict, request: Request):
    master = request.app.state.master_agent
    result = master.execute({
        "query": f"remind me about {body.get('task', 'reminder')}",
        "user_id": body.get("user_id", "demo_user"),
        "task": body.get("task"),
        "remind_at": body.get("remind_at"),
    })
    return result


@router.get("/reminders/list")
def list_reminders(user_id: str = "demo_user", request: Request = None):
    master = request.app.state.master_agent
    result = master.execute({
        "query": "list my reminders",
        "user_id": user_id,
    })
    return result


@router.delete("/reminders/{reminder_id}")
def cancel_reminder(reminder_id: int, user_id: str = "demo_user", request: Request = None):
    master = request.app.state.master_agent
    result = master.execute({
        "query": f"cancel reminder #{reminder_id}",
        "user_id": user_id,
        "reminder_id": reminder_id,
    })
    return result