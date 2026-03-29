"""
API endpoint tests for CampusOS.
Run: pytest tests/test_api/test_api.py -v
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


# ── Health ─────────────────────────────────────────────────────────────────────

class TestHealth:
    def test_root(self):
        res = client.get("/")
        assert res.status_code == 200
        assert res.json()["status"] == "running"

    def test_health_check(self):
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "healthy"

    def test_monitor_tokens(self):
        res = client.get("/api/monitor/tokens")
        assert res.status_code == 200
        data = res.json()
        assert "agents" in data
        assert "providers" in data


# ── Chat ───────────────────────────────────────────────────────────────────────

class TestChat:
    def test_chat_knowledge_query(self):
        res = client.post("/api/chat", json={
            "query": "What is the attendance requirement?",
            "user_id": "test_user",
        })
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["message"] is not None
        assert data["autonomy_trace"] is not None
        assert len(data["autonomy_trace"]) == 5  # THINK PLAN EXECUTE REVIEW UPDATE

    def test_chat_list_events(self):
        res = client.post("/api/chat", json={
            "query": "Show me upcoming events",
            "user_id": "test_user",
        })
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["metadata"]["specialist_agent"] == "EventOperationsAgent"

    def test_chat_lab_query(self):
        res = client.post("/api/chat", json={
            "query": "Show me available lab equipment",
            "user_id": "test_user",
        })
        assert res.status_code == 200
        data = res.json()
        assert data["metadata"]["specialist_agent"] == "LabAssistanceAgent"

    def test_chat_requires_query(self):
        res = client.post("/api/chat", json={"user_id": "test_user"})
        # Should either succeed with empty query or return 422
        assert res.status_code in [200, 422]

    def test_autonomy_trace_structure(self):
        res = client.post("/api/chat", json={
            "query": "When is the exam?",
            "user_id": "test_user",
        })
        trace = res.json().get("autonomy_trace", [])
        steps = [t["step"] for t in trace]
        assert "THINK"   in steps
        assert "PLAN"    in steps
        assert "EXECUTE" in steps
        assert "REVIEW"  in steps
        assert "UPDATE"  in steps


# ── Events ─────────────────────────────────────────────────────────────────────

class TestEvents:
    def test_get_events(self):
        res = client.get("/api/events")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "events" in data["data"]
        assert isinstance(data["data"]["events"], list)

    def test_get_events_has_required_fields(self):
        res = client.get("/api/events")
        events = res.json()["data"]["events"]
        if events:
            ev = events[0]
            assert "event_id" in ev
            assert "title"    in ev
            assert "date"     in ev
            assert "seats_total" in ev

    def test_my_registrations(self):
        res = client.get("/api/events/my-registrations?user_id=test_user")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "registrations" in data["data"]


# ── Lab ────────────────────────────────────────────────────────────────────────

class TestLab:
    def test_get_equipment(self):
        res = client.get("/api/lab/equipment")
        assert res.status_code == 200
        data = res.json()
        assert "equipment" in data.get("data", {})

    def test_my_lab_reservations(self):
        res = client.get("/api/lab/my-reservations?user_id=test_user")
        assert res.status_code == 200


# ── Grievances ─────────────────────────────────────────────────────────────────

class TestGrievances:
    def test_submit_grievance(self):
        res = client.post("/api/grievances/submit", json={
            "student_name": "Test Student",
            "student_email": "test@srmist.edu.in",
            "user_id": "test_user",
            "description": "WiFi not working in hostel room",
            "category": "hostel_maintenance",
        })
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "ticket_id" in data["data"]

    def test_track_invalid_ticket(self):
        res = client.get("/api/grievances/track/GRV-INVALID")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is False


# ── Reminders ──────────────────────────────────────────────────────────────────

class TestReminders:
    def test_list_reminders(self):
        res = client.get("/api/reminders/list?user_id=test_user")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "reminders" in data["data"]

    def test_create_reminder(self):
        res = client.post("/api/reminders/create", json={
            "user_id": "test_user_api",
            "task": "Test reminder from API test",
        })
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True


# ── Documents ──────────────────────────────────────────────────────────────────

class TestDocuments:
    def test_list_templates(self):
        res = client.get("/api/documents/templates")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        templates = data.get("data", {}).get("templates", [])
        assert len(templates) >= 4

    def test_generate_document(self):
        res = client.post("/api/documents/generate", json={
            "template": "leave_letter",
            "user_id": "test_user",
            "student_name": "Test Student",
            "data": {
                "student_name": "Test Student",
                "register_number": "RA2512052010001",
                "date_from": "2026-03-20",
                "date_to": "2026-03-22",
                "reason": "Medical reasons",
            },
        })
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "content" in data["data"]
