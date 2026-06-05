"""Context module for Agentic reasoning."""

from src.context.types import (
    Fact,
    Hypothesis,
    Contradiction,
    Observation,
    ReasoningContext
)
from src.context.manager import ContextManager

__all__ = [
    "Fact",
    "Hypothesis",
    "Contradiction",
    "Observation",
    "ReasoningContext",
    "ContextManager"
]