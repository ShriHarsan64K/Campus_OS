from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Text
from sqlalchemy.sql import func
from app.models.base import Base


class LabEquipment(Base):
    __tablename__ = "lab_equipment"

    equipment_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    total_count = Column(Integer, default=1)
    available_count = Column(Integer, default=1)
    location = Column(String(200), nullable=True)
    category = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "equipment_id": self.equipment_id,
            "name": self.name,
            "total_count": self.total_count,
            "available_count": self.available_count,
            "reserved_count": self.total_count - self.available_count,
            "location": self.location,
            "category": self.category,
            "description": self.description,
        }


class LabReservation(Base):
    __tablename__ = "lab_reservations"

    reservation_id = Column(Integer, primary_key=True, index=True)
    equipment_id = Column(Integer, ForeignKey("lab_equipment.equipment_id"), nullable=False)
    student_name = Column(String(100), nullable=False)
    student_email = Column(String(100), nullable=False)
    user_id = Column(String(50), nullable=True)
    purpose = Column(Text, nullable=True)
    reservation_date = Column(Date, nullable=True)
    status = Column(String(20), default="active")   # active / returned
    created_at = Column(DateTime, server_default=func.now())

    def to_dict(self):
        return {
            "reservation_id": self.reservation_id,
            "equipment_id": self.equipment_id,
            "student_name": self.student_name,
            "student_email": self.student_email,
            "purpose": self.purpose,
            "reservation_date": str(self.reservation_date) if self.reservation_date else None,
            "status": self.status,
        }