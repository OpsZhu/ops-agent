"""Unified AI provider abstraction - supports DashScope (Qwen) and OpenAI-compatible APIs."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from src.utils.logger import get_logger


class AIProvider(ABC):
    """Abstract base for AI model providers."""

    @abstractmethod
    def call(self, messages: List[Dict[str, str]], model: str, **kwargs) -> str:
        """Call the AI model and return response text."""
        pass


class DashScopeProvider(AIProvider):
    """DashScope provider for Qwen models."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.logger = get_logger()

    def call(self, messages: List[Dict[str, str]], model: str, **kwargs) -> str:
        import dashscope
        from dashscope import Generation

        if not self.api_key:
            raise Exception("DASHSCOPE_API_KEY not configured")

        dashscope.api_key = self.api_key

        response = Generation.call(
            model=model,
            messages=messages,
            result_format='message'
        )

        if response.status_code == 200:
            return response.output.choices[0].message.content
        else:
            raise Exception(f"DashScope API error: {response.code} - {response.message}")


class OpenAIProvider(AIProvider):
    """OpenAI-compatible provider (DeepSeek, OpenAI, vLLM, etc.)."""

    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com"):
        self.api_key = api_key
        self.base_url = base_url
        self.logger = get_logger()

    def call(self, messages: List[Dict[str, str]], model: str, **kwargs) -> str:
        from openai import OpenAI

        if not self.api_key:
            raise Exception("OPENAI_API_KEY not configured")

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            **kwargs
        )

        return response.choices[0].message.content


def create_provider(provider_name: str, api_key: str, **kwargs) -> AIProvider:
    """Factory function to create the appropriate AI provider."""
    logger = get_logger()

    if provider_name == "openai":
        base_url = kwargs.get("base_url", "https://api.deepseek.com")
        logger.info(f"Using OpenAI-compatible provider (base_url={base_url})")
        return OpenAIProvider(api_key=api_key, base_url=base_url)
    else:
        logger.info("Using DashScope provider")
        return DashScopeProvider(api_key=api_key)
