from abc import ABC, abstractmethod
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
import json
import logging

logger = logging.getLogger("campusos.audit")

# ── Audit log file ─────────────────────────────────────────────────
AUDIT_FILE = Path("logs/audit.jsonl")


def _write_audit(entry: dict):
    """Write a single audit entry to the persistent log."""
    try:
        AUDIT_FILE.parent.mkdir(exist_ok=True)
        with open(AUDIT_FILE, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass  # Audit failure must never crash the agent


class BaseAgent(ABC):
    """Base class for all CampusOS agents"""

    def __init__(self, llm_manager=None, db=None, vector_store=None):
        self.llm_manager  = llm_manager
        self.db           = db
        self.vector_store = vector_store
        self.agent_name   = self.__class__.__name__
        self.action_log   = []
        self._current_user_id = None   # set by execute() for audit

    @abstractmethod
    def can_handle(self, intent: str) -> bool:
        pass

    @abstractmethod
    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        pass

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)

    def log_action(self, action: str, details: Dict[str, Any] = None):
        """
        Log an action for autonomy trace AND write to persistent audit log.
        Every agent action is recorded: who / what / when / result.
        """
        details = details or {}
        log_entry = {
            "agent":     self.agent_name,
            "action":    action,
            "details":   details,
        }
        self.action_log.append(log_entry)

        # ── Persistent audit write ─────────────────────────────────
        # Only write meaningful steps (not internal trace noise)
        if action in ("THINK", "EXECUTE", "REVIEW", "UPDATE", "ERROR"):
            audit_entry = {
                "timestamp":  datetime.now().isoformat()[:19],
                "agent":      self.agent_name,
                "action":     action,
                "user_id":    self._current_user_id or details.get("user_id", ""),
                "intent":     details.get("intent") or details.get("intents", [""])[0] if isinstance(details.get("intents"), list) else details.get("intent", ""),
                "success":    details.get("success", details.get("passed", None)),
                "details":    {k: v for k, v in details.items() if k not in ("user_id",)},
            }
            _write_audit(audit_entry)

    def set_user_context(self, user_id: str):
        """Called by master_agent before execute() so audit knows who this is for."""
        self._current_user_id = user_id

    def get_action_log(self) -> List[Dict[str, Any]]:
        return self.action_log

    def reset_log(self):
        self.action_log = []