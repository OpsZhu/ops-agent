"""Webhook接收模块 - 支持Agentic多轮推理"""

from flask import Flask, request, jsonify
from concurrent.futures import ThreadPoolExecutor
import uuid
import os
from datetime import datetime
from typing import Dict, Optional, List
import ipaddress

from src.parser.alert_parser import parse_alert, set_provider
from src.ai.engine import AIDecisionEngine
from src.ai.provider import create_provider
from src.executor.runner import CommandRunner
from src.notifier.sender import NotificationSender
from src.config.loader import ConfigLoader
from src.utils.logger import get_logger
from src.utils.call_logger import CallLogger
from src.webhook.signature import SignatureVerifier

# Agentic组件
from src.runtime.config import load_agentic_config
from src.runtime.orchestrator import AgenticOrchestrator
from src.cache.diagnosis_cache import DiagnosisCache
from src.report.types import Report

# 全局组件
executor = ThreadPoolExecutor(max_workers=3)
config_loader = ConfigLoader()
logger = get_logger()
call_logger = CallLogger()

# 全局Agentic Orchestrator (延迟初始化)
_agentic_orchestrator = None
_api_token: Optional[str] = None
_allowed_ips: List[str] = []
_signature_verifier: Optional[SignatureVerifier] = None
_diagnosis_cache: Optional[DiagnosisCache] = None


def _parse_env_allowed_ips() -> List[str]:
    """从环境变量 ALLOWED_IPS 解析 IP 白名单（逗号分隔）"""
    env_val = os.getenv("ALLOWED_IPS", "").strip()
    if not env_val:
        return []
    return [ip.strip() for ip in env_val.split(",") if ip.strip()]


def _merge_allowed_ips(settings_ips: List[str], env_ips: List[str]) -> List[str]:
    """合并 settings.yaml 和环境变量的 IP 白名单（取并集，去重）"""
    merged = list(dict.fromkeys(settings_ips + env_ips))
    return merged


def ip_in_whitelist(client_ip: str, whitelist: List[str]) -> bool:
    """检查IP是否在白名单中，支持CIDR格式"""
    if not whitelist:
        return True  # 未配置白名单时允许所有

    try:
        client_addr = ipaddress.ip_address(client_ip)
        for item in whitelist:
            try:
                # 尝试作为网段解析 (CIDR)
                if '/' in item:
                    network = ipaddress.ip_network(item, strict=False)
                    if client_addr in network:
                        return True
                else:
                    # 单个IP
                    allowed_addr = ipaddress.ip_address(item)
                    if client_addr == allowed_addr:
                        return True
            except ValueError:
                logger.warning(f"Invalid IP whitelist item: {item}")
                continue
        return False
    except ValueError:
        logger.warning(f"Invalid client IP: {client_ip}")
        return False


def check_ip_whitelist() -> bool:
    """检查IP白名单"""
    if not _allowed_ips:
        return True  # 未配置白名单时不验证

    client_ip = request.remote_addr
    return ip_in_whitelist(client_ip, _allowed_ips)


def check_auth() -> bool:
    """检查API认证"""
    if not _api_token:
        return True  # 未配置token时不验证

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        return token == _api_token

    # 也支持query参数
    token = request.args.get("token", "")
    return token == _api_token


def require_auth(f):
    """认证装饰器 - 检查IP白名单和API Token"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        # 先检查IP白名单
        if not check_ip_whitelist():
            logger.warning(f"IP blocked: {request.remote_addr}")
            return jsonify({"error": "Forbidden", "message": "IP not in whitelist"}), 403

        # 再检查API Token
        if not check_auth():
            return jsonify({"error": "Unauthorized", "message": "Invalid or missing API token"}), 401

        return f(*args, **kwargs)
    return decorated


def require_ip_only(f):
    """仅检查IP白名单的装饰器 (用于webhook/alert)"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not check_ip_whitelist():
            logger.warning(f"IP blocked: {request.remote_addr}")
            return jsonify({"error": "Forbidden", "message": "IP not in whitelist"}), 403
        return f(*args, **kwargs)
    return decorated


