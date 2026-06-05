"""AI响应解析模块"""

import json
import re
from typing import List, Dict


class ParseError(Exception):
    """解析异常"""
    pass


def validate_commands_format(commands: List[Dict]) -> bool:
    """验证命令列表格式"""

    if not isinstance(commands, list):
        return False

    if len(commands) > 3:
        return False

    for cmd in commands:
        if not isinstance(cmd, dict):
            return False
        if "command" not in cmd:
            return False
        if not isinstance(cmd["command"], str):
            return False
        if "params" not in cmd:
            return False
        if not isinstance(cmd["params"], dict):
            return False

    return True


def parse_ai_commands(ai_response: str) -> List[Dict]:
    """从AI响应中解析命令列表"""

    # 1. 尝试直接解析JSON
    try:
        commands = json.loads(ai_response.strip())
        if validate_commands_format(commands):
            return commands
    except json.JSONDecodeError:
        pass

    # 2. 从文本中提取JSON数组
    json_pattern = r'\[\s*\{.*?\}\s*\]'
    matches = re.findall(json_pattern, ai_response, re.DOTALL)

    for match in matches:
        try:
            commands = json.loads(match)
            if validate_commands_format(commands):
                return commands
        except json.JSONDecodeError:
            continue

    # 3. 匹配多个独立JSON对象
    single_pattern = r'\{\s*"command"\s*:\s*"[^"]+"\s*,\s*"params"\s*:\s*\{[^}]*\}\s*\}'
    matches = re.findall(single_pattern, ai_response)

    commands = []
    for match in matches:
        try:
            cmd = json.loads(match)
            if "command" in cmd and "params" in cmd:
                commands.append(cmd)
        except json.JSONDecodeError:
            continue

    if commands and validate_commands_format(commands):
        return commands

    raise ParseError(f"Failed to parse commands from AI response: {ai_response[:200]}")