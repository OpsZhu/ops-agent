"""告警解析模块测试"""

import pytest
from src.parser.alert_parser import parse_alert, identify_alert_source, AlertSource


def test_identify_prometheus_source():
    alert_data = {"alerts": [{"labels": {"alertname": "HighCPU"}}]}
    source = identify_alert_source(alert_data)
    assert source == AlertSource.PROMETHEUS


def test_identify_zabbix_source():
    alert_data = {"subject": "High Memory", "host": "server-01", "message": "Memory high"}
    source = identify_alert_source(alert_data)
    assert source == AlertSource.ZABBIX


def test_identify_generic_source():
    alert_data = {"alert_name": "ServiceDown"}
    source = identify_alert_source(alert_data)
    assert source == AlertSource.GENERIC


def test_parse_prometheus_alert():
    alert_data = {
        "alerts": [{
            "labels": {"alertname": "HighCPU", "severity": "critical", "instance": "server-01"},
            "annotations": {"summary": "CPU usage over 90%"}
        }]
    }

    result = parse_alert(alert_data)
    assert result["alert_name"] == "HighCPU"
    assert result["severity"] == "critical"
    assert result["instance"] == "server-01"
    assert result["source"] == AlertSource.PROMETHEUS


def test_parse_zabbix_alert():
    alert_data = {
        "subject": "High Memory Usage",
        "message": "Memory usage is 95%",
        "host": "server-02",
        "priority": "high"
    }

    result = parse_alert(alert_data)
    assert result["alert_name"] == "High Memory Usage"
    assert result["instance"] == "server-02"
    assert result["source"] == AlertSource.ZABBIX


def test_parse_generic_alert():
    alert_data = {
        "alert_name": "ServiceDown",
        "severity": "warning",
        "message": "nginx service stopped",
        "host": "server-03"
    }

    result = parse_alert(alert_data)
    assert result["alert_name"] == "ServiceDown"
    assert result["source"] == AlertSource.GENERIC


def test_parse_alert_with_timestamp():
    alert_data = {"alert_name": "TestAlert"}
    result = parse_alert(alert_data)
    assert "timestamp" in result