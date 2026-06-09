# OpsAgent 服务器诊断智能体

> 🤖 基于大模型（通义千问 Qwen / Openai）的服务器告警智能诊断 Agent，支持 **Agentic 多轮推理**（Reason → Retrieve → Observe → Decide），自主决策诊断路径，深度分析告警根因。
> AIOps · LLM Agent · DevOps · SRE · 故障自愈 · Webhook 告警 · Prometheus / Zabbix / 飞书集成 · 100+ 安全白名单运维命令 · Python · Flask
> 🤖 AI-powered server alert diagnosis agent with multi-round agentic reasoning (ReAct loop). Receives webhooks from Prometheus / Zabbix, autonomously plans diagnostic paths and produces evidence-chained root-cause reports.


## 目录

- [功能特性](#功能特性)
- [系统架构](#系统架构)
- [运行流程详解](#运行流程详解)
- [模块详解](#模块详解)
- [数据流转](#数据流转)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [命令白名单](#命令白名单)
- [安全机制](#安全机制)
- [日志记录](#日志记录)
- [API接口](#api接口)
- [部署指南](#部署指南)

---

## 功能特性

### Agentic 多轮推理

- **自主决策**: AI 分析告警后自主规划诊断步骤，评估信息是否充足
- **循环推理**: Reason → Retrieve → Observe → Decide 循环，逐步逼近真相
- **智能终止**: 置信度阈值、信息充足、无新发现等多种终止条件
- **证据链追踪**: 自动积累事实、假设、矛盾信息，生成完整证据链
- **AI 决策记录**: 每轮推理的 AI 响应完整记录，便于审计追溯
- **场景路由**: 根据告警关键词自动匹配诊断路径，引导 AI 聚焦关键层
- **分层诊断**: 4 层模型（系统资源→进程服务→网络连接→应用日志），逐层排查
- **耗时统计**: 记录每轮推理和每条命令的执行耗时

### 核心能力

- **受限安全**: 只能执行预定义的白名单命令，参数严格验证防止命令注入
- **AI 决策**: 通义千问分析告警内容，智能选择诊断操作
- **异步处理**: Webhook 立即响应，诊断异步执行不阻塞
- **双通道通知**: 优先用户告警 API，失败 fallback 到飞书
- **多系统兼容**: 支持 Prometheus、Zabbix 等多种告警格式
- **容错降级**: Agentic 模式出错时自动降级到简单单轮模式
- **启动自检**: 启动时自动验证依赖、配置、系统工具，失败拒绝启动
- **结果缓存**: 按告警类型缓存诊断结果（TTL=300s），重复告警秒级响应
- **签名验证**: 支持 HMAC-SHA256 Webhook 请求签名验证
- **标准化报告**: 分层诊断结果 + 风险警告 + 系统信息，结构化输出

---

## 系统架构

### 整体架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        告警监控系统                               │
│                    (Prometheus / Zabbix / 自定义)                 │
└─────────────────────────────┬───────────────────────────────────┘
                              │ POST /webhook/alert
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Webhook Receiver                            │
│                    (Flask 异步处理)                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│  │ IP 白名单     │  │ API Token    │  │ HMAC-SHA256 签名验证  │   │
│  │ (allowed_ips)│  │ 认证         │  │ (WEBHOOK_SIGNING_    │   │
│  │              │  │              │  │  SECRET)             │   │
│  └──────────────┘  └──────────────┘  └──────────────────────┘   │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 解析告警
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Alert Parser                                 │
│                 (统一告警格式转换)                                 │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 标准化告警信息
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Diagnosis Cache                              │
│               (按告警类型缓存结果, TTL=300s)                       │
│              命中缓存 → 直接返回，跳过推理                         │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 未命中缓存
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Scene Router                                │
│               (根据告警关键词匹配诊断路径)                          │
├─────────────────────────────────────────────────────────────────┤
│  CPU告警 → 系统资源层优先    │  磁盘告警 → IO+inode 优先          │
│  内存告警 → OOM+进程层优先   │  网络告警 → 连接+防火墙优先         │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 场景提示
                              ▼
        ┌─────────────────────┴─────────────────────┐
        │                                           │
        ▼                                           ▼
┌───────────────────┐                   ┌───────────────────┐
│   Agentic 模式    │                   │    简单模式        │
│  (多轮推理开关)    │                   │   (降级备用)       │
└─────────┬─────────┘                   └─────────┬─────────┘
          │                                       │
          ▼                                       ▼
┌───────────────────────────────────┐   ┌───────────────────┐
│      Agentic Orchestrator         │   │   AI Engine       │
│        (推理协调器)                 │   │  (单轮决策)        │
├───────────────────────────────────┤   └─────────┬─────────┘
│                                   │             │
│  ┌─────────────────────────────┐ │             │
│  │    Session Manager          │ │             │
│  │      (会话管理)              │ │             │
│  └─────────────────────────────┘ │             │
│                                   │             │
│  ┌─────────────────────────────┐ │             │
│  │    Reasoning Engine         │ │             │
│  │      (推理引擎)              │ │             │
│  │                             │ │             │
│  │  ┌───────────────────────┐  │ │             │
│  │  │ Planner (任务规划)     │  │ │             │
│  │  │  + 场景路由提示        │  │ │             │
│  │  │  + 4层诊断策略         │  │ │             │
│  │  └───────────────────────┘  │ │             │
│  │  ┌───────────────────────┐  │ │             │
│  │  │ Reasoner (结果分析)    │  │ │             │
│  │  │  + 验证阈值评估        │  │ │             │
│  │  └───────────────────────┘  │ │             │
│  │  ┌───────────────────────┐  │ │             │
│  │  │ DecisionMaker (决策)  │  │ │             │
│  │  └───────────────────────┘  │ │             │
│  └─────────────────────────────┘ │             │
│                                   │             │
│  ┌─────────────────────────────┐ │             │
│  │    Context Manager          │ │             │
│  │      (上下文管理)            │ │             │
│  └─────────────────────────────┘ │             │
│                                   │             │
│  ┌─────────────────────────────┐ │             │
│  │    Tool Registry            │ │             │
│  │      (工具注册)              │ │             │
│  └─────────────────────────────┘ │             │
└───────────────────────────────────┘             │
          │                                       │
          ▼                                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Tool Registry                              │
│                     (100+ 诊断工具)                               │
├─────────────────────────────────────────────────────────────────┤
│  系统检查 │ 进程管理 │ 网络诊断 │ 服务管理 │ 日志检查 │ 文件系统 │
│  安全审计 │ 数据库   │ Web服务  │ 容器     │ Java     │ 性能分析 │
│  GuestOS深度诊断: iptables │ OOM │ 内核参数 │ TCP重传 │ SELinux │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 执行诊断命令
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Command Runner                              │
│                     (安全命令执行)                                │
├─────────────────────────────────────────────────────────────────┤
│  1. 白名单验证 → 2. 参数校验 → 3. 安全替换 → 4. 执行命令           │
│  超时保护: 60s  │  输出限制: 2000字符  │  耗时统计                 │
└─────────────────────────────┬───────────────────────────────────┘
                              │ 诊断结果
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Report Generator                          │
│                      (诊断报告生成)                               │
├─────────────────────────────────────────────────────────────────┤
│  诊断摘要 │ 根因分析 │ 证据链 │ 建议措施 │ 置信度                  │
│  分层结果(Layer1~4) │ 风险警告 │ 系统信息(hostname/OS/kernel)     │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Notification Sender                          │
│                      (双通道通知)                                 │
├─────────────────────────────────────────────────────────────────┤
│  用户告警 API (主通道) ──失败──→ 飞书 Webhook (备用通道)           │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Call Logger                               │
│                      (调用日志记录)                               │
├─────────────────────────────────────────────────────────────────┤
│  JSON 日志文件: logs/calls/{task_id}.json                        │
│  内容: 告警信息 │ AI决策详情 │ 执行结果 │ 诊断报告 │ 证据来源       │
│  耗时统计: 每轮耗时 │ 每条命令耗时                                │
└─────────────────────────────────────────────────────────────────┘
```

### 目录结构

```
ops-agent/
├── src/
│   ├── main.py                 # 主入口，加载配置启动服务（含启动自检）
│   │
│   ├── webhook/
│   │   ├── receiver.py         # Flask Webhook 接收，异步处理调度
│   │   └── signature.py        # Webhook HMAC-SHA256 签名验证
│   │
│   ├── parser/
│   │   └── alert_parser.py     # 告警解析，统一格式转换
│   │
│   ├── runtime/                # Agentic 运行时
│   │   ├── config.py           # Agentic 配置加载
│   │   ├── orchestrator.py     # 推理协调器，控制推理循环
│   │   ├── scene_router.py     # 场景路由，根据告警关键词匹配诊断路径
│   │   └── preflight.py        # 启动前自检（依赖/配置/工具验证）
│   │
│   ├── reasoning/              # 推理引擎
│   │   ├── engine.py           # Planner/Reasoner/DecisionMaker
│   │   └── prompts.py          # AI 提示词模板（含分层诊断策略）
│   │
│   ├── session/                # 会话管理
│   │   ├── state.py            # SessionState/RoundRecord/Task 定义
│   │   └── manager.py          # 会话生命周期管理
│   │
│   ├── context/                # 上下文管理
│   │   ├── types.py            # Fact/Hypothesis/Observation 定义
│   │   └── manager.py          # 上下文积累与更新
│   │
│   ├── tools/                  # 工具层
│   │   ├── registry.py         # 工具注册中心
│   │   └── command_tool.py     # 命令工具包装器
│   │
│   ├── executor/               # 命令执行
│   │   ├── whitelist.py        # 命令白名单加载
│   │   ├── validator.py        # 参数安全验证
│   │   └── runner.py           # 安全命令执行器（含超时/输出限制）
│   │
│   ├── report/                 # 报告生成
│   │   └── types.py            # Report/EvidenceItem/LayerResult 定义
│   │
│   ├── notifier/               # 通知发送
│   │   └── sender.py           # 双通道通知发送器
│   │
│   ├── cache/                  # 诊断缓存
│   │   └── diagnosis_cache.py  # 按告警类型缓存诊断结果（TTL=300s）
│   │
│   ├── ai/                     # AI 引擎（简单模式）
│   │   ├── engine.py           # 通义千问单轮决策
│   │   ├── parser.py           # AI 响应解析
│   │   └── prompts.py          # 提示词模板
│   │
│   ├── config/                 # 配置加载
│   │   └── loader.py           # YAML 配置加载器
│   │
│   └── utils/                  # 工具模块
│       ├── logger.py           # 日志配置
│       └── call_logger.py      # 调用日志 JSON 记录
│
├── config/
│   ├── commands.yaml           # 命令白名单（100+ 诊断命令）
│   ├── settings.yaml           # 系统配置（Agentic/AI/Webhook/Executor）
│   └── verification.yaml       # 验证阈值配置（CPU/内存/磁盘/IO 等）
│
├── logs/
│   └── calls/                  # 调用日志目录
│       └── {task_id}.json      # 单次调用完整记录
│
├── tests/                      # 单元测试
├── requirements.txt            # Python 依赖
├── .env.example                # 环境变量示例
└── README.md                   # 项目文档
```

---

## 运行流程详解

### 0. 启动自检阶段

```python
# 0.1 服务启动时自动执行 PreflightChecker
preflight = PreflightChecker()
result = preflight.check_all()

# 0.2 检查项
# - Python 版本 (>= 3.8)
# - 依赖包完整性 (dashscope, flask, pyyaml 等)
# - AI API Key 是否配置
# - 命令白名单是否可加载
# - 系统工具可用性 (top, free, df, ps, ss 等 24 个)
# - 磁盘空间 (>= 100MB)
# - 日志目录写权限

# 0.3 自检失败 → 拒绝启动，输出错误详情
# 0.4 自检通过 → 继续启动 Flask 服务
```

### 1. 告警接收阶段

```python
# 1.1 Flask Webhook 接收 POST 请求
POST /webhook/alert
Content-Type: application/json
Body: {"alert_name": "HighCPU", "severity": "critical", "message": "CPU使用率超过90%"}

# 1.2 三层安全验证
# ① IP 白名单检查 (config/settings.yaml → webhook.allowed_ips)
# ② API Token 认证 (Authorization: Bearer <token>)
# ③ HMAC-SHA256 签名验证 (X-Signature 头, 需配置 WEBHOOK_SIGNING_SECRET)

# 1.3 立即生成 task_id 并返回响应（异步处理不阻塞）
Response: {"status": "accepted", "task_id": "a1b2c3d4", "message": "Alert queued for diagnosis"}

# 1.4 ThreadPoolExecutor 异步提交处理任务
executor.submit(process_alert_async, alert_data, task_id)
```

### 2. 告警解析阶段

```python
# 2.1 识别告警来源
def identify_alert_source(alert_data):
    if "alerts" in alert_data:    → Prometheus 格式
    elif "subject" in alert_data: → Zabbix 格式
    else:                         → Generic 格式

# 2.2 统一转换为标准格式
{
    "source": "generic",
    "alert_name": "HighCPU",
    "severity": "critical",
    "instance": "Unknown",
    "summary": "CPU使用率超过90%",
    "timestamp": "2026-05-22T15:00:00"
}
```

### 3. 缓存检查与场景路由

```python
# 3.1 检查诊断缓存
alert_type = alert_info["alert_name"]  # 如 "HighCPU"
cached = diagnosis_cache.get(alert_type)
if cached:
    # 命中缓存 → 直接返回上次诊断结果，跳过推理
    return cached_result

# 3.2 场景路由识别
scene_context = scene_router.get_scene_context(alert_info)
# 输出示例:
# {
#   "scene_name": "cpu_alert",
#   "scene_hint": "CPU 告警场景，优先检查系统资源层...",
#   "strategy": "resource_first"
# }

# 3.3 场景提示传递给 Reasoning Engine
reasoning_engine.scene_hint = scene_context["scene_hint"]
```

### 4. 推理模式选择

```python
# 4.1 检查 Agentic 配置
if agentic_config.enabled and _agentic_orchestrator:
    → 进入 Agentic 多轮推理模式
else:
    → 进入简单单轮模式 (降级备用)
```

### 5. Agentic 多轮推理流程

```
┌──────────────────────────────────────────────────────────────────┐
│                    推理循环开始                                    │
│                                                                  │
│  Session 创建: session_id, max_rounds=5, current_round=0          │
│  Context 初始化: alert_summary, gathered_facts=[], hypotheses=[] │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    Round 0 (初始轮)                          │ │
│  │                                                             │ │
│  │  [Planner] 创建初始诊断计划                                   │ │
│  │  输入: 告警信息 + 工具描述                                     │ │
│  │  AI 输出: {"tasks": [                                        │ │
│  │    {"tool": "check_cpu", "parameters": {}, "priority": 1},  │ │
│  │    {"tool": "check_memory", ...},                           │ │
│  │    {"tool": "check_disk", ...}                              │ │
│  │  ]}                                                         │ │
│  │                                                             │ │
│  │  [Tool Registry] 执行诊断工具                                 │ │
│  │  check_cpu → check_memory → check_disk                      │ │
│  │  输出: TaskResult (success, output, error)                   │ │
│  │                                                             │ │
│  │  [Reasoner] 分析执行结果                                      │ │
│  │  输入: 执行结果 + 当前上下文                                   │ │
│  │  AI 输出: {                                                  │ │
│  │    "analysis": "系统无法识别 'top' 命令...",                  │ │
│  │    "facts_extracted": ["系统无法识别 'top' 命令"],           │ │
│  │    "confidence_score": 0.6,                                 │ │
│  │    "hypothesis_updated": true,                              │ │
│  │    "new_hypothesis": "目标系统可能不是 Linux..."             │ │
│  │  }                                                          │ │
│  │                                                             │ │
│  │  [Context Manager] 更新上下文                                 │ │
│  │  - 添加新事实 (Fact.source = "check_cpu, check_memory...")   │ │
│  │  - 更新假设                                                  │ │
│  │  - 更新置信度                                                │ │
│  │                                                             │ │
│  │  [DecisionMaker] 决策是否继续                                 │ │
│  │  快速检查终止条件:                                            │ │
│  │  - 达到最大轮次? confidence >= 0.85?                         │ │
│  │  - 信息充足? 无新事实?                                        │ │
│  │  若不终止 → AI 决策: {"action": "CONTINUE"}                   │ │
│  │                                                             │ │
│  │  [Record] 记录本轮 AI 响应                                    │ │
│  │  ai_decisions.append({                                      │ │
│  │    "planner_response": "...",                               │ │
│  │    "reasoner_response": "...",                              │ │
│  │    "decision_response": "...",                              │ │
│  │    "confidence_score": 0.6                                  │ │
│  │  })                                                         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                              │                                   │
│                              ▼ (action == CONTINUE)              │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    Round 1-N (后续轮)                        │ │
│  │                                                             │ │
│  │  [Planner] 调整诊断计划                                       │ │
│  │  输入: 告警 + 当前上下文摘要 + 已收集事实 + 历史观察            │ │
│  │  AI 输出: 根据 Round 0 发现的问题调整任务                      │ │
│  │                                                             │ │
│  │  [Tool Registry] 执行新工具                                  │ │
│  │  可能执行: check_process, check_network, check_service...   │ │
│  │                                                             │ │
│  │  [Reasoner] 分析新结果                                        │ │
│  │  提取新事实 → 判断是否与假设矛盾 → 更新置信度                   │ │
│  │                                                             │ │
│  │  [DecisionMaker] 检查终止条件                                 │ │
│  │  confidence >= 0.85 或 no_new_facts → 终止                   │ │
│  │                                                             │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                              │                                   │
│                              ▼ (终止条件满足)                     │
│                                                                  │
│  [Report Generator] 生成最终报告                                  │
│  输入: 所有事实 + 最终假设 + 证据链 + 使用工具                      │
│  AI 输出: {                                                      │
│    "summary": "系统缺少关键命令工具...",                          │
│    "root_cause": "目标系统未安装 procps 包...",                   │
│    "evidence": [{"fact": "...", "source": "check_cpu...", ...}],│
│    "recommendations": ["安装 procps 包...", "检查 PATH..."],     │
│    "confidence_score": 0.85                                     │
│  }                                                              │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 6. 命令执行流程（安全机制）

```python
# 5.1 白名单验证
if command_name not in whitelist:
    return {"success": False, "error": "Command not in whitelist"}

# 5.2 参数规则获取
param_rules = cmd_config.get("params", {})
# 例如:
# params:
#   process_name:
#     type: alphanumeric
#     pattern: '^[\w\-]+$'

# 5.3 参数校验
def validate_params(params, param_rules):
    for param_name, value in params.items():
        rule = param_rules[param_name]
        
        # 类型检查
        if rule["type"] == "alphanumeric":
            if not re.match(rule["pattern"], value):
                return False
        
        # 范围检查 (integer)
        if rule["type"] == "integer":
            if not (rule["min"] <= value <= rule["max"]):
                return False

# 5.4 安全替换（防止命令注入）
def safe_replace(template, params, param_rules):
    for param_name, value in params.items():
        # 使用 shlex.quote() 安全引号包裹
        command = re.sub(
            r'\{' + param_name + r'\}',
            shlex.quote(str(value)),  # 防止注入
            template
        )
    return command

# 5.5 执行命令
subprocess.run(command, shell=True, capture_output=True, timeout=10)
```

### 7. 通知发送流程

```python
# 6.1 尝试主通道（用户告警 API）
result = notification_sender.send_report(alert_info, report_dict)

# 6.2 主通道失败 → Fallback 到飞书
if not result:
    result = feishu_sender.send(report_text)
```

### 8. 日志记录流程

```python
# 7.1 生成 JSON 日志文件
call_logger.log_session(
    task_id="a1b2c3d4",
    alert_data=原始告警数据,
    alert_info=解析后的告警信息,
    result={
        "session_id": "session_xxx",
        "rounds_used": 3,
        "tools_used": ["check_cpu", "check_memory"],
        "ai_decisions": [每轮 AI 响应详情],
        "report": {
            "diagnosis_summary": "...",
            "root_cause": "...",
            "evidence": [{"description": "...", "source": "check_cpu, ..."}],
            "recommendations": [...],
            "confidence_score": 0.85
        },
        "success": True
    }
)

# 7.2 保存到文件
logs/calls/a1b2c3d4.json
```

---

## 模块详解

### Webhook Receiver (`src/webhook/receiver.py`)

**职责**: 接收告警 HTTP 请求，异步调度处理

**核心组件**:
- `ThreadPoolExecutor`: 3 个工作线程并发处理告警
- `create_app()`: Flask 应用工厂函数

**关键路由**:
| 路由 | 功能 |
|------|------|
| `POST /webhook/alert` | 接收告警，立即返回 task_id，异步处理 |
| `GET /health` | 健康检查 |
| `GET /commands` | 返回可用诊断命令列表 |
| `GET /logs` | 列出最近调用日志 |
| `GET /logs/{task_id}` | 查询指定任务完整日志 |
| `GET /agent/status` | Agentic 模式状态 |
| `GET /agent/sessions` | 活跃推理会话列表 |

### Alert Parser (`src/parser/alert_parser.py`)

**职责**: 统一不同告警系统的格式

**支持的告警来源**:
| 来源 | 识别特征 | 字段映射 |
|------|----------|----------|
| Prometheus | `alerts` 数组 | `labels.alertname`, `labels.severity`, `labels.instance` |
| Zabbix | `subject` 字段 | `subject`, `priority`, `host`, `message` |
| Generic | 其他格式 | `alert_name`, `severity`, `instance`, `message` |

**主机字段提取优先级**:
系统自动从告警数据中提取主机信息，支持以下字段（按优先级排序）：
- 英文字段：`instance`, `host`, `hostname`, `ip`, `server`, `node`, `target`, `device_ip`, `server_ip`, `host_name`, `server_name`
- 中文字段：`主机`, `实例`
- 同时支持 Prometheus labels 和顶层字段

**AI 智能提取**:
如果以上字段均未匹配，系统会调用通义千问 AI 模型分析整个告警信息，智能判断告警主机名称或 IP 地址。

**输出格式**:
```json
{
  "source": "prometheus|zabbix|generic",
  "alert_name": "告警名称",
  "severity": "critical|warning|info",
  "instance": "告警主机",
  "summary": "告警描述",
  "timestamp": "ISO时间戳"
}
```

### Agentic Orchestrator (`src/runtime/orchestrator.py`)

**职责**: 协调多轮推理循环

**核心方法**:
- `process_alert(alert_info)`: 主入口，选择 Agentic 或简单模式
- `_process_agentic(alert_info)`: 执行多轮推理循环
- `_generate_report()`: 生成最终诊断报告
- `_build_evidence_chain()`: 构建证据链（包含事实来源）

**推理循环控制**:
```python
while session.current_round < max_rounds:
    # 超时检查
    if elapsed > reasoning_timeout:
        break
    
    # 执行一轮推理
    decision, observation, ai_responses = reasoning_engine.reason(session, context_manager)
    
    # 记录本轮 AI 响应
    all_ai_decisions.append({
        "planner_response": ai_responses["planner"],
        "reasoner_response": ai_responses["reasoner"],
        "decision_response": ai_responses["decision_maker"],
        "confidence_score": observation.confidence_score
    })
    
    # 终止判断
    if not decision.should_continue:
        break
    
    session.current_round += 1
```

### Reasoning Engine (`src/reasoning/engine.py`)

**职责**: 执行 Reason → Retrieve → Observe → Decide 四步推理

**三大组件**:

| 组件 | 功能 | 输入 | 输出 |
|------|------|------|------|
| **Planner** | 规划诊断任务 | 告警 + 上下文 + 工具描述 | `{"tasks": [{tool, parameters, priority}]}` |
| **Reasoner** | 分析执行结果 | 执行结果 + 当前假设 + 已收集事实 | `{"analysis", "facts_extracted", "confidence_score", "hypothesis_updated"}` |
| **DecisionMaker** | 决策是否继续 | 当前轮次 + 置信度 + 事实数量 | `{"action": "CONTINUE|CONCLUDE", "reasoning"}` |

**AI 调用流程**:
```python
def _call_ai(prompt):
    # 1. 记录请求提示词
    logger.info(f"[Planner] === 请求提示词 ===\n{prompt}\n=== 请求结束 ===")
    
    # 2. 调用通义千问 API
    response = Generation.call(
        model="qwen-turbo",
        messages=[{"role": "user", "content": prompt}],
        result_format='message'
    )
    
    # 3. 记录 AI 响应
    logger.info(f"[Planner] === AI响应 ===\n{response}\n=== 响应结束 ===")
    
    return response
```

### Session Manager (`src/session/manager.py`)

**职责**: 推理会话生命周期管理

**核心数据结构** (`src/session/state.py`):

```python
@dataclass
class SessionState:
    session_id: str
    alert_info: Dict[str, Any]
    current_round: int = 0
    max_rounds: int = 5
    status: SessionStatus  # INIT | RUNNING | COMPLETED | FAILED
    round_history: List[RoundRecord]  # 每轮推理记录

@dataclass
class RoundRecord:
    round_number: int
    reasoning: str  # 分析内容
    confidence_score: float
    new_facts_count: int
    ai_responses: Dict[str, str]  # planner/reasoner/decision_maker 响应
    started_at: datetime    # 本轮开始时间
    completed_at: datetime  # 本轮结束时间
    duration_seconds: float # 本轮耗时

@dataclass
class Task:
    task_id: str
    description: str
    tool_name: str
    parameters: Dict[str, Any]
    priority: int
```

### Context Manager (`src/context/manager.py`)

**职责**: 积累推理上下文（事实、假设、置信度）

**核心数据结构** (`src/context/types.py`):

```python
@dataclass
class Fact:
    content: str  # 事实内容
    source: str   # 来源工具名 (如 "check_cpu, check_memory")
    round_number: int

@dataclass
class Hypothesis:
    description: str  # 假设描述
    supporting_facts: List[str]
    confidence: float

@dataclass
class Observation:
    round_number: int
    analysis: str  # AI 分析内容
    confidence_score: float
    new_facts: List[Fact]
    is_sufficient: bool  # 信息是否充足
    raw_response: str  # AI 原始响应

@dataclass
class ReasoningContext:
    gathered_facts: List[Fact]  # 累积的所有事实
    hypotheses: List[Hypothesis]
    current_confidence: float
    observation_history: List[Observation]
```

**关键方法**:
- `add_observation(observation)`: 添加新观察，更新上下文
- `get_context_summary()`: 生成 AI 提示词用的上下文摘要
- `get_facts_list()`: 返回事实内容列表

### Tool Registry (`src/tools/registry.py`)

**职责**: 工具注册与执行中心

**核心机制**:
```python
class ToolRegistry:
    def register(tool: Tool):
        self._tools[tool.name] = tool
    
    def execute_tool(name: str, params: Dict) -> ToolResult:
        tool = self._tools[name]
        return tool.execute(params)
    
    def get_tools_description() -> str:
        # 生成 AI 可读的工具描述
        # 用于 Planner 提示词
```

**命令工具包装** (`src/tools/command_tool.py`):
```python
class CommandTool(Tool):
    def execute(params: Dict) -> ToolResult:
        # 调用 CommandRunner 安全执行
        result = command_runner.execute(self.name, params)
        return ToolResult(
            success=result["success"],
            output=result["output"],
            error=result["error"]
        )
```

### Command Runner (`src/executor/runner.py`)

**职责**: 安全执行白名单命令

**安全流程**:
```
┌─────────────────┐
│  接收执行请求    │
│  (command_name, │
│   params)       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐    否    ┌─────────────────┐
│ 白名单验证       │ ───────→ │ 返回错误         │
│ whitelist.exists│         │ "Not in whitelist"│
└────────┬────────┘         └─────────────────┘
         │ 是
         ▼
┌─────────────────┐    否    ┌─────────────────┐
│ 获取命令配置     │ ───────→ │ 返回错误         │
│ template, rules │         │ "Invalid params" │
└────────┬────────┘         └─────────────────┘
         │ 是
         ▼
┌─────────────────┐
│ 参数安全验证     │
│ - 类型检查      │
│ - 正则匹配      │
│ - 范围约束      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 安全模板替换     │
│ shlex.quote()   │  ← 防止命令注入
│ 包裹参数值      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 执行命令        │
│ subprocess.run  │
│ timeout=10s     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 返回结果        │
│ {success,      │
│  output[:500], │
│  error}        │
└─────────────────┘
```

### Report Generator

**职责**: 生成结构化诊断报告

**报告结构** (`src/report/types.py`):
```python
@dataclass
class EvidenceItem:
    description: str  # 事实描述
    source: str       # 来源工具 (如 "check_cpu")
    relevance: str    # 相关性说明
    timestamp: datetime

@dataclass
class CheckResult:
    name: str         # 检查项名称
    command: str      # 执行的命令
    status: str       # normal | warning | critical
    detail: str       # 详细结果
    threshold: str    # 阈值说明
    recommendation: str  # 建议

@dataclass
class LayerResult:
    layer_name: str   # 层名称 (系统资源层/进程服务层/网络连接层/应用日志层)
    layer_number: int # 层编号 (1-4)
    checks: List[CheckResult]
    summary: str

@dataclass
class Report:
    session_id: str
    alert_name: str
    instance: str
    severity: str
    diagnosis_summary: str  # 一句话摘要
    root_cause: str         # 根因分析
    evidence: List[EvidenceItem]  # 证据链
    recommendations: List[str]    # 建议措施
    confidence_score: float
    rounds_used: int
    tools_used: List[str]
    layer_results: List[LayerResult]  # 分层诊断结果
    risk_warnings: List[str]          # 风险警告
    hostname: str                     # 主机名
    os_version: str                   # 操作系统版本
    kernel_version: str               # 内核版本
    uptime: str                       # 运行时间
```

### Notification Sender (`src/notifier/sender.py`)

**职责**: 双通道通知发送

**发送策略**:
```
主通道 (用户告警 API)
     │
     │ 失败
     ▼
备用通道 (飞书 Webhook)
```

---

## 数据流转

### 一次告警处理的完整数据流

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          原始告警数据                                      │
│  {"alert_name": "HighCPU", "severity": "critical", "message": "CPU > 90%"} │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ POST /webhook/alert
┌──────────────────────────────────────────────────────────────────────────┐
│                          Webhook 接收                                     │
│  - task_id = "a1b2c3d4"                                                   │
│  - 三层安全验证: IP白名单 → Token认证 → HMAC签名                           │
│  - 立即响应: {"status": "accepted", "task_id": "a1b2c3d4"}                │
│  - 异步提交: executor.submit(process_alert_async, ...)                   │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ parse_alert()
┌──────────────────────────────────────────────────────────────────────────┐
│                          标准化告警信息                                    │
│  {                                                                        │
│    "source": "generic",                                                   │
│    "alert_name": "HighCPU",                                               │
│    "severity": "critical",                                                │
│    "instance": "Unknown",                                                 │
│    "summary": "CPU使用率超过90%",                                          │
│    "timestamp": "2026-05-22T15:00:00"                                     │
│  }                                                                        │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ 缓存检查
┌──────────────────────────────────────────────────────────────────────────┐
│                          Diagnosis Cache                                  │
│  - 查询: alert_type = "HighCPU"                                           │
│  - 命中 → 直接返回缓存结果，跳过推理                                        │
│  - 未命中 → 继续                                                          │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │ 未命中
                              ▼ 场景路由
┌──────────────────────────────────────────────────────────────────────────┐
│                          Scene Router                                     │
│  - 匹配关键词: "CPU" → scene_name = "cpu_alert"                           │
│  - 策略: resource_first (优先检查系统资源层)                                │
│  - 场景提示传递给 Planner                                                  │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ Agentic 模式
┌──────────────────────────────────────────────────────────────────────────┐
│                          Session 创建                                     │
│  - session_id: "session_xxx"                                              │
│  - current_round: 0                                                       │
│  - max_rounds: 5                                                          │
│  - status: RUNNING                                                        │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ Round 0
┌──────────────────────────────────────────────────────────────────────────┐
│                          Planner 规划                                     │
│  Prompt: 告警信息 + 场景提示 + 4层诊断策略 + 工具描述                        │
│  AI Response: {                                                           │
│    "tasks": [                                                             │
│      {"tool": "check_cpu", "parameters": {}, "priority": 1},             │
│      {"tool": "check_memory", "parameters": {}, "priority": 2}           │
│    ],                                                                     │
│    "hypothesis": "CPU资源耗尽可能导致...",                                 │
│    "reasoning": "首先检查 CPU..."                                         │
│  }                                                                        │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ 执行工具
┌──────────────────────────────────────────────────────────────────────────┐
│                          Tool Registry 执行                               │
│  check_cpu → CommandRunner → "top -b -n 1 | head -20"                    │
│  输出: "CPU usage: 45%..."                                                │
│                                                                          │
│  check_memory → CommandRunner → "free -h"                                │
│  输出: "Mem: 8G total, 2G used..."                                       │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ Reasoner 分析
┌──────────────────────────────────────────────────────────────────────────┐
│                          Reasoner 分析                                    │
│  Prompt: 执行结果 + 当前假设                                               │
│  AI Response: {                                                           │
│    "analysis": "CPU 使用率正常，内存使用适中...",                           │
│    "facts_extracted": [                                                   │
│      "CPU 使用率 45%",                                                     │
│      "内存使用 2G/8G"                                                      │
│    ],                                                                     │
│    "confidence_score": 0.4,                                               │
│    "hypothesis_updated": true,                                            │
│    "new_hypothesis": "CPU 和内存正常，可能其他问题..."                      │
│  }                                                                        │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ Context 更新
┌──────────────────────────────────────────────────────────────────────────┐
│                          Context Manager 更新                             │
│  gathered_facts: [                                                        │
│    Fact(content="CPU使用率45%", source="check_cpu, check_memory"),        │
│    Fact(content="内存使用2G/8G", source="check_cpu, check_memory")        │
│  ]                                                                        │
│  current_hypothesis: "CPU和内存正常，可能其他问题..."                       │
│  current_confidence: 0.4                                                  │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ DecisionMaker 决策
┌──────────────────────────────────────────────────────────────────────────┐
│                          DecisionMaker                                    │
│  快速检查: confidence(0.4) < 0.85 → 继续                                  │
│  AI Response: {"action": "CONTINUE", "reasoning": "需要更多信息..."}       │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ 记录 AI 决策
┌──────────────────────────────────────────────────────────────────────────┐
│                          AI 决策记录                                       │
│  ai_decisions.append({                                                    │
│    "round": 0,                                                            │
│    "planner_response": "完整的 Planner AI 响应 JSON",                     │
│    "reasoner_response": "完整的 Reasoner AI 响应 JSON",                   │
│    "decision_response": "完整的 Decision AI 响应 JSON",                   │
│    "confidence_score": 0.4                                                │
│  })                                                                       │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ Round 1-N (循环继续)
                    ┌─────────┴─────────┐
                    │                   │
                    ▼                   ▼
              [继续推理]          [终止条件满足]
                    │                   │
                    │                   ▼
                    │         ┌─────────────────┐
                    │         │ 生成最终报告    │
                    │         │ - 调用 AI 总结  │
                    │         │ - 构建证据链    │
                    │         └────────┬────────┘
                    │                  │
                    └──────────────────┘
                              │
                              ▼ 生成报告
┌──────────────────────────────────────────────────────────────────────────┐
│                          Final Report                                     │
│  {                                                                        │
│    "diagnosis_summary": "系统缺少关键命令工具...",                          │
│    "root_cause": "未安装 procps 包...",                                    │
│    "evidence": [                                                          │
│      {                                                                    │
│        "description": "系统无法识别 'top' 命令",                           │
│        "source": "check_cpu",       ← 事实来源工具                         │
│        "relevance": "无法获取 CPU 信息"                                    │
│      }                                                                    │
│    ],                                                                     │
│    "recommendations": ["安装 procps 包"],                                  │
│    "confidence_score": 0.85                                               │
│  }                                                                        │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ 发送通知
┌──────────────────────────────────────────────────────────────────────────┐
│                          Notification                                     │
│  主通道: 用户告警 API (带完整报告)                                          │
│  备用通道: 飞书 Webhook                                                    │
└─────────────────────────────┬────────────────────────────────────────────┘
                              │
                              ▼ 记录日志
┌──────────────────────────────────────────────────────────────────────────┐
│                          JSON 日志文件                                     │
│  logs/calls/a1b2c3d4.json                                                 │
│  {                                                                        │
│    "task_id": "a1b2c3d4",                                                 │
│    "session_id": "session_xxx",                                           │
│    "timestamp": "2026-05-22T15:00:30",                                    │
│    "mode": "agentic",                                                     │
│    "alert": {...原始告警...},                                              │
│    "agentic_result": {                                                    │
│      "rounds_used": 3,                                                    │
│      "tools_used": ["check_cpu", "check_memory", ...],                   │
│      "success": true                                                      │
│    },                                                                     │
│    "ai_decisions": [                                                      │
│      {"round": 0, "planner_response": "...", ...},                        │
│      {"round": 1, "planner_response": "...", ...},                        │
│      {"round": 2, "planner_response": "...", ...}                         │
│    ],                                                                     │
│    "report": {...完整诊断报告...}                                          │
│  }                                                                        │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 快速开始

### 1. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`：
```
DASHSCOPE_API_KEY=your_qwen_api_key
ALERT_API_URL=http://your-alert-api/receive
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxx
```

### 3. 可选配置（按需修改）

以下配置文件可根据实际需求调整，所有文件位于 `config/` 目录下：

| 配置文件 | 用途 | 何时需要修改 |
|----------|------|-------------|
| `config/settings.yaml` | 主配置：Agentic 推理参数、Webhook 端口、通知通道、日志级别 | 调整推理轮次、超时时间、端口号 |
| `config/commands.yaml` | 命令白名单：定义所有可执行的诊断命令及参数规则 | 新增/禁用诊断命令、调整参数校验规则 |
| `config/verification.yaml` | 验证阈值：CPU/内存/磁盘/IO 等指标的告警阈值 | 调整正常/警告/严重三级阈值 |

> **PyInstaller 打包部署注意**：编译后的 `ops-agent` 二进制文件已内置默认配置。
> 部署后如需修改配置，只需在 `ops-agent` 同级目录创建 `config/` 文件夹，
> 放入需要覆盖的 YAML 文件即可，**无需重新编译**。程序会优先加载外部配置，未放入的文件自动使用内置默认值。

**常用配置项速查**：

```yaml
# config/settings.yaml - Agentic 推理参数
agentic:
  enabled: true              # 是否启用多轮推理（false 则降级为单轮模式）
  max_rounds: 5              # 最大推理轮次
  confidence_threshold: 0.85 # 置信度阈值，达到后自动终止
  reasoning_timeout: 60      # 单次推理超时（秒）

# config/settings.yaml - Webhook 安全
webhook:
  host: 0.0.0.0
  port: 9120
  allowed_ips:               # IP 白名单（留空则不限制）
    - "10.0.0.0/8"
    - "172.16.0.0/12"
api_token: "${API_TOKEN}"    # API 认证 Token（不设置则不启用认证）

# config/settings.yaml - 命令执行限制
executor:
  timeout: 60                # 单条命令执行超时（秒）
  max_output_length: 2000    # 命令输出最大字符数
```

```yaml
# config/commands.yaml - 命令白名单示例
commands:
  check_cpu:
    template: "top -b -n 1 | head -20"
    description: "检查CPU使用情况"
    # params 可选，定义参数校验规则
  check_process:
    template: "ps aux | grep {process_name}"
    description: "检查指定进程"
    params:
      process_name:
        type: alphanumeric
        pattern: '^[\w\-]+$'
```

```yaml
# config/verification.yaml - 阈值配置示例
verifications:
  check_cpu:
    thresholds:
      normal:   {max: 70, description: "正常"}
      warning:  {min: 70, max: 90, description: "偏高，需关注"}
      critical: {min: 90, max: 100, description: "严重，需立即处理"}
```

**安全相关可选配置**：

| 配置项 | 位置 | 说明 |
|--------|------|------|
| IP 白名单 | `config/settings.yaml` → `webhook.allowed_ips` | 限制允许调用 Webhook 的 IP 范围，支持 CIDR |
| IP 白名单（环境变量） | 环境变量 `ALLOWED_IPS` | 逗号分隔的 IP/CIDR 列表，与 settings.yaml 取**并集** |
| API Token | 环境变量 `API_TOKEN` | 保护 `/logs`、`/commands` 等查询接口 |
| Webhook 签名 | 环境变量 `WEBHOOK_SIGNING_SECRET` | 启用 HMAC-SHA256 请求签名验证，请求需携带 `X-Signature` 头 |
| 命令白名单 | `config/commands.yaml` | 只有在此文件中定义的命令才能被执行 |
| 参数校验规则 | `config/commands.yaml` → 每个命令的 `params` | 限制参数类型（alphanumeric/integer/hostname/path）和正则匹配 |

> **IP 白名单合并规则**：`settings.yaml` 的 `allowed_ips` 和环境变量 `ALLOWED_IPS` 取**并集**。
> 例如 `settings.yaml` 配了 `10.0.0.0/8`，`.env` 配了 `ALLOWED_IPS=192.168.1.100`，
> 则 `10.0.0.0/8` 和 `192.168.1.100` 都允许访问。两者都为空时才不限制。

### 4. 启动服务

```bash
python -m src.main
```

启动时会自动执行自检（Python 版本、依赖、API Key、系统工具等），自检失败则拒绝启动。

服务启动后访问 `http://localhost:9120`

> **⚠️ 防火墙放行**：OpsAgent 默认监听 **9120** 端口，请确保防火墙已放行该端口，
> 否则外部告警系统无法推送 Webhook 请求。
>
> ```bash
> # firewalld (CentOS 7/8, RHEL, Fedora)
> firewall-cmd --add-port=9120/tcp --permanent
> firewall-cmd --reload
>
> # iptables
> iptables -A INPUT -p tcp --dport 9120 -j ACCEPT
> service iptables save
>
> # ufw (Ubuntu/Debian)
> ufw allow 9120/tcp
>
> # 云服务器安全组
> # 登录云控制台 → 安全组规则 → 入方向 → 添加 TCP 9120
> ```

### 5. 测试告警

```bash
# 基本告警
curl -X POST http://localhost:9120/webhook/alert \
  -H "Content-Type: application/json" \
  -d '{"alert_name": "HighCPU", "severity": "critical", "message": "CPU使用率超过90%"}'

# 包含主机信息的告警 (推荐)
curl -X POST http://localhost:9120/webhook/alert \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-token" \
  -d '{"alert_name": "HighCPU", "severity": "critical", "instance": "192.168.1.100", "message": "CPU使用率超过90%"}'
```

### 6. 查看日志

```bash
# 查看调用日志列表
curl http://localhost:9120/logs

# 查看具体任务日志
curl http://localhost:9120/logs/{task_id}

# 或直接查看 JSON 文件
cat logs/calls/{task_id}.json
```

---

## 配置说明

### settings.yaml 主配置

```yaml
# AI 配置
ai:
  api_key: ${DASHSCOPE_API_KEY}  # 从环境变量读取
  model: qwen-turbo              # 通义千问模型

# Agentic 多轮推理配置
agentic:
  enabled: true                  # 启用多轮推理
  max_rounds: 5                  # 最大推理轮次
  confidence_threshold: 0.85     # 置信度终止阈值
  reasoning_timeout: 60          # 推理超时(秒)
  termination_conditions:
    max_rounds_reached: true
    sufficient_information: true
    no_new_information: true
  fallback:
    on_error: default_commands   # 错误降级策略

# Webhook 配置
webhook:
  host: 0.0.0.0
  port: 9120

# API认证token (可选，用于保护查询接口)
# 设置后，请求需要携带 Authorization: Bearer <token> 或 query参数 ?token=<token>
# 不设置则不启用认证
api_token: "${API_TOKEN}"

# 通知配置
notification:
  primary:
    type: api
    url: ${ALERT_API_URL}
  fallback:
    type: feishu
    webhook_url: ${FEISHU_WEBHOOK_URL}

# 日志配置
logging:
  level: INFO
  file: logs/agent.log
```

### 环境变量 (.env)

| 变量 | 说明 | 必需 |
|------|------|------|
| `DASHSCOPE_API_KEY` | 通义千问 API 密钥 | ✓ |
| `ALERT_API_URL` | 用户告警接收 API | ✗ |
| `FEISHU_WEBHOOK_URL` | 飞书机器人 Webhook | ✗ |
| `API_TOKEN` | API 接口认证 Token | ✗ |

---

## 命令白名单

### commands.yaml 结构

```yaml
commands:
  check_cpu:                      # 命令名（工具名）
    template: "top -b -n 1 | head -20"  # 命令模板
    description: "检查CPU使用情况"       # 工具描述（AI可见）
    params:                        # 参数定义（可选）
      process_name:                # 参数名
        type: alphanumeric         # 类型: alphanumeric | integer | hostname | path
        pattern: '^[\w\-]+$'       # 正则验证
        min: 1                     # 最小值（integer）
        max: 100                   # 最大值（integer）
        default: "nginx"           # 默认值
```

### 命令分类（100+ 诊断命令）

| 分类 | 命令示例 | 说明 |
|------|----------|------|
| **系统基础** | `check_cpu`, `check_memory`, `check_disk`, `check_system_load` | CPU/内存/磁盘/负载 |
| **进程管理** | `check_process`, `check_top_processes`, `check_zombie_processes` | 进程检查 |
| **网络诊断** | `check_network`, `check_ping`, `check_dns`, `check_http_response` | 网络/HTTP/DNS |
| **服务管理** | `check_service_status`, `check_service_logs` | Systemd 服务 |
| **日志检查** | `check_system_log`, `check_kernel_log`, `check_auth_log` | 系统日志 |
| **文件系统** | `check_file_permissions`, `check_large_files` | 文件分析 |
| **安全审计** | `check_login_history`, `check_ssh_config` | 安全检查 |
| **数据库** | `check_mysql_status`, `check_redis_status` | MySQL/Redis |
| **Web服务** | `check_nginx_*`, `check_php_*` | Nginx/PHP 日志 |
| **容器** | `check_docker_containers`, `check_docker_logs` | Docker |
| **Java** | `check_java_processes`, `check_jvm_memory` | JVM |
| **性能分析** | `check_sar_*` | sar 性能分析 |

### 添加新命令

```yaml
commands:
  check_custom_service:
    template: "systemctl status {service_name}"
    description: "检查自定义服务状态"
    params:
      service_name:
        type: alphanumeric
        pattern: '^[\w\-]+$'
```

---

## 安全机制

### API 认证

系统支持可选的 API Token 认证，保护查询接口：

**配置方式**:
```yaml
# config/settings.yaml
api_token: "${API_TOKEN}"  # 从环境变量读取
```

**认证方式**:
```bash
# Header 方式
curl -H "Authorization: Bearer your-token" http://localhost:9120/logs

# Query 参数方式
curl "http://localhost:9120/logs?token=your-token"
```

**认证范围**:
| 接口 | 是否需要认证 |
|------|-------------|
| `/webhook/alert` | ✓ 需要认证 |
| `/health` | ✗ 无需认证 |
| `/commands` | ✓ 需要认证 |
| `/logs` | ✓ 需要认证 |
| `/logs/{task_id}` | ✓ 需要认证 |
| `/agent/status` | ✓ 需要认证 |
| `/agent/sessions` | ✓ 需要认证 |

**注意**: 不配置 `API_TOKEN` 时，系统不启用认证。

### 三层防护

```
┌─────────────────────────────────────────────────────────────────┐
│                    第一层: 白名单限制                             │
│                                                                 │
│  - 只有 commands.yaml 中定义的命令可执行                          │
│  - 命令名必须完全匹配                                             │
│  - 未知命令返回 "Command not in whitelist"                       │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    第二层: 参数类型验证                            │
│                                                                 │
│  类型检查:                                                       │
│  - alphanumeric: 只允许字母数字下划线                             │
│  - integer: 数值范围检查 (min/max)                               │
│  - hostname: 主机名格式                                          │
│  - path: 文件路径（限制在指定目录）                               │
│                                                                 │
│  正则匹配:                                                       │
│  - 每个参数定义 pattern 正则表达式                                │
│  - 不匹配正则的值直接拒绝                                         │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    第三层: 安全替换                               │
│                                                                 │
│  - 使用 shlex.quote() 包裹参数值                                  │
│  - 防止命令注入: ; | & $ ` > < 等危险字符被转义                    │
│  - 参数替换使用正则精确匹配 {param_name}                           │
└─────────────────────────────────────────────────────────────────┘
```

### 命令注入防护示例

```python
# 危险输入
params = {"process_name": "nginx; rm -rf /"}

# 安全替换后
template = "ps aux | grep {process_name}"
# shlex.quote("nginx; rm -rf /") → "'nginx; rm -rf /'"
# 最终命令: ps aux | grep 'nginx; rm -rf /'
# 危险命令被包裹成普通字符串，不会执行
```

---

## 日志记录

### JSON 调用日志结构

```json
{
  "task_id": "a1b2c3d4",
  "session_id": "session_xxx",
  "timestamp": "2026-05-22T15:00:30.123456",
  "mode": "agentic",
  
  "alert": {
    "raw_data": {"alert_name": "HighCPU", ...},
    "parsed_info": {"source": "generic", "alert_name": "HighCPU", ...}
  },
  
  "agentic_result": {
    "rounds_used": 3,
    "tools_used": ["check_cpu", "check_memory", "check_disk"],
    "success": true
  },
  
  "ai_decisions": [
    {
      "round": 1,
      "planner_response": "完整的 Planner AI 响应 JSON...",
      "reasoner_response": "完整的 Reasoner AI 响应 JSON...",
      "decision_response": "完整的 DecisionMaker AI 响应 JSON...",
      "observation_analysis": "本轮分析摘要",
      "confidence_score": 0.6
    },
    {
      "round": 2,
      "planner_response": "...",
      "reasoner_response": "...",
      "confidence_score": 0.85
    }
  ],
  
  "report": {
    "diagnosis_summary": "系统缺少关键命令工具...",
    "root_cause": "未安装 procps 包...",
    "confidence_score": 0.85,
    "evidence": [
      {
        "description": "系统无法识别 'top' 命令",
        "source": "check_cpu",
        "relevance": "无法获取 CPU 信息"
      }
    ],
    "recommendations": ["安装 procps 包"]
  },
  
  "status": "completed"
}
```

### AI 决策审计

每轮推理完整记录：
- **planner_response**: 任务规划的完整 AI 响应
- **reasoner_response**: 结果分析的完整 AI 响应
- **decision_response**: 决策的完整 AI 响应
- **confidence_score**: 本轮置信度

### 证据来源追溯

每个证据记录来源工具：
```json
{
  "description": "CPU 使用率 45%",
  "source": "check_cpu",
  "relevance": "确认 CPU 状态正常"
}
```

---

## API接口

| 接口 | 方法 | 说明 | IP白名单 | Token | 示例 |
|------|------|------|----------|-------|------|
| `/webhook/alert` | POST | 接收告警 | ✓ | ✓ | `{"alert_name": "HighCPU"}` |
| `/health` | GET | 健康检查 | ✓ | ✗ | `{"status": "healthy"}` |
| `/commands` | GET | 可用命令列表 | ✓ | ✓ | `{"commands": ["check_cpu", ...]}` |
| `/logs` | GET | 调用日志列表 | ✓ | ✓ | `{"logs": ["a1b2c3d4.json", ...]}` |
| `/logs/{task_id}` | GET | 查询任务日志 | ✓ | ✓ | 返回完整 JSON |
| `/agent/status` | GET | Agentic 状态 | ✓ | ✓ | `{"enabled": true, "max_rounds": 5}` |
| `/agent/sessions` | GET | 活跃会话列表 | ✓ | ✓ | `{"sessions": [...]}` |

### IP白名单配置

支持 CIDR 格式网段匹配：

```yaml
webhook:
  port: 9120
  host: "0.0.0.0"
  allowed_ips:  # IP白名单 (可选)
    - "127.0.0.1"        # 本地
    - "192.168.100.0/24" # 内网网段
    - "10.0.0.10"        # 单个IP
```

验证失败返回：
- IP不在白名单：`403 Forbidden`
- Token无效：`401 Unauthorized`

---

## 部署指南

### 一键安装（推荐）

在目标 CentOS 7+ / Ubuntu 服务器上执行：

```bash
curl -fsSL https://raw.githubusercontent.com/opszhu/ops-agent/main/deploy/quick-install.sh | sudo bash
```

脚本会自动完成：系统检测 → 下载最新 Release → 配置环境变量 → 安装 systemd 服务。

> **注意**：一键安装依赖 GitHub Release 中预编译的二进制文件。
> 如需指定版本：`curl ... | sudo bash -s v1.0.0`

### 手动部署（离线安装）

适用于无法访问外网或 GitHub 的服务器环境。

**步骤 1：在有网络的机器上下载部署包**

从 [GitHub Releases](https://github.com/opszhu/ops-agent/releases) 下载 `ops-agent-deploy.tar.gz`，或使用 Docker 自行编译：

```bash
# 方式A：直接下载预编译包
wget https://github.com/opszhu/ops-agent/releases/latest/download/ops-agent-deploy.tar.gz

# 方式B：Docker 编译（生成兼容 CentOS 7 的二进制）
docker build -t ops-agent-builder-centos7 -f Dockerfile.centos7 .
mkdir -p dist
docker run --rm -v "$(pwd)/dist:/dist" ops-agent-builder-centos7
# 然后用 deploy/package.sh 打包
bash deploy/package.sh
```

**步骤 2：将部署包传输到目标服务器**

```bash
scp ops-agent-deploy.tar.gz root@目标服务器:/tmp/
```

**步骤 3：在目标服务器上离线安装**

```bash
ssh root@目标服务器
cd /tmp
tar -xzf ops-agent-deploy.tar.gz
cd ops-agent-deploy
vi .env          # 填入 DASHSCOPE_API_KEY 等配置
sudo ./install.sh install
```

> **离线安装无需任何网络**，部署包已包含完整的可执行程序和配置文件。
> 安装后 OpsAgent 仅需访问通义千问 API（`dashscope.aliyuncs.com`），无需访问 GitHub。

### PyInstaller 打包

```bash
pip install pyinstaller
pyinstaller --onefile src/main.py --name ops-agent
```

### CentOS 7 兼容打包 (GLIBC 2.17+)

使用 Docker 编译兼容 CentOS 7/Debian 8+ 的单文件可执行程序：

```bash
# 构建 Docker 镜像 (Python 3.9 + GLIBC 2.17)
docker build -t ops-agent-builder-centos7 -f Dockerfile.centos7 .

# 提取可执行文件
mkdir -p dist
docker run --rm -v "$(pwd)/dist:/dist" ops-agent-builder-centos7

# 输出: dist/ops-agent (约 24MB)
```

编译后的程序兼容：
- CentOS 7 (GLIBC 2.17)
- Debian 8+ (GLIBC 2.19+)
- Ubuntu 14.04+ (GLIBC 2.19+)
- RHEL 7+ (GLIBC 2.17)

> **配置更新策略**：打包时 `config/` 目录会作为**默认配置**打入二进制文件。
> 部署后只需在 `ops-agent` 同级目录创建 `config/` 文件夹，放入同名 YAML 文件即可覆盖默认配置，
> **无需重新编译**。详见下方 [部署目录结构](#部署目录结构)。

### 部署目录结构

```
/opt/ops-agent/
├── ops-agent              # 编译后的可执行文件
├── .env                   # 环境变量（DASHSCOPE_API_KEY 等）
├── config/                # 外部配置目录（可选，覆盖内置默认配置）
│   ├── settings.yaml      # 系统配置（白名单、端口、Agentic 参数等）
│   ├── commands.yaml      # 命令白名单（增删诊断命令）
│   └── verification.yaml  # 验证阈值（CPU/内存/磁盘告警阈值）
└── logs/                  # 日志目录（自动创建）
    └── calls/             # 调用日志
```

> **配置加载优先级**：`config/*.yaml`（外部） > 打包内置默认配置。
> 只需把需要修改的 YAML 文件放入 `config/` 目录即可覆盖，未放入的文件自动使用内置默认值。

### systemd 服务

```ini
[Unit]
Description=OpsAgent - 服务器告警智能诊断系统
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/ops-agent
ExecStart=/opt/ops-agent/ops-agent
Restart=always
RestartSec=5

# 环境变量（也可通过 .env 文件配置）
Environment="DASHSCOPE_API_KEY=your_key_here"

[Install]
WantedBy=multi-user.target
```

部署步骤：

```bash
# 1. 创建目录结构
mkdir -p /opt/ops-agent/config /opt/ops-agent/logs

# 2. 放入可执行文件
cp dist/ops-agent /opt/ops-agent/

# 3. 放入外部配置文件（按需覆盖默认值）
cp config/settings.yaml /opt/ops-agent/config/    # 可选
cp config/commands.yaml /opt/ops-agent/config/    # 可选
cp config/verification.yaml /opt/ops-agent/config/ # 可选

# 4. 配置环境变量
cp .env.example /opt/ops-agent/.env
vim /opt/ops-agent/.env   # 填入 DASHSCOPE_API_KEY 等

# 5. 安装 systemd 服务
cp ops-agent.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable ops-agent
systemctl start ops-agent
```

### Docker 部署

> **⚠️ 重要提示**：OpsAgent 需要诊断宿主机系统状态（CPU、内存、进程、磁盘、网络等），
> 因此 Docker 容器必须以特权模式运行，并挂载宿主机的关键目录。
> 如果仅按普通方式 `docker run`，容器内只能看到容器自身的资源，无法诊断宿主机问题。

**docker-compose.yaml**（推荐）：

```yaml
version: '3.8'
services:
  ops-agent:
    image: ops-agent:latest
    container_name: ops-agent
    restart: always
    pid: "host"                    # 共享宿主机 PID 命名空间（才能看到宿主机进程）
    network_mode: "host"           # 共享宿主机网络（才能检查宿主机端口/连接/防火墙）
    privileged: true               # 特权模式（才能访问 iptables、dmesg、sysctl 等）
    volumes:
      - /proc:/proc:ro             # 宿主机 /proc（CPU/内存/进程信息）
      - /sys:/sys:ro               # 宿主机 /sys（内核参数、设备信息）
      - /dev:/dev:ro               # 宿主机 /dev（磁盘设备）
      - /var/log:/var/log:ro       # 宿主机日志目录
      - /etc:/etc:ro               # 宿主机配置目录（systemd、cron 等）
      - /var/run/docker.sock:/var/run/docker.sock:ro  # Docker socket（如需检查容器）
      - ./logs:/app/logs           # 本地日志持久化
      - ./.env:/app/.env:ro        # 环境变量配置
    environment:
      - TZ=Asia/Shanghai
```

**手动 docker run**：

```bash
docker run -d \
  --name ops-agent \
  --restart always \
  --pid=host \
  --network=host \
  --privileged \
  -v /proc:/proc:ro \
  -v /sys:/sys:ro \
  -v /dev:/dev:ro \
  -v /var/log:/var/log:ro \
  -v /etc:/etc:ro \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/.env:/app/.env:ro \
  ops-agent:latest
```

**各挂载项说明**：

| 挂载项 | 用途 | 只读 | 必需 |
|--------|------|------|------|
| `/proc:/proc` | 读取宿主机 CPU、内存、进程、负载等信息 | ✓ | ✓ |
| `/sys:/sys` | 读取内核参数、设备信息 | ✓ | ✓ |
| `/dev:/dev` | 访问磁盘设备（`df`、`iostat` 等需要） | ✓ | ✓ |
| `/var/log:/var/log` | 读取系统和应用日志 | ✓ | ✓ |
| `/etc:/etc` | 读取 systemd 配置、cron 任务等 | ✓ | ✗ |
| `/var/run/docker.sock` | 检查宿主机 Docker 容器状态 | ✓ | ✗ |
| `--pid=host` | 共享宿主机进程空间，`ps`/`top` 才能看到宿主机进程 | - | ✓ |
| `--network=host` | 共享宿主机网络，`ss`/`iptables`/`ip` 才能检查宿主机网络 | - | ✓ |
| `--privileged` | 允许访问 `dmesg`、`iptables`、`sysctl` 等特权命令 | - | ✓ |

> **安全提醒**：`--privileged` 和 `--pid=host` 赋予了容器较高的权限。
> 建议仅在受信任的内网环境中使用，并通过 IP 白名单 + API Token + HMAC 签名
> 保护 Webhook 接口。如果对安全性有更高要求，推荐使用 **systemd 部署**方式。

---

## 测试

```bash
pytest tests/ -v
```

---

## License

MIT
