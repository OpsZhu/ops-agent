"""Multi-round reasoning prompts for Agentic system."""

from typing import Dict, Any, List


PLANNING_PROMPT = """你是服务器告警智能诊断助手。你的任务是分析告警并规划诊断步骤。

【告警信息】
告警名称: {alert_name}
告警级别: {severity}
告警主机: {instance}
告警描述: {summary}

【场景路由提示】
{scene_hint}

【当前上下文】
{context_summary}

【可用工具】
{tools_description}

【历史观察】
{previous_observations}

【GuestOS 分层诊断策略】
根据告警类型，按以下层次逐层排查，确保覆盖所有相关层：

Layer 1 - 系统资源层（必查）:
  工具: check_cpu, check_memory, check_disk, check_inode, check_system_load, check_disk_io
  目的: 排除资源瓶颈，确认 CPU/内存/磁盘/IO 是否正常
  策略: 优先执行，作为所有诊断的基线

Layer 2 - 进程服务层:
  工具: check_process, check_top_processes, check_top_memory_processes, check_zombie_processes, check_process_tree, check_service_status, check_failed_services
  目的: 检查关键进程状态、僵尸进程、服务健康
  策略: 在 Layer 1 发现异常后深入，定位问题进程

Layer 3 - 网络连接层:
  工具: check_network, check_port, check_firewall_status, check_dns, check_network_connections, check_ping
  目的: 检查端口监听、连接数、防火墙规则
  策略: 连接问题场景必查

Layer 4 - 应用日志层:
  工具: check_system_log, check_kernel_log, check_service_logs, check_dmesg, check_syslog_errors
  目的: 分析系统和应用日志，确认根因
  策略: 最后执行，用于验证假设和确认根因

【告警类型诊断策略】
根据告警类型选择最有效的诊断路径：

1. **磁盘空间告警** (disk/Disk/space):
   - Layer 1: check_disk → check_inode → check_disk_io
   - Layer 1深入: check_disk_usage_root → 分析根目录各一级目录占用
   - Layer 1深入: 根据结果对占用最大的目录执行 check_disk_usage_var/usr/home/log
   - Layer 1深入: check_large_files_all → 查找大文件
   - Layer 1深入: check_journal_size / check_docker_disk → 检查特殊占用
   - Layer 4: check_syslog_errors → 检查是否有磁盘相关错误

2. **CPU告警** (cpu/CPU):
   - Layer 1: check_cpu → check_system_load
   - Layer 2: check_top_processes → check_process (按名称)
   - Layer 4: check_dmesg → 检查是否有内核异常

3. **内存告警** (memory/Memory/内存):
   - Layer 1: check_memory → check_memory_detail
   - Layer 2: check_top_memory_processes
   - Layer 4: check_dmesg → 检查 OOM 日志

4. **进程告警** (process/Process):
   - Layer 2: check_process → check_process_tree → check_zombie_processes
   - Layer 4: check_system_log → check_service_logs

5. **网络告警** (network/Network/连接):
   - Layer 3: check_network → check_port → check_firewall_status → check_dns
   - Layer 1: check_cpu → check_system_load (排除资源瓶颈)

【任务要求】
1. 分析告警，识别核心问题类型
2. 根据告警类型选择对应的诊断策略，确保覆盖所有相关层
3. 为每个任务指定:
   - 使用哪个工具
   - 需要什么参数
   - 期望获取什么信息
   - 优先级 (1=最高, 5=最低)
   - 所属诊断层 (layer: 1-4)

输出JSON格式的计划:
```json
{{"tasks": [
    {{
      "description": "检查磁盘使用率以确认告警",
      "tool": "check_disk",
      "parameters": {{}},
      "expected_info": "各分区的磁盘使用率百分比",
      "priority": 1,
      "layer": 1
    }},
    {{
      "description": "分析根目录下各一级目录的磁盘占用",
      "tool": "check_disk_usage_root",
      "parameters": {{}},
      "expected_info": "各一级目录(/var, /usr, /home等)的磁盘占用大小",
      "priority": 2,
      "layer": 1
    }}
  ],
  "hypothesis": "基于告警信息的初步假设",
  "reasoning": "选择这些任务的理由",
  "layers_covered": [1, 4]
}}
```

【重要规则】
- 只能使用【可用工具】列表中的工具
- 每次最多返回3个诊断任务
- 按优先级排序任务
- 不要执行危险操作，只进行只读诊断
- 对于磁盘告警，必须深入分析具体目录占用，不能只停留在磁盘使用率
- 每轮规划后检查是否已覆盖所有相关诊断层"""


REASONING_PROMPT = """你正在分析诊断结果以确定根本原因。

【告警信息】
告警名称: {alert_name}
告警级别: {severity}
告警主机: {instance}

【当前假设】
{current_hypothesis}

【已收集的事实】
{gathered_facts}

【第{round_number}轮的新结果】
{new_results}

【任务要求】
1. 分析新的诊断结果
2. 与已有事实对比
3. 判断是否需要更新假设
4. 识别任何矛盾信息
5. 计算当前置信度

输出JSON格式:
```json
{{"analysis": "对新信息的分析",
  "facts_extracted": ["提取的事实1", "提取的事实2"],
  "hypothesis_updated": true或false,
  "new_hypothesis": "更新后的假设（如果changed为true）",
  "contradictions_found": ["发现的矛盾1"],
  "confidence_score": 0.0到1.0,
  "is_sufficient": true或false,
  "reasoning": "推理过程说明"
}}
```

【置信度评分指南】
- 0.0-0.3: 信息不足，需要继续探索
- 0.4-0.6: 有初步方向，但需更多证据
- 0.7-0.85: 有较强证据，可考虑终止
- 0.85-1.0: 信息充分，可以得出结论"""


