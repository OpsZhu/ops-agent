"""Tool abstraction and registry for Agentic system."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from datetime import datetime


@dataclass
class ToolResult:
    """Result of tool execution."""
    success: bool
    output: str
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class ToolMetadata:
    """Metadata describing a tool."""
    name: str
    description: str
    parameters_schema: Dict[str, Any]
    category: str = "diagnostic"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters_schema": self.parameters_schema,
            "category": self.category
        }


class Tool(ABC):
    """Abstract base class for all tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool identifier."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description for AI planning."""
        pass

    @property
    @abstractmethod
    def parameters_schema(self) -> Dict[str, Any]:
        """JSON-like schema describing parameters."""
        pass

    @abstractmethod
    def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute the tool with given parameters."""
        pass

    def get_metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name=self.name,
            description=self.description,
            parameters_schema=self.parameters_schema
        )


class ToolRegistry:
    """Registry managing all available tools."""

    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a new tool."""
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Remove a tool from registry."""
        if name in self._tools:
            del self._tools[name]

    def get_tool(self, name: str) -> Optional[Tool]:
        """Get tool by name."""
        return self._tools.get(name)

    def exists(self, name: str) -> bool:
        """Check if tool exists."""
        return name in self._tools

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def list_metadata(self) -> List[ToolMetadata]:
        """Get metadata for all tools."""
        return [tool.get_metadata() for tool in self._tools.values()]

    def execute_tool(self, name: str, params: Dict[str, Any]) -> ToolResult:
        """Execute a tool by name with validation."""
        tool = self.get_tool(name)
        if not tool:
            return ToolResult(
                success=False,
                output="",
                error=f"Tool '{name}' not found in registry"
            )

        return tool.execute(params)

    def get_tools_description(self) -> str:
        """Get formatted description for AI prompt."""
        lines = ["Available tools:"]
        for name, tool in self._tools.items():
            params_desc = ""
            if tool.parameters_schema:
                params_desc = " | Parameters: " + ", ".join(
                    f"{k}: {v.get('type', 'any')}"
                    for k, v in tool.parameters_schema.items()
                )
            lines.append(f"  - {name}: {tool.description}{params_desc}")
        return "\n".join(lines)

    def get_tools_json_schema(self) -> List[Dict[str, Any]]:
        """Get JSON schema for all tools (for AI function calling)."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters_schema
            }
            for tool in self._tools.values()
        ]