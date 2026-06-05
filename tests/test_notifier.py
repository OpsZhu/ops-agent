"""通知发送模块测试"""

import pytest
from unittest.mock import Mock, patch
from src.notifier.sender import NotificationSender


def test_format_message():
    sender = NotificationSender({})
    alert_info = {"alert_name": "HighCPU", "severity": "critical", "instance": "server-01"}
    results = [{"command": "check_cpu", "success": True, "output": "CPU: 90%"}]

    message = sender.format_message(alert_info, results)
    assert "HighCPU" in message
    assert "server-01" in message
    assert "check_cpu" in message


def test_format_message_with_empty_output():
    sender = NotificationSender({})
    alert_info = {"alert_name": "TestAlert"}
    results = [{"command": "check_test", "success": False, "output": ""}]

    message = sender.format_message(alert_info, results)
    assert "FAIL" in message


def test_send_to_alert_api_success():
    config = {
        "alert_api_url": "http://test.com/api",
        "alert_api_token": "test_token"
    }
    sender = NotificationSender(config)

    with patch('requests.post') as mock_post:
        mock_post.return_value = Mock(status_code=200)

        result = sender.send_to_alert_api({"alert_name": "test"}, "test message")
        assert result == True


def test_send_to_alert_api_failure():
    config = {
        "alert_api_url": "http://test.com/api",
        "alert_api_token": "test_token"
    }
    sender = NotificationSender(config)

    with patch('requests.post') as mock_post:
        mock_post.return_value = Mock(status_code=500)

        result = sender.send_to_alert_api({"alert_name": "test"}, "test message")
        assert result == False


def test_send_to_feishu():
    config = {"feishu_webhook_url": "http://feishu.test.com"}
    sender = NotificationSender(config)

    with patch('requests.post') as mock_post:
        mock_post.return_value = Mock(status_code=200)

        result = sender.send_to_feishu("test message")
        assert result == True


def test_send_fallback_to_feishu():
    config = {
        "alert_api_url": "http://test.com/api",
        "alert_api_token": "test_token",
        "feishu_webhook_url": "http://feishu.test.com"
    }
    sender = NotificationSender(config)

    alert_info = {"alert_name": "test"}
    results = [{"command": "check_cpu", "success": True, "output": "test"}]

    with patch('requests.post') as mock_post:
        # API失败，飞书成功
        mock_post.side_effect = [
            Mock(status_code=500),  # API失败
            Mock(status_code=200)   # 飞书成功
        ]

        success = sender.send(alert_info, results)
        assert success == True


def test_send_all_channels_fail():
    config = {
        "alert_api_url": "http://test.com/api",
        "feishu_webhook_url": "http://feishu.test.com"
    }
    sender = NotificationSender(config)

    alert_info = {"alert_name": "test"}
    results = [{"command": "check_cpu", "success": True, "output": "test"}]

    with patch('requests.post') as mock_post:
        mock_post.return_value = Mock(status_code=500)

        success = sender.send(alert_info, results)
        assert success == False