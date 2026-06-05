"""参数验证模块测试"""

import pytest
from src.executor.validator import ParamValidator, SecurityError


def test_validate_alphanumeric():
    validator = ParamValidator()
    assert validator.validate_value("nginx", "alphanumeric") == True
    assert validator.validate_value("my-service", "alphanumeric") == True
    assert validator.validate_value("nginx; rm -rf", "alphanumeric") == False


def test_validate_integer():
    validator = ParamValidator()
    assert validator.validate_value(80, "integer", {"min": 1, "max": 65535}) == True
    assert validator.validate_value(0, "integer", {"min": 1, "max": 65535}) == False
    assert validator.validate_value(70000, "integer", {"min": 1, "max": 65535}) == False


def test_validate_hostname():
    validator = ParamValidator()
    assert validator.validate_value("example.com", "hostname") == True
    assert validator.validate_value("192.168.1.1", "hostname_or_ip") == True
    assert validator.validate_value("host|cat /etc/passwd", "hostname") == False


def test_forbidden_chars():
    validator = ParamValidator()
    assert validator.contains_forbidden_chars("nginx") == False
    assert validator.contains_forbidden_chars("nginx;ls") == True
    assert validator.contains_forbidden_chars("nginx|cat") == True
    assert validator.contains_forbidden_chars("nginx$VAR") == True


def test_validate_params():
    validator = ParamValidator()
    param_rules = {
        "process_name": {"type": "alphanumeric", "pattern": "^[\w\-]+$"}
    }
    params = {"process_name": "nginx"}
    assert validator.validate_params(params, param_rules) == True

    # 无效参数
    params_invalid = {"process_name": "nginx;ls"}
    assert validator.validate_params(params_invalid, param_rules) == False


def test_validate_params_missing_rule():
    validator = ParamValidator()
    param_rules = {
        "process_name": {"type": "alphanumeric"}
    }
    params = {"unknown_param": "value"}
    assert validator.validate_params(params, param_rules) == False