#!/bin/bash
# OpsAgent 一键安装脚本
# 使用方法: curl -fsSL https://raw.githubusercontent.com/opszhu/ops-agent/main/deploy/quick-install.sh | sudo bash
# 或者:     wget -qO- https://raw.githubusercontent.com/opszhu/ops-agent/main/deploy/quick-install.sh | sudo bash

set -e

GITHUB_REPO="opszhu/ops-agent"
INSTALL_DIR="/opt/ops-agent"
TMP_DIR=$(mktemp -d)
RELEASE_VERSION="${1:-latest}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log_info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step()  { echo -e "${CYAN}[STEP]${NC} $1"; }

cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT

check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "请使用 root 权限运行: curl ... | sudo bash"
        exit 1
    fi
}

check_system() {
    log_step "检查系统环境..."

    if [ ! -f /etc/os-release ]; then
        log_error "无法识别操作系统"
        exit 1
    fi

    # 只读取需要的字段，避免 source 整个文件污染脚本变量
    OS_NAME=$(grep -oP '(?<=^NAME=").*(?=")' /etc/os-release 2>/dev/null || grep -oP '(?<=^NAME=).*' /etc/os-release 2>/dev/null | tr -d '"')
    OS_VERSION=$(grep -oP '(?<=^VERSION=").*(?=")' /etc/os-release 2>/dev/null || grep -oP '(?<=^VERSION=).*' /etc/os-release 2>/dev/null | tr -d '"')
    OS_ID=$(grep -oP '(?<=^ID=").*(?=")' /etc/os-release 2>/dev/null || grep -oP '(?<=^ID=).*' /etc/os-release 2>/dev/null | tr -d '"')

    log_info "操作系统: $OS_NAME $OS_VERSION"

    case "$OS_ID" in
        centos|rhel|fedora|amzn)
            PKG_MGR="yum"
            ;;
        ubuntu|debian)
            PKG_MGR="apt"
            ;;
        *)
            log_warn "未经测试的系统: $OS_ID，尝试继续..."
            PKG_MGR="yum"
            ;;
    esac
}

install_deps() {
    log_step "安装系统依赖..."

    if [ "$PKG_MGR" = "yum" ]; then
        yum install -y curl tar gzip 2>/dev/null || true
    elif [ "$PKG_MGR" = "apt" ]; then
        apt-get update -qq && apt-get install -y curl tar gzip 2>/dev/null || true
    fi
}

download_package() {
    log_step "下载 OpsAgent..."

    if [ "$RELEASE_VERSION" = "latest" ]; then
        DOWNLOAD_URL="https://github.com/${GITHUB_REPO}/releases/latest/download/ops-agent-deploy.tar.gz"
    else
        DOWNLOAD_URL="https://github.com/${GITHUB_REPO}/releases/download/${RELEASE_VERSION}/ops-agent-deploy.tar.gz"
    fi

    log_info "下载地址: $DOWNLOAD_URL"

    if ! curl -fsSL -o "$TMP_DIR/ops-agent.tar.gz" "$DOWNLOAD_URL"; then
        log_error "下载失败，请检查网络连接或版本号"
        log_info "如果 GitHub 无法访问，可手动下载:"
        log_info "  https://github.com/${GITHUB_REPO}/releases"
        exit 1
    fi

    log_info "下载完成，解压中..."
    tar -xzf "$TMP_DIR/ops-agent.tar.gz" -C "$TMP_DIR"
}

configure_env() {
    log_step "配置环境变量..."

    ENV_FILE="$TMP_DIR/ops-agent-deploy/.env"

    if [ ! -f "$ENV_FILE" ]; then
        log_error "未找到 .env 模板文件"
        exit 1
    fi

    echo ""
    echo "============================================"
    echo "  请配置以下必需参数"
    echo "============================================"
    echo ""

    read -p "AI 提供商 (qwen/openai，默认 qwen): " AI_PROVIDER
    AI_PROVIDER=${AI_PROVIDER:-qwen}

    if [ "$AI_PROVIDER" = "openai" ]; then
        read -p "AI_MODEL (默认 deepseek-chat): " AI_MODEL
        AI_MODEL=${AI_MODEL:-deepseek-chat}
        read -p "AI_BASE_URL (默认 https://api.deepseek.com): " AI_BASE_URL
        AI_BASE_URL=${AI_BASE_URL:-https://api.deepseek.com}
        read -p "OPENAI_API_KEY: " API_KEY
        if [ -z "$API_KEY" ]; then
            log_error "OPENAI_API_KEY 不能为空"
            exit 1
        fi
    else
        read -p "AI_MODEL (默认 qwen-turbo): " AI_MODEL
        AI_MODEL=${AI_MODEL:-qwen-turbo}
        read -p "DASHSCOPE_API_KEY: " API_KEY
        if [ -z "$API_KEY" ]; then
            log_error "DASHSCOPE_API_KEY 不能为空"
            exit 1
        fi
    fi

    read -p "API_TOKEN (API 认证 Token，回车跳过): " API_TOKEN
    read -p "ALLOWED_IPS (IP 白名单，逗号分隔，回车跳过): " ALLOWED_IPS

    cat > "$ENV_FILE" << EOF
AI_PROVIDER=${AI_PROVIDER}
AI_MODEL=${AI_MODEL}
EOF

    if [ "$AI_PROVIDER" = "openai" ]; then
        echo "AI_BASE_URL=${AI_BASE_URL}" >> "$ENV_FILE"
        echo "OPENAI_API_KEY=${API_KEY}" >> "$ENV_FILE"
    else
        echo "DASHSCOPE_API_KEY=${API_KEY}" >> "$ENV_FILE"
    fi

    cat >> "$ENV_FILE" << EOF
API_TOKEN=${API_TOKEN}
ALLOWED_IPS=${ALLOWED_IPS}
EOF

    log_info "环境变量配置完成"
}

run_install() {
    log_step "开始安装..."

    cd "$TMP_DIR/ops-agent-deploy"

    if [ ! -f "install.sh" ]; then
        log_error "未找到 install.sh"
        exit 1
    fi

    chmod +x install.sh
    ./install.sh install
}

show_firewall_notice() {
    echo ""
    echo "============================================"
    log_info "防火墙配置提醒"
    echo "============================================"
    echo ""
    echo "OpsAgent 监听 9120 端口，请确保防火墙已放行:"
    echo ""
    echo "  # firewalld (CentOS 7/8, RHEL)"
    echo "  firewall-cmd --add-port=9120/tcp --permanent"
    echo "  firewall-cmd --reload"
    echo ""
    echo "  # iptables"
    echo "  iptables -A INPUT -p tcp --dport 9120 -j ACCEPT"
    echo "  service iptables save"
    echo ""
    echo "  # ufw (Ubuntu/Debian)"
    echo "  ufw allow 9120/tcp"
    echo ""
    echo "  # 云服务器安全组"
    echo "  登录云控制台 → 安全组 → 入方向 → 添加 TCP 9120"
    echo ""
}

main() {
    echo ""
    echo "============================================"
    echo "  OpsAgent 一键安装脚本"
    echo "  GitHub: https://github.com/${GITHUB_REPO}"
    echo "============================================"
    echo ""

    check_root
    check_system
    install_deps
    download_package
    configure_env
    run_install
    show_firewall_notice
}

main
