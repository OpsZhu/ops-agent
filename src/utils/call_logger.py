"""调用日志模块 - 记录告警处理完整流程"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any
from src.utils.logger import get_logger


class CallLogger:
    """调用日志记录器"""

    def __init__(self, log_dir: str = "logs/calls"):
        self.log_dir = log_dir
        self.logger = get_logger()

        # 确保日志目录存在
        if not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)

    def log_call(self, task_id: str, alert_data: Dict, alert_info: Dict,
                 commands: List[Dict], results: List[Dict], notification_result: bool) -> Dict:
        """记录一次完整的调用"""

        call_record = {
            "task_id": task_id,
            "timestamp": datetime.now().isoformat(),
            "alert": {
                "raw_data": alert_data,
                "parsed_info": alert_info
            },
            "ai_decision": {
                "commands": commands,
                "count": len(commands)
            },
            "execution": {
                "results": results,
                "success_count": sum(1 for r in results if r.get("success")),
                "fail_count": sum(1 for r in results if not r.get("success"))
            },
            "notification": {
                "success": notification_result
            },
            "status": "completed" if notification_result else "partial"
        }

        # 保存到文件
        log_file = os.path.join(self.log_dir, f"{task_id}.json")
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(call_record, f, ensure_ascii=False, indent=2)
            self.logger.info(f"Call log saved: {log_file}")
        except Exception as e:
            self.logger.error(f"Failed to save call log: {e}")

        return call_record

    def get_call_log(self, task_id: str) -> Dict:
        """获取指定任务的调用日志"""
        log_file = os.path.join(self.log_dir, f"{task_id}.json")
        if os.path.exists(log_file):
            with open(log_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return None

    def list_call_logs(self, limit: int = 50) -> List[str]:
        """列出最近的调用日志文件"""
        if not os.path.exists(self.log_dir):
            return []

        files = sorted(
            [f for f in os.listdir(self.log_dir) if f.endswith(".json")],
            reverse=True
        )
        return files[:limit]

    def get_summary(self, days: int = 7) -> Dict:
        """获取调用统计摘要"""
        # 简化实现，返回目录中的日志数量
        files = self.list_call_logs(1000)
        return {
            "total_calls": len(files),
            "log_dir": self.log_dir
        }

    def log_session(self, task_id: str, alert_data: Dict, alert_info: Dict, result: Dict, notification_result: bool = None) -> Dict:
        """记录Agentic会话"""

        report = result.get("report", {})

        call_record = {
            "task_id": task_id,
            "session_id": result.get("session_id", task_id),
            "timestamp": datetime.now().isoformat(),
            "mode": "agentic",
            "alert": {
                "raw_data": alert_data,
                "parsed_info": alert_info
            },
            "agentic_result": {
                "rounds_used": result.get("rounds_used", 0),
                "tools_used": result.get("tools_used", []),
                "success": result.get("success", False)
            },
            "ai_decisions": result.get("ai_decisions", []),
            "report": {
                "diagnosis_summary": report.get("diagnosis_summary", ""),
                "root_cause": report.get("root_cause", ""),
                "confidence_score": report.get("confidence_score", 0),
                "recommendations": report.get("recommendations", []),
                "evidence": report.get("evidence", [])
            },
            "status": "completed" if result.get("success") else "partial",
            "notification": {
                "success": notification_result if notification_result is not None else False
            }
        }

        # 保存到文件
        log_file = os.path.join(self.log_dir, f"{task_id}.json")
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(call_record, f, ensure_ascii=False, indent=2)
            self.logger.info(f"Session log saved: {log_file}")
        except Exception as e:
            self.logger.error(f"Failed to save session log: {e}")

        return call_record