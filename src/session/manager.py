"""Session Manager for Agentic reasoning lifecycle."""

import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime

from src.session.state import SessionState, SessionStatus, Task, TaskResult, RoundRecord
from src.utils.logger import get_logger


class SessionManager:
    """Manages reasoning sessions with in-memory storage."""

    def __init__(self, max_rounds: int = 5):
        self.max_rounds = max_rounds
        self._sessions: Dict[str, SessionState] = {}
        self.logger = get_logger()

    def create_session(self, alert_info: Dict[str, Any], max_rounds: Optional[int] = None) -> SessionState:
        """Create a new reasoning session."""
        session_id = str(uuid.uuid4())[:8]
        rounds = max_rounds or self.max_rounds

        session = SessionState(
            session_id=session_id,
            alert_info=alert_info,
            max_rounds=rounds,
            status=SessionStatus.INIT,
            created_at=datetime.now()
        )

        self._sessions[session_id] = session
        self.logger.info(f"[Session {session_id}] Created with max_rounds={rounds}")

        return session

    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Retrieve a session by ID."""
        return self._sessions.get(session_id)

    def update_session(self, session_id: str, **kwargs) -> None:
        """Update session state."""
        session = self.get_session(session_id)
        if not session:
            self.logger.warning(f"[Session {session_id}] Not found for update")
            return

        for key, value in kwargs.items():
            if hasattr(session, key):
                setattr(session, key, value)

        self.logger.debug(f"[Session {session_id}] Updated: {kwargs}")

    def add_task_result(self, session_id: str, result: TaskResult) -> None:
        """Add a task execution result to session."""
        session = self.get_session(session_id)
        if not session:
            return

        session.completed_tasks.append(result)
        self.logger.info(f"[Session {session_id}] Added result for task {result.task_id}")

    def add_round_record(self, session_id: str, round_record: RoundRecord) -> None:
        """Add a round execution record to session."""
        session = self.get_session(session_id)
        if not session:
            return

        session.round_history.append(round_record)
        session.current_round = round_record.round_number + 1
        self.logger.info(f"[Session {session_id}] Completed round {round_record.round_number}")

    def set_plan(self, session_id: str, tasks: List[Task]) -> None:
        """Set the current execution plan."""
        session = self.get_session(session_id)
        if not session:
            return

        session.plan = tasks
        self.logger.info(f"[Session {session_id}] Set plan with {len(tasks)} tasks")

    def get_plan(self, session_id: str) -> List[Task]:
        """Get the current execution plan."""
        session = self.get_session(session_id)
        if not session:
            return []

        return session.plan

    def start_session(self, session_id: str) -> None:
        """Mark session as running."""
        self.update_session(session_id, status=SessionStatus.RUNNING)
        self.logger.info(f"[Session {session_id}] Started")

    def complete_session(self, session_id: str, conclusion: str, reason: str) -> None:
        """Mark session as completed with final conclusion."""
        session = self.get_session(session_id)
        if not session:
            return

        session.status = SessionStatus.COMPLETED
        session.final_conclusion = conclusion
        session.termination_reason = reason

        self.logger.info(f"[Session {session_id}] Completed: {reason}")

    def fail_session(self, session_id: str, error: str) -> None:
        """Mark session as failed."""
        session = self.get_session(session_id)
        if not session:
            return

        session.status = SessionStatus.FAILED
        session.termination_reason = error

        self.logger.error(f"[Session {session_id}] Failed: {error}")

    def abort_session(self, session_id: str, reason: str) -> None:
        """Abort session execution."""
        session = self.get_session(session_id)
        if not session:
            return

        session.status = SessionStatus.ABORTED
        session.termination_reason = reason

        self.logger.warning(f"[Session {session_id}] Aborted: {reason}")

    def get_active_sessions(self) -> List[SessionState]:
        """Get all active (running) sessions."""
        return [
            s for s in self._sessions.values()
            if s.status == SessionStatus.RUNNING
        ]

    def cleanup_session(self, session_id: str) -> None:
        """Remove session from memory."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            self.logger.debug(f"[Session {session_id}] Cleaned up")

    def get_session_summary(self, session_id: str) -> Dict[str, Any]:
        """Get a summary of session state for reporting."""
        session = self.get_session(session_id)
        if not session:
            return {}

        return {
            "session_id": session.session_id,
            "alert_name": session.alert_info.get("alert_name", "unknown"),
            "instance": session.alert_info.get("instance", "unknown"),
            "status": session.status.value,
            "rounds_used": session.current_round,
            "max_rounds": session.max_rounds,
            "tasks_completed": len(session.completed_tasks),
            "final_conclusion": session.final_conclusion,
            "termination_reason": session.termination_reason
        }