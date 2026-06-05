"""命令执行模块"""

import subprocess
import shlex
import re
from typing import Dict, Any
from src.executor.whitelist import WhitelistLoader
from src.executor.validator import ParamValidator, SecurityError
from src.utils.logger import get_logger
from src.config.loader import ConfigLoader


class CommandRunner:
    """安全命令执行器"""

    def __init__(self):
        self.whitelist = WhitelistLoader()
        self.validator = ParamValidator()
        self.logger = get_logger()
        self.config_loader = ConfigLoader()
        settings = self.config_loader.load_settings()
        self.timeout = settings.get("executor", {}).get("timeout", 30)
        self.max_output = settings.get("executor", {}).get("max_output_length", 1000)

    def execute(self, command_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """执行白名单命令"""

        # 检查命令是否在白名单
        if not self.whitelist.exists(command_name):
            self.logger.warning(f"Command not in whitelist: {command_name}")
            return {
                "command": command_name,
                "success": False,
                "output": "",
                "error": "Command not in whitelist"
            }

        # 获取命令配置
        cmd_config = self.whitelist.get_command(command_name)
        template = cmd_config["template"]
        param_rules = cmd_config.get("params", {})

        # 验证参数
        if param_rules and not self.validator.validate_params(params, param_rules):
            self.logger.warning(f"Invalid params for command: {command_name}")
            return {
                "command": command_name,
                "success": False,
                "output": "",
                "error": "Invalid parameters"
            }

        # 安全替换
        try:
            final_command = self.safe_replace(template, params, param_rules)
        except SecurityError as e:
            return {
                "command": command_name,
                "success": False,
                "output": "",
                "error": str(e)
            }

        # 执行命令
        self.logger.info(f"Executing: {final_command}")

        try:
            result = subprocess.run(
                final_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.timeout
            )

            output = result.stdout + result.stderr

            return {
                "command": command_name,
                "success": result.returncode == 0,
                "output": output[:self.max_output],
                "error": ""
            }

        except subprocess.TimeoutExpired:
            self.logger.error(f"Command timeout: {command_name}")
            return {
                "command": command_name,
                "success": False,
                "output": "",
                "error": "Command timeout"
            }
        except Exception as e:
            self.logger.error(f"Command execution error: {e}")
            return {
                "command": command_name,
                "success": False,
                "output": "",
                "error": str(e)
            }

    def safe_replace(self, template: str, params: Dict[str, Any], param_rules: Dict[str, Any]) -> str:
        """安全替换模板参数"""

        # 验证所有参数
        for param_name, value in params.items():
            if param_name in param_rules:
                rule = param_rules[param_name]
                if not self.validator.validate_value(value, rule.get("type", "alphanumeric"), rule):
                    raise SecurityError(f"Invalid param: {param_name}")

        # 安全替换
        command = template
        for param_name, value in params.items():
            # 使用正则精确匹配 {param_name}
            command = re.sub(
                r'\{' + re.escape(param_name) + r'\}',
                shlex.quote(str(value)),
                command
            )

        return command