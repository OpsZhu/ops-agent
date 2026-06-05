"""Reasoning Engine - Core of Agentic system with loop control."""

import json
import re
import uuid
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from src.ai.provider import AIProvider
from src.reasoning.prompts import (
    format_planning_prompt,
    format_reasoning_prompt,
    format_decision_prompt,
    format_conclusion_prompt
)
from src.session.state import Task, TaskResult, RoundRecord, SessionState
from src.session.manager import SessionManager
from src.tools.registry import ToolRegistry, ToolResult
from src.context.manager import ContextManager
from src.context.types import Observation, Fact
from src.utils.logger import get_logger


class DecisionAction(Enum):
    CONTINUE = "continue"
    CONCLUDE = "conclude"
    ABORT = "abort"


@dataclass
class Decision:
    action: DecisionAction
    reasoning: str
    next_tasks: List[Dict[str, Any]]
    conclusion: Optional[Dict[str, Any]]
    confidence: float
    should_continue: bool
    raw_response: str = ""


@dataclass
class TerminationReason(Enum):
    MAX_ROUNDS_REACHED = "max_rounds_reached"
    CONFIDENCE_THRESHOLD_MET = "confidence_threshold_met"
    SUFFICIENT_INFORMATION = "sufficient_information"
    NO_NEW_INFORMATION = "no_new_information"
    CRITICAL_ERROR = "critical_error"


class Planner:
    """AI-powered task planning."""

    def __init__(self, provider: AIProvider, model: str = "qwen-turbo"):
        self.provider = provider
        self.model = model
        self.logger = get_logger()

    def create_initial_plan(
        self,
        alert_info: Dict[str, Any],
        tools_description: str,
        scene_hint: str = ""
    ) -> Tuple[List[Task], str]:
        """Create initial diagnostic plan from alert."""
        prompt = format_planning_prompt(
            alert_info=alert_info,
            tools_description=tools_description,
            context_summary="这是初始诊断阶段，尚未收集任何信息。",
            previous_observations="暂无历史观察",
            scene_hint=scene_hint
        )

        response = self._call_ai(prompt)
        plan_data = self._parse_plan_response(response)

        tasks = []
        for i, task_data in enumerate(plan_data.get("tasks", [])[:3]):
            tool_name = task_data.get("tool", "check_cpu")

            # 验证工具名称在白名单中
            if not self.tool_registry.exists(tool_name):
                self.logger.warning(f"[Planner] Invalid tool name from AI: {tool_name}, skipping")
                continue

            task = Task(
                task_id=str(uuid.uuid4())[:8],
                description=task_data.get("description", ""),
                tool_name=tool_name,
                parameters=task_data.get("parameters", {}),
                priority=task_data.get("priority", 1),
                round_number=0
            )
            tasks.append(task)

        return tasks, response

    def adjust_plan(
        self,
        alert_info: Dict[str, Any],
        context_manager: ContextManager,
        tools_description: str,
        round_number: int,
        scene_hint: str = ""
    ) -> Tuple[List[Task], str]:
        """Adjust plan based on observations."""
        prompt = format_planning_prompt(
            alert_info=alert_info,
            tools_description=tools_description,
            context_summary=context_manager.get_context_summary(),
            previous_observations=context_manager.get_previous_observations(),
            scene_hint=scene_hint
        )

        response = self._call_ai(prompt)
        plan_data = self._parse_plan_response(response)

        tasks = []
        for i, task_data in enumerate(plan_data.get("tasks", [])[:3]):
            tool_name = task_data.get("tool", "check_cpu")

            # 验证工具名称在白名单中
            if not self.tool_registry.exists(tool_name):
                self.logger.warning(f"[Planner] Invalid tool name from AI: {tool_name}, skipping")
                continue

            task = Task(
                task_id=str(uuid.uuid4())[:8],
                description=task_data.get("description", ""),
                tool_name=tool_name,
                parameters=task_data.get("parameters", {}),
                priority=task_data.get("priority", 1),
                round_number=round_number
            )
            tasks.append(task)

        return tasks, response

    def _call_ai(self, prompt: str) -> str:
        """Call AI via provider with logging for Planner."""
        self.logger.info(f"[Planner] === 请求提示词 ===\n{prompt}\n=== 请求结束 ===")

        result = self.provider.call(
            messages=[{"role": "user", "content": prompt}],
            model=self.model
        )

        self.logger.info(f"[Planner] === AI响应 ===\n{result}\n=== 响应结束 ===")
        return result

    def _parse_plan_response(self, response: str) -> Dict[str, Any]:
        """Parse AI plan response to JSON - handles multiple formats."""
        self.logger.debug(f"AI response for planning: {response[:200]}...")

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
                    self.logger.info(f"Successfully parsed JSON from position {start_idx} to {end_idx}")
                    return data
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Brace-tracked JSON parse failed: {e}, JSON: {json_str[:100]}...")

        # 4. Fallback: return empty tasks
        self.logger.error(f"Failed to parse plan response. Raw response:\n{response}")
        return {"tasks": []}


