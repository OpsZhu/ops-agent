"""白名单加载模块测试"""

import pytest
from src.executor.whitelist import WhitelistLoader


def test_load_whitelist():
    loader = WhitelistLoader()
    whitelist = loader.load()
    assert "check_cpu" in whitelist


def test_get_command():
    loader = WhitelistLoader()
    cmd = loader.get_command("check_cpu")
    assert cmd["template"] == "top -b -n 1 | head -20"


def test_command_exists():
    loader = WhitelistLoader()
    assert loader.exists("check_cpu") == True
    assert loader.exists("invalid_command") == False


def test_get_command_params():
    loader = WhitelistLoader()
    cmd = loader.get_command("check_process")
    assert "params" in cmd
    assert "process_name" in cmd["params"]


def test_get_all_commands():
    loader = WhitelistLoader()
    commands = loader.get_all_commands()
    assert len(commands) > 0
    assert "check_cpu" in commands