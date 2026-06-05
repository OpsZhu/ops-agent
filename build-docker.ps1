# OpsAgent Docker 构建脚本 (PowerShell)
# 使用 CentOS 7 Docker 编译兼容 GLIBC 2.17+ 的可执行文件

param(
    [switch]$Package  # 是否同时打包部署文件
)

Write-Host "=== OpsAgent Docker Build ===" -ForegroundColor Green
Write-Host "Target: CentOS 7 (GLIBC 2.17+)" -ForegroundColor Cyan

# 检查 Docker
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "Error: Docker not installed or not running" -ForegroundColor Red
    exit 1
}

# 创建 dist 目录
if (-not (Test-Path "dist")) {
    New-Item -ItemType Directory -Path "dist" | Out-Null
}

# 检查必要文件
$requiredFiles = @("Dockerfile.centos7", "src/main.py", "config/settings.yaml", "config/commands.yaml")
foreach ($file in $requiredFiles) {
    if (-not (Test-Path $file)) {
        Write-Host "Error: Missing required file: $file" -ForegroundColor Red
        exit 1
    }
}

# 构建 CentOS 7 镜像
Write-Host "Building CentOS 7 Docker image..." -ForegroundColor Yellow
docker build -t ops-agent-builder-centos7 -f Dockerfile.centos7 .

if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker build failed" -ForegroundColor Red
    exit 1
}

# 运行容器，导出可执行文件
Write-Host "Compiling Linux executable..." -ForegroundColor Yellow
docker run --rm -v "${PWD}/dist:/dist" ops-agent-builder-centos7

# 验证编译结果
if (Test-Path "dist/ops-agent") {
    Write-Host "Build successful!" -ForegroundColor Green
    $fileInfo = Get-Item "dist\ops-agent"
    Write-Host "File: $($fileInfo.Name)"
    Write-Host "Size: $([math]::Round($fileInfo.Length / 1MB, 2)) MB"
    Write-Host "Time: $($fileInfo.LastWriteTime)"
} else {
    Write-Host "Build failed - file not found" -ForegroundColor Red
    exit 1
}

# 打包部署文件
if ($Package) {
    Write-Host "Creating deployment package..." -ForegroundColor Yellow
    bash deploy/package.sh

    if (Test-Path "dist/ops-agent-deploy-1.0.0.tar.gz") {
        Write-Host "Package created: dist/ops-agent-deploy-1.0.0.tar.gz" -ForegroundColor Green
    } else {
        Write-Host "Package creation failed" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "=== Build Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Output files:" -ForegroundColor Cyan
Write-Host "  - dist/ops-agent (executable)"
if ($Package) {
    Write-Host "  - dist/ops-agent-deploy-1.0.0.tar.gz (deployment package)"
}
Write-Host ""
Write-Host "Compatible systems:" -ForegroundColor Cyan
Write-Host "  - CentOS 7 (GLIBC 2.17)"
Write-Host "  - RHEL 7+"
Write-Host "  - Debian 8+"
Write-Host "  - Ubuntu 14.04+"