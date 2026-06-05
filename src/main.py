"""OpsAgent 服务器诊断智能体主入口"""

import os
import sys
from dotenv import load_dotenv
from src.webhook.receiver import create_app
from src.config.loader import ConfigLoader
from src.utils.logger import setup_logger, get_logger
from src.runtime.preflight import PreflightChecker

# 加载环境变量 (处理编码问题)
try:
    load_dotenv(encoding='utf-8')
except UnicodeDecodeError:
    # 封试使用其他编码
    load_dotenv(encoding='utf-8-sig')
except Exception:
    # 如果仍然失败，跳过 .env 文件
    pass


def main():
    """启动服务"""

    # 加载配置
    config_loader = ConfigLoader()
    settings = config_loader.load_settings()

    # 配置日志
    log_config = settings.get("logging", {})
    setup_logger(
        level=log_config.get("level", "INFO"),
        log_file=log_config.get("file")
    )
    logger = get_logger()

    # 启动前自检
    logger.info("Running preflight checks...")
    preflight = PreflightChecker()
    result = preflight.check_all()

    if not result.passed:
        logger.error("Preflight checks FAILED:")
        for error in result.errors:
            logger.error(f"  - {error}")
        for warning in result.warnings:
            logger.warning(f"  - {warning}")
        sys.exit(1)

    if result.warnings:
        logger.warning("Preflight checks passed with warnings:")
        for warning in result.warnings:
            logger.warning(f"  - {warning}")

    logger.info("Preflight checks passed successfully")

    # 创建应用
    app = create_app()

    # 启动服务
    webhook_config = settings.get("webhook", {})
    port = webhook_config.get("port", 9120)
    host = webhook_config.get("host", "0.0.0.0")

    print(f"Starting OpsAgent on {host}:{port}")
    print("API endpoints:")
    print("  - POST /webhook/alert  : Receive alert notifications")
    print("  - GET  /health         : Health check")
    print("  - GET  /commands       : List available commands")

    app.run(host=host, port=port)


if __name__ == "__main__":
    main()