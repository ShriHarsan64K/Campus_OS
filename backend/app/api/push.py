from fastapi import APIRouter
from app.utils.push_notifications import store_subscription, send_push
import os

router = APIRouter()


@router.post("/push/subscribe")
def subscribe(body: dict):
    """Store browser push subscription for a student."""
    user_id      = body.get("user_id")
    subscription = body.get("subscription")
    if not user_id or not subscription:
        return {"success": False, "message": "Missing user_id or subscription"}
    store_subscription(user_id, subscription)
    return {"success": True, "message": f"Push notifications enabled for {user_id}"}


@router.get("/push/vapid-public-key")
def get_vapid_key():
    """Frontend fetches this to create a push subscription."""
    key = os.getenv("VAPID_PUBLIC_KEY", "")
    return {"public_key": key, "configured": bool(key)}


@router.post("/push/test")
def test_push(body: dict):
    """Send a test push notification — useful during demo."""
    user_id = body.get("user_id", "demo")
    result  = send_push(
        user_id=user_id,
        title="🎓 CampusOS Test",
        body="Push notifications are working!",
        url="/",
    )
    return result
