"""Context types for accumulating reasoning state."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional


@dataclass
class Fact:
    """A piece of information gathered from tool execution."""
    content: str
    source: str
    timestamp: datetime = field(default_factory=datetime.now)
    relevance_score: float = 1.0
    round_number: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "relevance_score": self.relevance_score,
            "round_number": self.round_number
        }


@dataclass
class Hypothesis:
    """A hypothesis about the root cause."""
    description: str
    supporting_facts: List[str] = field(default_factory=list)
    contradicting_facts: List[str] = field(default_factory=list)
    confidence: float = 0.0
    round_number: int = 0
    is_final: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "supporting_facts": self.supporting_facts,
            "contradicting_facts": self.contradicting_facts,
            "confidence": self.confidence,
            "round_number": self.round_number,
            "is_final": self.is_final
        }


@dataclass
class Contradiction:
    """Detected contradiction between facts or hypotheses."""
    description: str
    fact1: str
    fact2: str
    round_number: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "fact1": self.fact1,
            "fact2": self.fact2,
            "round_number": self.round_number
        }


@dataclass
class Observation:
    """Observation from a single reasoning round."""
    round_number: int
    results_summary: str = ""
    new_facts: List[Fact] = field(default_factory=list)
    analysis: str = ""
    confidence_score: float = 0.0
    is_sufficient: bool = False
    hypothesis_updated: bool = False
    raw_response: str = ""

    @property
    def new_facts_count(self) -> int:
        return len(self.new_facts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_number": self.round_number,
            "results_summary": self.results_summary,
            "new_facts": [f.to_dict() for f in self.new_facts],
            "analysis": self.analysis,
            "confidence_score": self.confidence_score,
            "is_sufficient": self.is_sufficient,
            "hypothesis_updated": self.hypothesis_updated,
            "new_facts_count": self.new_facts_count,
            "raw_response": self.raw_response
        }


@dataclass
class ReasoningContext:
    """Complete context for multi-round reasoning."""
    alert_summary: str = ""
    gathered_facts: List[Fact] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    contradictions: List[Contradiction] = field(default_factory=list)
    observation_history: List[Observation] = field(default_factory=list)
    current_confidence: float = 0.0
    total_rounds: int = 0

    @property
    def current_hypothesis(self) -> Optional[Hypothesis]:
        if self.hypotheses:
            return self.hypotheses[-1]
        return None

    @property
    def facts_count(self) -> int:
        return len(self.gathered_facts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_summary": self.alert_summary,
            "gathered_facts": [f.to_dict() for f in self.gathered_facts],
            "hypotheses": [h.to_dict() for h in self.hypotheses],
            "contradictions": [c.to_dict() for c in self.contradictions],
            "observation_history": [o.to_dict() for o in self.observation_history],
            "current_confidence": self.current_confidence,
            "total_rounds": self.total_rounds,
            "facts_count": self.facts_count
        }