#!/bin/bash
# OpsAgent 部署脚本
# 使用方法: sudo ./install.sh

set -e

# 配置
INSTALL_DIR="/opt/ops-agent"
SERVICE_NAME="ops-agent"
BIN_FILE="ops-agent"
CONFIG_DIR="config"
ENV_FILE=".env"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查 root 权限
check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "请使用 root 权限运行此脚本: sudo ./install.sh"
        exit 1
    fi
}

# 检查必要文件
check_files() {
    local missing=0

    if [ ! -f "$BIN_FILE" ]; then
        log_error "缺少可执行文件: $BIN_FILE"
        missing=1
    fi

    if [ ! -d "$CONFIG_DIR" ]; then
        log_error "缺少配置目录: $CONFIG_DIR"
        missing=1
    fi

    if [ ! -f "$ENV_FILE" ]; then
        log_warn "缺少环境变量文件: $ENV_FILE (可选)"
    fi

    if [ $missing -eq 1 ]; then
        log_error "请确保以下文件存在于当前目录:"
        echo "  - $BIN_FILE (可执行程序)"
        echo "  - $CONFIG_DIR/ (配置目录)"
        echo "  - $ENV_FILE (环境变量，可选)"
        exit 1
    fi
}

# 创建安装目录
create_dirs() {
    log_info "创建安装目录: $INSTALL_DIR"
    mkdir -p "$INSTALL_DIR"
    mkdir -p "$INSTALL_DIR/logs"
    mkdir -p "$INSTALL_DIR/logs/calls"
}

# 复制文件
copy_files() {
    log_info "复制程序文件..."
    cp "$BIN_FILE" "$INSTALL_DIR/"
    chmod +x "$INSTALL_DIR/$BIN_FILE"

    log_info "复制配置目录..."
    cp -r "$CONFIG_DIR" "$INSTALL_DIR/"

    if [ -f "$ENV_FILE" ]; then
        log_info "复制环境变量文件..."
        cp "$ENV_FILE" "$INSTALL_DIR/"
    else
        log_warn "未找到 .env 文件，请手动配置环境变量"
    fi
}

# 创建 systemd 服务
create_service() {
    log_info "创建 systemd 服务..."

    cat > /etc/systemd/system/$SERVICE_NAME.service << EOF
[Unit]
Description=OpsAgent - 服务器告警智能诊断系统
Documentation=https://github.com/opszhu/ops-agent
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$INSTALL_DIR
ExecStart=/bin/sh -c 'exec $INSTALL_DIR/$BIN_FILE >> $INSTALL_DIR/logs/agent.log 2>&1'
Restart=always
RestartSec=5
KillMode=process
KillSignal=SIGTERM
TimeoutStopSec=30

EnvironmentFile=-$INSTALL_DIR/.env

# 安全限制
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

    chmod 644 /etc/systemd/system/$SERVICE_NAME.service
}

# 启动服务
start_service() {
    log_info "重载 systemd 配置..."
    systemctl daemon-reload

    log_info "启用服务自启动..."
    systemctl enable $SERVICE_NAME

    log_info "启动服务..."
    systemctl start $SERVICE_NAME

    sleep 2

    if systemctl is-active --quiet $SERVICE_NAME; then
        log_info "服务启动成功!"
    else
        log_error "服务启动失败，请检查日志: journalctl -u $SERVICE_NAME -n 50"
        exit 1
    fi
}

# 显示状态
show_status() {
    echo ""
    echo "========================================"
    log_info "OpsAgent 部署完成!"
    echo "========================================"
    echo ""
    echo "安装目录: $INSTALL_DIR"
    echo "服务名称: $SERVICE_NAME"
    echo "日志文件: $INSTALL_DIR/logs/agent.log"
    echo ""
    echo "常用命令:"
    echo "  查看状态: systemctl status $SERVICE_NAME"
    echo "  查看日志: tail -f $INSTALL_DIR/logs/agent.log"
    echo "  查看日志: journalctl -u $SERVICE_NAME -f"
    echo "  重启服务: systemctl restart $SERVICE_NAME"
    echo "  停止服务: systemctl stop $SERVICE_NAME"
    echo ""
    echo "健康检查: curl http://localhost:9120/health"
    echo ""

    if [ ! -f "$ENV_FILE" ]; then
        log_warn "请编辑环境变量文件: vi $INSTALL_DIR/.env"
        echo "必须配置的环境变量:"
        echo "  AI_PROVIDER=qwen (或 openai)"
        echo "  AI_MODEL=qwen-turbo"
        echo "  DASHSCOPE_API_KEY=your_api_key (千问)"
        echo "  OPENAI_API_KEY=your_api_key (OpenAI 兼容)"
        echo ""
    fi
}

# 卸载函数
uninstall() {
    log_info "停止服务..."
    systemctl stop $SERVICE_NAME || true
    systemctl disable $SERVICE_NAME || true

    log_info "删除服务文件..."
    rm -f /etc/systemd/system/$SERVICE_NAME.service
    systemctl daemon-reload

    log_info "删除安装目录..."
    rm -rf "$INSTALL_DIR"

    log_info "卸载完成!"
}

# 主流程
main() {
    case "$1" in
        install)
            check_root
            check_files
            create_dirs
            copy_files
            create_service
            start_service
            show_status
            ;;
        uninstall)
            check_root
            uninstall
            ;;
        status)
            systemctl status $SERVICE_NAME
            ;;
        restart)
            systemctl restart $SERVICE_NAME
            log_info "服务已重启"
            ;;
        *)
            echo "使用方法:"
            echo "  sudo ./install.sh install   - 安装 OpsAgent"
            echo "  sudo ./install.sh uninstall - 卸载 OpsAgent"
            echo "  sudo ./install.sh status    - 查看服务状态"
            echo "  sudo ./install.sh restart   - 重启服务"
            exit 1
            ;;
    esac
}

main "$@"