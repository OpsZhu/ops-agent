"""配置加载模块测试"""

import pytest
import os
from src.config.loader import ConfigLoader


def test_load_settings():
    loader = ConfigLoader()
    settings = loader.load_settings()
    assert "webhook" in settings
    assert settings["webhook"]["port"] == 9120


def test_load_commands():
    loader = ConfigLoader()
    commands = loader.load_commands()
    assert "check_cpu" in commands
    assert commands["check_cpu"]["template"] == "top -b -n 1 | head -20"


def test_resolve_env_var():
    os.environ["TEST_VAR"] = "test_value"
    loader = ConfigLoader()
    value = loader._resolve_env_var("${TEST_VAR}")
    assert value == "test_value"
    del os.environ["TEST_VAR"]