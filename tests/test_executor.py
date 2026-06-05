"""命令执行模块测试"""

import pytest
from src.executor.runner import CommandRunner
from src.executor.validator import SecurityError


def test_execute_simple_command():
    runner = CommandRunner()
    result = runner.execute("check_memory", {})
    # 注意：Windows上 free 命令不存在，命令可能失败
    # 但我们验证返回结构正确
    assert "command" in result
    assert "success" in result
    assert "output" in result


def test_execute_command_with_params():
    runner = CommandRunner()
    result = runner.execute("check_process", {"process_name": "python"})
    # 注意：在测试环境中，grep python 可能会匹配到测试进程本身
    assert "command" in result


def test_execute_invalid_command():
    runner = CommandRunner()
    result = runner.execute("invalid_command", {})
    assert result["success"] == False
    assert result["error"] == "Command not in whitelist"


def test_safe_replace():
    runner = CommandRunner()
    template = "ps aux | grep {process_name}"
    params = {"process_name": "nginx"}
    param_rules = {"process_name": {"type": "alphanumeric"}}
    command = runner.safe_replace(template, params, param_rules)
    # shlex.quote会添加引号
    assert "nginx" in command


def test_safe_replace_forbidden():
    runner = CommandRunner()
    template = "ps aux | grep {process_name}"
    params = {"process_name": "nginx;ls"}
    param_rules = {"process_name": {"type": "alphanumeric"}}
    with pytest.raises(SecurityError):
        runner.safe_replace(template, params, param_rules)


def test_execute_invalid_params():
    runner = CommandRunner()
    result = runner.execute("check_process", {"process_name": "nginx;rm -rf"})
    assert result["success"] == False