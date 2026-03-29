"""
CampusOS Goal Agent — M3
==========================
Students state a goal once → CampusOS pursues it across multiple sessions.

Example:
  Student: "I want to get placed this year"
  → Goal stored with structured steps
  → CampusMonitor checks progress each session
  → Proactively suggests: register for aptitude workshop → mock interview → etc.
  → Each step completed → next step suggested automatically

Goal types:
  placement  → aptitude training, mock interview, placement drive registration
  research   → find papers, reserve lab, generate project approval letter
  cgpa       → study schedule, exam reminders, workshop registration
  skills     → technical workshops, certifications, lab sessions
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

logger = logging.getLogger("campusos.goal_agent")

from app.agents.base_agent import BaseAgent


# ── Goal templates ─────────────────────────────────────────────────────────────
GOAL_TEMPLATES = {
    "placement": {
        "label":   "Get Placed",
        "icon":    "💼",
        "steps": [
            "Register for Mock Interviews & Resume Building",
            "Set reminder for placement drive dates",
            "Generate a resume cover letter",
            "Register for Leadership & Entrepreneurship Summit",
            "Set weekly aptitude practice reminder",
        ],
    },
    "research": {
        "label":   "Publish Research",
        "icon":    "🔬",
        "steps": [
            "Find recent papers on your research topic",
            "Reserve lab equipment for experiments",
            "Generate a project approval letter",
            "Set weekly research progress reminders",
            "Generate study notes on the core topic",
        ],
    },
    "cgpa": {
        "label":   "Improve CGPA",
        "icon":    "📈",
        "steps": [
            "Generate personalized study schedule",
            "Set daily study reminders",
            "Set reminders for all upcoming exams",
            "Register for relevant technical workshops",
            "Find study papers on weak subjects",
        ],
    },
    "skills": {
        "label":   "Build Technical Skills",
        "icon":    "⚡",
        "steps": [
            "Show upcoming technical workshops",
            "Reserve lab equipment for practice",
            "Find research papers on target skill",
            "Generate study notes on the skill",
            "Set weekly practice reminders",
        ],
    },
    "internship": {
        "label":   "Get an Internship",
        "icon":    "🏢",
        "steps": [
            "Generate internship permission letter",
            "Find research papers on target industry",
            "Register for industry networking events",
            "Set reminder for application deadlines",
            "Generate bonafide certificate request",
        ],
    },
}

# Trigger keywords for goal detection
GOAL_TRIGGERS = {
    "placement": [
        "get placed", "placement", "job", "campus drive", "interview",
        "placement season", "hired", "recruiter",
    ],
    "research": [
        "publish", "research paper", "project", "experiment", "lab work",
        "publish paper", "research topic",
    ],
    "cgpa": [
        "improve cgpa", "improve grades", "score better", "study harder",
        "cgpa", "better marks", "academic performance",
    ],
    "skills": [
        "learn", "skill", "certification", "practice", "improve skills",
        "technical skill", "coding skill",
    ],
    "internship": [
        "internship", "intern", "industry experience", "summer internship",
    ],
}


class GoalAgent(BaseAgent):
    """
    Multi-session goal pursuit agent.
    Detects goals from student queries, tracks progress,
    and proactively suggests next steps.
    """

    def __init__(self, llm_manager=None, db=None, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "GoalAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in ["set_goal", "check_goals", "advance_goal"]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent     = request.get("intent", "")
        student_id = request.get("user_id", "demo_user")

        self.log_action("THINK", {"query": request.get("query", ""), "intent": intent})

        try:
            if intent == "set_goal":
                return self._set_goal(request)
            elif intent == "check_goals":
                return self._check_goals(request)
            elif intent == "advance_goal":
                return self._advance_goal(request)
            else:
                return {"success": False, "message": f"Unknown intent: {intent}", "data": None}
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Goal agent failed: {str(e)}", "data": None}

    # ── Set Goal ───────────────────────────────────────────────────────────────

    def _set_goal(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query      = request.get("query", "")
        student_id = request.get("user_id", "demo_user")

        self.log_action("PLAN", {"action": "detect_and_set_goal", "query": query})

        goal_type = self._detect_goal_type(query)
        template  = GOAL_TEMPLATES.get(goal_type, GOAL_TEMPLATES["skills"])

        goal = {
            "goal":            query,
            "type":            goal_type,
            "label":           template["label"],
            "icon":            template["icon"],
            "steps":           template["steps"],
            "completed_steps": [],
            "created_at":      datetime.now().isoformat()[:16],
            "active":          True,
        }

        # Save to student memory
        self._save_goal(student_id, goal)

        self.log_action("EXECUTE", {"goal_type": goal_type, "steps": len(template["steps"])})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "goal_saved"})

        next_step = template["steps"][0]

        return {
            "success": True,
            "message": (
                f"Goal set! I'll help you {template['label'].lower()}. "
                f"First step: {next_step}"
            ),
            "data": {
                "goal":       query,
                "goal_type":  goal_type,
                "icon":       template["icon"],
                "label":      template["label"],
                "steps":      template["steps"],
                "next_step":  next_step,
                "total_steps": len(template["steps"]),
                "note":       "CampusOS will proactively remind you of each step.",
            },
        }

    # ── Check Goals ────────────────────────────────────────────────────────────

    def _check_goals(self, request: Dict[str, Any]) -> Dict[str, Any]:
        student_id = request.get("user_id", "demo_user")
        self.log_action("PLAN", {"action": "check_goals", "student_id": student_id})

        goals = self._load_goals(student_id)

        if not goals:
            return {
                "success": True,
                "message": "You have no active goals. Tell me what you want to achieve — e.g. 'I want to get placed' or 'I want to improve my CGPA'.",
                "data":    {"goals": []},
            }

        self.log_action("EXECUTE", {"goals_found": len(goals)})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "completed"})

        # Build progress summary
        summaries = []
        for goal in goals:
            if not goal.get("active"):
                continue
            steps     = goal.get("steps", [])
            completed = goal.get("completed_steps", [])
            remaining = [s for s in steps if s not in completed]
            progress  = len(completed) / len(steps) if steps else 0

            summaries.append({
                "goal":             goal["goal"],
                "type":             goal["type"],
                "icon":             goal.get("icon", "🎯"),
                "label":            goal.get("label", ""),
                "progress_pct":     int(progress * 100),
                "completed_steps":  completed,
                "remaining_steps":  remaining,
                "next_step":        remaining[0] if remaining else "All steps completed! 🎉",
            })

        return {
            "success": True,
            "message": f"You have {len(summaries)} active goal(s)",
            "data":    {"goals": summaries},
        }

    # ── Advance Goal ───────────────────────────────────────────────────────────

    def _advance_goal(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Mark current step as complete and get next step."""
        student_id    = request.get("user_id", "demo_user")
        completed_step = request.get("completed_step", "")

        self.log_action("PLAN", {"action": "advance_goal", "step": completed_step})

        goals = self._load_goals(student_id)
        if not goals:
            return {"success": False, "message": "No active goals found", "data": None}

        updated = False
        next_step = None

        for goal in goals:
            if not goal.get("active"):
                continue

            steps     = goal.get("steps", [])
            completed = goal.get("completed_steps", [])

            # Mark step as completed
            if completed_step and completed_step not in completed:
                completed.append(completed_step)
                goal["completed_steps"] = completed

            # Get next step
            remaining = [s for s in steps if s not in completed]
            if remaining:
                next_step = remaining[0]
            else:
                goal["active"] = False   # all steps done!

            updated = True
            break

        if updated:
            self._save_all_goals(student_id, goals)

        self.log_action("EXECUTE", {"completed": completed_step, "next": next_step})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "goal_advanced"})

        return {
            "success": True,
            "message": (
                f"✅ Step completed: {completed_step}. "
                + (f"Next: {next_step}" if next_step else "All steps completed! 🎉")
            ),
            "data": {
                "completed_step": completed_step,
                "next_step":      next_step,
                "goal_complete":  next_step is None,
            },
        }

    # ── Static methods for use by CampusMonitor ────────────────────────────────

    @staticmethod
    def detect_goal_in_query(query: str) -> Optional[str]:
        """
        Returns goal type if query expresses a goal, else None.
        Called by MasterAgent to detect goal-setting queries.
        """
        q = query.lower()
        for goal_type, triggers in GOAL_TRIGGERS.items():
            if any(t in q for t in triggers):
                # Only trigger if query has goal-setting phrasing
                if any(p in q for p in [
                    "i want to", "i want", "help me", "my goal",
                    "i need to", "planning to", "trying to",
                    "want to", "wish to", "aiming",
                ]):
                    return goal_type
        return None

    # ── Private helpers ────────────────────────────────────────────────────────

    def _detect_goal_type(self, query: str) -> str:
        q = query.lower()
        for goal_type, triggers in GOAL_TRIGGERS.items():
            if any(t in q for t in triggers):
                return goal_type
        return "skills"  # default

    def _load_goals(self, student_id: str) -> List[Dict]:
        try:
            from app.core.learning_engine import learning_engine
            memory = learning_engine.get_memory(student_id)
            goals  = memory.get("goals", [])
            return [g for g in goals if g.get("active", True)]
        except Exception as e:
            logger.debug(f"Goal load failed: {e}")
            return []

    def _save_goal(self, student_id: str, goal: Dict):
        try:
            from app.core.learning_engine import learning_engine
            from app.core.database import db
            from app.models.student_memory import StudentMemoryModel

            memory = learning_engine.get_memory(student_id)
            goals  = memory.get("goals", [])

            # Check if similar goal already exists
            existing = next(
                (g for g in goals if g.get("type") == goal["type"] and g.get("active")),
                None,
            )
            if not existing:
                goals.append(goal)
                memory["goals"] = goals
                learning_engine.memory.save(student_id, memory)

        except Exception as e:
            logger.debug(f"Goal save failed: {e}")

    def _save_all_goals(self, student_id: str, goals: List[Dict]):
        try:
            from app.core.learning_engine import learning_engine
            memory = learning_engine.get_memory(student_id)
            memory["goals"] = goals
            learning_engine.memory.save(student_id, memory)
        except Exception as e:
            logger.debug(f"Goal save all failed: {e}")