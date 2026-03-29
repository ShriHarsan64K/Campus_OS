from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.models.base import Base


class Event(Base):
    __tablename__ = "events"

    event_id     = Column(Integer, primary_key=True, index=True)
    title        = Column(String, nullable=False, index=True)
    date         = Column(String, nullable=True)   # stored as date string for SQLite compat
    time         = Column(String, nullable=True)
    venue        = Column(String, nullable=True)
    category     = Column(String, nullable=True)
    description  = Column(String, nullable=True)
    seats_total  = Column(Integer, default=100)
    seats_booked = Column(Integer, default=0)
    created_at   = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "event_id":        self.event_id,
            "title":           self.title,
            "date":            str(self.date) if self.date else None,
            "time":            self.time,
            "venue":           self.venue,
            "category":        self.category,
            "description":     self.description,
            "seats_total":     self.seats_total,
            "seats_booked":    self.seats_booked,
            "seats_available": self.seats_total - self.seats_booked,
        }


class Registration(Base):
    __tablename__ = "registrations"

    registration_id   = Column(Integer, primary_key=True, index=True)
    event_id          = Column(Integer, ForeignKey("events.event_id"), nullable=False)
    user_id           = Column(String(50), nullable=True, index=True)   # ✅ ADDED — was missing
    student_name      = Column(String, nullable=False)
    student_email     = Column(String, nullable=False)
    confirmation_code = Column(String, unique=True, nullable=False)
    registered_at     = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "registration_id":   self.registration_id,
            "event_id":          self.event_id,
            "user_id":           self.user_id,
            "student_name":      self.student_name,
            "student_email":     self.student_email,
            "confirmation_code": self.confirmation_code,
            "registered_at":     str(self.registered_at) if self.registered_at else None,
        }
