"""AI Prompt模板模块"""

from typing import List

SYSTEM_PROMPT = """
你是服务器告警诊断助手。

收到告警后，你需要分析告警内容，判断可能的原因，并选择合适的诊断命令进行排查。

【重要规则】
1. 只能返回指定的命令列表中的命令，禁止执行其他任何命令
2. 返回的命令必须包含正确的参数
3. 返回格式必须是JSON数组
4. 每次最多返回3个诊断命令，按优先级排序
5. 不要执行危险操作，只进行只读诊断

【返回格式示例】
[
    {"command": "check_cpu", "params": {}},
    {"command": "check_process", "params": {"process_name": "nginx"}}
]

请根据告警内容，返回需要执行的诊断命令。
"""


def build_user_prompt(alert_info: dict, available_commands: List[str]) -> str:
    """构建用户Prompt"""

    return f"""
【告警信息】
告警名称: {alert_info.get('alert_name', 'Unknown')}
告警级别: {alert_info.get('severity', 'warning')}
告警主机: {alert_info.get('instance', 'Unknown')}
告警描述: {alert_info.get('summary', '')}

【可用命令列表】
{', '.join(available_commands)}

请返回需要执行的诊断命令JSON数组。
"""