"""Scene Router - Pre-AI scenario identification for guided diagnosis."""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class SceneRoute:
    name: str
    keywords: List[str]
    strategy: str
    priority_tools: List[str]
    layer_focus: List[int] = field(default_factory=lambda: [1, 2, 3, 4])


SCENE_ROUTES: Dict[str, SceneRoute] = {
    "disk_full": SceneRoute(
        name="disk_full",
        keywords=["disk", "space", "storage", "容量", "磁盘", "分区", "partition"],
        strategy="deep_disk_analysis",
        priority_tools=[
            "check_disk",
            "check_disk_usage_root",
            "check_large_files_all",
            "check_inode",
        ],
        layer_focus=[1, 4]
    ),
    "high_cpu": SceneRoute(
        name="high_cpu",
        keywords=["CPU", "cpu", "负载", "load", "idle", "使用率"],
        strategy="performance_diagnosis",
        priority_tools=[
            "check_cpu",
            "check_top_processes",
            "check_system_load",
        ],
        layer_focus=[1, 2]
    ),
    "high_memory": SceneRoute(
        name="high_memory",
        keywords=["memory", "内存", "OOM", "oom", "mem"],
        strategy="memory_diagnosis",
        priority_tools=[
            "check_memory",
            "check_top_memory_processes",
            "check_oom",
        ],
        layer_focus=[1, 2, 4]
    ),
    "service_down": SceneRoute(
        name="service_down",
        keywords=["service", "服务", "down", "stopped", "exit", "crash", "崩溃", "停止"],
        strategy="service_diagnosis",
        priority_tools=[
            "check_process",
            "check_service_logs",
            "check_port",
        ],
        layer_focus=[2, 3, 4]
    ),
    "network_issue": SceneRoute(
        name="network_issue",
        keywords=["network", "网络", "connection", "timeout", "refused", "连接", "超时"],
        strategy="network_diagnosis",
        priority_tools=[
            "check_network",
            "check_port",
            "check_firewall_status",
            "check_dns",
        ],
        layer_focus=[3]
    ),
    "disk_io": SceneRoute(
        name="disk_io",
        keywords=["IO", "io", "iowait", "磁盘IO", "读写", "throughput"],
        strategy="io_performance_diagnosis",
        priority_tools=[
            "check_disk_io",
            "check_top_processes",
            "check_disk",
        ],
        layer_focus=[1, 2]
    ),
    "process_anomaly": SceneRoute(
        name="process_anomaly",
        keywords=["process", "进程", "zombie", "僵尸", "defunct"],
        strategy="process_health_diagnosis",
        priority_tools=[
            "check_process",
            "check_zombie_processes",
            "check_process_tree",
        ],
        layer_focus=[2]
    ),
}


class SceneRouter:
    """Pre-AI scene identification to guide Planner."""

    def __init__(self):
        self._routes = SCENE_ROUTES

    def identify_scene(self, alert_info: Dict[str, Any]) -> Optional[SceneRoute]:
        alert_name = alert_info.get("alert_name", "")
        alert_summary = alert_info.get("summary", "")
        combined_text = f"{alert_name} {alert_summary}".lower()

        best_match = None
        best_score = 0

        for route_name, route in self._routes.items():
            score = 0
            for keyword in route.keywords:
                if keyword.lower() in combined_text:
                    score += 1
            if score > best_score:
                best_score = score
                best_match = route

        if best_match and best_score > 0:
            return best_match
        return None

    def get_scene_context(self, alert_info: Dict[str, Any]) -> Dict[str, Any]:
        scene = self.identify_scene(alert_info)
        if not scene:
            return {
                "scene_detected": False,
                "scene_name": "unknown",
                "strategy": "general_diagnosis",
                "priority_tools": [],
                "layer_focus": [1, 2, 3, 4],
                "scene_hint": ""
            }

        layer_names = {1: "系统资源层", 2: "进程服务层", 3: "网络连接层", 4: "应用日志层"}
        focus_layers = [layer_names.get(l, f"Layer {l}") for l in scene.layer_focus]

        hint = (
            f"场景识别: {scene.strategy}。"
            f"建议优先关注: {', '.join(focus_layers)}。"
            f"推荐优先工具: {', '.join(scene.priority_tools[:5])}。"
        )

        return {
            "scene_detected": True,
            "scene_name": scene.name,
            "strategy": scene.strategy,
            "priority_tools": scene.priority_tools,
            "layer_focus": scene.layer_focus,
            "scene_hint": hint
        }
