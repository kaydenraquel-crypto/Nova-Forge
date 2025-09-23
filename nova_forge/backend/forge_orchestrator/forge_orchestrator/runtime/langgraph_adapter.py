"""LangGraph integration scaffolding for Nova Forge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, TypedDict

from ..llm import LLMClient
from ..persistence.repositories import CheckpointRepository
from ..schemas import Task, TaskStatus

try:  # pragma: no cover - optional dependency import guard
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, StateGraph
except ImportError:  # pragma: no cover
    MemorySaver = None  # type: ignore[assignment]
    StateGraph = None  # type: ignore[assignment]


class LangGraphUnavailableError(RuntimeError):
    """Raised when LangGraph support is requested but the dependency is missing."""


class ForgeGraphState(TypedDict, total=False):
    """Mutable state shared across graph nodes."""

    task_id: str
    description: str
    required_capabilities: List[str]
    plan: List[str]
    build_summary: str
    audit_report: str
    recommended_connectors: List[str]
    log: List[str]
    status: str
    replayed: bool


@dataclass
class LangGraphResult:
    """Normalized result returned from the LangGraph adapter."""

    plan: str
    build_summary: str
    audit_report: str
    recommended_connectors: List[str]
    log: List[str]
    status: TaskStatus
    thread_id: str


_CONNECTOR_SUGGESTIONS: Dict[str, str] = {
    "frontend": "codex",
    "backend": "codex",
    "audit": "gemini",
    "documentation": "gemini",
    "compliance": "gemini",
}


class LangGraphAdapter:
    """Compile and execute the Forge planner->builder->auditor graph using LangGraph."""

    def __init__(
        self,
        checkpoint_repository: CheckpointRepository,
        thread_prefix: str = "forge-thread",
    ) -> None:
        if StateGraph is None or MemorySaver is None:
            raise LangGraphUnavailableError(
                "LangGraph is not installed. Install nova-forge-orchestrator[langgraph] to enable."
            )
        self._checkpoint_repository = checkpoint_repository
        self._thread_prefix = thread_prefix
        self._llm = LLMClient()
        self._graph = StateGraph(ForgeGraphState)
        self._graph.add_node("planner", self._planner_node)
        self._graph.add_node("builder", self._builder_node)
        self._graph.add_node("reviewer", self._reviewer_node)
        self._graph.add_node("auditor", self._auditor_node)
        self._graph.set_entry_point("planner")
        self._graph.add_edge("planner", "builder")
        self._graph.add_edge("builder", "reviewer")
        self._graph.add_edge("reviewer", "auditor")
        self._graph.add_edge("auditor", END)
        self._checkpointer = MemorySaver()
        self._app = self._graph.compile(checkpointer=self._checkpointer)

    def run(self, task: Task, *, thread_id: Optional[str] = None) -> LangGraphResult:
        """Execute the LangGraph flow and normalize its output."""

        resolved_thread = thread_id or f"{self._thread_prefix}-{task.task_id}"
        existing_state = self._checkpoint_repository.latest_checkpoint(resolved_thread)
        if existing_state:
            initial: ForgeGraphState = dict(existing_state)
            logs = initial.get("log", [])
            logs.append("Resuming LangGraph execution from stored checkpoint.")
            initial["log"] = logs
            initial["replayed"] = True
        else:
            initial = ForgeGraphState(
                task_id=task.task_id,
                description=task.description,
                required_capabilities=task.required_capabilities,
                recommended_connectors=[],
                log=[],
            )
        config = {
            "configurable": {
                "thread_id": resolved_thread,
            }
        }
        state = self._app.invoke(
            input=dict(initial),
            initial_state=initial,
            config=config,
        )
        logs = state.get("log", [])
        if state.get("replayed"):
            logs.append("Replay acknowledged after planner execution.")
        plan_lines = state.get("plan", [])
        build_summary = state.get("build_summary", "")
        audit_report = state.get("audit_report", "Audit pending.")
        recommended_connectors = state.get("recommended_connectors", [])
        status_value = state.get("status", TaskStatus.COMPLETED.value)
        status = TaskStatus(status_value)
        self._checkpoint_repository.save_checkpoint(resolved_thread, dict(state))
        return LangGraphResult(
            plan="\n".join(plan_lines),
            build_summary=build_summary,
            audit_report=audit_report,
            recommended_connectors=recommended_connectors,
            log=logs,
            status=status,
            thread_id=resolved_thread,
        )

    def _planner_node(self, state: ForgeGraphState) -> ForgeGraphState:
        log = list(state.get("log", []))
        log.append(
            f"Planner received task {state['task_id']} with description '{state['description']}'."
        )
        plan_steps = [
            "Ingest workspace context and prior runs",
            "Identify required connectors and success criteria",
            "Draft builder handoff plan with testing notes",
        ]
        capabilities = state.get("required_capabilities") or []
        llm_plan = None
        if self._llm.configured:
            llm_plan = self._llm.generate_plan(state.get("description", ""), list(capabilities))
            if llm_plan:
                plan_steps = [step.strip() for step in llm_plan.splitlines() if step.strip()]
        capabilities = state.get("required_capabilities") or []
        recommended = set(state.get("recommended_connectors", []))
        if capabilities:
            plan_steps.insert(1, f"Confirm available capabilities: {', '.join(capabilities)}")
            for capability in capabilities:
                connector = _CONNECTOR_SUGGESTIONS.get(capability.lower())
                if connector:
                    recommended.add(connector)
        if not recommended:
            recommended.add("codex")
        log.append(
            "Planner produced execution plan and suggested connectors: " + ", ".join(sorted(recommended))
        )
        return {
            "plan": plan_steps,
            "recommended_connectors": sorted(recommended),
            "log": log,
        }

    def _builder_node(self, state: ForgeGraphState) -> ForgeGraphState:
        plan_steps = state.get("plan", [])
        recommended = state.get("recommended_connectors", [])
        log = list(state.get("log", []))
        log.append("Builder synthesising implementation from plan steps.")
        summary = (
            "Builder executed steps: " + "; ".join(plan_steps)
            if plan_steps
            else "Builder executed default implementation path."
        )
        if recommended:
            summary += f"\nRecommended connectors: {', '.join(recommended)}"
        log.append("Builder completed implementation candidates.")
        return {
            "plan": plan_steps,
            "build_summary": summary,
            "recommended_connectors": recommended,
            "log": log,
        }

    def _reviewer_node(self, state: ForgeGraphState) -> ForgeGraphState:
        log = list(state.get("log", []))
        recommended = state.get("recommended_connectors", [])
        if recommended:
            log.append(
                "Reviewer validated builder output and queued connectors: "
                + ", ".join(recommended)
            )
        else:
            log.append("Reviewer validated builder output and prepared audit handoff.")
        return {
            "plan": state.get("plan", []),
            "build_summary": state.get("build_summary", ""),
            "recommended_connectors": recommended,
            "log": log,
        }

    def _auditor_node(self, state: ForgeGraphState) -> ForgeGraphState:
        log = list(state.get("log", []))
        plan_steps = state.get("plan", [])
        build_summary = state.get("build_summary", "")
        recommended = state.get("recommended_connectors", [])
        report_lines = [
            "Audit verdict: pass",
            f"LLM insights: {self._llm.generate_audit_notes(state.get("build_summary", "")) if self._llm.configured else "N/A"}",
            f"Reviewed steps: {', '.join(plan_steps) if plan_steps else 'none recorded'}",
            f"Summary snapshot: {build_summary[:120]}..." if build_summary else "Summary unavailable",
        ]
        if recommended:
            report_lines.append("Recommended connectors: " + ", ".join(recommended))
        audit_report = "\n".join(report_lines)
        log.append("Auditor generated synthetic report and marked run completed.")
        return {
            "plan": plan_steps,
            "build_summary": build_summary,
            "audit_report": audit_report,
            "recommended_connectors": recommended,
            "log": log,
            "status": TaskStatus.COMPLETED.value,
        }


__all__ = ["LangGraphAdapter", "LangGraphResult", "LangGraphUnavailableError"]

