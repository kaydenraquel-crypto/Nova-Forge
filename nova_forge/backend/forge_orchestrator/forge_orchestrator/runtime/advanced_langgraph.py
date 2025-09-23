"""Advanced LangGraph integration with parallel processing and human-in-the-loop capabilities."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, TypedDict, Union

from ..llm import LLMClient
from ..persistence.repositories import CheckpointRepository
from ..schemas import Task, TaskStatus

try:
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, StateGraph
    from langgraph.prebuilt import ToolNode
    from langgraph.types import Interrupt
except ImportError:
    MemorySaver = None
    StateGraph = None
    ToolNode = None
    Interrupt = None

logger = logging.getLogger(__name__)


class WorkflowType(str, Enum):
    """Types of advanced workflows."""
    PARALLEL_EXECUTION = "parallel_execution"
    HUMAN_IN_LOOP = "human_in_loop"
    CONDITIONAL_BRANCHING = "conditional_branching"
    ITERATIVE_REFINEMENT = "iterative_refinement"


class NodeStatus(str, Enum):
    """Status of individual workflow nodes."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING_APPROVAL = "waiting_approval"
    SKIPPED = "skipped"


@dataclass
class WorkflowNode:
    """Represents a node in the advanced workflow graph."""
    node_id: str
    name: str
    description: str
    status: NodeStatus = NodeStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    output: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    requires_approval: bool = False
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class AdvancedForgeState(TypedDict, total=False):
    """Enhanced state for advanced LangGraph workflows."""

    # Core task information
    task_id: str
    description: str
    workflow_type: str
    required_capabilities: List[str]

    # Workflow execution state
    nodes: Dict[str, Dict[str, Any]]  # node_id -> WorkflowNode dict
    execution_order: List[str]
    current_node: Optional[str]
    parallel_branches: List[List[str]]

    # Results and outputs
    plan: List[str]
    build_summary: str
    audit_report: str
    recommended_connectors: List[str]
    quality_metrics: Dict[str, float]

    # Human interaction
    pending_approvals: List[str]
    approval_history: List[Dict[str, Any]]
    human_feedback: List[Dict[str, Any]]

    # Execution tracking
    log: List[str]
    status: str
    error_count: int
    retry_count: int
    max_retries: int

    # Advanced features
    checkpoint_frequency: int
    auto_rollback: bool
    conditional_logic: Dict[str, Any]
    dynamic_routing: bool

    # Telemetry and monitoring
    execution_metrics: Dict[str, Any]
    performance_data: Dict[str, Any]
    resource_usage: Dict[str, Any]


