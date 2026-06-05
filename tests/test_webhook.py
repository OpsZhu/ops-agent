"""Webhook接收模块测试"""

import pytest
from src.webhook.receiver import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    return app.test_client()


def test_health_check(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json["status"] == "healthy"


def test_webhook_no_data(client):
    response = client.post('/webhook/alert', data=None, content_type='application/json')
    # Flask返回415或400取决于请求格式
    assert response.status_code in [400, 415]


def test_webhook_empty_json(client):
    response = client.post('/webhook/alert', json={})
    # 空JSON对象被视为无效数据（缺少告警信息）
    assert response.status_code == 400


def test_webhook_valid_alert(client):
    alert_data = {"alert_name": "HighCPU", "severity": "critical"}
    response = client.post('/webhook/alert', json=alert_data)
    assert response.status_code == 200
    assert response.json["status"] == "accepted"
    assert "task_id" in response.json


def test_list_commands(client):
    response = client.get('/commands')
    assert response.status_code == 200
    assert "commands" in response.json
    assert len(response.json["commands"]) > 0