"""
Scheduler for CampusOS Smart Reminder Agent.
Uses APScheduler to fire reminders at the scheduled time.
Reminders are stored in the DB with status='scheduled'.
When fired, status updates to 'sent'.
"""
from datetime import datetime
import logging

logger = logging.getLogger("campusos.scheduler")

_scheduler = None


def get_scheduler():
    """Lazy-initialize the scheduler (avoids import errors if APScheduler not installed)."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.jobstores.memory import MemoryJobStore

        _scheduler = BackgroundScheduler(
            jobstores={"default": MemoryJobStore()},
            job_defaults={"coalesce": True, "max_instances": 1},
            timezone="Asia/Kolkata",  # IST
        )
        _scheduler.start()
        logger.info("✅ Scheduler started (APScheduler)")
        return _scheduler

    except ImportError:
        logger.warning("⚠️  APScheduler not installed. Reminders stored but won't auto-fire.")
        logger.warning("   Install with: pip install apscheduler")
        return None


def schedule_reminder(reminder_id: int, remind_at: datetime, task: str, user_id: str):
    """
    Schedule a reminder to fire at remind_at.
    When fired, updates DB status to 'sent' and logs the notification.
    """
    scheduler = get_scheduler()
    if not scheduler:
        logger.info(f"Reminder {reminder_id} saved to DB (scheduler unavailable)")
        return False

    job_id = f"reminder_{reminder_id}"

    def fire_reminder():
        """Called by scheduler at remind_at time."""
        from app.core.database import db
        from app.models.reminders import Reminder

        logger.info(f"🔔 REMINDER FIRED: [{user_id}] {task}")

        try:
            with db.get_session() as session:
                reminder = session.query(Reminder).filter_by(reminder_id=reminder_id).first()
                if reminder and reminder.status == "scheduled":
                    reminder.status = "sent"
                    logger.info(f"✅ Reminder {reminder_id} marked as sent")
        except Exception as e:
            logger.error(f"Failed to update reminder {reminder_id}: {e}")

    # Remove existing job if any
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)

    # Schedule new job
    scheduler.add_job(
        fire_reminder,
        trigger="date",
        run_date=remind_at,
        id=job_id,
        name=f"Reminder for {user_id}: {task[:40]}",
        misfire_grace_time=3600,  # Fire up to 1 hour late
    )

    logger.info(f"⏰ Scheduled reminder {reminder_id} for {remind_at.strftime('%Y-%m-%d %H:%M')} IST")
    return True


def cancel_scheduled_reminder(reminder_id: int):
    """Remove a scheduled reminder from the scheduler."""
    scheduler = get_scheduler()
    if not scheduler:
        return

    job_id = f"reminder_{reminder_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
        logger.info(f"❌ Cancelled scheduled reminder {reminder_id}")


def load_pending_reminders():
    """
    On startup, reload all pending reminders from DB into scheduler.
    Called from main.py startup event.
    """
    scheduler = get_scheduler()
    if not scheduler:
        return

    try:
        from app.core.database import db
        from app.models.reminders import Reminder

        now = datetime.now()

        with db.get_session() as session:
            pending = session.query(Reminder).filter_by(status="scheduled").all()
            count = 0
            for r in pending:
                if r.remind_at and r.remind_at > now:
                    schedule_reminder(r.reminder_id, r.remind_at, r.task, r.user_id)
                    count += 1
                elif r.remind_at and r.remind_at <= now:
                    # Past reminder — mark as sent
                    r.status = "sent"

        logger.info(f"✅ Loaded {count} pending reminders from database")

    except Exception as e:
        logger.error(f"Failed to load pending reminders: {e}")


def shutdown_scheduler():
    """Gracefully shutdown the scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler shut down")
        _scheduler = None
