"""Session state data structures for Agentic reasoning."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional


class SessionStatus(Enum):
    """Session lifecycle status."""
    INIT = "init"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class Task:
    """A diagnostic task to be executed."""
    task_id: str
    description: str
    tool_name: str
    parameters: Dict[str, Any]
    priority: int = 1
    status: TaskStatus = TaskStatus.PENDING
    dependencies: List[str] = field(default_factory=list)
    expected_info: str = ""
    round_number: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "description": self.description,
            "tool_name": self.tool_name,
            "parameters": self.parameters,
            "priority": self.priority,
            "status": self.status.value,
            "dependencies": self.dependencies,
            "expected_info": self.expected_info,
            "round_number": self.round_number
        }


@dataclass
class TaskResult:
    """Result of a task execution."""
    task_id: str
    tool_name: str
    parameters: Dict[str, Any]
    output: str
    success: bool
    timestamp: datetime = field(default_factory=datetime.now)
    round_number: int = 0
    error: str = ""
    facts_extracted: List[str] = field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tool_name": self.tool_name,
            "parameters": self.parameters,
            "output": self.output,
            "success": self.success,
            "timestamp": self.timestamp.isoformat(),
            "round_number": self.round_number,
            "error": self.error,
            "facts_extracted": self.facts_extracted,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds
        }


@dataclass
class RoundRecord:
    """Record of a single reasoning round."""
    round_number: int
    tasks: List[Task] = field(default_factory=list)
    results: List[TaskResult] = field(default_factory=list)
    reasoning: str = ""
    decision: str = ""
    confidence_score: float = 0.0
    new_facts_count: int = 0
    is_sufficient: bool = False
    ai_responses: Dict[str, Any] = field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_number": self.round_number,
            "tasks": [t.to_dict() for t in self.tasks],
            "results": [r.to_dict() for r in self.results],
            "reasoning": self.reasoning,
            "decision": self.decision,
            "confidence_score": self.confidence_score,
            "new_facts_count": self.new_facts_count,
            "is_sufficient": self.is_sufficient,
            "ai_responses": self.ai_responses,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds
        }


@dataclass
class SessionState:
    """Complete state of a reasoning session."""
    session_id: str
    alert_info: Dict[str, Any]
    created_at: datetime = field(default_factory=datetime.now)
    current_round: int = 0
    max_rounds: int = 5
    status: SessionStatus = SessionStatus.INIT
    plan: List[Task] = field(default_factory=list)
    completed_tasks: List[TaskResult] = field(default_factory=list)
    round_history: List[RoundRecord] = field(default_factory=list)
    final_conclusion: Optional[str] = None
    termination_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "alert_info": self.alert_info,
            "created_at": self.created_at.isoformat(),
            "current_round": self.current_round,
            "max_rounds": self.max_rounds,
            "status": self.status.value,
            "plan": [t.to_dict() for t in self.plan],
            "completed_tasks": [r.to_dict() for r in self.completed_tasks],
            "round_history": [r.to_dict() for r in self.round_history],
            "final_conclusion": self.final_conclusion,
            "termination_reason": self.termination_reason
        }