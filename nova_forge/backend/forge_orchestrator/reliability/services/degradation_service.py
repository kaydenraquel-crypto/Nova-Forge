"""Graceful degradation engine with intelligent service degradation levels."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Callable, Set
from dataclasses import asdict, dataclass, field
from uuid import uuid4
import statistics
from collections import defaultdict, deque

from sqlalchemy.orm import Session

from ..models.circuit_breaker_models import (
    DegradationEventModel,
    DegradationLevel,
    DegradationConfig,
    DegradationMetrics,
    FailureType,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.reliability.degradation")


@dataclass
class ServiceHealth:
    """Service health status."""
    service_name: str
    health_score: float  # 0-100
    error_rate: float
    response_time_p95: float
    cpu_utilization: float
    memory_utilization: float
    dependency_health: float
    last_updated: datetime
    issues: List[str] = field(default_factory=list)


@dataclass
class DegradationAction:
    """Action to be taken during degradation."""
    action_type: str  # disable_feature, reduce_quality, enable_cache, etc.
    target: str  # Feature/component being affected
    parameters: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


@dataclass
class DegradationPlan:
    """Plan for degrading a service."""
    service_name: str
    target_level: DegradationLevel
    actions: List[DegradationAction]
    estimated_impact: Dict[str, Any]
    rollback_plan: List[DegradationAction]
    trigger_reason: str


class FeatureFlag:
    """Feature flag for degradation control."""

    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled
        self.degradation_overrides: Dict[DegradationLevel, bool] = {}

    def is_enabled(self, degradation_level: DegradationLevel = DegradationLevel.NONE) -> bool:
        """Check if feature is enabled at given degradation level."""
        if degradation_level in self.degradation_overrides:
            return self.degradation_overrides[degradation_level]
        return self.enabled

    def set_degradation_override(self, level: DegradationLevel, enabled: bool) -> None:
        """Set feature state for specific degradation level."""
        self.degradation_overrides[level] = enabled


class ServiceDegradationManager:
    """Manages degradation for a specific service."""

    def __init__(
        self,
        service_name: str,
        config: DegradationConfig,
        session_manager: ForgeSessionManager
    ):
        self.service_name = service_name
        self.config = config
        self.session_manager = session_manager

        # Current state
        self.current_level = DegradationLevel.NONE
        self.active_actions: List[DegradationAction] = []
        self.degradation_start_time: Optional[datetime] = None

        # Feature flags
        self.feature_flags: Dict[str, FeatureFlag] = {}

        # Health monitoring
        self.health_history: deque = deque(maxlen=100)
        self.metrics_window: deque = deque(maxlen=50)

        # Callbacks
        self.degradation_callbacks: List[Callable] = []
        self.recovery_callbacks: List[Callable] = []

    async def assess_health(self, metrics: Dict[str, float]) -> ServiceHealth:
        """Assess current service health based on metrics."""
        health_score = 100.0
        issues = []

        # Check each threshold
        for metric_name, threshold in self.config.trigger_thresholds.items():
            if metric_name in metrics:
                current_value = metrics[metric_name]

                if metric_name == "error_rate":
                    if current_value > threshold:
                        impact = min(50, (current_value - threshold) / threshold * 50)
                        health_score -= impact
                        issues.append(f"High error rate: {current_value:.2%} > {threshold:.2%}")

                elif metric_name == "response_time_p95":
                    if current_value > threshold:
                        impact = min(30, (current_value - threshold) / threshold * 30)
                        health_score -= impact
                        issues.append(f"High response time: {current_value:.0f}ms > {threshold:.0f}ms")

                elif metric_name in ["cpu_utilization", "memory_utilization"]:
                    if current_value > threshold:
                        impact = min(20, (current_value - threshold) / (1 - threshold) * 20)
                        health_score -= impact
                        issues.append(f"High {metric_name}: {current_value:.1%} > {threshold:.1%}")

                elif metric_name == "dependency_failures":
                    if current_value > threshold:
                        impact = min(40, (current_value - threshold) / threshold * 40)
                        health_score -= impact
                        issues.append(f"High dependency failures: {current_value:.2%} > {threshold:.2%}")

        health_score = max(0, health_score)

        health = ServiceHealth(
            service_name=self.service_name,
            health_score=health_score,
            error_rate=metrics.get("error_rate", 0.0),
            response_time_p95=metrics.get("response_time_p95", 0.0),
            cpu_utilization=metrics.get("cpu_utilization", 0.0),
            memory_utilization=metrics.get("memory_utilization", 0.0),
            dependency_health=1.0 - metrics.get("dependency_failures", 0.0),
            last_updated=datetime.now(UTC),
            issues=issues
        )

        # Store in history
        self.health_history.append(health)

        return health

    async def determine_required_degradation_level(self, health: ServiceHealth) -> DegradationLevel:
        """Determine what degradation level is required based on health."""
        if not self.config.enabled:
            return DegradationLevel.NONE

        if health.health_score >= 90:
            return DegradationLevel.NONE
        elif health.health_score >= 70:
            return DegradationLevel.MINIMAL
        elif health.health_score >= 50:
            return DegradationLevel.MODERATE
        elif health.health_score >= 25:
            return DegradationLevel.SEVERE
        else:
            return DegradationLevel.EMERGENCY

    async def create_degradation_plan(
        self,
        target_level: DegradationLevel,
        health: ServiceHealth
    ) -> DegradationPlan:
        """Create a plan for degrading to the target level."""
        if target_level not in self.config.levels:
            raise ValueError(f"Unknown degradation level: {target_level}")

        level_config = self.config.levels[target_level]
        actions = []
        rollback_actions = []

        # Feature disabling actions
        features_to_disable = level_config.get("disable_features", [])
        for feature in features_to_disable:
            if feature == "*":
                # Disable all non-essential features
                for feature_name, flag in self.feature_flags.items():
                    if flag.enabled and not feature_name.startswith("essential_"):
                        actions.append(DegradationAction(
                            action_type="disable_feature",
                            target=feature_name,
                            description=f"Disable feature {feature_name}"
                        ))
                        rollback_actions.append(DegradationAction(
                            action_type="enable_feature",
                            target=feature_name,
                            description=f"Re-enable feature {feature_name}"
                        ))
            else:
                actions.append(DegradationAction(
                    action_type="disable_feature",
                    target=feature,
                    description=f"Disable feature {feature}"
                ))
                rollback_actions.append(DegradationAction(
                    action_type="enable_feature",
                    target=feature,
                    description=f"Re-enable feature {feature}"
                ))

        # Quality reduction actions
        if level_config.get("reduce_quality", False):
            actions.append(DegradationAction(
                action_type="reduce_quality",
                target="all_services",
                parameters={"quality_level": 0.7},
                description="Reduce service quality to 70%"
            ))
            rollback_actions.append(DegradationAction(
                action_type="restore_quality",
                target="all_services",
                parameters={"quality_level": 1.0},
                description="Restore full service quality"
            ))

        # Cache extension actions
        if level_config.get("cache_extend", False):
            actions.append(DegradationAction(
                action_type="extend_cache",
                target="all_caches",
                parameters={"extension_factor": 3.0},
                description="Extend cache TTL by 3x"
            ))
            rollback_actions.append(DegradationAction(
                action_type="restore_cache",
                target="all_caches",
                description="Restore normal cache TTL"
            ))

        # Read-only mode
        if level_config.get("read_only", False):
            actions.append(DegradationAction(
                action_type="enable_read_only",
                target="all_endpoints",
                description="Enable read-only mode"
            ))
            rollback_actions.append(DegradationAction(
                action_type="disable_read_only",
                target="all_endpoints",
                description="Disable read-only mode"
            ))

        # Static content serving
        if level_config.get("serve_static_only", False):
            actions.append(DegradationAction(
                action_type="enable_static_only",
                target="web_server",
                description="Serve only static content"
            ))
            rollback_actions.append(DegradationAction(
                action_type="disable_static_only",
                target="web_server",
                description="Resume dynamic content serving"
            ))

        # Estimate impact
        estimated_impact = {
            "performance_improvement": self._estimate_performance_improvement(actions),
            "feature_availability": self._estimate_feature_availability(actions),
            "user_experience_impact": self._estimate_ux_impact(actions),
            "resource_savings": self._estimate_resource_savings(actions)
        }

        return DegradationPlan(
            service_name=self.service_name,
            target_level=target_level,
            actions=actions,
            estimated_impact=estimated_impact,
            rollback_plan=rollback_actions,
            trigger_reason=f"Health score: {health.health_score:.1f}, Issues: {', '.join(health.issues[:3])}"
        )

    async def execute_degradation_plan(self, plan: DegradationPlan) -> bool:
        """Execute a degradation plan."""
        try:
            # Record degradation event start
            event_id = await self._start_degradation_event(plan)

            # Execute actions
            executed_actions = []
            for action in plan.actions:
                success = await self._execute_action(action)
                if success:
                    executed_actions.append(action)
                else:
                    logger.error(f"Failed to execute degradation action: {action.description}")

            if executed_actions:
                self.current_level = plan.target_level
                self.active_actions = executed_actions
                self.degradation_start_time = datetime.now(UTC)

                # Trigger callbacks
                for callback in self.degradation_callbacks:
                    try:
                        await callback(self.service_name, plan.target_level, executed_actions)
                    except Exception as e:
                        logger.error(f"Degradation callback failed: {e}")

                logger.warning(f"Service {self.service_name} degraded to {plan.target_level.value}")
                return True
            else:
                logger.error(f"No degradation actions could be executed for {self.service_name}")
                return False

        except Exception as e:
            logger.error(f"Failed to execute degradation plan for {self.service_name}: {e}")
            return False

    async def attempt_recovery(self, health: ServiceHealth) -> bool:
        """Attempt to recover from degradation."""
        if self.current_level == DegradationLevel.NONE:
            return True  # Already at normal level

        required_level = await self.determine_required_degradation_level(health)

        # Can we improve the degradation level?
        if required_level.value < self.current_level.value or required_level == DegradationLevel.NONE:
            return await self._recover_to_level(required_level, health)

        return False

    async def _recover_to_level(self, target_level: DegradationLevel, health: ServiceHealth) -> bool:
        """Recover to a specific degradation level."""
        if target_level == DegradationLevel.NONE:
            # Full recovery - execute all rollback actions
            rollback_actions = []
            for action in self.active_actions:
                rollback_action = self._create_rollback_action(action)
                if rollback_action:
                    rollback_actions.append(rollback_action)

            success = await self._execute_rollback_actions(rollback_actions)
            if success:
                await self._complete_degradation_event(True)
                self.current_level = DegradationLevel.NONE
                self.active_actions = []
                self.degradation_start_time = None

                # Trigger recovery callbacks
                for callback in self.recovery_callbacks:
                    try:
                        await callback(self.service_name, DegradationLevel.NONE)
                    except Exception as e:
                        logger.error(f"Recovery callback failed: {e}")

                logger.info(f"Service {self.service_name} fully recovered from degradation")
                return True

        else:
            # Partial recovery - create new plan for target level
            new_plan = await self.create_degradation_plan(target_level, health)
            return await self.execute_degradation_plan(new_plan)

        return False

    async def _execute_action(self, action: DegradationAction) -> bool:
        """Execute a single degradation action."""
        try:
            if action.action_type == "disable_feature":
                return await self._disable_feature(action.target)
            elif action.action_type == "reduce_quality":
                return await self._reduce_quality(action.parameters.get("quality_level", 0.7))
            elif action.action_type == "extend_cache":
                return await self._extend_cache_ttl(action.parameters.get("extension_factor", 2.0))
            elif action.action_type == "enable_read_only":
                return await self._enable_read_only_mode()
            elif action.action_type == "enable_static_only":
                return await self._enable_static_only_mode()
            else:
                logger.warning(f"Unknown degradation action type: {action.action_type}")
                return False

        except Exception as e:
            logger.error(f"Failed to execute action {action.action_type}: {e}")
            return False

    async def _disable_feature(self, feature_name: str) -> bool:
        """Disable a specific feature."""
        if feature_name in self.feature_flags:
            self.feature_flags[feature_name].enabled = False
            logger.info(f"Disabled feature: {feature_name}")
            return True
        else:
            # Create disabled feature flag
            self.feature_flags[feature_name] = FeatureFlag(feature_name, enabled=False)
            logger.info(f"Created and disabled feature flag: {feature_name}")
            return True

    async def _reduce_quality(self, quality_level: float) -> bool:
        """Reduce service quality."""
        # This would integrate with service configuration
        logger.info(f"Reduced service quality to {quality_level * 100}%")
        return True

    async def _extend_cache_ttl(self, extension_factor: float) -> bool:
        """Extend cache time-to-live."""
        # This would integrate with caching layer
        logger.info(f"Extended cache TTL by factor of {extension_factor}")
        return True

    async def _enable_read_only_mode(self) -> bool:
        """Enable read-only mode."""
        # This would integrate with application middleware
        logger.info("Enabled read-only mode")
        return True

    async def _enable_static_only_mode(self) -> bool:
        """Enable static-only serving mode."""
        # This would integrate with web server configuration
        logger.info("Enabled static-only serving mode")
        return True

    async def _execute_rollback_actions(self, actions: List[DegradationAction]) -> bool:
        """Execute rollback actions."""
        success_count = 0
        for action in actions:
            try:
                if await self._execute_action(action):
                    success_count += 1
            except Exception as e:
                logger.error(f"Rollback action failed: {e}")

        return success_count == len(actions)

    def _create_rollback_action(self, original_action: DegradationAction) -> Optional[DegradationAction]:
        """Create rollback action for an original action."""
        rollback_map = {
            "disable_feature": "enable_feature",
            "reduce_quality": "restore_quality",
            "extend_cache": "restore_cache",
            "enable_read_only": "disable_read_only",
            "enable_static_only": "disable_static_only"
        }

        rollback_type = rollback_map.get(original_action.action_type)
        if rollback_type:
            return DegradationAction(
                action_type=rollback_type,
                target=original_action.target,
                parameters=original_action.parameters,
                description=f"Rollback: {original_action.description}"
            )
        return None

    async def _start_degradation_event(self, plan: DegradationPlan) -> str:
        """Start a degradation event record."""
        event_id = str(uuid4())

        with self.session_manager.get_session() as session:
            event = DegradationEventModel(
                event_id=event_id,
                service_name=self.service_name,
                degradation_level=plan.target_level.value,
                trigger_reason=plan.trigger_reason,
                trigger_metrics={},  # Would include actual metrics
                trigger_thresholds=self.config.trigger_thresholds,
                features_disabled=[action.target for action in plan.actions if action.action_type == "disable_feature"],
                configuration_changes={}  # Would include configuration changes
            )
            session.add(event)
            session.commit()

        return event_id

    async def _complete_degradation_event(self, recovered_automatically: bool) -> None:
        """Complete the current degradation event."""
        if not self.degradation_start_time:
            return

        with self.session_manager.get_session() as session:
            # Find the most recent uncompleted event
            event = session.query(DegradationEventModel).filter(
                DegradationEventModel.service_name == self.service_name,
                DegradationEventModel.ended_at.is_(None)
            ).order_by(DegradationEventModel.started_at.desc()).first()

            if event:
                event.ended_at = datetime.now(UTC)
                event.duration_seconds = (event.ended_at - event.started_at).total_seconds()
                event.recovered_automatically = recovered_automatically
                event.recovery_trigger = "health_improvement" if recovered_automatically else "manual"
                session.commit()

    def _estimate_performance_improvement(self, actions: List[DegradationAction]) -> float:
        """Estimate performance improvement from actions."""
        improvement = 0.0
        for action in actions:
            if action.action_type == "disable_feature":
                improvement += 5.0  # 5% improvement per disabled feature
            elif action.action_type == "reduce_quality":
                improvement += 15.0  # 15% improvement from quality reduction
            elif action.action_type == "extend_cache":
                improvement += 10.0  # 10% improvement from cache extension
        return min(improvement, 50.0)  # Cap at 50%

    def _estimate_feature_availability(self, actions: List[DegradationAction]) -> float:
        """Estimate remaining feature availability."""
        disabled_features = len([a for a in actions if a.action_type == "disable_feature"])
        total_features = len(self.feature_flags) or 10  # Assume 10 if no flags defined
        return max(0, (total_features - disabled_features) / total_features * 100)

    def _estimate_ux_impact(self, actions: List[DegradationAction]) -> str:
        """Estimate user experience impact."""
        impact_score = 0
        for action in actions:
            if action.action_type == "disable_feature":
                impact_score += 1
            elif action.action_type == "reduce_quality":
                impact_score += 3
            elif action.action_type == "enable_read_only":
                impact_score += 4
            elif action.action_type == "enable_static_only":
                impact_score += 5

        if impact_score <= 2:
            return "minimal"
        elif impact_score <= 5:
            return "moderate"
        elif impact_score <= 8:
            return "significant"
        else:
            return "severe"

    def _estimate_resource_savings(self, actions: List[DegradationAction]) -> Dict[str, float]:
        """Estimate resource savings from actions."""
        savings = {"cpu": 0.0, "memory": 0.0, "network": 0.0}

        for action in actions:
            if action.action_type == "disable_feature":
                savings["cpu"] += 2.0
                savings["memory"] += 1.5
            elif action.action_type == "reduce_quality":
                savings["cpu"] += 15.0
                savings["memory"] += 10.0
                savings["network"] += 20.0
            elif action.action_type == "extend_cache":
                savings["cpu"] += 10.0
                savings["network"] += 15.0

        return savings

    def register_degradation_callback(self, callback: Callable) -> None:
        """Register callback for degradation events."""
        self.degradation_callbacks.append(callback)

    def register_recovery_callback(self, callback: Callable) -> None:
        """Register callback for recovery events."""
        self.recovery_callbacks.append(callback)

    def is_feature_enabled(self, feature_name: str) -> bool:
        """Check if a feature is currently enabled."""
        if feature_name in self.feature_flags:
            return self.feature_flags[feature_name].is_enabled(self.current_level)
        return True  # Default to enabled for undefined features


class GracefulDegradationEngine:
    """Main engine for managing graceful degradation across services."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.service_managers: Dict[str, ServiceDegradationManager] = {}
        self.global_config = DegradationConfig()
        self.monitoring_enabled = True
        self.monitoring_interval = 30  # seconds

    async def register_service(
        self,
        service_name: str,
        config: Optional[DegradationConfig] = None
    ) -> ServiceDegradationManager:
        """Register a service for degradation management."""
        if config is None:
            config = self.global_config

        manager = ServiceDegradationManager(service_name, config, self.session_manager)
        self.service_managers[service_name] = manager

        logger.info(f"Registered service {service_name} for degradation management")
        return manager

    async def update_service_health(self, service_name: str, metrics: Dict[str, float]) -> None:
        """Update health metrics for a service and potentially trigger degradation."""
        if service_name not in self.service_managers:
            # Auto-register service with default config
            await self.register_service(service_name)

        manager = self.service_managers[service_name]

        # Assess health
        health = await manager.assess_health(metrics)

        # Determine required degradation level
        required_level = await manager.determine_required_degradation_level(health)

        # Take action if needed
        if required_level != manager.current_level:
            if required_level.value > manager.current_level.value:
                # Need to degrade further
                plan = await manager.create_degradation_plan(required_level, health)
                success = await manager.execute_degradation_plan(plan)
                if success:
                    logger.warning(f"Degraded {service_name} to {required_level.value}")
                else:
                    logger.error(f"Failed to degrade {service_name} to {required_level.value}")
            else:
                # Can potentially recover
                success = await manager.attempt_recovery(health)
                if success:
                    logger.info(f"Recovered {service_name} to better degradation level")

    async def force_degradation(
        self,
        service_name: str,
        level: DegradationLevel,
        reason: str = "Manual override"
    ) -> bool:
        """Force a service to a specific degradation level."""
        if service_name not in self.service_managers:
            return False

        manager = self.service_managers[service_name]

        # Create fake health to justify the degradation
        health = ServiceHealth(
            service_name=service_name,
            health_score=0.0,
            error_rate=1.0,
            response_time_p95=10000.0,
            cpu_utilization=1.0,
            memory_utilization=1.0,
            dependency_health=0.0,
            last_updated=datetime.now(UTC),
            issues=[reason]
        )

        plan = await manager.create_degradation_plan(level, health)
        plan.trigger_reason = reason

        return await manager.execute_degradation_plan(plan)

    async def force_recovery(self, service_name: str) -> bool:
        """Force recovery of a service to normal operation."""
        if service_name not in self.service_managers:
            return False

        manager = self.service_managers[service_name]

        # Create healthy metrics to justify recovery
        health = ServiceHealth(
            service_name=service_name,
            health_score=100.0,
            error_rate=0.0,
            response_time_p95=100.0,
            cpu_utilization=0.3,
            memory_utilization=0.4,
            dependency_health=1.0,
            last_updated=datetime.now(UTC),
            issues=[]
        )

        return await manager._recover_to_level(DegradationLevel.NONE, health)

    async def get_service_status(self, service_name: str) -> Optional[Dict[str, Any]]:
        """Get current degradation status for a service."""
        if service_name not in self.service_managers:
            return None

        manager = self.service_managers[service_name]

        return {
            "service_name": service_name,
            "current_level": manager.current_level.value,
            "active_actions": len(manager.active_actions),
            "degradation_start_time": manager.degradation_start_time.isoformat() if manager.degradation_start_time else None,
            "enabled_features": {
                name: flag.is_enabled(manager.current_level)
                for name, flag in manager.feature_flags.items()
            },
            "health_history_size": len(manager.health_history),
            "last_health_score": manager.health_history[-1].health_score if manager.health_history else None
        }

    async def get_all_service_status(self) -> Dict[str, Dict[str, Any]]:
        """Get degradation status for all services."""
        status = {}
        for service_name in self.service_managers:
            service_status = await self.get_service_status(service_name)
            if service_status:
                status[service_name] = service_status
        return status

    async def get_degradation_metrics(self, service_name: str, days: int = 7) -> DegradationMetrics:
        """Get degradation metrics for a service."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        with self.session_manager.get_session() as session:
            events = session.query(DegradationEventModel).filter(
                DegradationEventModel.service_name == service_name,
                DegradationEventModel.started_at >= start_date
            ).all()

            total_events = len(events)
            total_duration_hours = sum(
                (event.duration_seconds or 0) / 3600 for event in events
            )

            average_duration = (total_duration_hours / total_events) if total_events > 0 else 0

            recovery_count = len([e for e in events if e.recovered_automatically])
            recovery_rate = (recovery_count / total_events * 100) if total_events > 0 else 100

            # Current level
            manager = self.service_managers.get(service_name)
            current_level = manager.current_level if manager else DegradationLevel.NONE

            return DegradationMetrics(
                service_name=service_name,
                current_level=current_level,
                total_events=total_events,
                total_duration_hours=total_duration_hours,
                average_event_duration=average_duration,
                recovery_rate=recovery_rate,
                impact_summary={
                    "analysis_period_days": days,
                    "events_analyzed": total_events,
                    "automatic_recoveries": recovery_count
                }
            )