class Reasoner:
    """Analyzes results and extracts facts."""

    def __init__(self, provider: AIProvider, model: str = "qwen-turbo"):
        self.provider = provider
        self.model = model
        self.logger = get_logger()

    def analyze_results(
        self,
        alert_info: Dict[str, Any],
        context_manager: ContextManager,
        results: List[TaskResult],
        round_number: int
    ) -> Observation:
        """Analyze execution results and create observation."""
        new_results_str = self._format_results(results)

        # Get tool names used in this round for fact source (regardless of success)
        tools_used = ", ".join([r.tool_name for r in results])

        prompt = format_reasoning_prompt(
            alert_info=alert_info,
            current_hypothesis=(
                context_manager.context.current_hypothesis.description
                if context_manager.context.current_hypothesis else "暂无假设"
            ),
            gathered_facts=context_manager.get_facts_list(),
            new_results=new_results_str,
            round_number=round_number
        )

        response = self._call_ai(prompt)
        analysis_data = self._parse_analysis_response(response)

        observation = Observation(
            round_number=round_number,
            results_summary=new_results_str,
            analysis=analysis_data.get("analysis", ""),
            confidence_score=analysis_data.get("confidence_score", 0.0),
            is_sufficient=analysis_data.get("is_sufficient", False),
            hypothesis_updated=analysis_data.get("hypothesis_updated", False),
            new_facts=[
                Fact(content=f, source=tools_used, round_number=round_number)
                for f in analysis_data.get("facts_extracted", [])
            ],
            raw_response=response
        )

        return observation

    def _format_results(self, results: List[TaskResult]) -> str:
        """Format task results for prompt."""
        lines = []
        for r in results:
            status = "成功" if r.success else "失败"
            lines.append(f"工具: {r.tool_name} ({status})")
            lines.append(f"输出: {r.output[:200]}")
            if r.error:
                lines.append(f"错误: {r.error}")
            lines.append("")
        return chr(10).join(lines)

    def _call_ai(self, prompt: str) -> str:
        """Call AI via provider with logging for Reasoner."""
        self.logger.info(f"[Reasoner] === 请求提示词 ===\n{prompt}\n=== 请求结束 ===")

        result = self.provider.call(
            messages=[{"role": "user", "content": prompt}],
            model=self.model
        )

        self.logger.info(f"[Reasoner] === AI响应 ===\n{result}\n=== 响应结束 ===")
        return result

    def _parse_analysis_response(self, response: str) -> Dict[str, Any]:
        """Parse analysis response to JSON - handles multiple formats."""
        self.logger.debug(f"AI response for analysis: {response[:200]}...")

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
                    self.logger.info(f"Successfully parsed analysis JSON")
                    return data
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Brace-tracked JSON parse failed: {e}")

        # 4. Fallback
        self.logger.error(f"Failed to parse analysis response. Raw response:\n{response}")
        return {"analysis": response[:100], "confidence_score": 0.0, "facts_extracted": []}


