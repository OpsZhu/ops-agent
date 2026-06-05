#!/bin/bash
# OpsAgent 打包脚本
# 将部署所需文件打包成一个压缩包

set -e

PACKAGE_NAME="ops-agent-deploy"
VERSION="1.0.0"
DIST_DIR="dist-package"

# 颜色输出
GREEN='\033[0;32m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

# 创建打包目录
create_package_dir() {
    log_info "创建打包目录..."
    rm -rf "$DIST_DIR"
    mkdir -p "$DIST_DIR/$PACKAGE_NAME"
}

# 复制文件
copy_files() {
    log_info "复制程序文件..."

    # 可执行文件
    if [ -f "dist/ops-agent" ]; then
        cp "dist/ops-agent" "$DIST_DIR/$PACKAGE_NAME/"
        chmod +x "$DIST_DIR/$PACKAGE_NAME/ops-agent"
    else
        echo "错误: 未找到 dist/ops-agent，请先编译"
        exit 1
    fi

    # 配置目录
    cp -r "config" "$DIST_DIR/$PACKAGE_NAME/"

    # 部署脚本
    cp "deploy/install.sh" "$DIST_DIR/$PACKAGE_NAME/"
    chmod +x "$DIST_DIR/$PACKAGE_NAME/install.sh"

    # 环境变量示例文件
    if [ -f ".env.example" ]; then
        cp ".env.example" "$DIST_DIR/$PACKAGE_NAME/.env"
        log_info "已复制 .env.example 作为 .env 模板"
    else
        # 创建默认 .env 文件
        cat > "$DIST_DIR/$PACKAGE_NAME/.env" << 'EOF'
# AI模型配置
AI_PROVIDER=qwen
AI_MODEL=qwen-turbo
# AI_BASE_URL=https://api.deepseek.com

# API密钥 (根据 AI_PROVIDER 二选一)
DASHSCOPE_API_KEY=your_dashscope_api_key_here
# OPENAI_API_KEY=your_openai_api_key_here

ALERT_API_URL=http://your-alert-system/api/notify
ALERT_API_TOKEN=your_api_token_here

FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/your_webhook_id

API_TOKEN=
EOF
        log_info "已创建默认 .env 文件"
    fi

    # README
    cat > "$DIST_DIR/$PACKAGE_NAME/README.txt" << 'EOF'
OpsAgent 部署包
================

目录结构:
  ops-agent          - 可执行程序
  config/            - 配置文件目录
  install.sh         - 部署脚本
  .env               - 环境变量配置

部署步骤:
1. 编辑 .env 文件，配置必要的环境变量
   - AI_PROVIDER (qwen 或 openai)
   - AI_MODEL (模型名称)
   - DASHSCOPE_API_KEY 或 OPENAI_API_KEY (必需)

2. 执行部署脚本
   sudo ./install.sh install

3. 检查服务状态
   systemctl status ops-agent

4. 测试健康检查
   curl http://localhost:9120/health

常用命令:
  systemctl status ops-agent   - 查看状态
  systemctl restart ops-agent  - 重启服务
  journalctl -u ops-agent -f   - 查看日志

卸载:
  sudo ./install.sh uninstall

更多信息请参考 README.md
EOF
}

# 打包
create_package() {
    log_info "创建压缩包..."
    cd "$DIST_DIR"
    tar -czf "${PACKAGE_NAME}-${VERSION}.tar.gz" "$PACKAGE_NAME"
    cd ..
    mv "$DIST_DIR/${PACKAGE_NAME}-${VERSION}.tar.gz" "dist/"
    log_info "打包完成: dist/${PACKAGE_NAME}-${VERSION}.tar.gz"
}

# 清理
cleanup() {
    rm -rf "$DIST_DIR"
}

# 显示结果
show_result() {
    echo ""
    echo "========================================"
    log_info "打包完成!"
    echo "========================================"
    echo ""
    echo "输出文件: dist/${PACKAGE_NAME}-${VERSION}.tar.gz"
    echo ""
    echo "包含文件:"
    echo "  - ops-agent (可执行程序)"
    echo "  - config/ (配置目录)"
    echo "  - install.sh (部署脚本)"
    echo "  - .env (环境变量模板)"
    echo "  - README.txt (部署说明)"
    echo ""
    echo "部署方法:"
    echo "  1. 解压: tar -xzf ${PACKAGE_NAME}-${VERSION}.tar.gz"
    echo "  2. 进入目录: cd ${PACKAGE_NAME}"
    echo "  3. 配置: vi .env"
    echo "  4. 安装: sudo ./install.sh install"
    echo ""
}

# 主流程
main() {
    create_package_dir
    copy_files
    create_package
    cleanup
    show_result
}

main