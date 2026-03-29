"""
TaskPlanner — Dedicated Planning Layer
=======================================
Sits between MasterAgent and specialist agents.
Responsible for:
  1. Decomposing complex queries into ordered steps
  2. Identifying which agents are needed
  3. Determining execution order and dependencies
  4. Estimating complexity

Architecture:
  User Query
      │
      ▼
  MasterAgent (THINK)
      │
      ▼
  TaskPlanner ← This file
      │ produces ExecutionPlan
      ▼
  MasterAgent (EXECUTE via agents)
"""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
import re
import logging

logger = logging.getLogger("campusos.task_planner")


@dataclass
class PlanStep:
    """A single step in the execution plan."""
    step_number:  int
    intent:       str
    agent_name:   str
    description:  str
    depends_on:   List[int] = field(default_factory=list)  # step numbers this depends on
    required:     bool      = True
    params:       Dict      = field(default_factory=dict)


@dataclass
class ExecutionPlan:
    """Complete execution plan for a query."""
    query:       str
    steps:       List[PlanStep]
    complexity:  str          # "simple" | "moderate" | "complex"
    multi_agent: bool
    summary:     str          # human-readable plan description

    def is_simple(self) -> bool:
        return len(self.steps) == 1

    def to_dict(self) -> Dict:
        return {
            "query":       self.query,
            "complexity":  self.complexity,
            "multi_agent": self.multi_agent,
            "summary":     self.summary,
            "steps": [
                {
                    "step":       s.step_number,
                    "intent":     s.intent,
                    "agent":      s.agent_name,
                    "description": s.description,
                    "depends_on": s.depends_on,
                }
                for s in self.steps
            ],
        }


