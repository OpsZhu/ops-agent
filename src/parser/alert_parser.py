"""告警解析模块"""

from typing import Dict, Optional
from datetime import datetime
import json
import re

from src.ai.provider import AIProvider
from src.utils.logger import get_logger


class AlertSource:
    """告警来源类型"""
    PROMETHEUS = "prometheus"
    ZABBIX = "zabbix"
    GENERIC = "generic"


_logger = get_logger()

_provider: Optional[AIProvider] = None
_model: str = "qwen-turbo"


def set_provider(provider: AIProvider, model: str = "qwen-turbo"):
    """设置 AI Provider"""
    global _provider, _model
    _provider = provider
    _model = model


def set_api_key(key: str):
    """兼容旧接口 - 已废弃，请使用 set_provider"""
    pass


def identify_alert_source(alert_data: Dict) -> str:
    """识别告警来源"""

    if "alerts" in alert_data:
        return AlertSource.PROMETHEUS
    elif "subject" in alert_data:
        return AlertSource.ZABBIX
    else:
        return AlertSource.GENERIC


def extract_instance(alert_data: Dict, labels: Dict = None) -> str:
    """提取实例/主机信息，支持多种字段名（包括中英文）"""
    candidates = []

    # 从labels中提取 (Prometheus格式)
    if labels:
        candidates.extend([
            labels.get("instance"),
            labels.get("host"),
            labels.get("hostname"),
            labels.get("ip"),
            labels.get("node"),
            labels.get("server"),
            labels.get("主机"),
            labels.get("实例")
        ])

    # 从alert_data顶层提取 (支持中英文字段名)
    candidates.extend([
        alert_data.get("instance"),
        alert_data.get("host"),
        alert_data.get("hostname"),
        alert_data.get("ip"),
        alert_data.get("server"),
        alert_data.get("node"),
        alert_data.get("target"),
        alert_data.get("device_ip"),
        alert_data.get("server_ip"),
        alert_data.get("主机"),
        alert_data.get("实例"),
        alert_data.get("host_name"),
        alert_data.get("server_name")
    ])

    # 返回第一个非空值
    for c in candidates:
        if c and isinstance(c, str) and c.strip():
            return c.strip()

    # 所有字段都没匹配到，调用 AI 判断
    return _ai_extract_instance(alert_data)


def _ai_extract_instance(alert_data: Dict) -> str:
    """调用 AI 从告警信息中提取主机名"""
    global _provider, _model

    if not _provider:
        _logger.warning("No AI provider set for instance extraction, returning Unknown")
        return "Unknown"

    try:
        prompt = f"""请从以下告警信息中提取告警主机名称或IP地址。

告警信息:
{json.dumps(alert_data, ensure_ascii=False, indent=2)}

要求:
1. 找出告警涉及的主机名、服务器名、实例名或IP地址
2. 只返回主机名/IP，不要返回其他内容
3. 如果无法确定，返回 "Unknown"
4. 返回格式为纯文本，不要JSON格式

主机名/IP:"""

        result = _provider.call(
            messages=[{"role": "user", "content": prompt}],
            model=_model
        )

        result = result.strip()
        result = re.sub(r'^[\*\`\-\s]+', '', result)
        result = re.sub(r'[\*\`\-\s]+$', '', result)
        _logger.info(f"AI extracted instance: {result}")
        return result if result else "Unknown"

    except Exception as e:
        _logger.error(f"AI instance extraction error: {e}")
        return "Unknown"


def parse_alert(alert_data: Dict) -> Dict:
    """统一解析告警格式"""

    source = identify_alert_source(alert_data)

    if source == AlertSource.PROMETHEUS:
        alerts = alert_data.get("alerts", [{}])
        first_alert = alerts[0] if alerts else {}
        labels = first_alert.get("labels", {})
        annotations = first_alert.get("annotations", {})

        return {
            "source": source,
            "alert_name": labels.get("alertname", "Unknown"),
            "severity": labels.get("severity", "warning"),
            "instance": extract_instance(alert_data, labels),
            "summary": annotations.get("summary", ""),
            "timestamp": datetime.now().isoformat()
        }

    elif source == AlertSource.ZABBIX:
        return {
            "source": source,
            "alert_name": alert_data.get("subject", "Unknown"),
            "severity": alert_data.get("priority", "warning"),
            "instance": extract_instance(alert_data),
            "summary": alert_data.get("message", ""),
            "timestamp": datetime.now().isoformat()
        }

    else:
        return {
            "source": source,
            "alert_name": alert_data.get("alert_name", alert_data.get("name", "Unknown")),
            "severity": alert_data.get("severity", alert_data.get("priority", "warning")),
            "instance": extract_instance(alert_data),
            "summary": alert_data.get("message", alert_data.get("summary", alert_data.get("description", ""))),
            "timestamp": datetime.now().isoformat()
        }