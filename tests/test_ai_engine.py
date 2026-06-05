"""AI决策引擎模块测试"""

import pytest
from unittest.mock import Mock, patch
from src.ai.engine import AIDecisionEngine, DEFAULT_DIAGNOSIS_COMMANDS


def test_build_prompt():
    engine = AIDecisionEngine()
    alert_info = {"alert_name": "HighCPU", "severity": "critical"}
    prompt = engine.build_prompt(alert_info)
    assert "HighCPU" in prompt
    assert "check_cpu" in prompt


def test_get_diagnosis_commands_success():
    engine = AIDecisionEngine()

    with patch('src.ai.engine.call_qwen_api') as mock_api:
        mock_api.return_value = '[{"command": "check_cpu", "params": {}}, {"command": "check_memory", "params": {}}]'

        alert_info = {"alert_name": "HighCPU"}
        commands = engine.get_diagnosis_commands(alert_info)

        assert len(commands) == 2
        assert commands[0]["command"] == "check_cpu"


def test_get_diagnosis_commands_fallback():
    engine = AIDecisionEngine()

    with patch('src.ai.engine.call_qwen_api') as mock_api:
        mock_api.side_effect = Exception("API error")

        alert_info = {"alert_name": "HighCPU"}
        commands = engine.get_diagnosis_commands(alert_info)

        # 应返回默认命令
        assert len(commands) == 3
        assert commands[0]["command"] == "check_cpu"


def test_get_diagnosis_commands_invalid_command():
    engine = AIDecisionEngine()

    with patch('src.ai.engine.call_qwen_api') as mock_api:
        # 返回不在白名单中的命令
        mock_api.return_value = '[{"command": "rm_rf", "params": {}}, {"command": "check_cpu", "params": {}}]'

        alert_info = {"alert_name": "HighCPU"}
        commands = engine.get_diagnosis_commands(alert_info)

        # 只保留白名单中的命令
        assert len(commands) == 1
        assert commands[0]["command"] == "check_cpu"


def test_default_commands():
    assert len(DEFAULT_DIAGNOSIS_COMMANDS) == 3
    assert DEFAULT_DIAGNOSIS_COMMANDS[0]["command"] == "check_cpu"