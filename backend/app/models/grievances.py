from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.models.base import Base


class Grievance(Base):
    __tablename__ = "grievances"

    grievance_id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(30), unique=True, nullable=False, index=True)
    student_name = Column(String(100), nullable=False)
    student_email = Column(String(100), nullable=True)
    user_id = Column(String(50), nullable=True)
    # hostel_maintenance / academic / it_support / library / transport / other
    category = Column(String(50), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(String(10), default="medium")   # low / medium / high
    status = Column(String(20), default="open")        # open / in_progress / resolved / closed
    assigned_to = Column(String(200), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def to_dict(self):
        return {
            "grievance_id": self.grievance_id,
            "ticket_id": self.ticket_id,
            "student_name": self.student_name,
            "category": self.category,
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "assigned_to": self.assigned_to,
            "created_at": str(self.created_at) if self.created_at else None,
            "updated_at": str(self.updated_at) if self.updated_at else None,
        }