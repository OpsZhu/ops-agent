"""Preflight Checker - Startup self-check for OpsAgent."""

import os
import sys
import shutil
from typing import Dict, Any, List
from dataclasses import dataclass, field

from src.utils.logger import get_logger


@dataclass
class PreflightResult:
    passed: bool
    checks: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class PreflightChecker:
    """Agent startup self-check."""

    REQUIRED_SYSTEM_TOOLS = [
        "top", "free", "df", "ps", "ss", "netstat",
        "du", "find", "grep", "awk", "tail", "head",
        "cat", "ls", "uptime", "uname", "hostname",
        "systemctl", "journalctl", "dmesg", "ping",
        "curl", "nslookup", "iptables", "ip",
    ]

    REQUIRED_PYTHON_VERSION = (3, 8)

    REQUIRED_PACKAGES = [
        "dashscope", "flask", "pyyaml", "requests",
        "python-dotenv",
    ]

    def __init__(self, log_dir: str = "/var/log/ops-agent"):
        self.logger = get_logger()
        self.log_dir = log_dir

    def check_all(self) -> PreflightResult:
        result = PreflightResult(passed=True)

        checks = [
            ("python_version", self._check_python),
            ("dependencies", self._check_deps),
            ("ai_api_key", self._check_api_key),
            ("commands_whitelist", self._check_whitelist),
            ("required_tools", self._check_system_tools),
            ("disk_space", self._check_disk_space),
            ("write_permission", self._check_write_perm),
        ]

        for check_name, check_fn in checks:
            try:
                check_result = check_fn()
                result.checks[check_name] = check_result
                if check_result.get("status") == "fail":
                    result.passed = False
                    result.errors.append(f"{check_name}: {check_result.get('message', 'failed')}")
                elif check_result.get("status") == "warning":
                    result.warnings.append(f"{check_name}: {check_result.get('message', 'warning')}")
            except Exception as e:
                result.checks[check_name] = {"status": "fail", "message": str(e)}
                result.passed = False
                result.errors.append(f"{check_name}: {e}")

        return result

    def _check_python(self) -> Dict[str, Any]:
        version = sys.version_info[:2]
        if version >= self.REQUIRED_PYTHON_VERSION:
            return {
                "status": "pass",
                "message": f"Python {version[0]}.{version[1]}",
                "version": f"{version[0]}.{version[1]}"
            }
        return {
            "status": "fail",
            "message": f"Python {version[0]}.{version[1]} < {self.REQUIRED_PYTHON_VERSION[0]}.{self.REQUIRED_PYTHON_VERSION[1]} required",
            "version": f"{version[0]}.{version[1]}"
        }

    def _check_deps(self) -> Dict[str, Any]:
        if getattr(sys, 'frozen', False):
            return {"status": "pass", "message": "PyInstaller bundle (dependencies built-in)"}

        missing = []
        for pkg in self.REQUIRED_PACKAGES:
            try:
                __import__(pkg.replace("-", "_"))
            except ImportError:
                missing.append(pkg)

        if not missing:
            return {"status": "pass", "message": "All required packages installed"}
        return {
            "status": "fail",
            "message": f"Missing packages: {', '.join(missing)}",
            "missing": missing
        }

    def _check_api_key(self) -> Dict[str, Any]:
        provider = os.getenv("AI_PROVIDER", "qwen")
        if provider == "openai":
            key = os.getenv("OPENAI_API_KEY", "")
            key_name = "OPENAI_API_KEY"
        else:
            key = os.getenv("DASHSCOPE_API_KEY", "")
            key_name = "DASHSCOPE_API_KEY"

        if key and key != "${" + key_name + "}":
            return {"status": "pass", "message": f"{key_name} configured"}
        return {
            "status": "fail",
            "message": f"{key_name} not set or still has placeholder value"
        }

    def _check_whitelist(self) -> Dict[str, Any]:
        try:
            from src.config.loader import ConfigLoader
            loader = ConfigLoader()
            commands = loader.load_commands()
            if commands and len(commands) > 0:
                return {
                    "status": "pass",
                    "message": f"Whitelist loaded: {len(commands)} commands",
                    "count": len(commands)
                }
            return {"status": "fail", "message": "Whitelist is empty"}
        except Exception as e:
            return {"status": "fail", "message": f"Failed to load whitelist: {e}"}

    def _check_system_tools(self) -> Dict[str, Any]:
        missing = []
        for cmd in self.REQUIRED_SYSTEM_TOOLS:
            if not shutil.which(cmd):
                missing.append(cmd)

        optional_missing = [m for m in missing if m in ("sar", "iostat", "mpstat", "nc", "traceroute", "docker")]
        critical_missing = [m for m in missing if m not in optional_missing]

        if not critical_missing:
            result = {"status": "pass", "message": "All critical system tools available"}
            if optional_missing:
                result["status"] = "warning"
                result["message"] = f"Optional tools missing: {', '.join(optional_missing)}"
                result["missing"] = optional_missing
            return result

        return {
            "status": "fail",
            "message": f"Critical tools missing: {', '.join(critical_missing)}",
            "missing": critical_missing
        }

    def _check_disk_space(self) -> Dict[str, Any]:
        try:
            import shutil
            stat = shutil.disk_usage(self.log_dir if os.path.exists(self.log_dir) else "/")
            free_mb = stat.free / (1024 * 1024)
            if free_mb > 100:
                return {"status": "pass", "message": f"Disk free: {free_mb:.0f}MB"}
            elif free_mb > 50:
                return {"status": "warning", "message": f"Low disk space: {free_mb:.0f}MB free"}
            return {"status": "fail", "message": f"Critical low disk: {free_mb:.0f}MB free"}
        except Exception as e:
            return {"status": "warning", "message": f"Cannot check disk: {e}"}

    def _check_write_perm(self) -> Dict[str, Any]:
        try:
            os.makedirs(self.log_dir, exist_ok=True)
            test_file = os.path.join(self.log_dir, ".preflight_test")
            with open(test_file, "w") as f:
                f.write("test")
            os.remove(test_file)
            return {"status": "pass", "message": f"Log directory writable: {self.log_dir}"}
        except Exception as e:
            return {"status": "fail", "message": f"Cannot write to {self.log_dir}: {e}"}

    def format_report(self, result: PreflightResult) -> str:
        lines = [
            "=" * 60,
            "  OpsAgent Preflight Check Report",
            "=" * 60,
            f"  Overall: {'PASS' if result.passed else 'FAIL'}",
            "",
        ]

        for name, check in result.checks.items():
            status = check.get("status", "unknown").upper()
            icon = "OK" if status == "PASS" else ("WARN" if status == "WARNING" else "FAIL")
            lines.append(f"  [{icon}] {name}: {check.get('message', '')}")

        if result.warnings:
            lines.append("")
            lines.append("  Warnings:")
            for w in result.warnings:
                lines.append(f"    - {w}")

        if result.errors:
            lines.append("")
            lines.append("  Errors:")
            for e in result.errors:
                lines.append(f"    - {e}")

        lines.append("=" * 60)
        return "\n".join(lines)
