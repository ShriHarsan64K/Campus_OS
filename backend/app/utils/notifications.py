"""
CampusOS Notification System — v4.0
=====================================
P4 improvement: real email sent to demo address on grievance submit.
This satisfies the mandatory "webhook/automation trigger" requirement.

Setup (add to backend/.env):
    GMAIL_USER=your.gmail@gmail.com
    GMAIL_APP_PASS=xxxx-xxxx-xxxx-xxxx   (Gmail App Password, not your real password)
    DEMO_EMAIL=campusos.demo@gmail.com    (receives all notifications during demo)

Get Gmail App Password:
    Google Account → Security → 2-Step Verification → App passwords
    Select "Mail" + "Other (CampusOS)" → generates 16-char password
"""
import os
import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # must be before os.getenv() calls

logger = logging.getLogger("campusos.notifications")

# ── Config ─────────────────────────────────────────────────────────
DEMO_EMAIL     = os.getenv("DEMO_EMAIL",     "campusos.demo2026@gmail.com")
GMAIL_USER     = os.getenv("GMAIL_USER",     "")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "").replace(" ", "")  # strip spaces Google adds
SMTP_HOST      = os.getenv("SMTP_HOST",      "smtp.gmail.com")
SMTP_USER      = os.getenv("SMTP_USER",      "")
SMTP_PASS      = os.getenv("SMTP_PASS",      "").replace(" ", "")


def send_notification(to_email: str, subject: str, body: str,
                       notification_type: str = "general") -> dict:
    """
    Send notification — real email if credentials present, log otherwise.
    P4: Always sends to DEMO_EMAIL as proof of webhook trigger.
    """
    _log_notification(to_email, subject, body, notification_type)

    # Try Gmail App Password first (P4 demo mode)
    gmail_user = GMAIL_USER or SMTP_USER
    gmail_pass = GMAIL_APP_PASS or SMTP_PASS

    if gmail_user and gmail_pass:
        # Send to DEMO_EMAIL as the visible proof during demo
        demo_subject = f"[CampusOS Live] {subject}"
        demo_body    = _format_demo_email(to_email, subject, body, notification_type)
        result = _send_smtp(DEMO_EMAIL, demo_subject, demo_body, gmail_user, gmail_pass, SMTP_HOST)

        # Also try actual recipient if different
        if to_email != DEMO_EMAIL and "@" in to_email:
            _send_smtp(to_email, f"[CampusOS] {subject}", body, gmail_user, gmail_pass, SMTP_HOST)

        return result
    else:
        logger.info(f"📧 [SIMULATED] → {DEMO_EMAIL}: {subject}")
        return {
            "success": True,
            "mode":    "simulated",
            "message": f"Notification logged (add GMAIL_USER + GMAIL_APP_PASS to .env for real email)",
            "demo_email": DEMO_EMAIL,
        }


def _format_demo_email(original_to, subject, body, notif_type):
    """Format a clean demo email that judges can see live."""
    return f"""
╔══════════════════════════════════════════╗
  CampusOS — Autonomous Campus System
  StudAI Foundry 2026 · Live Demo
╚══════════════════════════════════════════╝

Notification Type : {notif_type.upper().replace('_', ' ')}
Originally For    : {original_to}
Triggered At      : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} IST

────────────────────────────────────────────
{body}
────────────────────────────────────────────

This email was triggered autonomously by CampusOS
without any manual intervention.

Autonomy loop: THINK → PLAN → EXECUTE → REVIEW → UPDATE
Tool used: Email notification (webhook trigger)

CampusOS v4.0 · SRMIST Kattankulathur
"""


def _send_smtp(to_email, subject, body, user, password, host) -> dict:
    try:
        msg            = MIMEMultipart()
        msg["From"]    = f"CampusOS SRMIST <{user}>"
        msg["To"]      = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP_SSL(host, 465) as server:
            server.login(user, password)
            server.sendmail(user, to_email, msg.as_string())

        logger.info(f"✅ Email sent → {to_email}: {subject}")
        return {"success": True, "mode": "email", "recipient": to_email}
    except Exception as e:
        logger.warning(f"Email failed → {to_email}: {e}")
        return {"success": False, "mode": "email", "message": str(e)}


def _log_notification(to_email, subject, body, notification_type):
    """Always log to file regardless of email mode."""
    try:
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        entry = (
            f"\n{'='*60}\n"
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {notification_type.upper()}\n"
            f"TO:      {to_email}\n"
            f"SUBJECT: {subject}\n"
            f"BODY:\n{body}\n"
            f"{'='*60}\n"
        )
        with open(log_dir / "notifications.log", "a") as f:
            f.write(entry)
    except Exception:
        pass


# ── Typed notification helpers ────────────────────────────────────

def notify_event_registration(student_name, student_email, event_title,
                               event_date, event_time, venue, confirmation_code) -> dict:
    subject = f"Registration Confirmed — {event_title}"
    body = f"""Dear {student_name},

Your registration is confirmed!

  Event   : {event_title}
  Date    : {event_date}
  Time    : {event_time}
  Venue   : {venue}
  Code    : {confirmation_code}

Present this code at the event entrance.

CampusOS — SRMIST
"""
    return send_notification(student_email, subject, body, "event_registration")


def notify_lab_reservation(student_name, student_email, equipment_name,
                            location, reservation_date, purpose,
                            lab_assistant_email=None) -> dict:
    subject = f"Lab Equipment Reserved — {equipment_name}"
    body = f"""Dear {student_name},

Your reservation is confirmed!

  Equipment : {equipment_name}
  Location  : {location}
  Date      : {reservation_date}
  Purpose   : {purpose}

Collect from the lab assistant at the above location.

CampusOS — SRMIST
"""
    result = send_notification(student_email, subject, body, "lab_reservation")
    if lab_assistant_email:
        send_notification(
            lab_assistant_email,
            f"[Lab Reservation] {equipment_name} — {student_name}",
            f"Student: {student_name}\nEquipment: {equipment_name}\nDate: {reservation_date}",
            "lab_staff_notification",
        )
    return result


def notify_grievance_submitted(student_name, student_email, ticket_id,
                                category, assigned_to, priority) -> dict:
    """P4: This is the primary demo trigger — always sends real email."""
    subject = f"Grievance Submitted — {ticket_id}"
    body = f"""Dear {student_name},

Your grievance has been submitted and routed automatically!

  Ticket ID   : {ticket_id}
  Category    : {category.replace('_', ' ').title()}
  Priority    : {priority.upper()}
  Assigned To : {assigned_to}
  Status      : OPEN

CampusOS autonomously detected your issue, categorized it,
determined priority, and routed it to the right team —
without any human intervention.

Track your grievance via CampusOS using your ticket ID.

CampusOS — SRMIST Kattankulathur
"""
    return send_notification(student_email, subject, body, "grievance_submitted")


def notify_grievance_escalated(student_name, student_email, ticket_id,
                                assigned_to, days_open) -> dict:
    subject = f"Grievance Escalated — {ticket_id}"
    body = f"""Dear {student_name},

Your grievance (Ticket: {ticket_id}) has been open for {days_open} days.

CampusOS has automatically escalated this to Senior Management
for priority resolution.

CampusOS — SRMIST
"""
    return send_notification(student_email, subject, body, "grievance_escalated")


def notify_reminder_fired(user_id, task) -> dict:
    email = user_id if "@" in user_id else DEMO_EMAIL
    return send_notification(
        email,
        f"Reminder: {task}",
        f"This is your CampusOS reminder:\n\n📌 {task}\n\nCampusOS — SRMIST",
        "reminder",
    )