"""Agentic Orchestrator - Main runtime controller."""

import json
import re
import time
from typing import Dict, Any, Optional
from datetime import datetime

from src.ai.provider import AIProvider, create_provider
from src.runtime.config import AgenticConfig, load_agentic_config
from src.runtime.scene_router import SceneRouter
from src.session.manager import SessionManager
from src.session.state import SessionState, SessionStatus, Task, TaskResult, RoundRecord
from src.reasoning.engine import ReasoningEngine, Decision, DecisionAction, TerminationReason
from src.reasoning.prompts import format_conclusion_prompt
from src.tools.registry import ToolRegistry
from src.tools.command_tool import register_command_tools
from src.context.manager import ContextManager
from src.report.types import Report, EvidenceItem
from src.executor.runner import CommandRunner
from src.ai.engine import DEFAULT_DIAGNOSIS_COMMANDS, AIDecisionEngine
from src.utils.logger import get_logger


class AgenticOrchestrator:
    """Orchestrates multi-round Agentic reasoning workflow."""

    def __init__(self, config: AgenticConfig):
        self.config = config
        self.logger = get_logger()

        self.provider = create_provider(
            provider_name=config.provider,
            api_key=config.api_key,
            base_url=config.provider_base_url
        )

        self.session_manager = SessionManager(max_rounds=config.max_rounds)
        self.tool_registry = ToolRegistry()
        self.scene_router = SceneRouter()
        self.reasoning_engine = ReasoningEngine(
            provider=self.provider,
            model=config.model,
            confidence_threshold=config.confidence_threshold,
            tool_registry=self.tool_registry
        )

        self._initialize_tools()
        self._simple_engine: Optional[AIDecisionEngine] = None

    def _initialize_tools(self) -> None:
        """Register all whitelisted commands as tools."""
        runner = CommandRunner()
        register_command_tools(self.tool_registry, runner)
        self.logger.info(f"Registered {len(self.tool_registry.list_tools())} tools")

    def _get_simple_engine(self) -> AIDecisionEngine:
        """Get or create simple fallback engine."""
        if self._simple_engine is None:
            self._simple_engine = AIDecisionEngine(
                api_key=self.config.api_key,
                model=self.config.model
            )
        return self._simple_engine

    def process_alert(self, alert_info: Dict[str, Any]) -> Dict[str, Any]:
        """Main entry point - process alert with Agentic reasoning."""
        self.logger.info(f"Processing alert: {alert_info.get('alert_name', 'unknown')}")

        if not self.config.enabled:
            return self._process_simple(alert_info)

        try:
            return self._process_agentic(alert_info)
        except Exception as e:
            self.logger.error(f"Agentic processing failed: {e}")
            if self.config.fallback.get("on_error") == "default_commands":
                return self._fallback_to_simple(alert_info, str(e))
            raise

    def _process_agentic(self, alert_info: Dict[str, Any]) -> Dict[str, Any]:
        """Execute multi-round Agentic reasoning."""
        session = self.session_manager.create_session(
            alert_info,
            max_rounds=self.config.max_rounds
        )
        context_manager = ContextManager(session.session_id, alert_info)

        scene_context = self.scene_router.get_scene_context(alert_info)
        self.reasoning_engine.scene_hint = scene_context.get("scene_hint", "")
        self.logger.info(
            f"[Session {session.session_id}] Scene: {scene_context.get('scene_name', 'unknown')}, "
            f"Strategy: {scene_context.get('strategy', 'general')}"
        )

        self.session_manager.start_session(session.session_id)

        start_time = time.time()
        rounds_executed = 0
        all_ai_decisions = []

        try:
            while session.current_round < self.config.max_rounds:
                timeout_check = time.time() - start_time
                if timeout_check > self.config.reasoning_timeout:
                    self.logger.warning(f"[Session {session.session_id}] Timeout exceeded")
                    break

                round_start = time.time()
                decision, observation, ai_responses, task_results = self.reasoning_engine.reason(
                    session, context_manager
                )
                round_end = time.time()
                round_duration = round_end - round_start

                # Add task results to session for tracking tools_used
                session.completed_tasks.extend(task_results)

                # Record round with AI responses and timing
                round_record = RoundRecord(
                    round_number=session.current_round,
                    reasoning=observation.analysis,
                    confidence_score=observation.confidence_score,
                    new_facts_count=observation.new_facts_count,
                    is_sufficient=observation.is_sufficient,
                    ai_responses=ai_responses,
                    started_at=datetime.fromtimestamp(round_start),
                    completed_at=datetime.fromtimestamp(round_end),
                    duration_seconds=round_duration
                )
                self.session_manager.add_round_record(session.session_id, round_record)

                # Collect AI decisions for logging
                all_ai_decisions.append({
                    "round": session.current_round,
                    "planner_response": ai_responses.get("planner", ""),
                    "reasoner_response": ai_responses.get("reasoner", ""),
                    "decision_response": ai_responses.get("decision_maker", ""),
                    "observation_analysis": observation.analysis,
                    "confidence_score": observation.confidence_score
                })

                rounds_executed += 1
                session.current_round += 1

                if not decision.should_continue:
                    self.logger.info(f"[Session {session.session_id}] Terminating: {decision.reasoning}")
                    break

            # Generate final report
            report = self._generate_report(
                session,
                context_manager,
                alert_info,
                rounds_executed
            )

            self.session_manager.complete_session(
                session.session_id,
                report.diagnosis_summary,
                decision.reasoning if decision else "max_rounds"
            )

            return {
                "session_id": session.session_id,
                "report": report.to_dict(),
                "rounds_used": rounds_executed,
                "tools_used": list(set(
                    r.tool_name for r in session.completed_tasks
                )),
                "success": True,
                "ai_decisions": all_ai_decisions
            }

        except Exception as e:
            import traceback
            self.logger.error(f"[Session {session.session_id}] Failed with exception: {type(e).__name__}: {e}")
            self.logger.error(traceback.format_exc())
            self.session_manager.fail_session(session.session_id, str(e))
            raise

    def _generate_report(
        self,
        session: SessionState,
        context_manager: ContextManager,
        alert_info: Dict[str, Any],
        rounds_executed: int
    ) -> Report:
        """Generate final diagnosis report."""
        tools_used = list(set(r.tool_name for r in session.completed_tasks))

        # Call AI for final conclusion
        conclusion_prompt = format_conclusion_prompt(
            alert_info=alert_info,
            all_facts=context_manager.get_facts_list(),
            final_hypothesis=(
                context_manager.context.current_hypothesis.description
                if context_manager.context.current_hypothesis else ""
            ),
            evidence_chain=self._build_evidence_chain(context_manager),
            tools_used=tools_used,
            rounds_used=rounds_executed
        )

        conclusion_response = self._call_ai(conclusion_prompt)
        conclusion_data = self._parse_json_response(conclusion_response)

        evidence_items = []
        for e in conclusion_data.get("evidence", []):
            if isinstance(e, dict):
                evidence_items.append(EvidenceItem(
                    description=e.get("fact", ""),
                    source=e.get("source", ""),
                    relevance=e.get("relevance", "")
                ))
            elif isinstance(e, str):
                evidence_items.append(EvidenceItem(description=e))

        report = Report(
            session_id=session.session_id,
            alert_name=alert_info.get("alert_name", "unknown"),
            instance=alert_info.get("instance", "unknown"),
            severity=alert_info.get("severity", "unknown"),
            diagnosis_summary=conclusion_data.get("summary", ""),
            root_cause=conclusion_data.get("root_cause", ""),
            evidence=evidence_items,
            recommendations=conclusion_data.get("recommendations", []),
            confidence_score=context_manager.context.current_confidence,
            rounds_used=rounds_executed,
            tools_used=tools_used
        )

        return report

    def _build_evidence_chain(self, context_manager: ContextManager) -> str:
        """Build evidence chain from facts with sources."""
        facts = context_manager.context.gathered_facts
        if not facts:
            return "暂无证据链"

        lines = []
        for i, fact in enumerate(facts[-10:], 1):
            source_str = f" (来源: {fact.source})" if fact.source else ""
            lines.append(f"{i}. {fact.content}{source_str}")

        return chr(10).join(lines)

    def _call_ai(self, prompt: str) -> str:
        """Call AI via provider with logging."""
        self.logger.info(f"[Orchestrator] === 结论请求提示词 ===\n{prompt}\n=== 请求结束 ===")

        result = self.provider.call(
            messages=[{"role": "user", "content": prompt}],
            model=self.config.model
        )

        self.logger.info(f"[Orchestrator] === 结论AI响应 ===\n{result}\n=== 响应结束 ===")
        return result

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from AI response - handles multiple formats."""
        self.logger.debug(f"AI response for conclusion: {response[:200]}...")

        # 1. Try direct JSON parse
        try:
            return json.loads(response.strip())
        except json.JSONDecodeError:
            pass

        # 2. Try extracting from markdown code block
        code_block_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
        code_match = re.search(code_block_pattern, response)
        if code_match:
            try:
                return json.loads(code_match.group(1).strip())
            except json.JSONDecodeError as e:
                self.logger.warning(f"Markdown block JSON parse failed: {e}")

        # 3. Find the first complete JSON object by tracking braces
        start_idx = response.find('{')
        if start_idx != -1:
            brace_count = 0
            end_idx = start_idx
            for i, char in enumerate(response[start_idx:], start_idx):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_idx = i
                        break

            if end_idx > start_idx:
                json_str = response[start_idx:end_idx + 1]
                try:
                    data = json.loads(json_str)
                    self.logger.info(f"Successfully parsed conclusion JSON")
                    return data
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Brace-tracked JSON parse failed: {e}")

        # 4. Fallback
        self.logger.error(f"Failed to parse JSON response. Raw response:\n{response}")
        return {"summary": response[:100], "root_cause": response[:100]}

    def _process_simple(self, alert_info: Dict[str, Any]) -> Dict[str, Any]:
        """Process with simple single-round mode."""
        engine = self._get_simple_engine()
        commands = engine.get_diagnosis_commands(alert_info)

        runner = CommandRunner()
        results = []
        for cmd in commands:
            result = runner.execute(cmd["command"], cmd.get("params", {}))
            results.append({
                "command": cmd["command"],
                "success": result["success"],
                "output": result["output"]
            })

        return {
            "session_id": "simple",
            "report": {
                "diagnosis_summary": "简单模式诊断完成",
                "root_cause": "需要人工分析",
                "recommendations": [],
                "confidence_score": 0.0
            },
            "rounds_used": 1,
            "tools_used": [cmd["command"] for cmd in commands],
            "success": True,
            "mode": "simple"
        }

    def _fallback_to_simple(self, alert_info: Dict[str, Any], error: str) -> Dict[str, Any]:
        """Fallback to simple mode on Agentic error."""
        self.logger.warning(f"Falling back to simple mode due to: {error}")

        runner = CommandRunner()
        results = []

        for cmd_name in self.config.get_fallback_commands():
            result = runner.execute(cmd_name, {})
            results.append({
                "command": cmd_name,
                "success": result["success"],
                "output": result["output"]
            })

        return {
            "session_id": "fallback",
            "report": {
                "diagnosis_summary": f"Agentic模式失败，降级诊断: {error}",
                "root_cause": "需要人工分析",
                "recommendations": [],
                "confidence_score": 0.0
            },
            "rounds_used": 1,
            "tools_used": self.config.get_fallback_commands(),
            "success": True,
            "mode": "fallback",
            "error": error
        }