"""CommandTool - wraps existing CommandRunner as Tool interface."""

from typing import Dict, Any, TYPE_CHECKING

from src.tools.registry import Tool, ToolResult
from src.executor.runner import CommandRunner
from src.executor.whitelist import WhitelistLoader
from src.utils.logger import get_logger

if TYPE_CHECKING:
    from src.tools.registry import ToolRegistry


class CommandTool(Tool):
    """Wraps existing CommandRunner as a standardized Tool."""

    def __init__(self, command_name: str, command_config: Dict[str, Any], runner: CommandRunner):
        self._name = command_name
        self._config = command_config
        self._runner = runner
        self._logger = get_logger()

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._config.get("description", f"Execute {self._name} command")

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        params = self._config.get("params", {})
        schema = {}
        for param_name, param_config in params.items():
            schema[param_name] = {
                "type": param_config.get("type", "string"),
                "description": f"Parameter for {self._name}",
                "required": True
            }
            if "pattern" in param_config:
                schema[param_name]["pattern"] = param_config["pattern"]
        return schema

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute command using existing CommandRunner with all security layers."""
        self._logger.info(f"[Tool {self._name}] Executing with params: {params}")

        result = self._runner.execute(self._name, params)

        return ToolResult(
            success=result.get("success", False),
            output=result.get("output", ""),
            error=result.get("error"),
            metadata={"command": self._name, "raw_result": result}
        )


def register_command_tools(registry, runner: CommandRunner = None) -> None:
    """Register all whitelisted commands as tools."""
    from src.tools.registry import ToolRegistry

    if runner is None:
        runner = CommandRunner()

    whitelist = WhitelistLoader()
    commands = whitelist.load()

    for command_name, command_config in commands.items():
        tool = CommandTool(command_name, command_config, runner)
        registry.register(tool)
        get_logger().debug(f"Registered tool: {command_name}")