"""Report types for diagnosis output."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional


@dataclass
class CheckResult:
    """Single check result with threshold evaluation."""
    name: str
    command: str
    status: str = "unknown"
    detail: str = ""
    threshold: str = ""
    recommendation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "command": self.command,
            "status": self.status,
            "detail": self.detail,
            "threshold": self.threshold,
            "recommendation": self.recommendation
        }


@dataclass
class LayerResult:
    """Single layer diagnosis result."""
    layer_name: str
    layer_number: int
    checks: List[CheckResult] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "layer_name": self.layer_name,
            "layer_number": self.layer_number,
            "checks": [c.to_dict() for c in self.checks],
            "summary": self.summary
        }


@dataclass
class EvidenceItem:
    """A piece of evidence supporting the diagnosis."""
    description: str
    source: str = ""
    relevance: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "source": self.source,
            "relevance": self.relevance,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class TimelineEvent:
    """An event in the diagnosis timeline."""
    timestamp: datetime
    event_type: str
    description: str
    round_number: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type,
            "description": self.description,
            "round_number": self.round_number
        }


@dataclass
class Report:
    """Complete diagnosis report with layered structure."""
    session_id: str
    alert_name: str
    instance: str
    severity: str
    diagnosis_summary: str
    root_cause: str
    evidence: List[EvidenceItem] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    confidence_score: float = 0.0
    rounds_used: int = 0
    tools_used: List[str] = field(default_factory=list)
    timeline: List[TimelineEvent] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    needs_human_review: bool = False
    layer_results: List[LayerResult] = field(default_factory=list)
    risk_warnings: List[str] = field(default_factory=list)
    hostname: str = ""
    os_version: str = ""
    kernel_version: str = ""
    uptime: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "alert_name": self.alert_name,
            "instance": self.instance,
            "severity": self.severity,
            "diagnosis_summary": self.diagnosis_summary,
            "root_cause": self.root_cause,
            "evidence": [e.to_dict() for e in self.evidence],
            "recommendations": self.recommendations,
            "confidence_score": self.confidence_score,
            "rounds_used": self.rounds_used,
            "tools_used": self.tools_used,
            "timeline": [t.to_dict() for t in self.timeline],
            "created_at": self.created_at.isoformat(),
            "needs_human_review": self.needs_human_review,
            "layer_results": [lr.to_dict() for lr in self.layer_results],
            "risk_warnings": self.risk_warnings,
            "hostname": self.hostname,
            "os_version": self.os_version,
            "kernel_version": self.kernel_version,
            "uptime": self.uptime
        }

    def get_summary_text(self) -> str:
        """Get one-line summary for notifications."""
        return f"[{self.alert_name}] {self.diagnosis_summary}"

    def get_full_text(self) -> str:
        """Get full report as formatted text with layered structure."""
        lines = [
            "================== GuestOS Diagnostic Report ==================",
            "【Basic Information】",
            f"  Hostname: {self.hostname or 'N/A'}",
            f"  OS: {self.os_version or 'N/A'}",
            f"  Kernel: {self.kernel_version or 'N/A'}",
            f"  Uptime: {self.uptime or 'N/A'}",
            f"  Time: {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]

        if self.layer_results:
            for lr in self.layer_results:
                lines.append(f"【{lr.layer_name}】")
                for check in lr.checks:
                    status_icon = "OK" if check.status == "pass" else ("WARN" if check.status == "warning" else "CRIT")
                    lines.append(f"  {check.name}: {check.detail} [{status_icon}]")
                if lr.summary:
                    lines.append(f"  Summary: {lr.summary}")
                lines.append("")

        lines.extend([
            f"【Diagnosis Summary】{self.diagnosis_summary}",
            "",
            f"【Root Cause】{self.root_cause}",
            "",
            "【Evidence Chain】"
        ])

        for i, item in enumerate(self.evidence, 1):
            lines.append(f"  {i}. {item.description}")
            if item.source:
                lines.append(f"     Source: {item.source}")

        lines.extend([
            "",
            "【Recommendations】"
        ])

        for i, rec in enumerate(self.recommendations, 1):
            lines.append(f"  {i}. {rec}")

        if self.risk_warnings:
            lines.append("")
            lines.append("【Risk Warnings】")
            for w in self.risk_warnings:
                lines.append(f"  {w}")

        lines.extend([
            "",
            f"  Confidence: {self.confidence_score:.1%}",
            f"  Rounds: {self.rounds_used}",
            f"  Tools: {', '.join(self.tools_used)}"
        ])

        if self.needs_human_review:
            lines.append("")
            lines.append("  *** NEEDS HUMAN REVIEW ***")

        lines.append("===============================================================")
        return chr(10).join(lines)