"""AI响应解析模块测试"""

import pytest
from src.ai.parser import parse_ai_commands, ParseError, validate_commands_format


def test_parse_pure_json():
    response = '[{"command": "check_cpu", "params": {}}, {"command": "check_memory", "params": {}}]'
    commands = parse_ai_commands(response)
    assert len(commands) == 2
    assert commands[0]["command"] == "check_cpu"


def test_parse_json_in_text():
    response = '''
    根据告警，建议执行以下命令：
    [{"command": "check_cpu", "params": {}}, {"command": "check_disk", "params": {}}]
    '''
    commands = parse_ai_commands(response)
    assert len(commands) == 2


def test_parse_multiple_json_objects():
    response = '''
    先检查CPU：{"command": "check_cpu", "params": {}}
    再检查内存：{"command": "check_memory", "params": {}}
    '''
    commands = parse_ai_commands(response)
    assert len(commands) == 2


def test_parse_invalid_response():
    response = "请检查服务器状态"
    with pytest.raises(ParseError):
        parse_ai_commands(response)


def test_validate_commands_format_valid():
    valid = [{"command": "check_cpu", "params": {}}]
    assert validate_commands_format(valid) == True


def test_validate_commands_format_invalid():
    # 缺少command字段
    invalid = [{"name": "check_cpu"}]
    assert validate_commands_format(invalid) == False

    # 超过3个命令
    too_many = [
        {"command": "check_cpu", "params": {}},
        {"command": "check_memory", "params": {}},
        {"command": "check_disk", "params": {}},
        {"command": "check_network", "params": {}}
    ]
    assert validate_commands_format(too_many) == False

    # params不是dict
    invalid_params = [{"command": "check_cpu", "params": "invalid"}]
    assert validate_commands_format(invalid_params) == False