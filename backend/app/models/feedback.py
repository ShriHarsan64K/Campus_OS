from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.models.base import Base


class ResponseFeedback(Base):
    __tablename__ = "response_feedback"

    id             = Column(Integer, primary_key=True, index=True)
    student_id     = Column(String(50), nullable=False, index=True)
    query          = Column(Text, nullable=False)
    intent_used    = Column(String(50), nullable=False, index=True)
    rating         = Column(Integer, nullable=False)
    correct_intent = Column(String(50), nullable=True)
    response       = Column(Text, nullable=True)
    created_at     = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "id":             self.id,
            "student_id":     self.student_id,
            "query":          self.query,
            "intent_used":    self.intent_used,
            "rating":         self.rating,
            "correct_intent": self.correct_intent,
            "created_at":     str(self.created_at)[:16] if self.created_at else None,
        }
