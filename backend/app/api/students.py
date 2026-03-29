from fastapi import APIRouter, HTTPException
from app.models.students import Student
from app.core.database import db

router = APIRouter()

# Demo students (same as frontend quick-access demo accounts)
DEMO_STUDENTS = {
    "RA2512052010001": {
        "register_number": "RA2512052010001",
        "name": "Shri Harsan",
        "email": "shri.harsan@srmist.edu.in",
        "department": "Computing Technologies",
        "year": "3rd Year",
        "phone": "+91 9876543210",
        "cgpa": "9.2"
    },
    "RA2512052010002": {
        "register_number": "RA2512052010002",
        "name": "Divya",
        "email": "divya@srmist.edu.in",
        "department": "Data Science & Business Systems",
        "year": "3rd Year",
        "phone": "+91 9876543211",
        "cgpa": "9.5"
    },
    "RA2512052010003": {
        "register_number": "RA2512052010003",
        "name": "Rohith",
        "email": "rohith@srmist.edu.in",
        "department": "Computing Technologies",
        "year": "3rd Year",
        "phone": "+91 9876543212",
        "cgpa": "9.0"
    },
    "RA2512052010004": {
        "register_number": "RA2512052010004",
        "name": "Ishitha",
        "email": "ishitha@srmist.edu.in",
        "department": "Computing Technologies",
        "year": "3rd Year",
        "phone": "+91 9876543213",
        "cgpa": "9.3"
    },
}


@router.get("/students/{register_number}")
def get_student(register_number: str):
    """
    Get student information by register number.
    Used for login validation.
    """
    with db.get_session() as session:
        student = session.query(Student).filter_by(
            register_number=register_number.upper()
        ).first()

        if not student:
            demo = DEMO_STUDENTS.get(register_number.upper())
            if demo:
                return {"success": True, "data": demo}

            raise HTTPException(
                status_code=404,
                detail=f"Student with register number {register_number} not found"
            )

        return {
            "success": True,
            "data": student.to_dict()
        }


@router.get("/students")
def list_students():
    """
    List all students (for testing/demo purposes).
    In production, this would be restricted.
    """
    with db.get_session() as session:
        students = session.query(Student).all()
        
        return {
            "success": True,
            "data": {
                "students": [s.to_dict() for s in students],
                "total": len(students)
            }
        }