class DecisionMaker:
    """Decides whether to continue or conclude."""

    def __init__(
        self,
        provider: AIProvider,
        model: str = "qwen-turbo",
        confidence_threshold: float = 0.85
    ):
        self.provider = provider
        self.model = model
        self.confidence_threshold = confidence_threshold
        self.logger = get_logger()

    def make_decision(
        self,
        session: SessionState,
        context_manager: ContextManager
    ) -> Decision:
        """Make decision based on current state."""
        prompt = format_decision_prompt(
            current_round=session.current_round,
            max_rounds=session.max_rounds,
            confidence_score=context_manager.context.current_confidence,
            facts_count=context_manager.context.facts_count,
            current_hypothesis=(
                context_manager.context.current_hypothesis.description
                if context_manager.context.current_hypothesis else ""
            ),
            confidence_threshold=self.confidence_threshold
        )

        response = self._call_ai(prompt)
        decision_data = self._parse_decision_response(response)

        action_str = decision_data.get("action", "CONCLUDE").upper()
        action = DecisionAction.CONTINUE if action_str == "CONTINUE" else DecisionAction.CONCLUDE

        return Decision(
            action=action,
            reasoning=decision_data.get("reasoning", ""),
            next_tasks=decision_data.get("next_tasks", []),
            conclusion=decision_data.get("conclusion"),
            confidence=decision_data.get("conclusion", {}).get("confidence", 0.0) if decision_data.get("conclusion") else 0.0,
            should_continue=(action == DecisionAction.CONTINUE),
            raw_response=response
        )

    def check_termination(
        self,
        session: SessionState,
        observation: Observation
    ) -> Tuple[bool, Optional[TerminationReason]]:
        """Check termination conditions without AI call."""
        # Max rounds reached
        if session.current_round >= session.max_rounds:
            return True, TerminationReason.MAX_ROUNDS_REACHED

        # Confidence threshold met
        if observation.confidence_score >= self.confidence_threshold:
            return True, TerminationReason.CONFIDENCE_THRESHOLD_MET

        # AI determined sufficient
        if observation.is_sufficient:
            return True, TerminationReason.SUFFICIENT_INFORMATION

        # No new information
        if observation.new_facts_count == 0 and session.current_round >= 2:
            return True, TerminationReason.NO_NEW_INFORMATION

        return False, None

    def _call_ai(self, prompt: str) -> str:
        """Call AI via provider with logging for DecisionMaker."""
        self.logger.info(f"[DecisionMaker] === 请求提示词 ===\n{prompt}\n=== 请求结束 ===")

        result = self.provider.call(
            messages=[{"role": "user", "content": prompt}],
            model=self.model
        )

        self.logger.info(f"[DecisionMaker] === AI响应 ===\n{result}\n=== 响应结束 ===")
        return result

    def _parse_decision_response(self, response: str) -> Dict[str, Any]:
        """Parse decision response to JSON - handles multiple formats."""
        self.logger.debug(f"AI response for decision: {response[:200]}...")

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
                    self.logger.info(f"Successfully parsed decision JSON")
                    return data
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Brace-tracked JSON parse failed: {e}")

        # 4. Fallback
        self.logger.error(f"Failed to parse decision response. Raw response:\n{response}")
        return {"action": "CONCLUDE", "reasoning": response[:100]}