class AdvancedLangGraphAdapter:
    """Advanced LangGraph adapter with parallel processing and human-in-the-loop capabilities."""

    def __init__(
        self,
        checkpoint_repository: CheckpointRepository,
        thread_prefix: str = "advanced-forge",
        enable_parallel: bool = True,
        enable_human_loop: bool = True,
        max_parallel_nodes: int = 3,
    ) -> None:
        if StateGraph is None or MemorySaver is None:
            raise RuntimeError("LangGraph is not installed")

        self._checkpoint_repository = checkpoint_repository
        self._thread_prefix = thread_prefix
        self._llm = LLMClient()
        self._enable_parallel = enable_parallel
        self._enable_human_loop = enable_human_loop
        self._max_parallel_nodes = max_parallel_nodes

        # Build the advanced graph
        self._graph = self._build_advanced_graph()
        self._checkpointer = MemorySaver()
        self._app = self._graph.compile(
            checkpointer=self._checkpointer,
            interrupt_before=["human_approval", "quality_gate"] if enable_human_loop else []
        )

    def _build_advanced_graph(self) -> StateGraph:
        """Build the advanced workflow graph."""
        graph = StateGraph(AdvancedForgeState)

        # Core workflow nodes
        graph.add_node("initialize", self._initialize_node)
        graph.add_node("planner", self._advanced_planner_node)
        graph.add_node("parallel_builder", self._parallel_builder_node)
        graph.add_node("quality_gate", self._quality_gate_node)
        graph.add_node("human_approval", self._human_approval_node)
        graph.add_node("auditor", self._advanced_auditor_node)
        graph.add_node("finalizer", self._finalizer_node)
        graph.add_node("error_handler", self._error_handler_node)

        # Conditional routing nodes
        graph.add_node("route_workflow", self._route_workflow_node)
        graph.add_node("check_parallel", self._check_parallel_node)
        graph.add_node("merge_results", self._merge_results_node)

        # Set entry point
        graph.set_entry_point("initialize")

        # Define workflow edges
        graph.add_edge("initialize", "route_workflow")
        graph.add_conditional_edges(
            "route_workflow",
            self._route_decision,
            {
                "standard": "planner",
                "parallel": "planner",
                "human_loop": "planner",
                "iterative": "planner"
            }
        )

        graph.add_edge("planner", "check_parallel")
        graph.add_conditional_edges(
            "check_parallel",
            self._parallel_decision,
            {
                "parallel": "parallel_builder",
                "sequential": "parallel_builder"
            }
        )

        graph.add_edge("parallel_builder", "merge_results")
        graph.add_edge("merge_results", "quality_gate")

        graph.add_conditional_edges(
            "quality_gate",
            self._quality_decision,
            {
                "pass": "auditor",
                "fail": "error_handler",
                "human_review": "human_approval"
            }
        )

        graph.add_edge("human_approval", "auditor")
        graph.add_edge("auditor", "finalizer")
        graph.add_edge("finalizer", END)

        graph.add_conditional_edges(
            "error_handler",
            self._error_decision,
            {
                "retry": "planner",
                "abort": END,
                "escalate": "human_approval"
            }
        )

        return graph

    async def run_async(
        self,
        task: Task,
        workflow_type: WorkflowType = WorkflowType.PARALLEL_EXECUTION,
        *,
        thread_id: Optional[str] = None,
        human_approval_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """Execute the advanced workflow asynchronously."""

        resolved_thread = thread_id or f"{self._thread_prefix}-{task.task_id}"

        # Initialize state
        initial_state = AdvancedForgeState(
            task_id=task.task_id,
            description=task.description,
            workflow_type=workflow_type.value,
            required_capabilities=task.required_capabilities,
            nodes={},
            execution_order=[],
            current_node=None,
            parallel_branches=[],
            plan=[],
            build_summary="",
            audit_report="",
            recommended_connectors=[],
            quality_metrics={},
            pending_approvals=[],
            approval_history=[],
            human_feedback=[],
            log=[],
            status=TaskStatus.RUNNING.value,
            error_count=0,
            retry_count=0,
            max_retries=3,
            checkpoint_frequency=5,
            auto_rollback=True,
            conditional_logic={},
            dynamic_routing=True,
            execution_metrics={},
            performance_data={},
            resource_usage={}
        )

        config = {
            "configurable": {
                "thread_id": resolved_thread,
                "human_approval_callback": human_approval_callback
            }
        }

        try:
            # Execute the workflow
            state = self._app.invoke(
                input=dict(initial_state),
                config=config
            )

            # Save final checkpoint
            self._checkpoint_repository.save_checkpoint(resolved_thread, dict(state))

            return state

        except Exception as e:
            logger.error(f"Advanced workflow failed: {e}")
            # Handle errors and save error state
            error_state = dict(initial_state)
            error_state.update({
                "status": TaskStatus.FAILED.value,
                "log": initial_state.get("log", []) + [f"Workflow failed: {str(e)}"]
            })
            self._checkpoint_repository.save_checkpoint(resolved_thread, error_state)
            raise

    def _initialize_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Initialize the workflow."""
        log = list(state.get("log", []))
        log.append(f"Initializing advanced workflow for task {state['task_id']}")

        # Initialize workflow nodes based on type
        nodes = {}
        workflow_type = state.get("workflow_type", WorkflowType.PARALLEL_EXECUTION.value)

        if workflow_type == WorkflowType.PARALLEL_EXECUTION.value:
            nodes.update({
                "frontend_analysis": self._create_node("frontend_analysis", "Frontend Analysis"),
                "backend_analysis": self._create_node("backend_analysis", "Backend Analysis"),
                "security_scan": self._create_node("security_scan", "Security Scanning"),
            })

        state.update({
            "nodes": {k: self._node_to_dict(v) for k, v in nodes.items()},
            "log": log,
            "execution_metrics": {
                "started_at": datetime.now(UTC).isoformat(),
                "initialized_nodes": len(nodes)
            }
        })

        return state

    def _advanced_planner_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Enhanced planner with dynamic routing and optimization."""
        log = list(state.get("log", []))
        log.append("Advanced planner analyzing task requirements")

        # Analyze task complexity and determine optimal execution strategy
        capabilities = state.get("required_capabilities", [])
        workflow_type = state.get("workflow_type")

        # Generate optimized plan
        plan = []
        if "frontend" in capabilities:
            plan.append("Analyze frontend requirements and dependencies")
        if "backend" in capabilities:
            plan.append("Design backend architecture and APIs")
        if "database" in capabilities:
            plan.append("Plan database schema and migrations")

        # Determine parallel execution branches
        parallel_branches = []
        if workflow_type == WorkflowType.PARALLEL_EXECUTION.value:
            if "frontend" in capabilities and "backend" in capabilities:
                parallel_branches = [
                    ["frontend_analysis", "security_scan"],
                    ["backend_analysis", "database_design"]
                ]

        # Update execution order based on dependencies
        execution_order = self._compute_execution_order(state)

        state.update({
            "plan": plan,
            "parallel_branches": parallel_branches,
            "execution_order": execution_order,
            "log": log,
            "current_node": "planner"
        })

        return state

    def _parallel_builder_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Execute builder tasks in parallel when possible."""
        log = list(state.get("log", []))

        parallel_branches = state.get("parallel_branches", [])

        if parallel_branches and self._enable_parallel:
            log.append(f"Executing {len(parallel_branches)} parallel branches")

            # Simulate parallel execution
            results = {}
            for i, branch in enumerate(parallel_branches):
                branch_results = self._execute_branch(branch, state)
                results[f"branch_{i}"] = branch_results
                log.append(f"Completed branch {i} with {len(branch)} nodes")

            state.update({
                "build_summary": f"Parallel execution completed: {len(results)} branches",
                "log": log,
                "execution_metrics": {
                    **state.get("execution_metrics", {}),
                    "parallel_branches_executed": len(parallel_branches),
                    "parallel_completion_time": datetime.now(UTC).isoformat()
                }
            })
        else:
            log.append("Executing sequential build process")
            # Sequential execution fallback
            state.update({
                "build_summary": "Sequential build process completed",
                "log": log
            })

        return state

    def _quality_gate_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Advanced quality gate with metrics and thresholds."""
        log = list(state.get("log", []))
        log.append("Running quality gate analysis")

        # Calculate quality metrics
        quality_metrics = {
            "code_coverage": 0.85,  # Simulated
            "security_score": 0.92,
            "performance_score": 0.78,
            "maintainability": 0.88,
            "documentation_coverage": 0.75
        }

        # Define quality thresholds
        thresholds = {
            "code_coverage": 0.80,
            "security_score": 0.90,
            "performance_score": 0.70,
            "maintainability": 0.80,
            "documentation_coverage": 0.70
        }

        # Check if all metrics meet thresholds
        quality_passed = all(
            quality_metrics[metric] >= thresholds[metric]
            for metric in thresholds
        )

        log.append(f"Quality gate {'PASSED' if quality_passed else 'FAILED'}")
        for metric, value in quality_metrics.items():
            threshold = thresholds[metric]
            status = "✓" if value >= threshold else "✗"
            log.append(f"  {metric}: {value:.2f} (threshold: {threshold:.2f}) {status}")

        state.update({
            "quality_metrics": quality_metrics,
            "log": log,
            "quality_gate_passed": quality_passed
        })

        return state

    def _human_approval_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Human-in-the-loop approval node."""
        log = list(state.get("log", []))

        if not self._enable_human_loop:
            log.append("Human approval skipped (disabled)")
            return state

        log.append("Requesting human approval")

        # Create approval request
        approval_request = {
            "task_id": state["task_id"],
            "quality_metrics": state.get("quality_metrics", {}),
            "build_summary": state.get("build_summary", ""),
            "timestamp": datetime.now(UTC).isoformat(),
            "requires_review": True
        }

        # Add to pending approvals
        pending_approvals = list(state.get("pending_approvals", []))
        pending_approvals.append(approval_request)

        state.update({
            "pending_approvals": pending_approvals,
            "log": log,
            "status": TaskStatus.WAITING_APPROVAL.value if self._enable_human_loop else state.get("status")
        })

        # This would trigger an interrupt in real LangGraph execution
        if self._enable_human_loop:
            log.append("Workflow paused for human approval")

        return state

    def _advanced_auditor_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Enhanced auditor with comprehensive analysis."""
        log = list(state.get("log", []))
        log.append("Running advanced audit analysis")

        # Comprehensive audit report
        quality_metrics = state.get("quality_metrics", {})
        audit_sections = []

        # Security audit
        security_score = quality_metrics.get("security_score", 0.0)
        audit_sections.append(f"Security Analysis: {security_score:.1%} compliance")
        if security_score < 0.90:
            audit_sections.append("  ⚠️  Security improvements needed")

        # Performance audit
        performance_score = quality_metrics.get("performance_score", 0.0)
        audit_sections.append(f"Performance Analysis: {performance_score:.1%} optimized")

        # Code quality audit
        maintainability = quality_metrics.get("maintainability", 0.0)
        audit_sections.append(f"Code Quality: {maintainability:.1%} maintainable")

        # Recommendations
        recommendations = []
        if quality_metrics.get("code_coverage", 0.0) < 0.85:
            recommendations.append("Increase test coverage")
        if security_score < 0.95:
            recommendations.append("Address security vulnerabilities")
        if performance_score < 0.80:
            recommendations.append("Optimize performance bottlenecks")

        audit_report = "\n".join(audit_sections)
        if recommendations:
            audit_report += "\n\nRecommendations:\n" + "\n".join(f"• {rec}" for rec in recommendations)

        state.update({
            "audit_report": audit_report,
            "log": log,
            "recommended_connectors": ["codex", "gemini"] if recommendations else ["codex"]
        })

        return state

    def _finalizer_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Finalize the workflow execution."""
        log = list(state.get("log", []))
        log.append("Finalizing workflow execution")

        # Calculate final metrics
        execution_metrics = state.get("execution_metrics", {})
        execution_metrics.update({
            "completed_at": datetime.now(UTC).isoformat(),
            "total_nodes_executed": len([n for n in state.get("nodes", {}).values()
                                       if n.get("status") == NodeStatus.COMPLETED.value]),
            "workflow_duration": "calculated_duration_here",
            "success_rate": 1.0 - (state.get("error_count", 0) / max(1, len(state.get("nodes", {}))))
        })

        state.update({
            "status": TaskStatus.COMPLETED.value,
            "execution_metrics": execution_metrics,
            "log": log
        })

        return state

    # Helper methods
    def _create_node(self, node_id: str, name: str, **kwargs) -> WorkflowNode:
        """Create a workflow node."""
        return WorkflowNode(
            node_id=node_id,
            name=name,
            description=kwargs.get("description", f"Execute {name}"),
            **kwargs
        )

    def _node_to_dict(self, node: WorkflowNode) -> Dict[str, Any]:
        """Convert WorkflowNode to dictionary."""
        return {
            "node_id": node.node_id,
            "name": node.name,
            "description": node.description,
            "status": node.status.value,
            "started_at": node.started_at.isoformat() if node.started_at else None,
            "completed_at": node.completed_at.isoformat() if node.completed_at else None,
            "output": node.output,
            "error": node.error,
            "requires_approval": node.requires_approval,
            "dependencies": node.dependencies,
            "metadata": node.metadata
        }

    def _compute_execution_order(self, state: AdvancedForgeState) -> List[str]:
        """Compute optimal execution order based on dependencies."""
        # Simplified topological sort
        nodes = state.get("nodes", {})
        return list(nodes.keys())  # Simplified for demo

    def _execute_branch(self, branch: List[str], state: AdvancedForgeState) -> Dict[str, Any]:
        """Execute a parallel branch."""
        # Simulate parallel execution
        return {"nodes_executed": len(branch), "status": "completed"}

    # Conditional routing methods
    def _route_decision(self, state: AdvancedForgeState) -> str:
        """Decide workflow routing based on type."""
        workflow_type = state.get("workflow_type", "")
        if workflow_type == WorkflowType.PARALLEL_EXECUTION.value:
            return "parallel"
        elif workflow_type == WorkflowType.HUMAN_IN_LOOP.value:
            return "human_loop"
        return "standard"

    def _parallel_decision(self, state: AdvancedForgeState) -> str:
        """Decide between parallel and sequential execution."""
        parallel_branches = state.get("parallel_branches", [])
        return "parallel" if parallel_branches and self._enable_parallel else "sequential"

    def _quality_decision(self, state: AdvancedForgeState) -> str:
        """Decide quality gate outcome."""
        quality_passed = state.get("quality_gate_passed", False)
        if quality_passed:
            return "pass"
        elif self._enable_human_loop:
            return "human_review"
        else:
            return "fail"

    def _error_decision(self, state: AdvancedForgeState) -> str:
        """Decide error handling strategy."""
        retry_count = state.get("retry_count", 0)
        max_retries = state.get("max_retries", 3)

        if retry_count < max_retries:
            return "retry"
        elif self._enable_human_loop:
            return "escalate"
        else:
            return "abort"

    def _error_handler_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Handle errors and decide recovery strategy."""
        log = list(state.get("log", []))
        error_count = state.get("error_count", 0) + 1
        retry_count = state.get("retry_count", 0)

        log.append(f"Error handler invoked (error #{error_count})")

        state.update({
            "error_count": error_count,
            "log": log
        })

        return state

    def _route_workflow_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Route workflow based on configuration."""
        log = list(state.get("log", []))
        workflow_type = state.get("workflow_type", "")
        log.append(f"Routing workflow type: {workflow_type}")

        state.update({"log": log})
        return state

    def _check_parallel_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Check if parallel execution is possible."""
        log = list(state.get("log", []))
        parallel_branches = state.get("parallel_branches", [])

        if parallel_branches and self._enable_parallel:
            log.append(f"Parallel execution enabled: {len(parallel_branches)} branches")
        else:
            log.append("Sequential execution mode")

        state.update({"log": log})
        return state

    def _merge_results_node(self, state: AdvancedForgeState) -> AdvancedForgeState:
        """Merge results from parallel execution."""
        log = list(state.get("log", []))
        log.append("Merging parallel execution results")

        # Simulate result merging
        state.update({"log": log})
        return state


# Factory function for creating advanced workflows
def create_advanced_workflow(
    workflow_type: WorkflowType,
    checkpoint_repository: CheckpointRepository,
    **kwargs
) -> AdvancedLangGraphAdapter:
    """Factory function to create advanced workflows."""

    config = {
        "enable_parallel": workflow_type in [WorkflowType.PARALLEL_EXECUTION],
        "enable_human_loop": workflow_type in [WorkflowType.HUMAN_IN_LOOP],
        **kwargs
    }

    return AdvancedLangGraphAdapter(
        checkpoint_repository=checkpoint_repository,
        **config
    )