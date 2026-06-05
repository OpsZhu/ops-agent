"""Runtime configuration for Agentic system."""

import os
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum

from src.utils.logger import get_logger


class StorageType(Enum):
    MEMORY = "memory"
    FILE = "file"


@dataclass
class AgenticConfig:
    """Configuration for Agentic reasoning."""
    enabled: bool = True
    max_rounds: int = 5
    reasoning_timeout: int = 300
    confidence_threshold: float = 0.85
    model: str = "qwen-turbo"
    api_key: str = ""
    provider: str = "qwen"
    provider_base_url: str = ""

    termination_conditions: Dict[str, bool] = field(default_factory=lambda: {
        "max_rounds_reached": True,
        "sufficient_information": True,
        "no_new_information": True,
        "confidence_threshold_met": True
    })

    session: Dict[str, Any] = field(default_factory=lambda: {
        "storage": "memory",
        "cleanup_interval": 3600
    })

    fallback: Dict[str, Any] = field(default_factory=lambda: {
        "on_error": "default_commands",
        "default_commands": ["check_cpu", "check_memory", "check_disk"]
    })

    @classmethod
    def from_settings(cls, settings: Dict[str, Any]) -> "AgenticConfig":
        """Load config from settings dict."""
        agentic_settings = settings.get("agentic", {})

        provider = os.getenv("AI_PROVIDER", "qwen")
        model = os.getenv("AI_MODEL", "qwen-turbo")

        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY", "")
        else:
            api_key = os.getenv("DASHSCOPE_API_KEY", "")

        return cls(
            enabled=agentic_settings.get("enabled", True),
            max_rounds=agentic_settings.get("max_rounds", 5),
            reasoning_timeout=agentic_settings.get("reasoning_timeout", 300),
            confidence_threshold=agentic_settings.get("confidence_threshold", 0.85),
            model=model,
            api_key=api_key,
            provider=provider,
            provider_base_url=os.getenv("AI_BASE_URL", ""),
            termination_conditions=agentic_settings.get("termination_conditions", {
                "max_rounds_reached": True,
                "sufficient_information": True,
                "no_new_information": True,
                "confidence_threshold_met": True
            }),
            session=agentic_settings.get("session", {
                "storage": "memory",
                "cleanup_interval": 3600
            }),
            fallback=agentic_settings.get("fallback", {
                "on_error": "default_commands"
            })
        )

    def should_check_condition(self, condition: str) -> bool:
        """Check if a termination condition is enabled."""
        return self.termination_conditions.get(condition, True)

    def get_fallback_commands(self) -> List[str]:
        """Get fallback command names."""
        return self.fallback.get("default_commands", ["check_cpu", "check_memory", "check_disk"])


def load_agentic_config(settings: Dict[str, Any]) -> AgenticConfig:
    """Load Agentic configuration from settings."""
    config = AgenticConfig.from_settings(settings)

    if not config.api_key:
        provider = os.getenv("AI_PROVIDER", "qwen")
        env_var = "OPENAI_API_KEY" if provider == "openai" else "DASHSCOPE_API_KEY"
        get_logger().warning(f"{env_var} not set - AI reasoning may fail")

    return config