from sqlalchemy import Column, String, DateTime
from .base import Base
from datetime import datetime


class Student(Base):
    __tablename__ = "students"

    register_number = Column(String(20), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), nullable=False)
    department = Column(String(100))
    year = Column(String(20))
    phone = Column(String(15))
    cgpa = Column(String(5))
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "register_number": self.register_number,
            "name": self.name,
            "email": self.email,
            "department": self.department,
            "year": self.year,
            "phone": self.phone,
            "cgpa": self.cgpa,
        }