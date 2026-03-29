"""
Unit tests for all CampusOS specialist agents.
Run: pytest tests/test_agents/test_agents.py -v
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from unittest.mock import MagicMock, patch
from app.core.database import db
from app.core.llm_manager import llm_manager
from app.core.vector_store import vector_store


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def setup_db():
    """Create tables before each test."""
    db.create_tables()


@pytest.fixture
def mock_llm():
    m = MagicMock()
    m.query.return_value = "Mock LLM response for testing."
    return m


# ── Student Support Agent ──────────────────────────────────────────────────────

class TestStudentSupportAgent:
    def setup_method(self):
        from app.agents.student_support import StudentSupportAgent
        self.agent = StudentSupportAgent(llm_manager, db, vector_store)

    def test_can_handle_knowledge_query(self):
        assert self.agent.can_handle("knowledge_query") is True

    def test_cannot_handle_event_registration(self):
        assert self.agent.can_handle("event_registration") is False

    def test_execute_returns_success(self):
        result = self.agent.execute({
            "intent": "knowledge_query",
            "query": "What is the attendance requirement?",
            "user_id": "test_user",
        })
        assert result["success"] is True
        assert "data" in result
        assert "answer" in result["data"]

    def test_execute_with_exam_query(self):
        result = self.agent.execute({
            "intent": "knowledge_query",
            "query": "When is the mid-term exam?",
            "user_id": "test_user",
        })
        assert result["success"] is True
        assert len(result["data"]["answer"]) > 10

    def test_validate_result_success(self):
        assert self.agent.validate_result({"success": True}) is True

    def test_validate_result_failure(self):
        assert self.agent.validate_result({"success": False}) is False


# ── Event Operations Agent ─────────────────────────────────────────────────────

class TestEventOperationsAgent:
    def setup_method(self):
        from app.agents.event_operations import EventOperationsAgent
        self.agent = EventOperationsAgent(llm_manager, db, vector_store)

    def test_can_handle_list_events(self):
        assert self.agent.can_handle("list_events") is True

    def test_can_handle_event_registration(self):
        assert self.agent.can_handle("event_registration") is True

    def test_cannot_handle_knowledge_query(self):
        assert self.agent.can_handle("knowledge_query") is False

    def test_list_events_returns_success(self):
        result = self.agent.execute({
            "intent": "list_events",
            "query": "Show me upcoming events",
            "user_id": "test_user",
        })
        assert result["success"] is True
        assert "events" in result.get("data", {})

    def test_event_registration_no_match(self):
        """Registration fails gracefully when event not found."""
        result = self.agent.execute({
            "intent": "event_registration",
            "query": "Register me for event that does not exist xyz123",
            "user_id": "test_user",
        })
        # Should return success=False with informative message
        assert result["success"] is False
        assert result["message"] is not None


# ── Lab Assistance Agent ───────────────────────────────────────────────────────

class TestLabAssistanceAgent:
    def setup_method(self):
        from app.agents.lab_assistance import LabAssistanceAgent
        self.agent = LabAssistanceAgent(llm_manager, db, vector_store)

    def test_can_handle_lab_reservation(self):
        assert self.agent.can_handle("lab_reservation") is True

    def test_can_handle_list_equipment(self):
        assert self.agent.can_handle("list_equipment") is True

    def test_list_equipment_returns_success(self):
        result = self.agent.execute({
            "intent": "list_equipment",
            "query": "Show available equipment",
            "user_id": "test_user",
        })
        assert result["success"] is True
        assert "equipment" in result.get("data", {})

    def test_reserve_unknown_equipment(self):
        """Reservation fails gracefully for unknown equipment."""
        result = self.agent.execute({
            "intent": "lab_reservation",
            "query": "Reserve xyz_nonexistent_device",
            "user_id": "test_user",
        })
        assert result["success"] is False


# ── Grievance Routing Agent ────────────────────────────────────────────────────

class TestGrievanceRoutingAgent:
    def setup_method(self):
        from app.agents.grievance_routing import GrievanceRoutingAgent
        self.agent = GrievanceRoutingAgent(llm_manager, db, vector_store)

    def test_can_handle_submit_grievance(self):
        assert self.agent.can_handle("submit_grievance") is True

    def test_can_handle_track_grievance(self):
        assert self.agent.can_handle("track_grievance") is True

    def test_submit_grievance_creates_ticket(self):
        result = self.agent.execute({
            "intent": "submit_grievance",
            "query": "My hostel wifi is not working",
            "user_id": "test_user",
            "student_name": "Test Student",
            "student_email": "test@srmist.edu.in",
        })
        assert result["success"] is True
        assert "ticket_id" in result.get("data", {})
        ticket_id = result["data"]["ticket_id"]
        assert ticket_id.startswith("GRV-")

    def test_ticket_id_format(self):
        result = self.agent.execute({
            "intent": "submit_grievance",
            "query": "Classroom projector broken",
            "user_id": "test_user_2",
            "student_name": "Another Student",
        })
        assert result["success"] is True
        ticket = result["data"]["ticket_id"]
        parts = ticket.split("-")
        assert len(parts) == 3
        assert parts[0] == "GRV"
        assert len(parts[1]) == 4  # Year

    def test_track_nonexistent_ticket(self):
        result = self.agent.execute({
            "intent": "track_grievance",
            "query": "track ticket GRV-2026-XXXXXX",
            "user_id": "test_user",
        })
        assert result["success"] is False


# ── Reminder Agent ─────────────────────────────────────────────────────────────

class TestReminderAgent:
    def setup_method(self):
        from app.agents.reminder_agent import ReminderAgent
        self.agent = ReminderAgent(llm_manager, db, vector_store)

    def test_can_handle_set_reminder(self):
        assert self.agent.can_handle("set_reminder") is True

    def test_can_handle_list_reminders(self):
        assert self.agent.can_handle("list_reminders") is True

    def test_set_reminder_creates_record(self):
        result = self.agent.execute({
            "intent": "set_reminder",
            "query": "Remind me tomorrow about AI workshop",
            "user_id": "test_user_rem",
        })
        assert result["success"] is True
        assert "reminder_id" in result.get("data", {})
        assert result["data"]["status"] == "scheduled"

    def test_list_reminders_returns_list(self):
        result = self.agent.execute({
            "intent": "list_reminders",
            "query": "Show my reminders",
            "user_id": "test_user_rem",
        })
        assert result["success"] is True
        assert "reminders" in result.get("data", {})
        assert isinstance(result["data"]["reminders"], list)


# ── Document Generator Agent ───────────────────────────────────────────────────

class TestDocumentGeneratorAgent:
    def setup_method(self):
        from app.agents.document_generator import DocumentGeneratorAgent
        self.agent = DocumentGeneratorAgent(llm_manager, db, vector_store)

    def test_can_handle_generate_document(self):
        assert self.agent.can_handle("generate_document") is True

    def test_can_handle_list_templates(self):
        assert self.agent.can_handle("list_templates") is True

    def test_generate_leave_letter(self):
        result = self.agent.execute({
            "intent": "generate_document",
            "query": "Generate a leave letter",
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
        assert result["success"] is True
        assert "content" in result.get("data", {})
        assert "document_id" in result["data"]
        content = result["data"]["content"]
        assert "Test Student" in content

    def test_list_templates_returns_all(self):
        result = self.agent.execute({
            "intent": "list_templates",
            "query": "Show document templates",
            "user_id": "test_user",
        })
        assert result["success"] is True
        templates = result.get("data", {}).get("templates", [])
        assert len(templates) >= 4
        template_ids = [t["template_id"] for t in templates]
        assert "leave_letter" in template_ids
        assert "internship_request" in template_ids
