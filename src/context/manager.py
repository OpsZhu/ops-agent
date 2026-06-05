"""Context Manager for accumulating reasoning state across rounds."""

from typing import Dict, Any, List, Optional
from datetime import datetime

from src.context.types import (
    Fact,
    Hypothesis,
    Contradiction,
    Observation,
    ReasoningContext
)
from src.session.state import TaskResult
from src.utils.logger import get_logger


class ContextManager:
    """Manages accumulated context across reasoning rounds."""

    def __init__(self, session_id: str, alert_info: Dict[str, Any]):
        self.session_id = session_id
        self.logger = get_logger()
        self.context = ReasoningContext(
            alert_summary=self._build_alert_summary(alert_info)
        )

    def _build_alert_summary(self, alert_info: Dict[str, Any]) -> str:
        """Build a summary string from alert info."""
        return (
            f"{alert_info.get('alert_name', 'unknown')} "
            f"(severity={alert_info.get('severity', 'unknown')}, "
            f"host={alert_info.get('instance', 'unknown')})"
        )

    def add_observation(self, observation: Observation) -> None:
        """Add a new observation and update context."""
        self.context.observation_history.append(observation)
        self.context.total_rounds = observation.round_number

        # Add new facts to gathered facts
        for fact in observation.new_facts:
            self.context.gathered_facts.append(fact)

        # Update confidence
        self.context.current_confidence = observation.confidence_score

        self.logger.info(
            f"[Session {self.session_id}] Added observation round {observation.round_number}: "
            f"{observation.new_facts_count} new facts, confidence={observation.confidence_score}"
        )

    def add_facts_from_results(
        self,
        results: List[TaskResult],
        facts_list: List[str],
        round_number: int
    ) -> None:
        """Add facts extracted from task results."""
        for fact_content in facts_list:
            fact = Fact(
                content=fact_content,
                source="ai_extraction",
                timestamp=datetime.now(),
                round_number=round_number
            )
            self.context.gathered_facts.append(fact)

        self.logger.info(
            f"[Session {self.session_id}] Added {len(facts_list)} facts from round {round_number}"
        )

    def set_hypothesis(
        self,
        description: str,
        supporting_facts: List[str],
        confidence: float,
        round_number: int
    ) -> None:
        """Set or update the current hypothesis."""
        hypothesis = Hypothesis(
            description=description,
            supporting_facts=supporting_facts,
            confidence=confidence,
            round_number=round_number
        )

        self.context.hypotheses.append(hypothesis)
        self.context.current_confidence = confidence

        self.logger.info(
            f"[Session {self.session_id}] Hypothesis updated: {description[:50]}... "
            f"(confidence={confidence})"
        )

    def add_contradiction(
        self,
        description: str,
        fact1: str,
        fact2: str,
        round_number: int
    ) -> None:
        """Add a detected contradiction."""
        contradiction = Contradiction(
            description=description,
            fact1=fact1,
            fact2=fact2,
            round_number=round_number
        )
        self.context.contradictions.append(contradiction)

        self.logger.warning(
            f"[Session {self.session_id}] Contradiction detected: {description}"
        )

    def get_context_summary(self) -> str:
        """Generate human-readable context summary for AI prompt."""
        facts_lines = []
        for f in self.context.gathered_facts[-10:]:
            facts_lines.append(f"  - {f.content} (来源: {f.source})")

        hypothesis_str = ""
        if self.context.current_hypothesis:
            hypothesis_str = self.context.current_hypothesis.description

        contradictions_str = ""
        if self.context.contradictions:
            contradictions_str = f"\n发现的矛盾: {len(self.context.contradictions)}个"

        return f"""
已收集事实: {self.context.facts_count}条
{chr(10).join(facts_lines) if facts_lines else '  暂无'}

当前假设: {hypothesis_str or '暂无'}
置信度: {self.context.current_confidence:.2f}{contradictions_str}
"""

    def get_facts_list(self) -> List[str]:
        """Get list of all fact contents."""
        return [f.content for f in self.context.gathered_facts]

    def get_previous_observations(self) -> str:
        """Format previous observations for prompt."""
        if not self.context.observation_history:
            return "暂无历史观察"

        lines = []
        for obs in self.context.observation_history[-3:]:
            lines.append(f"轮次 {obs.round_number}:")
            lines.append(f"  分析: {obs.analysis[:100]}...")
            lines.append(f"  新事实数: {obs.new_facts_count}")
            lines.append(f"  置信度: {obs.confidence_score:.2f}")

        return chr(10).join(lines)

    def build_prompt_context(self) -> Dict[str, Any]:
        """Build context dictionary for prompt formatting."""
        return {
            "context_summary": self.get_context_summary(),
            "facts_count": self.context.facts_count,
            "facts_list": self.get_facts_list(),
            "current_hypothesis": (
                self.context.current_hypothesis.description
                if self.context.current_hypothesis else ""
            ),
            "confidence_score": self.context.current_confidence,
            "previous_observations": self.get_previous_observations(),
            "has_contradictions": len(self.context.contradictions) > 0
        }

    def get_context(self) -> ReasoningContext:
        """Get the full reasoning context."""
        return self.context