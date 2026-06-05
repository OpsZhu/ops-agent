"""通知发送模块 - 支持Agentic报告"""

import requests
from typing import Dict, List
from src.utils.logger import get_logger


class NotificationSender:
    """双通道通知发送器"""

    def __init__(self, config: Dict):
        self.alert_api_url = config.get("alert_api_url")
        self.alert_api_token = config.get("alert_api_token")
        self.feishu_webhook_url = config.get("feishu_webhook_url")
        self.timeout = config.get("timeout", 10)
        self.logger = get_logger()

    def send(self, alert_info: Dict, results: List[Dict]) -> bool:
        """发送诊断结果，优先告警API，失败fallback飞书"""

        message = self.format_message(alert_info, results)

        # 优先尝试告警API
        if self.alert_api_url:
            success = self.send_to_alert_api(alert_info, message)
            if success:
                self.logger.info("Notification sent via Alert API")
                return True
            self.logger.warning("Alert API failed, fallback to Feishu")

        # Fallback到飞书
        if self.feishu_webhook_url:
            success = self.send_to_feishu(message)
            if success:
                self.logger.info("Notification sent via Feishu")
                return True

        self.logger.error("All notification channels failed")
        return False

    def send_report(self, alert_info: Dict, report: Dict) -> bool:
        """发送Agentic报告，优先告警API，失败fallback飞书"""

        message = self.format_report_message(alert_info, report)

        # 优先尝试告警API
        if self.alert_api_url:
            success = self.send_report_to_alert_api(alert_info, report, message)
            if success:
                self.logger.info("Report sent via Alert API")
                return True
            self.logger.warning("Alert API failed, fallback to Feishu")

        # Fallback到飞书
        if self.feishu_webhook_url:
            success = self.send_to_feishu(message)
            if success:
                self.logger.info("Report sent via Feishu")
                return True

        self.logger.error("All notification channels failed")
        return False

    def send_to_alert_api(self, alert_info: Dict, message: str) -> bool:
        """调用用户告警API"""

        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.alert_api_token}"
            }

            payload = {
                "alert_name": alert_info.get("alert_name"),
                "instance": alert_info.get("instance"),
                "severity": alert_info.get("severity"),
                "diagnosis": message,
                "timestamp": alert_info.get("timestamp")
            }

            response = requests.post(
                self.alert_api_url,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )

            return response.status_code == 200

        except requests.RequestException as e:
            self.logger.error(f"Alert API error: {e}")
            return False

    def send_to_feishu(self, message: str) -> bool:
        """调用飞书Webhook"""

        try:
            payload = {
                "msg_type": "text",
                "content": {"text": message}
            }

            response = requests.post(
                self.feishu_webhook_url,
                json=payload,
                timeout=self.timeout
            )

            return response.status_code == 200

        except requests.RequestException as e:
            self.logger.error(f"Feishu webhook error: {e}")
            return False

    def format_message(self, alert_info: Dict, results: List[Dict]) -> str:
        """格式化诊断结果消息"""

        lines = [
            "【告警诊断报告】",
            f"告警名称: {alert_info.get('alert_name', 'Unknown')}",
            f"告警级别: {alert_info.get('severity', 'warning')}",
            f"告警主机: {alert_info.get('instance', 'Unknown')}",
            f"告警描述: {alert_info.get('summary', '')}",
            "",
            "【诊断结果】"
        ]

        for i, result in enumerate(results, 1):
            status = "OK" if result.get("success") else "FAIL"
            lines.append(f"{i}. [{status}] {result.get('command')}")
            output = result.get("output", "")
            if output:
                # 截取前200字符
                lines.append(f"   输出: {output[:200]}")
            lines.append("")

        return "\n".join(lines)

    def send_report_to_alert_api(self, alert_info: Dict, report: Dict, message: str) -> bool:
        """发送报告到告警API"""

        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.alert_api_token}"
            }

            payload = {
                "alert_name": alert_info.get("alert_name"),
                "instance": alert_info.get("instance"),
                "severity": alert_info.get("severity"),
                "session_id": report.get("session_id"),
                "diagnosis_summary": report.get("diagnosis_summary"),
                "root_cause": report.get("root_cause"),
                "recommendations": report.get("recommendations", []),
                "confidence_score": report.get("confidence_score", 0),
                "rounds_used": report.get("rounds_used", 0),
                "tools_used": report.get("tools_used", []),
                "message": message,
                "timestamp": alert_info.get("timestamp")
            }

            response = requests.post(
                self.alert_api_url,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )

            return response.status_code == 200

        except requests.RequestException as e:
            self.logger.error(f"Alert API error: {e}")
            return False

    def format_report_message(self, alert_info: Dict, report: Dict) -> str:
        """格式化Agentic报告消息"""

        lines = [
            "【智能诊断报告】",
            f"告警名称: {alert_info.get('alert_name', 'Unknown')}",
            f"告警级别: {alert_info.get('severity', 'warning')}",
            f"告警主机: {alert_info.get('instance', 'Unknown')}",
            "",
            f"【诊断摘要】{report.get('diagnosis_summary', '暂无')}",
            "",
            f"【根本原因】{report.get('root_cause', '暂无')}",
            "",
            "【证据链】"
        ]

        evidence = report.get("evidence", [])
        for i, item in enumerate(evidence, 1):
            if isinstance(item, dict):
                desc = item.get("description", "")
                source = item.get("source", "")
                lines.append(f"{i}. {desc}")
                if source:
                    lines.append(f"   来源: {source}")
            elif isinstance(item, str):
                lines.append(f"{i}. {item}")

        lines.extend([
            "",
            "【建议措施】"
        ])

        recommendations = report.get("recommendations", [])
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"{i}. {rec}")

        lines.extend([
            "",
            f"置信度: {report.get('confidence_score', 0):.1%}",
            f"诊断轮次: {report.get('rounds_used', 0)}",
            f"使用工具: {', '.join(report.get('tools_used', []))}"
        ])

        if report.get("needs_human_review"):
            lines.append("")
            lines.append("⚠️ 需要人工复核")

        return "\n".join(lines)