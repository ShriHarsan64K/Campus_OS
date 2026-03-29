"""
CampusOS Push Notification System
===================================
Uses Web Push Protocol (VAPID) to send real browser push notifications.
No email needed — notifications appear even when browser is closed.

Setup:
  pip install pywebpush

Generate VAPID keys (run once):
  python -c "from py_vapid import Vapid; v=Vapid(); v.generate_keys(); print('PRIVATE:', v.private_key.private_bytes_raw().hex()); print('PUBLIC:', v.public_key.public_bytes_raw().hex())"

Add to backend/.env:
  VAPID_PRIVATE_KEY=your_private_key_here
  VAPID_PUBLIC_KEY=your_public_key_here
  VAPID_EMAIL=mailto:shriharsan0@gmail.com
"""
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("campusos.push")

VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_PUBLIC_KEY  = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_EMAIL       = os.getenv("VAPID_EMAIL", "mailto:shriharsan0@gmail.com")

# In-memory subscription store (Phase 2: move to DB)
_subscriptions: dict = {}  # user_id -> subscription_info


def store_subscription(user_id: str, subscription: dict):
    """Store a push subscription for a user."""
    _subscriptions[user_id] = subscription
    logger.info(f"📲 Push subscription stored for {user_id}")


def get_subscription(user_id: str) -> dict:
    return _subscriptions.get(user_id)


def send_push(user_id: str, title: str, body: str,
              icon: str = "/icon-192.png",
              url: str = "/",
              urgent: bool = False) -> dict:
    """
    Send a push notification to a student.
    Falls back to logging if VAPID not configured.
    """
    subscription = get_subscription(user_id)

    if not subscription:
        logger.info(f"📲 [NO SUB] Push for {user_id}: {title} — {body}")
        return {"success": False, "reason": "no_subscription"}

    if not VAPID_PRIVATE_KEY or not VAPID_PUBLIC_KEY:
        logger.info(f"📲 [NO VAPID] Push for {user_id}: {title} — {body}")
        return {"success": False, "reason": "vapid_not_configured"}

    try:
        from pywebpush import webpush, WebPushException

        payload = json.dumps({
            "title":   title,
            "body":    body,
            "icon":    icon,
            "urgent":  urgent,
            "data":    {"url": url},
        })

        webpush(
            subscription_info=subscription,
            data=payload,
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims={"sub": VAPID_EMAIL},
        )

        logger.info(f"✅ Push sent to {user_id}: {title}")
        return {"success": True, "mode": "push"}

    except Exception as e:
        logger.error(f"Push failed for {user_id}: {e}")
        return {"success": False, "reason": str(e)}


def send_push_to_all(title: str, body: str, url: str = "/"):
    """Broadcast to all subscribed users."""
    results = []
    for user_id in list(_subscriptions.keys()):
        r = send_push(user_id, title, body, url=url)
        results.append({"user_id": user_id, **r})
    return results


# ── Typed notification senders ─────────────────────────────────────

def push_reminder(user_id: str, task: str):
    return send_push(
        user_id,
        title="⏰ CampusOS Reminder",
        body=task,
        url="/",
        urgent=True,
    )


def push_event_registered(user_id: str, event_title: str, confirmation_code: str):
    return send_push(
        user_id,
        title="✅ Registration Confirmed",
        body=f"{event_title} — Code: {confirmation_code}",
        url="/?page=events",
    )


def push_grievance_update(user_id: str, ticket_id: str, status: str):
    return send_push(
        user_id,
        title="📋 Grievance Update",
        body=f"Ticket {ticket_id} status: {status.upper()}",
        url="/?page=grievances",
    )


def push_lab_reminder(user_id: str, equipment: str, date: str):
    return send_push(
        user_id,
        title="🔬 Lab Session Today",
        body=f"{equipment} — {date}",
        url="/?page=lab",
        urgent=True,
    )
