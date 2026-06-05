"""AI决策引擎模块"""

from typing import List, Dict
from src.ai.provider import AIProvider
from src.ai.prompts import SYSTEM_PROMPT, build_user_prompt
from src.ai.parser import parse_ai_commands, ParseError
from src.executor.whitelist import WhitelistLoader
from src.executor.validator import ParamValidator
from src.utils.logger import get_logger

# 默认诊断命令（AI调用失败时使用）
DEFAULT_DIAGNOSIS_COMMANDS = [
    {"command": "check_cpu", "params": {}},
    {"command": "check_memory", "params": {}},
    {"command": "check_disk", "params": {}}
]


class AIDecisionEngine:
    """AI决策引擎"""

    def __init__(self, provider: AIProvider = None, model: str = "qwen-turbo"):
        self.provider = provider
        self.model = model
        self.whitelist = WhitelistLoader()
        self.validator = ParamValidator()
        self.logger = get_logger()

        if not self.provider:
            self.logger.warning("AI provider not configured - AI decision will use default commands")

    def build_prompt(self, alert_info: Dict) -> str:
        """构建完整Prompt"""
        available_commands = self.whitelist.get_all_commands()
        return build_user_prompt(alert_info, available_commands)

    def get_diagnosis_commands(self, alert_info: Dict) -> List[Dict]:
        """获取诊断命令列表"""

        try:
            user_prompt = self.build_prompt(alert_info)

            if not self.provider:
                raise Exception("AI provider not configured")

            self.logger.info(f"Calling AI with model: {self.model}")
            ai_response = self.provider.call(
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                model=self.model
            )

            commands = parse_ai_commands(ai_response)

            validated_commands = self._validate_commands(commands)

            if validated_commands:
                self.logger.info(f"AI decision returned {len(validated_commands)} commands")
                return validated_commands
            else:
                self.logger.warning("AI returned no valid commands, using defaults")
                return DEFAULT_DIAGNOSIS_COMMANDS

        except Exception as e:
            self.logger.warning(f"AI decision failed: {e}, using default commands")
            return DEFAULT_DIAGNOSIS_COMMANDS

    def _validate_commands(self, commands: List[Dict]) -> List[Dict]:
        """验证命令是否在白名单"""

        validated = []
        for cmd in commands:
            command_name = cmd["command"]

            if not self.whitelist.exists(command_name):
                self.logger.warning(f"Command not in whitelist: {command_name}")
                continue

            # 验证参数
            cmd_config = self.whitelist.get_command(command_name)
            param_rules = cmd_config.get("params", {})

            if self.validator.validate_params(cmd["params"], param_rules):
                validated.append(cmd)
            else:
                self.logger.warning(f"Invalid params for: {command_name}")

        return validated