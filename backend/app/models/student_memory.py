from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from sqlalchemy.sql import func
from app.models.base import Base


class StudentMemoryModel(Base):
    __tablename__ = "student_memory"

    student_id        = Column(String(50), primary_key=True, index=True)
    preferred_topics  = Column(Text, default="[]")
    query_patterns    = Column(Text, default="{}")
    pain_points       = Column(Text, default="[]")
    goals             = Column(Text, default="[]")
    interaction_count = Column(Integer, default=0)
    satisfaction_avg  = Column(Float, default=0.0)
    last_seen         = Column(DateTime, nullable=True)
    updated_at        = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def to_dict(self):
        import json
        def safe(s):
            try: return json.loads(s or "[]")
            except: return []
        return {
            "student_id":        self.student_id,
            "preferred_topics":  safe(self.preferred_topics),
            "query_patterns":    safe(self.query_patterns),
            "pain_points":       safe(self.pain_points),
            "goals":             safe(self.goals),
            "interaction_count": self.interaction_count,
            "satisfaction_avg":  self.satisfaction_avg,
            "last_seen":         str(self.last_seen)[:16] if self.last_seen else None,
        }
