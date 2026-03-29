import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from app.core.database import db
from app.models.students import Student


def seed_students():
    """Seed database with demo students"""
    
    print("🌱 Creating student records...")
    
    students_data = [
        {
            "register_number": "RA2512052010001",
            "name": "Shri Harsan",
            "email": "shri.harsan@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "3rd Year",
            "phone": "+91 9876543210",
            "cgpa": "9.2"
        },
        {
            "register_number": "RA2512052010002",
            "name": "Divya",
            "email": "divya@srmist.edu.in",
            "department": "Data Science & Business Systems",
            "year": "3rd Year",
            "phone": "+91 9876543211",
            "cgpa": "9.5"
        },
        {
            "register_number": "RA2512052010003",
            "name": "Rohith",
            "email": "rohith@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "3rd Year",
            "phone": "+91 9876543212",
            "cgpa": "9.0"
        },
        {
            "register_number": "RA2512052010004",
            "name": "Ishitha",
            "email": "ishitha@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "3rd Year",
            "phone": "+91 9876543213",
            "cgpa": "9.3"
        },
        {
            "register_number": "RA2512052010005",
            "name": "Ananya Sharma",
            "email": "ananya.sharma@srmist.edu.in",
            "department": "Artificial Intelligence & ML",
            "year": "2nd Year",
            "phone": "+91 9876543214",
            "cgpa": "8.8"
        },
        {
            "register_number": "RA2512052010006",
            "name": "Arjun Patel",
            "email": "arjun.patel@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "4th Year",
            "phone": "+91 9876543215",
            "cgpa": "8.5"
        },
        {
            "register_number": "RA2512052010007",
            "name": "Priya Menon",
            "email": "priya.menon@srmist.edu.in",
            "department": "Networking & Communications",
            "year": "3rd Year",
            "phone": "+91 9876543216",
            "cgpa": "9.1"
        },
        {
            "register_number": "RA2512052010008",
            "name": "Karthik Reddy",
            "email": "karthik.reddy@srmist.edu.in",
            "department": "Data Science & Business Systems",
            "year": "2nd Year",
            "phone": "+91 9876543217",
            "cgpa": "8.7"
        },
        {
            "register_number": "RA2512052010009",
            "name": "Meera Iyer",
            "email": "meera.iyer@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "4th Year",
            "phone": "+91 9876543218",
            "cgpa": "9.4"
        },
        {
            "register_number": "RA2512052010010",
            "name": "Rahul Kumar",
            "email": "rahul.kumar@srmist.edu.in",
            "department": "Artificial Intelligence & ML",
            "year": "3rd Year",
            "phone": "+91 9876543219",
            "cgpa": "8.9"
        },
        {
            "register_number": "RA2512052010011",
            "name": "Sneha Desai",
            "email": "sneha.desai@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "2nd Year",
            "phone": "+91 9876543220",
            "cgpa": "9.0"
        },
        {
            "register_number": "RA2512052010012",
            "name": "Vikram Singh",
            "email": "vikram.singh@srmist.edu.in",
            "department": "Data Science & Business Systems",
            "year": "4th Year",
            "phone": "+91 9876543221",
            "cgpa": "8.6"
        },
        {
            "register_number": "RA2512052010013",
            "name": "Aisha Khan",
            "email": "aisha.khan@srmist.edu.in",
            "department": "Networking & Communications",
            "year": "3rd Year",
            "phone": "+91 9876543222",
            "cgpa": "9.2"
        },
        {
            "register_number": "RA2512052010014",
            "name": "Deepak Rao",
            "email": "deepak.rao@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "2nd Year",
            "phone": "+91 9876543223",
            "cgpa": "8.8"
        },
        {
            "register_number": "RA2512052010015",
            "name": "Kavya Nair",
            "email": "kavya.nair@srmist.edu.in",
            "department": "Artificial Intelligence & ML",
            "year": "4th Year",
            "phone": "+91 9876543224",
            "cgpa": "9.6"
        },
        {
            "register_number": "RA2512052010016",
            "name": "Siddharth Gupta",
            "email": "siddharth.gupta@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "3rd Year",
            "phone": "+91 9876543225",
            "cgpa": "8.7"
        },
        {
            "register_number": "RA2512052010017",
            "name": "Tanvi Joshi",
            "email": "tanvi.joshi@srmist.edu.in",
            "department": "Data Science & Business Systems",
            "year": "2nd Year",
            "phone": "+91 9876543226",
            "cgpa": "9.3"
        },
        {
            "register_number": "RA2512052010018",
            "name": "Aditya Verma",
            "email": "aditya.verma@srmist.edu.in",
            "department": "Networking & Communications",
            "year": "4th Year",
            "phone": "+91 9876543227",
            "cgpa": "8.5"
        },
        {
            "register_number": "RA2512052010019",
            "name": "Pooja Rao",
            "email": "pooja.rao@srmist.edu.in",
            "department": "Computing Technologies",
            "year": "3rd Year",
            "phone": "+91 9876543228",
            "cgpa": "9.1"
        },
        {
            "register_number": "RA2512052010020",
            "name": "Nikhil Mehta",
            "email": "nikhil.mehta@srmist.edu.in",
            "department": "Artificial Intelligence & ML",
            "year": "2nd Year",
            "phone": "+91 9876543229",
            "cgpa": "8.9"
        },
    ]
    
    with db.get_session() as session:
        for student_data in students_data:
            # Check if student already exists
            existing = session.query(Student).filter_by(
                register_number=student_data["register_number"]
            ).first()
            
            if not existing:
                student = Student(**student_data)
                session.add(student)
        
        print(f"✅ Seeded {len(students_data)} students")


if __name__ == "__main__":
    print("🚀 Starting student database seeding...")
    
    # Create tables first
    db.create_tables()
    
    # Seed students
    seed_students()
    
    print("\n✅ Student database seeding complete!")
    print("📁 Database file: backend/campusos.db")
    print("\n📋 Demo Login Credentials:")
    print("   RA2512052010001 - Shri Harsan")
    print("   RA2512052010002 - Divya")
    print("   RA2512052010003 - Rohith")
    print("   RA2512052010004 - Ishitha")