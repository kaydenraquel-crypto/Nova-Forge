"""Phase 0 Forge runtime with LangGraph-friendly interface."""

from __future__ import annotations

import random
from typing import List, Optional, Tuple

from ..schemas import Task, TaskStatus
from .langgraph_adapter import LangGraphAdapter


class ForgeRuntime:
    """Executes planner -> builder loops with optional LangGraph support."""

    def __init__(
        self,
        enable_langgraph: bool = False,
        langgraph_adapter: Optional[LangGraphAdapter] = None,
    ) -> None:
        self.enable_langgraph = enable_langgraph
        self._langgraph = langgraph_adapter if enable_langgraph and langgraph_adapter else None

    def run_task(self, task: Task) -> Tuple[str, str, List[str], TaskStatus, Optional[str], List[str]]:
        """Execute the planner and builder workflow for the provided task."""

        if self._langgraph is not None:
            result = self._langgraph.run(task)
            connectors_note = (
                "\nConnectors queued: " + ", ".join(result.recommended_connectors)
                if result.recommended_connectors
                else ""
            )
            combined_summary = (
                f"{result.build_summary}\nAudit Report:\n{result.audit_report}{connectors_note}"
            ).strip()
            log = list(result.log)
            if result.recommended_connectors:
                log.append(
                    "LangGraph recommended connectors: "
                    + ", ".join(result.recommended_connectors)
                )
            log.append("LangGraph audit report attached to summary.")
            return (
                result.plan,
                combined_summary,
                log,
                result.status,
                result.thread_id,
                result.recommended_connectors,
            )

        log: List[str] = []
        log.append(f"Planner received task {task.task_id} with description '{task.description}'.")

        plan = self._generate_plan(task)
        log.append("Planner produced execution plan.")

        build_summary, status = self._execute_builder(task, plan, log)

        connectors: List[str] = []
        if status == TaskStatus.COMPLETED:
            audit_summary, status = self._execute_auditor(task, log)
            build_summary = f"{build_summary}\nAudit Summary: {audit_summary}"
        else:
            log.append("Audit skipped due to builder failure.")

        log.append(f"Final status recorded as {status.value}.")
        return plan, build_summary, log, status, None, connectors

    def _generate_plan(self, task: Task) -> str:
        steps = [
            f"Review existing workspace context for {task.task_id}",
            "Outline implementation approach with connectors and tests",
            "Coordinate builder agent hand-off",
        ]
        if task.required_capabilities:
            capabilities = ", ".join(task.required_capabilities)
            steps.insert(1, f"Ensure capabilities available: {capabilities}")
        return "\n".join(f"- {step}" for step in steps)

    def _execute_builder(self, task: Task, plan: str, log: List[str]) -> Tuple[str, TaskStatus]:
        log.append("Builder consuming plan steps.")
        success_probability = 0.85
        if any(tag.lower() in {"audit", "compliance"} for tag in task.required_capabilities):
            success_probability = 0.92
        succeeded = random.random() <= success_probability
        if succeeded:
            summary = (
                "Generated scaffold code and documentation for task "
                f"{task.task_id}; ready for review."
            )
            return summary, TaskStatus.COMPLETED
        summary = (
            "Encountered a simulated build failure; requires human intervention "
            f"for task {task.task_id}."
        )
        return summary, TaskStatus.FAILED

    def _execute_auditor(self, task: Task, log: List[str]) -> Tuple[str, TaskStatus]:
        log.append("Auditor evaluating builder output.")
        pass_probability = 0.97
        passed = random.random() <= pass_probability
        if passed:
            summary = f"Audit pass for task {task.task_id}; no blocking issues detected."
            log.append("Auditor approved builder output.")
            return summary, TaskStatus.COMPLETED
        summary = f"Audit failed for task {task.task_id}; follow-up required."
        log.append("Auditor flagged issues requiring attention.")
        return summary, TaskStatus.FAILED


__all__ = ["ForgeRuntime"]