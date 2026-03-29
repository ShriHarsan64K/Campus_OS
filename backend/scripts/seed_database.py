from app.core.database import db
from app.models.events import Event
from app.models.students import Student
from app.models.lab_equipment import LabEquipment
from datetime import datetime, timedelta

def seed_events():
    """
    Seed database with comprehensive event coverage for all departments.
    Review Gap #8: 26 new events with proper categories.
    """
    
    with db.get_session() as session:
        # Clear existing events
        session.query(Event).delete()
        
        now = datetime.now()
        
        # 26 diverse events across all SRM departments
        events = [
            # CSE/AI/ML (5 events)
            {
                "title": "AI/ML Bootcamp 2026",
                "date": (now + timedelta(days=5)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "Tech Park Seminar Hall A",
                "category": "data_science",
                "description": "Hands-on workshop on neural networks, deep learning, and LLMs",
                "seats_total": 120,
                "seats_booked": 45,
            },
            {
                "title": "Hackathon 2026 — Build for Change",
                "date": (now + timedelta(days=12)).strftime('%Y-%m-%d'),
                "time": "9:00 AM",
                "venue": "Innovation Lab",
                "category": "hackathon",
                "description": "24-hour hackathon with ₹1,00,000 prize pool",
                "seats_total": 200,
                "seats_booked": 167,
            },
            {
                "title": "LangChain & AutoGen Workshop",
                "date": (now + timedelta(days=8)).strftime('%Y-%m-%d'),
                "time": "2:00 PM",
                "venue": "UB Block Lab 301",
                "category": "technical",
                "description": "Build multi-agent systems with LangGraph and AutoGen",
                "seats_total": 80,
                "seats_booked": 12,
            },
            {
                "title": "Data Science Symposium",
                "date": (now + timedelta(days=15)).strftime('%Y-%m-%d'),
                "time": "11:00 AM",
                "venue": "Main Auditorium",
                "category": "data_science",
                "description": "Industry experts on ML pipelines, feature engineering, model deployment",
                "seats_total": 300,
                "seats_booked": 89,
            },
            {
                "title": "Computer Vision Masterclass",
                "date": (now + timedelta(days=20)).strftime('%Y-%m-%d'),
                "time": "3:00 PM",
                "venue": "IL-203",
                "category": "technical",
                "description": "YOLO, Detectron2, Segment Anything — practical implementation",
                "seats_total": 60,
                "seats_booked": 8,
            },
            
            # Cybersecurity/Networking (3 events)
            {
                "title": "Ethical Hacking Workshop",
                "date": (now + timedelta(days=7)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "Cyber Lab - UB Block",
                "category": "technical",
                "description": "Penetration testing, OWASP Top 10, CTF challenges",
                "seats_total": 50,
                "seats_booked": 3,
            },
            {
                "title": "Network Security Bootcamp",
                "date": (now + timedelta(days=18)).strftime('%Y-%m-%d'),
                "time": "9:00 AM",
                "venue": "Network Lab",
                "category": "technical",
                "description": "Firewalls, IDS/IPS, VPN configuration, zero trust architecture",
                "seats_total": 40,
                "seats_booked": 7,
            },
            {
                "title": "Bug Bounty: Getting Started",
                "date": (now + timedelta(days=25)).strftime('%Y-%m-%d'),
                "time": "4:00 PM",
                "venue": "Online (Zoom)",
                "category": "technical",
                "description": "Real-world bug hunting, responsible disclosure, HackerOne walkthrough",
                "seats_total": 150,
                "seats_booked": 42,
            },
            
            # ECE/IoT/VLSI (3 events)
            {
                "title": "IoT Innovations Expo",
                "date": (now + timedelta(days=10)).strftime('%Y-%m-%d'),
                "time": "1:00 PM",
                "venue": "ECE Department",
                "category": "technical",
                "description": "Smart home, industrial IoT, LoRaWAN, Edge AI",
                "seats_total": 100,
                "seats_booked": 23,
            },
            {
                "title": "VLSI Design Workshop",
                "date": (now + timedelta(days=22)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "VLSI Lab",
                "category": "technical",
                "description": "Verilog, SystemVerilog, FPGA prototyping",
                "seats_total": 35,
                "seats_booked": 5,
            },
            {
                "title": "Embedded Systems Hackathon",
                "date": (now + timedelta(days=30)).strftime('%Y-%m-%d'),
                "time": "9:00 AM",
                "venue": "Innovation Lab",
                "category": "hackathon",
                "description": "Build with Arduino, ESP32, Raspberry Pi — prizes ₹50K",
                "seats_total": 80,
                "seats_booked": 19,
            },
            
            # Mechanical/Robotics (2 events)
            {
                "title": "Robotics Arena 2026",
                "date": (now + timedelta(days=14)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "Robotics Lab",
                "category": "technical",
                "description": "ROS2, autonomous navigation, SLAM algorithms",
                "seats_total": 60,
                "seats_booked": 11,
            },
            {
                "title": "CAD/CAM Workshop",
                "date": (now + timedelta(days=28)).strftime('%Y-%m-%d'),
                "time": "2:00 PM",
                "venue": "Mechanical Department",
                "category": "technical",
                "description": "SolidWorks, ANSYS, 3D printing design",
                "seats_total": 50,
                "seats_booked": 6,
            },
            
            # Biotech/Chemical (2 events)
            {
                "title": "Biotech Innovations Symposium",
                "date": (now + timedelta(days=16)).strftime('%Y-%m-%d'),
                "time": "11:00 AM",
                "venue": "Biotech Block",
                "category": "technical",
                "description": "Gene editing, CRISPR, synthetic biology",
                "seats_total": 70,
                "seats_booked": 14,
            },
            {
                "title": "Green Chemistry Workshop",
                "date": (now + timedelta(days=24)).strftime('%Y-%m-%d'),
                "time": "3:00 PM",
                "venue": "Chemistry Lab",
                "category": "technical",
                "description": "Sustainable processes, waste reduction, renewable energy",
                "seats_total": 40,
                "seats_booked": 4,
            },
            
            # Management/Soft Skills (3 events)
            {
                "title": "Leadership & Entrepreneurship Summit",
                "date": (now + timedelta(days=9)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "MBA Block Auditorium",
                "category": "placement",
                "description": "Startup founders, VCs, product managers share insights",
                "seats_total": 200,
                "seats_booked": 78,
            },
            {
                "title": "Mock Interviews & Resume Building",
                "date": (now + timedelta(days=11)).strftime('%Y-%m-%d'),
                "time": "9:00 AM",
                "venue": "Placement Cell",
                "category": "placement",
                "description": "HR experts, one-on-one feedback, ATS resume tips",
                "seats_total": 100,
                "seats_booked": 56,
            },
            {
                "title": "Public Speaking Masterclass",
                "date": (now + timedelta(days=19)).strftime('%Y-%m-%d'),
                "time": "4:00 PM",
                "venue": "Seminar Hall B",
                "category": "placement",
                "description": "TED-style speaking, storytelling, confidence building",
                "seats_total": 80,
                "seats_booked": 22,
            },
            
            # Cultural (3 events)
            {
                "title": "TechFest 2026 — Cultural Night",
                "date": (now + timedelta(days=17)).strftime('%Y-%m-%d'),
                "time": "6:00 PM",
                "venue": "Open Air Theatre",
                "category": "cultural",
                "description": "Music, dance, drama performances by student clubs",
                "seats_total": 500,
                "seats_booked": 234,
            },
            {
                "title": "Photography Exhibition",
                "date": (now + timedelta(days=13)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "Art Gallery",
                "category": "cultural",
                "description": "Student photography showcase — nature, portraits, abstract",
                "seats_total": 150,
                "seats_booked": 31,
            },
            {
                "title": "Battle of Bands",
                "date": (now + timedelta(days=26)).strftime('%Y-%m-%d'),
                "time": "5:00 PM",
                "venue": "Main Stage",
                "category": "cultural",
                "description": "Student bands compete — rock, indie, electronic genres",
                "seats_total": 400,
                "seats_booked": 189,
            },
            
            # Sports (2 events)
            {
                "title": "Inter-College Football Tournament",
                "date": (now + timedelta(days=21)).strftime('%Y-%m-%d'),
                "time": "7:00 AM",
                "venue": "Sports Ground",
                "category": "sports",
                "description": "Team registration open — prizes ₹30K",
                "seats_total": 22,
                "seats_booked": 18,
            },
            {
                "title": "Marathon for a Cause",
                "date": (now + timedelta(days=29)).strftime('%Y-%m-%d'),
                "time": "6:00 AM",
                "venue": "Campus Circuit",
                "category": "sports",
                "description": "5K/10K run — proceeds to NGO partner",
                "seats_total": 300,
                "seats_booked": 127,
            },
            
            # Research/Academic (3 events)
            {
                "title": "Research Paper Writing Workshop",
                "date": (now + timedelta(days=6)).strftime('%Y-%m-%d'),
                "time": "2:00 PM",
                "venue": "Library Conference Room",
                "category": "technical",
                "description": "IEEE format, LaTeX, literature review, avoiding predatory journals",
                "seats_total": 60,
                "seats_booked": 9,
            },
            {
                "title": "PhD Opportunities — Info Session",
                "date": (now + timedelta(days=23)).strftime('%Y-%m-%d'),
                "time": "11:00 AM",
                "venue": "Research Block",
                "category": "placement",
                "description": "Faculty guidance on MS/PhD applications, GRE prep, funding",
                "seats_total": 50,
                "seats_booked": 7,
            },
            {
                "title": "Open Source Contribution Day",
                "date": (now + timedelta(days=27)).strftime('%Y-%m-%d'),
                "time": "10:00 AM",
                "venue": "CSE Labs",
                "category": "technical",
                "description": "Contribute to real GitHub projects — mentors available",
                "seats_total": 70,
                "seats_booked": 15,
            },
        ]
        
        for ev in events:
            event = Event(**ev)
            session.add(event)
        
        session.commit()
        print(f"✅ Seeded {len(events)} diverse events across all departments")


def seed_students():
    """Seed demo students."""
    with db.get_session() as session:
        # Check if already seeded
        existing = session.query(Student).filter_by(register_number="RA2512052010001").first()
        if existing:
            print("Students already seeded, skipping")
            return
        
        students = [
            {
                "register_number": "RA2512052010001",
                "name": "Shri Harsan",
                "email": "shriharsan0@gmail.com",
                "department": "Computing Technologies",
                "year": 3,
                "cgpa": 9.2,
            },
            {
                "register_number": "RA2512052010002",
                "name": "Demo Student",
                "email": "demo@srmist.edu.in",
                "department": "Computer Science",
                "year": 2,
                "cgpa": 8.5,
            },
        ]
        
        for s in students:
            student = Student(**s)
            session.add(student)
        
        session.commit()
        print(f"✅ Seeded {len(students)} students")


def seed_lab_equipment():
    """Seed lab equipment."""
    with db.get_session() as session:
        # Check if already seeded
        existing = session.query(LabEquipment).first()
        if existing:
            print("Lab equipment already seeded, skipping")
            return
        
        equipment = [
            {"name": "Arduino Uno", "category": "Microcontroller", "total_count": 50, "available_count": 32, "location": "TP-301, Tech Park A"},
            {"name": "Raspberry Pi 4", "category": "SBC", "total_count": 30, "available_count": 18, "location": "UB-204, University Block"},
            {"name": "Oscilloscope", "category": "Measurement", "total_count": 20, "available_count": 15, "location": "ECE Lab 105"},
            {"name": "3D Printer", "category": "Fabrication", "total_count": 5, "available_count": 3, "location": "IL-203, Innovation Lab"},
            {"name": "Soldering Station", "category": "Tools", "total_count": 40, "available_count": 28, "location": "Electronics Workshop"},
            {"name": "ESP32 DevKit", "category": "IoT", "total_count": 60, "available_count": 41, "location": "IoT Lab, UB-301"},
            {"name": "Multimeter", "category": "Measurement", "total_count": 100, "available_count": 73, "location": "All Labs"},
            {"name": "Power Supply Unit", "category": "Equipment", "total_count": 25, "available_count": 19, "location": "Power Lab"},
        ]
        
        for eq in equipment:
            item = LabEquipment(**eq)
            session.add(item)
        
        session.commit()
        print(f"✅ Seeded {len(equipment)} lab equipment items")


if __name__ == "__main__":
    print("🌱 CampusOS Database Seeding\n" + "="*40)
    
    # Create all tables first
    db.create_tables()
    print("✅ All database tables created\n")
    
    # Seed data
    seed_events()
    seed_students()
    seed_lab_equipment()
    
    print("\n✅ Database seeding complete!")
