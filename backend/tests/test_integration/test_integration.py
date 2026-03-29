"""
Integration tests — multi-agent collaboration scenarios.
Tests the full flow: MasterAgent → SpecialistAgent → Database.
Run: pytest tests/test_integration/test_integration.py -v
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from app.core.database import db
from app.core.llm_manager import llm_manager
from app.core.vector_store import vector_store
from app.agents.master_agent import MasterAgent
from app.agents.student_support import StudentSupportAgent
from app.agents.event_operations import EventOperationsAgent
from app.agents.lab_assistance import LabAssistanceAgent
from app.agents.grievance_routing import GrievanceRoutingAgent
from app.agents.reminder_agent import ReminderAgent
from app.agents.document_generator import DocumentGeneratorAgent


@pytest.fixture(scope="module")
def master():
    """Build a fully wired MasterAgent for integration tests."""
    db.create_tables()
    m = MasterAgent(llm_manager, db, vector_store)
    m.register_agent(StudentSupportAgent(llm_manager, db, vector_store))
    m.register_agent(EventOperationsAgent(llm_manager, db, vector_store))
    m.register_agent(LabAssistanceAgent(llm_manager, db, vector_store))
    m.register_agent(GrievanceRoutingAgent(llm_manager, db, vector_store))
    m.register_agent(ReminderAgent(llm_manager, db, vector_store))
    m.register_agent(DocumentGeneratorAgent(llm_manager, db, vector_store))
    return m


class TestMasterAgentRouting:
    def test_routes_knowledge_to_student_support(self, master):
        result = master.execute({"query": "When is mid-term exam?", "user_id": "test"})
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "StudentSupportAgent"

    def test_routes_events_to_event_operations(self, master):
        result = master.execute({"query": "Show me upcoming events", "user_id": "test"})
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "EventOperationsAgent"

    def test_routes_lab_to_lab_assistance(self, master):
        result = master.execute({"query": "Show available lab equipment", "user_id": "test"})
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "LabAssistanceAgent"

    def test_routes_grievance_to_grievance_routing(self, master):
        result = master.execute({
            "query": "My hostel wifi is broken, urgent",
            "user_id": "test",
        })
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "GrievanceRoutingAgent"

    def test_routes_reminder_to_reminder_agent(self, master):
        result = master.execute({
            "query": "Remind me tomorrow about my assignment",
            "user_id": "test",
        })
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "ReminderAgent"

    def test_routes_document_to_document_generator(self, master):
        result = master.execute({
            "query": "Generate a leave letter for me",
            "user_id": "test",
        })
        assert result["success"] is True
        assert result["metadata"]["specialist_agent"] == "DocumentGeneratorAgent"


class TestAutonomyTrace:
    def test_trace_has_five_steps(self, master):
        result = master.execute({
            "query": "What is the attendance requirement?",
            "user_id": "test",
        })
        trace = result.get("autonomy_trace", [])
        steps = [t["step"] for t in trace]
        assert "THINK"   in steps
        assert "PLAN"    in steps
        assert "EXECUTE" in steps
        assert "REVIEW"  in steps
        assert "UPDATE"  in steps

    def test_metadata_has_required_fields(self, master):
        result = master.execute({"query": "Show events", "user_id": "test"})
        meta = result.get("metadata", {})
        assert "master_agent"    in meta
        assert "specialist_agent" in meta
        assert "intent"          in meta

    def test_trace_resets_between_requests(self, master):
        """No log accumulation across multiple requests."""
        result1 = master.execute({"query": "Show events", "user_id": "test"})
        result2 = master.execute({"query": "Show events", "user_id": "test"})
        # Both should have exactly 5 steps, not 10
        assert len(result1["autonomy_trace"]) == 5
        assert len(result2["autonomy_trace"]) == 5


class TestEndToEndScenarios:
    """Test complete real-world scenarios from the spec doc."""

    def test_scenario_event_registration_flow(self, master):
        """
        Spec scenario: Student registers for AI workshop.
        THINK → PLAN → EXECUTE (DB write) → REVIEW → UPDATE
        """
        result = master.execute({
            "query": "Register me for AI workshop",
            "user_id": "integration_test_user",
            "student_name": "Integration Test",
            "student_email": "integration@srmist.edu.in",
        })
        assert result["success"] is True
        assert result["data"] is not None
        assert "confirmation_code" in result["data"]

    def test_scenario_grievance_submission(self, master):
        """
        Spec scenario: Student submits hostel complaint.
        AI categorizes → routes → creates ticket → returns tracking ID.
        """
        result = master.execute({
            "query": "The AC in my hostel room is not working, it's urgent",
            "user_id": "grievance_test_user",
        })
        assert result["success"] is True
        data = result["data"]
        assert "ticket_id" in data
        assert data["category"] == "hostel_maintenance"
        assert data["priority"] == "high"  # "urgent" should trigger high priority

    def test_scenario_reminder_scheduling(self, master):
        """
        Spec scenario: Student sets a reminder for tomorrow's event.
        """
        result = master.execute({
            "query": "Remind me tomorrow at 8am about the hackathon registration deadline",
            "user_id": "reminder_test_user",
        })
        assert result["success"] is True
        assert result["data"]["status"] == "scheduled"

    def test_scenario_document_generation(self, master):
        """
        Spec scenario: Student generates a leave letter.
        """
        result = master.execute({
            "query": "Generate a leave letter for me",
            "user_id": "doc_test_user",
            "student_name": "Test Student",
        })
        assert result["success"] is True
        content = result["data"].get("content", "")
        assert len(content) > 50  # Should be a full letter

    def test_response_format_consistency(self, master):
        """All responses must follow the standard AgentResponse format."""
        queries = [
            "When is the mid-term exam?",
            "Show me events",
            "Reserve an Arduino",
            "My wifi is broken",
            "Remind me tomorrow",
            "Generate a leave letter",
        ]
        for query in queries:
            result = master.execute({"query": query, "user_id": "format_test"})
            assert "success"        in result, f"Missing 'success' for: {query}"
            assert "message"        in result, f"Missing 'message' for: {query}"
            assert "autonomy_trace" in result, f"Missing 'autonomy_trace' for: {query}"
            assert "metadata"       in result, f"Missing 'metadata' for: {query}"
