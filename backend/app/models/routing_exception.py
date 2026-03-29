from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean
from sqlalchemy.sql import func
from app.models.base import Base


class RoutingException(Base):
    __tablename__ = "routing_exceptions"

    id             = Column(Integer, primary_key=True, index=True)
    query_pattern  = Column(String(200), nullable=False, unique=True, index=True)
    wrong_intent   = Column(String(50), nullable=False)
    correct_intent = Column(String(50), nullable=False)
    times_seen     = Column(Integer, default=1)
    confidence     = Column(Float, default=0.9)
    active         = Column(Boolean, default=True)
    created_at     = Column(DateTime, server_default=func.now())
    updated_at     = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def to_dict(self):
        return {
            "pattern":        self.query_pattern,
            "wrong_intent":   self.wrong_intent,
            "correct_intent": self.correct_intent,
            "times_seen":     self.times_seen,
            "active":         self.active,
        }
