from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.models.base import Base


class Reminder(Base):
    __tablename__ = "reminders"

    reminder_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(50), nullable=False, index=True)
    task = Column(Text, nullable=False)
    remind_at = Column(DateTime, nullable=False)
    status = Column(String(20), default="scheduled")   # scheduled / sent / cancelled
    created_at = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "reminder_id": self.reminder_id,
            "user_id": self.user_id,
            "task": self.task,
            "remind_at": str(self.remind_at) if self.remind_at else None,
            "status": self.status,
            "created_at": str(self.created_at) if self.created_at else None,
        }