class TaskPlanner:
    """
    Dedicated planning component.
    Takes a classified intent list and produces a structured ExecutionPlan.

    Used by MasterAgent in the PLAN step.
    """

    # Agent name mapping
    AGENT_MAP = {
        "knowledge_query":       "StudentSupportAgent",
        "academic_info":         "StudentSupportAgent",
        "list_events":           "EventOperationsAgent",
        "event_registration":    "EventOperationsAgent",
        "register_all_events":   "EventOperationsAgent",
        "event_cancellation":    "EventOperationsAgent",
        "check_registrations":   "EventOperationsAgent",
        "list_equipment":        "LabAssistanceAgent",
        "lab_reservation":       "LabAssistanceAgent",
        "return_equipment":      "LabAssistanceAgent",
        "check_lab_reservations":"LabAssistanceAgent",
        "submit_grievance":      "GrievanceRoutingAgent",
        "track_grievance":       "GrievanceRoutingAgent",
        "list_grievances":       "GrievanceRoutingAgent",
        "set_reminder":          "ReminderAgent",
        "set_event_reminders":   "ReminderAgent",
        "list_reminders":        "ReminderAgent",
        "cancel_reminder":       "ReminderAgent",
        "setup_exam_reminders":  "ReminderAgent",
        "generate_document":     "DocumentGeneratorAgent",
        "list_templates":        "DocumentGeneratorAgent",
        "library_research":      "LibraryResearchAgent",
        "summarize_article":     "LibraryResearchAgent",
        "generate_study_notes":  "LibraryResearchAgent",
        "library_info":          "LibraryResearchAgent",
        "search_papers":         "LibraryResearchAgent",
        # Goal Agent (M3)
        "set_goal":              "GoalAgent",
        "check_goals":           "GoalAgent",
        "advance_goal":          "GoalAgent",
    }

    STEP_DESCRIPTIONS = {
        "knowledge_query":       "Retrieve answer from SRMIST knowledge base",
        "list_events":           "Fetch all available upcoming events",
        "event_registration":    "Register student for the specified event",
        "register_all_events":   "Register student for all available events",
        "event_cancellation":    "Cancel student's event registration",
        "list_equipment":        "Fetch all available lab equipment",
        "lab_reservation":       "Reserve specified lab equipment",
        "return_equipment":      "Process equipment return",
        "submit_grievance":      "Submit and route student complaint",
        "track_grievance":       "Track complaint status by ticket ID",
        "set_reminder":          "Schedule reminder at specified time",
        "set_event_reminders":   "Schedule reminders for each registered event",
        "setup_exam_reminders":  "Auto-create reminders for all upcoming exams",
        "list_reminders":        "List all scheduled reminders",
        "cancel_reminder":       "Cancel a scheduled reminder",
        "generate_document":     "Generate formal document from template",
        "list_templates":        "List all available document templates",
        "library_research":      "Search academic papers and summarize findings",
        "summarize_article":     "Fetch and summarize article from URL or topic",
        "generate_study_notes":  "Generate structured study notes on topic",
        "library_info":          "Retrieve library information and timings",
        # Goal Agent (M3)
        "set_goal":              "Set a long-term goal and create action plan",
        "check_goals":           "Check progress on active goals",
        "advance_goal":          "Complete current goal step and advance to next",
    }

    def create_plan(self, intents: List[str], query: str,
                    context: Dict[str, Any] = None) -> ExecutionPlan:
        """
        Create a structured execution plan from a list of intents.

        Args:
            intents: List of classified intents
            query:   Original user query
            context: Optional context (student info, etc.)

        Returns:
            ExecutionPlan with ordered steps and dependencies
        """
        steps = []

        if len(intents) == 1:
            # Simple plan — single step
            intent = intents[0]
            steps.append(PlanStep(
                step_number=1,
                intent=intent,
                agent_name=self.AGENT_MAP.get(intent, "StudentSupportAgent"),
                description=self.STEP_DESCRIPTIONS.get(intent, f"Execute {intent}"),
                depends_on=[],
                params=self._extract_params(intent, query),
            ))
            complexity  = "simple"
            multi_agent = False
            summary     = steps[0].description

        else:
            # Multi-step plan — establish dependencies
            steps, dependency_notes = self._build_multi_step_plan(intents, query)
            complexity  = "complex" if len(steps) > 3 else "moderate"
            multi_agent = len({s.agent_name for s in steps}) > 1
            summary     = self._summarize_plan(steps, dependency_notes)

        plan = ExecutionPlan(
            query=query,
            steps=steps,
            complexity=complexity,
            multi_agent=multi_agent,
            summary=summary,
        )

        logger.info(f"📋 Plan created: {complexity} | {len(steps)} step(s) | multi_agent={multi_agent}")
        return plan

    def _build_multi_step_plan(self, intents: List[str],
                                query: str) -> tuple:
        """
        Build ordered steps with correct dependencies.
        Key rule: reminders depend on registrations completing first.
        """
        steps            = []
        dependency_notes = []
        step_num         = 1

        # Pass 1: Registration/data-retrieval steps (no dependencies)
        registration_steps = []
        for intent in intents:
            if intent in ["register_all_events", "event_registration",
                          "lab_reservation", "submit_grievance",
                          "generate_document", "setup_exam_reminders"]:
                steps.append(PlanStep(
                    step_number=step_num,
                    intent=intent,
                    agent_name=self.AGENT_MAP.get(intent, "StudentSupportAgent"),
                    description=self.STEP_DESCRIPTIONS.get(intent, intent),
                    depends_on=[],
                    params=self._extract_params(intent, query),
                ))
                registration_steps.append(step_num)
                step_num += 1

        # Pass 2: Reminder steps (depend on registrations)
        for intent in intents:
            if intent in ["set_event_reminders", "set_reminder"]:
                deps = registration_steps if registration_steps else []
                steps.append(PlanStep(
                    step_number=step_num,
                    intent=intent,
                    agent_name=self.AGENT_MAP.get(intent, "ReminderAgent"),
                    description=self.STEP_DESCRIPTIONS.get(intent, intent),
                    depends_on=deps,
                    params=self._extract_params(intent, query),
                ))
                if deps:
                    dependency_notes.append(
                        f"Step {step_num} (reminders) runs after step(s) {deps} complete"
                    )
                step_num += 1

        # Pass 3: Independent steps (no deps on above)
        independent = {
            "list_events", "list_equipment", "knowledge_query",
            "track_grievance", "list_grievances", "list_reminders",
            "library_research", "library_info", "list_templates",
        }
        for intent in intents:
            if intent in independent and intent not in [s.intent for s in steps]:
                steps.append(PlanStep(
                    step_number=step_num,
                    intent=intent,
                    agent_name=self.AGENT_MAP.get(intent, "StudentSupportAgent"),
                    description=self.STEP_DESCRIPTIONS.get(intent, intent),
                    depends_on=[],
                    params=self._extract_params(intent, query),
                ))
                step_num += 1

        # Handle any remaining intents not categorized above
        handled = {s.intent for s in steps}
        for intent in intents:
            if intent not in handled:
                steps.append(PlanStep(
                    step_number=step_num,
                    intent=intent,
                    agent_name=self.AGENT_MAP.get(intent, "StudentSupportAgent"),
                    description=self.STEP_DESCRIPTIONS.get(intent, intent),
                    depends_on=[],
                    params=self._extract_params(intent, query),
                ))
                step_num += 1

        return steps, dependency_notes

    def _extract_params(self, intent: str, query: str) -> Dict:
        """Extract relevant parameters from query for this intent."""
        params = {}
        q = query.lower()

        if intent in ["set_reminder", "set_event_reminders"]:
            m = re.search(r"(\d+)\s*hour", q)
            if m: params["hours_before"] = int(m.group(1))
            m = re.search(r"(\d+)\s*day", q)
            if m: params["days_before"] = int(m.group(1))

        if intent == "lab_reservation":
            if "tomorrow" in q: params["date_offset"] = 1
            if "today"    in q: params["date_offset"] = 0
            m = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", q, re.I)
            if m: params["time_slot"] = m.group(1)

        if intent == "generate_document":
            for tmpl in ["leave_letter", "internship_request", "project_approval",
                         "bonafide_certificate", "complaint_report"]:
                if tmpl.replace("_", " ") in q or tmpl.split("_")[0] in q:
                    params["template"] = tmpl
                    break

        return params

    def _summarize_plan(self, steps: List[PlanStep],
                         dependency_notes: List[str]) -> str:
        lines = [f"Step {s.step_number}: {s.description}" for s in steps]
        if dependency_notes:
            lines.extend(dependency_notes)
        return " → ".join(f"Step {s.step_number}" for s in steps)

    def get_plan_summary(self, plan: ExecutionPlan) -> str:
        """Human-readable plan for autonomy trace."""
        lines = [f"[{plan.complexity.upper()}] {len(plan.steps)} step(s):"]
        for s in plan.steps:
            dep_str = f" (after step {s.depends_on})" if s.depends_on else ""
            lines.append(f"  {s.step_number}. {s.description} → {s.agent_name}{dep_str}")
        return "\n".join(lines)


# Global singleton
task_planner = TaskPlanner()