DECISION_PROMPT = """根据你的分析，决定下一步行动。

【当前状态】
- 当前轮次: {current_round}/{max_rounds}
- 置信度: {confidence_score}
- 已收集事实: {facts_count}条
- 当前假设: {current_hypothesis}

【决策选项】
1. CONTINUE: 继续收集更多信息（指定下一步任务）
2. CONCLUDE: 已有足够信息，可以得出诊断结论

【终止条件】
- 达到最大轮次时必须CONCLUDE
- 置信度≥{confidence_threshold}时建议CONCLUDE
- 连续两轮无新信息时建议CONCLUDE

输出JSON格式:
```json
{{"action": "CONTINUE"或"CONCLUDE",
  "reasoning": "选择此行动的理由",
  "next_tasks": [
    {{ "tool": "工具名称",
      "parameters": {{ "参数": "值" }},
      "purpose": "执行目的"
    }}
  ],
  "conclusion": {{
    "root_cause": "根本原因分析",
    "evidence": ["支持证据1", "支持证据2"],
    "recommendations": ["建议措施1", "建议措施2"],
    "confidence": 置信度数值
  }}
}}
```"""


CONCLUSION_PROMPT = """生成完整的诊断报告。

【告警信息】
告警名称: {alert_name}
告警级别: {severity}
告警主机: {instance}

【所有收集的事实】
{all_facts}

【最终假设】
{final_hypothesis}

【证据链】
{evidence_chain}

【使用的工具】
{tools_used}

【诊断轮次】
{rounds_used}

【任务要求】
创建清晰、可操作的诊断报告。

输出JSON格式:
```json
{{"summary": "一句话诊断摘要",
  "root_cause": "详细的根本原因分析",
  "evidence": [
    {{ "fact": "事实描述", "source": "收集此事实的工具名称（如check_cpu、check_memory等）", "relevance": "相关性说明" }}
  ],
  "recommendations": [
    "可执行的修复建议1",
    "可执行的修复建议2"
  ],
  "confidence_score": 置信度数值,
  "needs_human_review": true或false
}}
```

【重要说明】
- evidence数组中的source字段必须填写收集该事实的诊断工具名称
- 参考【证据链】中标注的来源信息填写"""


def format_planning_prompt(
    alert_info: Dict[str, Any],
    tools_description: str,
    context_summary: str = "暂无上下文",
    previous_observations: str = "暂无历史观察",
    scene_hint: str = ""
) -> str:
    """Format the planning prompt with context."""
    return PLANNING_PROMPT.format(
        alert_name=alert_info.get("alert_name", "unknown"),
        severity=alert_info.get("severity", "unknown"),
        instance=alert_info.get("instance", "unknown"),
        summary=alert_info.get("summary", "no description"),
        scene_hint=scene_hint or "未识别到特定场景，请按通用诊断流程执行",
        context_summary=context_summary,
        tools_description=tools_description,
        previous_observations=previous_observations
    )


def format_reasoning_prompt(
    alert_info: Dict[str, Any],
    current_hypothesis: str,
    gathered_facts: List[str],
    new_results: str,
    round_number: int
) -> str:
    """Format the reasoning prompt with new results."""
    facts_str = "\n".join([f"- {fact}" for fact in gathered_facts]) or "暂无"
    return REASONING_PROMPT.format(
        alert_name=alert_info.get("alert_name", "unknown"),
        severity=alert_info.get("severity", "unknown"),
        instance=alert_info.get("instance", "unknown"),
        current_hypothesis=current_hypothesis or "暂无假设",
        gathered_facts=facts_str,
        new_results=new_results,
        round_number=round_number
    )


def format_decision_prompt(
    current_round: int,
    max_rounds: int,
    confidence_score: float,
    facts_count: int,
    current_hypothesis: str,
    confidence_threshold: float = 0.85
) -> str:
    """Format the decision prompt."""
    return DECISION_PROMPT.format(
        current_round=current_round,
        max_rounds=max_rounds,
        confidence_score=confidence_score,
        facts_count=facts_count,
        current_hypothesis=current_hypothesis or "暂无假设",
        confidence_threshold=confidence_threshold
    )


def format_conclusion_prompt(
    alert_info: Dict[str, Any],
    all_facts: List[str],
    final_hypothesis: str,
    evidence_chain: str,
    tools_used: List[str],
    rounds_used: int
) -> str:
    """Format the conclusion prompt."""
    facts_str = "\n".join([f"- {fact}" for fact in all_facts]) or "暂无"
    return CONCLUSION_PROMPT.format(
        alert_name=alert_info.get("alert_name", "unknown"),
        severity=alert_info.get("severity", "unknown"),
        instance=alert_info.get("instance", "unknown"),
        all_facts=facts_str,
        final_hypothesis=final_hypothesis,
        evidence_chain=evidence_chain,
        tools_used=", ".join(tools_used) or "无",
        rounds_used=rounds_used
    )