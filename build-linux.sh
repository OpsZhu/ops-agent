#!/bin/bash
# OpsAgent Linux 构建脚本
# 在 Linux 系统上直接编译可执行文件

set -e

VERSION="1.0.0"
PACKAGE_NAME="ops-agent-deploy"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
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

# 检查 Python
check_python() {
    if ! command -v python3 &> /dev/null; then
        log_error "Python3 not installed"
        echo "Install: yum install python39 || apt install python3.9"
        exit 1
    fi

    PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    log_info "Python version: $PYTHON_VERSION"
}

# 检查必要文件
check_files() {
    local missing=0
    local files=("src/main.py" "config/settings.yaml" "config/commands.yaml" "requirements.txt")

    for file in "${files[@]}"; do
        if [ ! -f "$file" ]; then
            log_error "Missing: $file"
            missing=1
        fi
    done

    if [ $missing -eq 1 ]; then
        exit 1
    fi
}

# 编译可执行文件
build_executable() {
    log_info "Creating virtual environment..."

    # 清理旧的 venv
    rm -rf venv build/ dist/ ops-agent.spec

    python3 -m venv venv
    source venv/bin/activate

    log_info "Installing dependencies..."
    pip install --upgrade pip setuptools wheel
    pip install pyinstaller
    pip install -r requirements.txt

    log_info "Building executable with PyInstaller..."
    pyinstaller --onefile \
        --name ops-agent \
        --add-data "config:config" \
        --hidden-import openai \
        --clean \
        src/main.py

    deactivate

    # 验证
    if [ -f "dist/ops-agent" ]; then
        chmod +x dist/ops-agent
        log_info "Build successful!"
        ls -lh dist/ops-agent
    else
        log_error "Build failed - executable not found"
        exit 1
    fi
}

# 打包部署文件
build_package() {
    log_info "Creating deployment package..."

    DIST_DIR="dist-package"
    rm -rf "$DIST_DIR"
    mkdir -p "$DIST_DIR/$PACKAGE_NAME"

    # 复制文件
    cp dist/ops-agent "$DIST_DIR/$PACKAGE_NAME/"
    chmod +x "$DIST_DIR/$PACKAGE_NAME/ops-agent"

    cp -r config "$DIST_DIR/$PACKAGE_NAME/"
    cp deploy/install.sh "$DIST_DIR/$PACKAGE_NAME/"
    chmod +x "$DIST_DIR/$PACKAGE_NAME/install.sh"

    # 创建 .env 模板
    cat > "$DIST_DIR/$PACKAGE_NAME/.env" << 'EOF'
# OpsAgent 环境变量配置
# 请根据实际情况修改

# 通义千问 API Key (必需)
DASHSCOPE_API_KEY=

# 用户告警 API (可选)
ALERT_API_URL=
ALERT_API_TOKEN=

# 飞书 Webhook (可选)
FEISHU_WEBHOOK_URL=

# API 认证 Token (可选)
API_TOKEN=
EOF

    # 创建 README
    cat > "$DIST_DIR/$PACKAGE_NAME/README.txt" << 'EOF'
OpsAgent 部署包
================

目录结构:
  ops-agent          - 可执行程序
  config/            - 配置文件目录
    settings.yaml    - 系统配置
    commands.yaml    - 命令白名单
  install.sh         - 部署脚本
  .env               - 环境变量配置

部署步骤:
1. 编辑 .env 文件，配置必要的环境变量
   vi .env
   - DASHSCOPE_API_KEY (必需)

2. 执行部署脚本
   sudo ./install.sh install

3. 检查服务状态
   systemctl status ops-agent

4. 测试健康检查
   curl http://localhost:9120/health

常用命令:
  systemctl status ops-agent   - 查看状态
  systemctl restart ops-agent  - 重启服务
  tail -f /opt/ops-agent/logs/agent.log - 查看日志

卸载:
  sudo ./install.sh uninstall
EOF

    # 打包
    cd "$DIST_DIR"
    tar -czf "${PACKAGE_NAME}-${VERSION}.tar.gz" "$PACKAGE_NAME"
    cd ..
    mv "$DIST_DIR/${PACKAGE_NAME}-${VERSION}.tar.gz" dist/

    rm -rf "$DIST_DIR"

    log_info "Package created: dist/${PACKAGE_NAME}-${VERSION}.tar.gz"
}

# 清理
cleanup() {
    rm -rf venv/ build/ ops-agent.spec
}

# 显示结果
show_result() {
    echo ""
    echo -e "${GREEN}=== Build Complete ===${NC}"
    echo ""
    echo -e "${CYAN}Output files:${NC}"
    echo "  - dist/ops-agent (executable)"
    if [ "$DO_PACKAGE" = "true" ]; then
        echo "  - dist/${PACKAGE_NAME}-${VERSION}.tar.gz (deployment package)"
    fi
    echo ""
    echo -e "${CYAN}Deploy:${NC}"
    echo "  tar -xzf ${PACKAGE_NAME}-${VERSION}.tar.gz"
    echo "  cd ${PACKAGE_NAME}"
    echo "  vi .env"
    echo "  sudo ./install.sh install"
}

# 主流程
DO_PACKAGE="false"

# 解析参数
while [ "$#" -gt 0 ]; do
    case "$1" in
        -p|--package)
            DO_PACKAGE="true"
            ;;
        -h|--help)
            echo "Usage: ./build-linux.sh [-p|--package]"
            echo "  -p, --package  Also create deployment package"
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            exit 1
            ;;
    esac
    shift
done

log_info "=== Host Agent Linux Build ==="

check_python
check_files
build_executable

if [ "$DO_PACKAGE" = "true" ]; then
    build_package
fi

cleanup
show_result