def create_app() -> Flask:
    """创建Flask应用"""

    app = Flask(__name__)

    # 加载配置
    settings = config_loader.load_settings()
    notification_config = settings.get("notification", {})
    webhook_config = settings.get("webhook", {})

    # 创建 AI Provider (从环境变量读取)
    provider_name = os.getenv("AI_PROVIDER", "qwen")
    ai_model = os.getenv("AI_MODEL", "qwen-turbo")
    if provider_name == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "")
        base_url = os.getenv("AI_BASE_URL", "https://api.deepseek.com")
    else:
        api_key = os.getenv("DASHSCOPE_API_KEY", "")
        base_url = ""

    ai_provider = create_provider(
        provider_name=provider_name,
        api_key=api_key,
        base_url=base_url
    )

    # 设置 Provider 给 alert_parser 用于 AI 提取主机
    set_provider(ai_provider, ai_model)

    # 加载IP白名单（settings.yaml 与 环境变量 ALLOWED_IPS 取并集）
    global _allowed_ips
    settings_ips = webhook_config.get("allowed_ips", [])
    env_ips = _parse_env_allowed_ips()
    _allowed_ips = _merge_allowed_ips(settings_ips, env_ips)
    if _allowed_ips:
        logger.info(f"IP whitelist enabled: {_allowed_ips}")
        if settings_ips:
            logger.info(f"  - from settings.yaml: {settings_ips}")
        if env_ips:
            logger.info(f"  - from env ALLOWED_IPS: {env_ips}")

    # 加载API认证token
    global _api_token
    _api_token = settings.get("api_token") or settings.get("api", {}).get("token")
    if _api_token:
        logger.info("API authentication enabled")

    # 初始化简单模式组件 (用于fallback)
    ai_engine = AIDecisionEngine(
        provider=ai_provider,
        model=ai_model
    )
    command_runner = CommandRunner()
    notification_sender = NotificationSender(notification_config)

    # 初始化Agentic组件
    global _agentic_orchestrator, _signature_verifier, _diagnosis_cache
    agentic_config = load_agentic_config(settings)
    if agentic_config.enabled:
        _agentic_orchestrator = AgenticOrchestrator(agentic_config)
        logger.info("Agentic Orchestrator initialized with multi-round reasoning")
    else:
        logger.info("Agentic mode disabled, using simple single-round mode")

    _signature_verifier = SignatureVerifier()
    if _signature_verifier.enabled:
        logger.info("Webhook signature verification enabled")
    else:
        logger.info("Webhook signature verification disabled (no WEBHOOK_SIGNING_SECRET set)")

    _diagnosis_cache = DiagnosisCache(ttl_seconds=300)
    logger.info("Diagnosis cache initialized (TTL=300s)")

    def process_alert_async(alert_data: Dict, task_id: str):
        """异步处理告警 - 支持Agentic多轮推理"""

        try:
            logger.info(f"[Task {task_id}] Start processing")

            # 解析告警
            alert_info = parse_alert(alert_data)
            logger.info(f"[Task {task_id}] Alert parsed: {alert_info['alert_name']}")

            # 检查缓存
            alert_type = alert_info.get("alert_name", "unknown")
            if _diagnosis_cache:
                cached = _diagnosis_cache.get(alert_type)
                if cached:
                    logger.info(f"[Task {task_id}] Using cached result for {alert_type}")
                    cached["session_id"] = f"cached-{task_id}"
                    cached["from_cache"] = True
                    notification_sender.send_report(alert_info, cached.get("report", {}))
                    call_logger.log_session(
                        task_id=task_id,
                        alert_data=alert_data,
                        alert_info=alert_info,
                        result=cached
                    )
                    return

            # 判断使用Agentic还是简单模式
            if _agentic_orchestrator:
                # Agentic多轮推理
                result = _agentic_orchestrator.process_alert(alert_info)
                logger.info(f"[Task {task_id}] Agentic processing completed: {result.get('rounds_used', 0)} rounds")

                # 缓存结果
                if _diagnosis_cache:
                    _diagnosis_cache.set(alert_type, result)

                # 发送报告通知
                report_dict = result.get("report", {})
                notification_result = notification_sender.send_report(alert_info, report_dict)
                logger.info(f"[Task {task_id}] Notification sent: {notification_result}")

                # 记录调用日志 (Agentic模式)
                call_logger.log_session(
                    task_id=task_id,
                    alert_data=alert_data,
                    alert_info=alert_info,
                    result=result,
                    notification_result=notification_result
                )
            else:
                # 简单单轮模式
                commands = ai_engine.get_diagnosis_commands(alert_info)
                logger.info(f"[Task {task_id}] AI decided {len(commands)} commands")

                results = []
                for cmd in commands:
                    result = command_runner.execute(cmd["command"], cmd["params"])
                    results.append(result)
                    logger.info(f"[Task {task_id}] Executed: {cmd['command']}")

                notification_result = notification_sender.send(alert_info, results)
                logger.info(f"[Task {task_id}] Notification sent: {notification_result}")

                # 记录调用日志 (简单模式)
                call_logger.log_call(
                    task_id=task_id,
                    alert_data=alert_data,
                    alert_info=alert_info,
                    commands=commands,
                    results=results,
                    notification_result=notification_result
                )

            logger.info(f"[Task {task_id}] Completed")

        except Exception as e:
            logger.error(f"[Task {task_id}] Error: {e}")

    @app.route('/webhook/alert', methods=['POST'])
    @require_auth
    def handle_alert():
        """告警Webhook入口 - 验证IP白名单和Token"""

        if _signature_verifier and _signature_verifier.enabled:
            signature_header = request.headers.get("X-Signature", "")
            if not _signature_verifier.verify_request(request.get_data(), signature_header):
                logger.warning(f"Signature verification failed from {request.remote_addr}")
                return jsonify({"error": "Signature verification failed"}), 403

        alert_data = request.get_json()

        if not alert_data:
            return jsonify({"error": "No data received"}), 400

        task_id = str(uuid.uuid4())[:8]

        # 异步处理
        executor.submit(process_alert_async, alert_data, task_id)

        logger.info(f"Alert received from {request.remote_addr}, task_id={task_id}")

        # 立即响应
        return jsonify({
            "status": "accepted",
            "task_id": task_id,
            "message": "Alert queued for diagnosis"
        }), 200

    @app.route('/health', methods=['GET'])
    @require_ip_only
    def health_check():
        """健康检查 - 仅验证IP白名单"""
        return jsonify({
            "status": "healthy",
            "timestamp": datetime.now().isoformat()
        }), 200

    @app.route('/commands', methods=['GET'])
    @require_auth
    def list_commands():
        """查看可用命令列表"""
        whitelist = config_loader.load_commands()
        return jsonify({"commands": list(whitelist.keys())}), 200

    @app.route('/logs/<task_id>', methods=['GET'])
    @require_auth
    def get_call_log(task_id):
        """查询指定任务的调用日志"""
        log = call_logger.get_call_log(task_id)
        if log:
            return jsonify(log), 200
        return jsonify({"error": "Log not found"}), 404

    @app.route('/logs', methods=['GET'])
    @require_auth
    def list_call_logs():
        """列出最近的调用日志"""
        limit = request.args.get('limit', 50, type=int)
        logs = call_logger.list_call_logs(limit)
        return jsonify({"logs": logs, "count": len(logs)}), 200

    @app.route('/agent/status', methods=['GET'])
    @require_auth
    def agentic_status():
        """查询Agent状态"""
        return jsonify({
            "enabled": _agentic_orchestrator is not None,
            "config": {
                "provider": agentic_config.provider if _agentic_orchestrator else "",
                "model": agentic_config.model if _agentic_orchestrator else "",
                "max_rounds": agentic_config.max_rounds if _agentic_orchestrator else 0,
                "confidence_threshold": agentic_config.confidence_threshold if _agentic_orchestrator else 0
            },
            "tools_registered": len(_agentic_orchestrator.tool_registry.list_tools()) if _agentic_orchestrator else 0
        }), 200

    @app.route('/agent/sessions', methods=['GET'])
    @require_auth
    def list_active_sessions():
        """列出活跃的Agent会话"""
        if not _agentic_orchestrator:
            return jsonify({"error": "Agentic mode not enabled"}), 400

        sessions = _agentic_orchestrator.session_manager.get_active_sessions()
        return jsonify({
            "sessions": [s.to_dict() for s in sessions],
            "count": len(sessions)
        }), 200

    return app