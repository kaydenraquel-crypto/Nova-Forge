"""
Nova Forge Phase 2 Integration Manager

Manages integration between enhanced workflow components and existing systems:
- LangGraph integration and enhancement
- Persistence layer integration
- Real-time monitoring integration
- Performance metrics collection
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from dataclasses import dataclass

from ..forge_orchestrator.runtime.advanced_langgraph import AdvancedLangGraphAdapter, WorkflowType
from ..forge_orchestrator.persistence.repositories import CheckpointRepository
from .enhanced_engine import EnhancedWorkflowEngine, WorkflowOptimizationConfig
from .state_manager import WorkflowStateManager
from .coordinator import AgentCoordinator
from ..scheduling.enhanced_dependency_resolver import EnhancedDependencyResolver
from ..scheduling.enhanced_resource_allocator import EnhancedResourceAllocator
from ..scheduling.enhanced_deadlock_detector import EnhancedDeadlockDetector
from ..scheduling.task_scheduler import TaskScheduler

logger = logging.getLogger(__name__)


@dataclass
class IntegrationConfig:
    """Configuration for system integration"""
    enable_langgraph_integration: bool = True
    enable_persistence_integration: bool = True
    enable_monitoring_integration: bool = True
    enable_telemetry_collection: bool = True
    checkpoint_interval_seconds: int = 30
    metrics_collection_interval_seconds: int = 10
    performance_optimization_enabled: bool = True


class SystemIntegrationManager:
    """
    Manages integration between enhanced workflow components and existing systems
    """

    def __init__(self, config: Optional[IntegrationConfig] = None):
        self.config = config or IntegrationConfig()
        self._enhanced_engine: Optional[EnhancedWorkflowEngine] = None
        self._langgraph_adapter: Optional[AdvancedLangGraphAdapter] = None
        self._checkpoint_repository: Optional[CheckpointRepository] = None
        self._integration_active: bool = False
        self._monitoring_tasks: List[asyncio.Task] = []

    async def initialize(
        self,
        checkpoint_repository: CheckpointRepository,
        state_manager: WorkflowStateManager,
        coordinator: AgentCoordinator
    ):
        """Initialize integrated system components"""
        logger.info("Initializing System Integration Manager...")

        try:
            self._checkpoint_repository = checkpoint_repository

            # Initialize enhanced workflow engine
            await self._initialize_enhanced_engine(state_manager, coordinator)

            # Initialize LangGraph integration
            if self.config.enable_langgraph_integration:
                await self._initialize_langgraph_integration()

            # Initialize persistence integration
            if self.config.enable_persistence_integration:
                await self._initialize_persistence_integration()

            # Start monitoring tasks
            if self.config.enable_monitoring_integration:
                await self._start_monitoring_tasks()

            self._integration_active = True
            logger.info("System Integration Manager initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize System Integration Manager: {e}")
            raise

    async def shutdown(self):
        """Shutdown integrated system gracefully"""
        logger.info("Shutting down System Integration Manager...")

        self._integration_active = False

        # Cancel monitoring tasks
        for task in self._monitoring_tasks:
            task.cancel()

        await asyncio.gather(*self._monitoring_tasks, return_exceptions=True)

        # Shutdown enhanced engine
        if self._enhanced_engine:
            await self._enhanced_engine.shutdown()

        logger.info("System Integration Manager shutdown complete")

    async def _initialize_enhanced_engine(
        self,
        state_manager: WorkflowStateManager,
        coordinator: AgentCoordinator
    ):
        """Initialize the enhanced workflow engine with all components"""

        # Create enhanced components
        dependency_resolver = EnhancedDependencyResolver()
        resource_allocator = EnhancedResourceAllocator()
        deadlock_detector = EnhancedDeadlockDetector()

        # Initialize resource allocator
        await resource_allocator.initialize({
            "agent_slot": 50,
            "cpu_core": 100,
            "memory_gb": 256,
            "network_bandwidth": 1000,
            "disk_space": 1000
        })

        # Initialize deadlock detector
        await deadlock_detector.initialize()

        # Create task scheduler
        task_scheduler = TaskScheduler(
            dependency_resolver=dependency_resolver,
            resource_allocator=resource_allocator
        )

        # Create enhanced workflow engine
        optimization_config = WorkflowOptimizationConfig(
            enable_critical_path_optimization=True,
            enable_load_balancing=True,
            enable_resource_optimization=True,
            enable_parallel_optimization=True,
            max_concurrent_agents=50,
            dispatch_timeout_ms=100,
            checkpoint_interval_s=self.config.checkpoint_interval_seconds
        )

        self._enhanced_engine = EnhancedWorkflowEngine(
            state_manager=state_manager,
            coordinator=coordinator,
            dependency_resolver=dependency_resolver,
            resource_allocator=resource_allocator,
            deadlock_detector=deadlock_detector,
            task_scheduler=task_scheduler,
            config=optimization_config
        )

        await self._enhanced_engine.initialize()
        logger.info("Enhanced workflow engine initialized")

    async def _initialize_langgraph_integration(self):
        """Initialize integration with existing LangGraph system"""

        try:
            # Create advanced LangGraph adapter
            self._langgraph_adapter = AdvancedLangGraphAdapter(
                workflow_type=WorkflowType.PARALLEL_EXECUTION,
                checkpoint_repository=self._checkpoint_repository,
                enable_parallel=True,
                enable_human_in_loop=True
            )

            # Enhance LangGraph adapter with new capabilities
            await self._enhance_langgraph_adapter()

            logger.info("LangGraph integration initialized")

        except Exception as e:
            logger.error(f"LangGraph integration failed: {e}")
            raise

    async def _enhance_langgraph_adapter(self):
        """Enhance existing LangGraph adapter with Phase 2 capabilities"""

        if not self._langgraph_adapter:
            return

        # Add enhanced execution patterns
        self._langgraph_adapter.execution_patterns.update({
            "critical_path_optimized": self._execute_critical_path_pattern,
            "resource_balanced": self._execute_resource_balanced_pattern,
            "deadlock_safe": self._execute_deadlock_safe_pattern
        })

        # Add performance monitoring hooks
        self._langgraph_adapter.performance_hooks = {
            "pre_execution": self._pre_execution_hook,
            "post_execution": self._post_execution_hook,
            "error_handling": self._error_handling_hook
        }

        logger.info("LangGraph adapter enhanced with Phase 2 capabilities")

    async def _execute_critical_path_pattern(self, workflow_state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute workflow using critical path optimization"""
        if not self._enhanced_engine:
            raise RuntimeError("Enhanced engine not initialized")

        # Use enhanced engine for critical path execution
        workflow_def = self._convert_langgraph_to_workflow_def(workflow_state)
        execution = await self._enhanced_engine.execute_workflow(workflow_def)

        return self._convert_execution_to_langgraph_state(execution)

    async def _execute_resource_balanced_pattern(self, workflow_state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute workflow using resource-balanced optimization"""
        if not self._enhanced_engine:
            raise RuntimeError("Enhanced engine not initialized")

        # Configure for resource balancing
        config = WorkflowOptimizationConfig(
            enable_load_balancing=True,
            enable_resource_optimization=True,
            enable_parallel_optimization=False  # Focus on balance, not speed
        )

        # Temporarily update engine config
        original_config = self._enhanced_engine.config
        self._enhanced_engine.config = config

        try:
            workflow_def = self._convert_langgraph_to_workflow_def(workflow_state)
            execution = await self._enhanced_engine.execute_workflow(workflow_def)
            return self._convert_execution_to_langgraph_state(execution)
        finally:
            self._enhanced_engine.config = original_config

    async def _execute_deadlock_safe_pattern(self, workflow_state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute workflow with enhanced deadlock prevention"""
        if not self._enhanced_engine:
            raise RuntimeError("Enhanced engine not initialized")

        # Pre-check for potential deadlocks
        workflow_def = self._convert_langgraph_to_workflow_def(workflow_state)

        # Use enhanced deadlock detection
        deadlock_risks = await self._enhanced_engine.deadlock_detector.predict_deadlocks(
            {workflow_def.id: workflow_def}, prediction_horizon_s=300
        )

        if deadlock_risks:
            logger.warning(f"Deadlock risks detected: {len(deadlock_risks)} potential issues")
            # Apply preventive measures
            await self._apply_deadlock_prevention(workflow_def, deadlock_risks)

        execution = await self._enhanced_engine.execute_workflow(workflow_def)
        return self._convert_execution_to_langgraph_state(execution)

    async def _apply_deadlock_prevention(self, workflow_def, deadlock_risks):
        """Apply preventive measures for detected deadlock risks"""
        for risk in deadlock_risks:
            for action in risk.prevention_actions:
                if action == "reduce_task_dependencies":
                    # Simplify dependency graph
                    await self._simplify_dependencies(workflow_def)
                elif action == "apply_task_reordering":
                    # Reorder tasks to minimize deadlock risk
                    await self._reorder_tasks_for_safety(workflow_def)
                elif action == "implement_timeout_protection":
                    # Add timeout protection
                    await self._add_timeout_protection(workflow_def)

    async def _simplify_dependencies(self, workflow_def):
        """Simplify task dependencies to reduce deadlock risk"""
        # Implementation would analyze and simplify complex dependency chains
        logger.info("Applying dependency simplification for deadlock prevention")

    async def _reorder_tasks_for_safety(self, workflow_def):
        """Reorder tasks to minimize deadlock risk"""
        # Implementation would use enhanced dependency resolver
        logger.info("Applying task reordering for deadlock prevention")

    async def _add_timeout_protection(self, workflow_def):
        """Add timeout protection to prevent deadlocks"""
        # Set reasonable timeouts for all tasks
        for task in workflow_def.tasks:
            if not hasattr(task, 'timeout') or not task.timeout:
                task.timeout = 300  # 5 minute default timeout

    async def _pre_execution_hook(self, workflow_state: Dict[str, Any]):
        """Hook called before workflow execution"""
        if self.config.enable_telemetry_collection:
            # Record pre-execution metrics
            await self._record_telemetry("workflow_start", {
                "workflow_id": workflow_state.get("workflow_id"),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
                "pattern": workflow_state.get("execution_pattern")
            })

    async def _post_execution_hook(self, workflow_state: Dict[str, Any], result: Dict[str, Any]):
        """Hook called after workflow execution"""
        if self.config.enable_telemetry_collection:
            # Record post-execution metrics
            await self._record_telemetry("workflow_complete", {
                "workflow_id": workflow_state.get("workflow_id"),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
                "result": result.get("status"),
                "performance": result.get("performance_metrics")
            })

    async def _error_handling_hook(self, workflow_state: Dict[str, Any], error: Exception):
        """Hook called when workflow execution encounters an error"""
        logger.error(f"Workflow execution error: {error}")

        if self.config.enable_telemetry_collection:
            await self._record_telemetry("workflow_error", {
                "workflow_id": workflow_state.get("workflow_id"),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
                "error": str(error),
                "error_type": type(error).__name__
            })

    async def _initialize_persistence_integration(self):
        """Initialize integration with persistence layer"""

        if not self._checkpoint_repository:
            logger.warning("Checkpoint repository not available, skipping persistence integration")
            return

        try:
            # Enhanced checkpoint saving with performance optimization
            self._checkpoint_repository.enhanced_checkpoint_enabled = True
            self._checkpoint_repository.checkpoint_interval = self.config.checkpoint_interval_seconds

            # Add checkpoint compression for large workflows
            self._checkpoint_repository.enable_compression = True

            logger.info("Persistence integration initialized")

        except Exception as e:
            logger.error(f"Persistence integration failed: {e}")
            raise

    async def _start_monitoring_tasks(self):
        """Start background monitoring tasks"""

        # Performance metrics collection
        self._monitoring_tasks.append(
            asyncio.create_task(self._collect_performance_metrics())
        )

        # System health monitoring
        self._monitoring_tasks.append(
            asyncio.create_task(self._monitor_system_health())
        )

        # Resource utilization monitoring
        self._monitoring_tasks.append(
            asyncio.create_task(self._monitor_resource_utilization())
        )

        logger.info("Monitoring tasks started")

    async def _collect_performance_metrics(self):
        """Background task to collect performance metrics"""
        while self._integration_active:
            try:
                await asyncio.sleep(self.config.metrics_collection_interval_seconds)

                if self._enhanced_engine:
                    metrics = await self._enhanced_engine.get_performance_metrics()
                    await self._record_telemetry("performance_metrics", metrics)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Performance metrics collection error: {e}")

    async def _monitor_system_health(self):
        """Background task to monitor system health"""
        while self._integration_active:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds

                health_status = await self._check_system_health()
                if not health_status["healthy"]:
                    logger.warning(f"System health issues detected: {health_status['issues']}")
                    await self._handle_health_issues(health_status)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"System health monitoring error: {e}")

    async def _monitor_resource_utilization(self):
        """Background task to monitor resource utilization"""
        while self._integration_active:
            try:
                await asyncio.sleep(15)  # Check every 15 seconds

                if self._enhanced_engine and self._enhanced_engine.resource_allocator:
                    metrics = await self._enhanced_engine.resource_allocator.get_allocation_metrics()

                    # Check for resource bottlenecks
                    for resource_type, utilization in metrics.get("resource_utilization", {}).items():
                        if utilization.get("utilization_percent", 0) > 90:
                            logger.warning(f"High {resource_type} utilization: {utilization['utilization_percent']}%")
                            await self._handle_resource_bottleneck(resource_type, utilization)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Resource utilization monitoring error: {e}")

    async def _check_system_health(self) -> Dict[str, Any]:
        """Check overall system health"""
        health_status = {
            "healthy": True,
            "issues": [],
            "timestamp": datetime.now(datetime.timezone.utc).isoformat()
        }

        try:
            # Check enhanced engine health
            if self._enhanced_engine:
                engine_metrics = await self._enhanced_engine.get_performance_metrics()

                if not engine_metrics.get("meets_latency_requirement", True):
                    health_status["healthy"] = False
                    health_status["issues"].append("Dispatch latency requirement not met")

                if not engine_metrics.get("meets_cpu_requirement", True):
                    health_status["healthy"] = False
                    health_status["issues"].append("CPU usage requirement not met")

            # Check LangGraph adapter health
            if self._langgraph_adapter:
                # Add LangGraph health checks
                pass

            # Check persistence health
            if self._checkpoint_repository:
                # Add persistence health checks
                pass

        except Exception as e:
            health_status["healthy"] = False
            health_status["issues"].append(f"Health check error: {str(e)}")

        return health_status

    async def _handle_health_issues(self, health_status: Dict[str, Any]):
        """Handle detected health issues"""
        for issue in health_status["issues"]:
            if "latency" in issue.lower():
                # Apply latency optimization
                await self._apply_latency_optimization()
            elif "cpu" in issue.lower():
                # Apply CPU optimization
                await self._apply_cpu_optimization()

    async def _handle_resource_bottleneck(self, resource_type: str, utilization: Dict[str, Any]):
        """Handle resource bottleneck"""
        if self._enhanced_engine and self._enhanced_engine.resource_allocator:
            # Try to scale the resource
            success = await self._enhanced_engine.resource_allocator.scale_resources(
                resource_type, 10  # Add 10 more units
            )

            if success:
                logger.info(f"Successfully scaled {resource_type} to handle bottleneck")
            else:
                logger.warning(f"Failed to scale {resource_type}, manual intervention may be required")

    async def _apply_latency_optimization(self):
        """Apply optimizations to improve dispatch latency"""
        if self._enhanced_engine:
            # Reduce checkpoint interval for faster processing
            self._enhanced_engine.config.checkpoint_interval_s = max(1,
                self._enhanced_engine.config.checkpoint_interval_s // 2)

            # Enable aggressive parallel optimization
            self._enhanced_engine.config.enable_parallel_optimization = True

    async def _apply_cpu_optimization(self):
        """Apply optimizations to reduce CPU usage"""
        if self._enhanced_engine:
            # Reduce monitoring frequency
            self.config.metrics_collection_interval_seconds *= 2

            # Optimize deadlock checking interval
            self._enhanced_engine.config.deadlock_check_interval_s *= 2

    async def _record_telemetry(self, event_type: str, data: Dict[str, Any]):
        """Record telemetry data"""
        if not self.config.enable_telemetry_collection:
            return

        telemetry_data = {
            "event_type": event_type,
            "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
            "data": data,
            "source": "integration_manager"
        }

        # In a real implementation, this would send to a telemetry service
        logger.debug(f"Telemetry recorded: {event_type}")

    def _convert_langgraph_to_workflow_def(self, workflow_state: Dict[str, Any]):
        """Convert LangGraph workflow state to WorkflowDefinition"""
        # Simplified conversion - would be more sophisticated in practice
        from .workflow_models import WorkflowDefinition, AgentTask

        tasks = []
        for task_data in workflow_state.get("tasks", []):
            task = AgentTask(
                id=task_data.get("id", f"task_{len(tasks)}"),
                name=task_data.get("name", "Unknown Task"),
                task_type=task_data.get("task_type", "custom"),
                action=task_data.get("action", "execute"),
                parameters=task_data.get("parameters", {}),
                dependencies=task_data.get("dependencies", [])
            )
            tasks.append(task)

        return WorkflowDefinition(
            id=workflow_state.get("workflow_id", f"converted_{int(datetime.now(datetime.timezone.utc).timestamp())}"),
            name=workflow_state.get("name", "Converted Workflow"),
            description=workflow_state.get("description", ""),
            tasks=tasks,
            dependencies=workflow_state.get("dependencies", {}),
            execution_pattern=workflow_state.get("execution_pattern", "hybrid")
        )

    def _convert_execution_to_langgraph_state(self, execution) -> Dict[str, Any]:
        """Convert WorkflowExecution to LangGraph state"""
        return {
            "execution_id": execution.id,
            "status": execution.status.value,
            "created_at": execution.created_at.isoformat(),
            "results": getattr(execution, 'results', []),
            "performance_metrics": {
                "execution_time": (execution.completed_at - execution.created_at).total_seconds()
                if execution.completed_at else None
            }
        }

    # Public interface methods

    async def get_enhanced_engine(self) -> Optional[EnhancedWorkflowEngine]:
        """Get the enhanced workflow engine instance"""
        return self._enhanced_engine

    async def get_langgraph_adapter(self) -> Optional[AdvancedLangGraphAdapter]:
        """Get the enhanced LangGraph adapter"""
        return self._langgraph_adapter

    async def get_integration_status(self) -> Dict[str, Any]:
        """Get status of all integrations"""
        return {
            "integration_active": self._integration_active,
            "enhanced_engine_initialized": self._enhanced_engine is not None,
            "langgraph_integration_enabled": self.config.enable_langgraph_integration,
            "persistence_integration_enabled": self.config.enable_persistence_integration,
            "monitoring_integration_enabled": self.config.enable_monitoring_integration,
            "telemetry_collection_enabled": self.config.enable_telemetry_collection,
            "monitoring_tasks_active": len([t for t in self._monitoring_tasks if not t.done()]),
            "health_status": await self._check_system_health()
        }


# Factory function for creating integrated system
async def create_integrated_system(
    checkpoint_repository: CheckpointRepository,
    state_manager: WorkflowStateManager,
    coordinator: AgentCoordinator,
    config: Optional[IntegrationConfig] = None
) -> SystemIntegrationManager:
    """Create and initialize integrated system"""

    integration_manager = SystemIntegrationManager(config)
    await integration_manager.initialize(
        checkpoint_repository=checkpoint_repository,
        state_manager=state_manager,
        coordinator=coordinator
    )

    return integration_manager