class ReasoningEngine:
    """Core Agentic reasoning engine coordinating all components."""

    def __init__(
        self,
        provider: AIProvider,
        model: str = "qwen-turbo",
        confidence_threshold: float = 0.85,
        tool_registry: ToolRegistry = None
    ):
        self.provider = provider
        self.model = model
        self.logger = get_logger()

        self.planner = Planner(provider, model)
        self.reasoner = Reasoner(provider, model)
        self.decision_maker = DecisionMaker(provider, model, confidence_threshold)

        self.tool_registry = tool_registry or ToolRegistry()
        self.planner.tool_registry = self.tool_registry
        self.scene_hint = ""

    def set_tool_registry(self, registry: ToolRegistry) -> None:
        """Set tool registry."""
        self.tool_registry = registry

    def execute_tasks(
        self,
        tasks: List[Task],
        round_number: int
    ) -> List[TaskResult]:
        """Execute planned tasks."""
        results = []
        for task in tasks:
            task.status = "running"
            self.logger.info(f"[Round {round_number}] Executing: {task.tool_name}")

            started_at = datetime.now()
            tool_result = self.tool_registry.execute_tool(
                task.tool_name,
                task.parameters
            )
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()

            result = TaskResult(
                task_id=task.task_id,
                tool_name=task.tool_name,
                parameters=task.parameters,
                output=tool_result.output,
                success=tool_result.success,
                error=tool_result.error or "",
                round_number=round_number,
                started_at=started_at,
                completed_at=completed_at,
                duration_seconds=duration
            )

            task.status = "completed" if result.success else "failed"
            results.append(result)

        return results

    def reason(
        self,
        session: SessionState,
        context_manager: ContextManager
    ) -> Tuple[Decision, Observation, Dict[str, str], List[TaskResult]]:
        """Execute one reasoning round: Reason → Retrieve → Observe → Decide.

        Returns:
            Tuple of (Decision, Observation, ai_responses_dict, task_results)
        """
        round_number = session.current_round
        ai_responses = {}
        task_results = []  # Store executed task results

        # Reason: Analyze current context
        if round_number == 0:
            # Initial planning
            tasks, planner_response = self.planner.create_initial_plan(
                session.alert_info,
                self.tool_registry.get_tools_description(),
                scene_hint=self.scene_hint
            )
            ai_responses["planner"] = planner_response
        else:
            # Adjust plan based on observations
            tasks, planner_response = self.planner.adjust_plan(
                session.alert_info,
                context_manager,
                self.tool_registry.get_tools_description(),
                round_number,
                scene_hint=self.scene_hint
            )
            ai_responses["planner"] = planner_response

        if not tasks:
            # No tasks, conclude
            observation = Observation(
                round_number=round_number,
                confidence_score=0.0
            )
            return Decision(
                action=DecisionAction.CONCLUDE,
                reasoning="No tasks planned",
                next_tasks=[],
                conclusion=None,
                confidence=0.0,
                should_continue=False,
                raw_response=""
            ), observation, ai_responses, task_results

        # Retrieve: Execute tools
        task_results = self.execute_tasks(tasks, round_number)

        # Observe: Analyze results
        observation = self.reasoner.analyze_results(
            session.alert_info,
            context_manager,
            task_results,
            round_number
        )
        ai_responses["reasoner"] = observation.raw_response

        # Update context
        context_manager.add_observation(observation)

        if observation.hypothesis_updated:
            analysis_data = getattr(observation, "_raw_analysis", {})
            context_manager.set_hypothesis(
                description=analysis_data.get("new_hypothesis", ""),
                supporting_facts=observation.new_facts,
                confidence=observation.confidence_score,
                round_number=round_number
            )

        # Decide: Check termination first (fast path)
        should_terminate, reason = self.decision_maker.check_termination(
            session, observation
        )

        if should_terminate:
            return Decision(
                action=DecisionAction.CONCLUDE,
                reasoning=f"Termination: {reason.value}",
                next_tasks=[],
                conclusion=None,
                confidence=observation.confidence_score,
                should_continue=False,
                raw_response=""
            ), observation, ai_responses, task_results

        # Make AI decision
        decision = self.decision_maker.make_decision(session, context_manager)
        ai_responses["decision_maker"] = decision.raw_response

        return decision, observation, ai_responses, task_results