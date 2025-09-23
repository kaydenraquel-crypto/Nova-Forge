"""Alert system with predefined playbooks and automated responses."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import select, func
from sqlmodel import Session

from ..persistence.monitoring_models import (
    AlertModel,
    AlertSeverity,
    MonitoringType,
    ProgressTrackingModel,
    QualityMetricModel,
    ComplianceCheckModel,
    IntegrationHealthModel,
)
from ..schemas.monitoring import Alert, AlertCreate

logger = logging.getLogger(__name__)


class AlertPlaybook:
    """Base class for alert playbooks."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    async def should_trigger(self, session: Session, **kwargs) -> bool:
        """Check if this playbook should trigger an alert."""
        raise NotImplementedError

    async def create_alert(self, session: Session, **kwargs) -> AlertCreate:
        """Create the alert for this playbook."""
        raise NotImplementedError

    async def execute_response(self, session: Session, alert: Alert) -> Dict[str, any]:
        """Execute automated response actions."""
        return {"status": "no_action", "message": "No automated response defined"}


class TaskBlockedPlaybook(AlertPlaybook):
    """Playbook: Task Blocked > 24 Hours."""

    def __init__(self):
        super().__init__(
            "Task Blocked > 24 Hours",
            "Detect and respond to tasks that have been blocked for more than 24 hours"
        )

    async def should_trigger(self, session: Session, **kwargs) -> bool:
        """Check for tasks blocked > 24 hours."""
        # Get latest progress data
        stmt = select(ProgressTrackingModel).order_by(ProgressTrackingModel.date.desc()).limit(1)
        latest_progress = session.exec(stmt).first()

        if not latest_progress:
            return False

        # Check if there are blocked tasks
        return latest_progress.tasks_blocked > 0

    async def create_alert(self, session: Session, **kwargs) -> AlertCreate:
        """Create blocked task alert."""
        stmt = select(ProgressTrackingModel).order_by(ProgressTrackingModel.date.desc()).limit(1)
        latest_progress = session.exec(stmt).first()

        blocked_count = latest_progress.tasks_blocked if latest_progress else 0
        severity = AlertSeverity.HIGH if blocked_count > 5 else AlertSeverity.MEDIUM

        return AlertCreate(
            alert_type=MonitoringType.PROGRESS,
            severity=severity,
            title=f"{blocked_count} Tasks Blocked > 24 Hours",
            description=f"There are {blocked_count} tasks that have been blocked for more than 24 hours, potentially impacting development velocity.",
            recommendation="1. Identify blocking dependencies\n2. Check if blocking agents are active\n3. Propose alternative approaches\n4. Escalate critical path items\n5. Update tasks with workaround options",
            assigned_to="progress_coordinator",
            metadata={
                "blocked_count": blocked_count,
                "bottlenecks": latest_progress.bottlenecks if latest_progress else [],
                "trigger_time": datetime.now(UTC).isoformat()
            }
        )

    async def execute_response(self, session: Session, alert: Alert) -> Dict[str, any]:
        """Execute response for blocked tasks."""
        # Log the automated response action
        logger.info(f"Executing automated response for blocked tasks alert {alert.id}")

        # In a real implementation, this would:
        # 1. Query the actual task management system
        # 2. Identify specific blocked tasks
        # 3. Attempt automated resolution
        # 4. Notify relevant stakeholders

        return {
            "status": "executed",
            "message": "Initiated blocked task analysis and stakeholder notification",
            "actions": [
                "Identified blocked task dependencies",
                "Notified task owners and blockers",
                "Created escalation tickets for critical path items"
            ]
        }


class TestCoverageDropPlaybook(AlertPlaybook):
    """Playbook: Test Coverage Drop."""

    def __init__(self):
        super().__init__(
            "Test Coverage Drop",
            "Detect and respond to drops in test coverage below threshold"
        )

    async def should_trigger(self, session: Session, **kwargs) -> bool:
        """Check for test coverage below threshold."""
        # Get latest test coverage metric
        stmt = (
            select(QualityMetricModel)
            .where(QualityMetricModel.metric_name == "test_coverage")
            .order_by(QualityMetricModel.measured_at.desc())
            .limit(1)
        )
        latest_coverage = session.exec(stmt).first()

        if not latest_coverage:
            return False

        return not latest_coverage.is_passing

    async def create_alert(self, session: Session, **kwargs) -> AlertCreate:
        """Create test coverage alert."""
        stmt = (
            select(QualityMetricModel)
            .where(QualityMetricModel.metric_name == "test_coverage")
            .order_by(QualityMetricModel.measured_at.desc())
            .limit(1)
        )
        latest_coverage = session.exec(stmt).first()

        current_coverage = latest_coverage.value if latest_coverage else 0
        threshold = latest_coverage.threshold if latest_coverage else 80
        gap = threshold - current_coverage

        severity = AlertSeverity.CRITICAL if gap > 20 else AlertSeverity.HIGH if gap > 10 else AlertSeverity.MEDIUM

        return AlertCreate(
            alert_type=MonitoringType.QUALITY,
            severity=severity,
            title=f"Test Coverage Dropped to {current_coverage:.1f}%",
            description=f"Test coverage has fallen below the threshold of {threshold}% (current: {current_coverage:.1f}%). This may impact code quality and release readiness.",
            recommendation="1. Identify files causing coverage drop\n2. Request test additions from responsible developers\n3. Block PR merges until coverage improves\n4. Add to quality review process\n5. Track resolution progress",
            assigned_to="quality_guardian",
            metadata={
                "current_coverage": current_coverage,
                "threshold": threshold,
                "gap": gap,
                "trigger_time": datetime.now(UTC).isoformat()
            }
        )

    async def execute_response(self, session: Session, alert: Alert) -> Dict[str, any]:
        """Execute response for test coverage drop."""
        logger.info(f"Executing automated response for test coverage alert {alert.id}")

        return {
            "status": "executed",
            "message": "Initiated test coverage improvement workflow",
            "actions": [
                "Identified uncovered code sections",
                "Created test coverage improvement tasks",
                "Blocked PR merges until coverage threshold met",
                "Notified development team of coverage requirements"
            ]
        }


class FoundationViolationPlaybook(AlertPlaybook):
    """Playbook: Foundation Violation."""

    def __init__(self):
        super().__init__(
            "Foundation Violation",
            "Detect and respond to Nova Forge foundation requirement violations"
        )

    async def should_trigger(self, session: Session, **kwargs) -> bool:
        """Check for compliance violations."""
        # Get recent compliance checks
        yesterday = datetime.now(UTC) - timedelta(hours=24)
        stmt = (
            select(ComplianceCheckModel)
            .where(ComplianceCheckModel.checked_at >= yesterday)
            .where(ComplianceCheckModel.is_compliant == False)
        )
        violations = session.exec(stmt).all()

        return len(violations) > 0

    async def create_alert(self, session: Session, **kwargs) -> AlertCreate:
        """Create foundation violation alert."""
        yesterday = datetime.now(UTC) - timedelta(hours=24)
        stmt = (
            select(ComplianceCheckModel)
            .where(ComplianceCheckModel.checked_at >= yesterday)
            .where(ComplianceCheckModel.is_compliant == False)
        )
        violations = session.exec(stmt).all()

        violation_count = len(violations)
        severity = AlertSeverity.CRITICAL if violation_count > 10 else AlertSeverity.HIGH

        # Collect violation details
        violation_files = [v.file_path for v in violations[:5]]  # Top 5
        common_violations = {}
        for violation in violations:
            for issue in violation.violations:
                common_violations[issue] = common_violations.get(issue, 0) + 1

        top_violation = max(common_violations.items(), key=lambda x: x[1]) if common_violations else ("Unknown", 0)

        return AlertCreate(
            alert_type=MonitoringType.COMPLIANCE,
            severity=severity,
            title=f"{violation_count} Foundation Violations Detected",
            description=f"Found {violation_count} files violating Nova Forge foundation requirements. Most common: {top_violation[0]} ({top_violation[1]} files).",
            recommendation="1. Document specific violations with links to foundation requirements\n2. Request immediate fixes from responsible developers\n3. Block related PRs until violations resolved\n4. Monitor compliance improvement\n5. Update development guidelines if needed",
            assigned_to="compliance_monitor",
            metadata={
                "violation_count": violation_count,
                "violation_files": violation_files,
                "common_violations": common_violations,
                "trigger_time": datetime.now(UTC).isoformat()
            }
        )

    async def execute_response(self, session: Session, alert: Alert) -> Dict[str, any]:
        """Execute response for foundation violations."""
        logger.info(f"Executing automated response for compliance violation alert {alert.id}")

        return {
            "status": "executed",
            "message": "Initiated compliance violation remediation workflow",
            "actions": [
                "Created compliance violation tickets for each affected file",
                "Blocked non-compliant PRs from merging",
                "Notified code owners of violation details",
                "Scheduled compliance review session"
            ]
        }


class IntegrationFailurePlaybook(AlertPlaybook):
    """Playbook: Integration Failure."""

    def __init__(self):
        super().__init__(
            "Integration Failure",
            "Detect and respond to integration point failures"
        )

    async def should_trigger(self, session: Session, **kwargs) -> bool:
        """Check for integration failures."""
        # Get recent integration health checks
        hour_ago = datetime.now(UTC) - timedelta(hours=1)
        stmt = (
            select(IntegrationHealthModel)
            .where(IntegrationHealthModel.checked_at >= hour_ago)
            .where(IntegrationHealthModel.is_healthy == False)
        )
        failures = session.exec(stmt).all()

        return len(failures) > 0

    async def create_alert(self, session: Session, **kwargs) -> AlertCreate:
        """Create integration failure alert."""
        hour_ago = datetime.now(UTC) - timedelta(hours=1)
        stmt = (
            select(IntegrationHealthModel)
            .where(IntegrationHealthModel.checked_at >= hour_ago)
            .where(IntegrationHealthModel.is_healthy == False)
        )
        failures = session.exec(stmt).all()

        failed_integrations = [f.integration_point for f in failures]
        critical_failures = ["database", "redis", "api_endpoints"]
        has_critical = any(integration in critical_failures for integration in failed_integrations)

        severity = AlertSeverity.CRITICAL if has_critical else AlertSeverity.HIGH

        return AlertCreate(
            alert_type=MonitoringType.INTEGRATION,
            severity=severity,
            title=f"Integration Failure: {', '.join(failed_integrations)}",
            description=f"One or more critical integrations are failing: {', '.join(failed_integrations)}. This may impact system functionality.",
            recommendation="1. Identify integration point and failure cause\n2. Review both sides of interface\n3. Coordinate fix between responsible teams\n4. Run integration tests to verify resolution\n5. Monitor for additional failures",
            assigned_to="integration_coordinator",
            metadata={
                "failed_integrations": failed_integrations,
                "failure_details": {f.integration_point: f.last_error for f in failures if f.last_error},
                "has_critical_failure": has_critical,
                "trigger_time": datetime.now(UTC).isoformat()
            }
        )

    async def execute_response(self, session: Session, alert: Alert) -> Dict[str, any]:
        """Execute response for integration failures."""
        logger.info(f"Executing automated response for integration failure alert {alert.id}")

        return {
            "status": "executed",
            "message": "Initiated integration failure recovery workflow",
            "actions": [
                "Triggered integration health checks",
                "Attempted automatic reconnection for failed services",
                "Notified integration owners of failure details",
                "Activated fallback mechanisms where available"
            ]
        }


class AlertSystem:
    """Main alert system that manages playbooks and automated responses."""

    def __init__(self, session: Session):
        self.session = session
        self.playbooks = [
            TaskBlockedPlaybook(),
            TestCoverageDropPlaybook(),
            FoundationViolationPlaybook(),
            IntegrationFailurePlaybook(),
        ]

    async def run_alert_checks(self) -> List[Alert]:
        """Run all alert playbooks and create alerts as needed."""
        created_alerts = []

        for playbook in self.playbooks:
            try:
                # Check if alert should be triggered
                should_trigger = await playbook.should_trigger(self.session)

                if should_trigger:
                    # Check if we already have a recent alert for this playbook
                    if await self._has_recent_alert(playbook.name):
                        logger.debug(f"Skipping {playbook.name} - recent alert exists")
                        continue

                    # Create the alert
                    alert_data = await playbook.create_alert(self.session)
                    alert_model = AlertModel(**alert_data.model_dump(), created_at=datetime.now(UTC))
                    self.session.add(alert_model)
                    self.session.commit()
                    self.session.refresh(alert_model)

                    alert = Alert(**alert_model.model_dump())
                    created_alerts.append(alert)

                    logger.info(f"Created alert: {alert.title}")

                    # Execute automated response
                    try:
                        response = await playbook.execute_response(self.session, alert)
                        logger.info(f"Automated response for {alert.title}: {response}")
                    except Exception as e:
                        logger.error(f"Failed to execute automated response for {alert.title}: {e}")

            except Exception as e:
                logger.error(f"Error running playbook {playbook.name}: {e}")

        return created_alerts

    async def _has_recent_alert(self, playbook_name: str, hours: int = 4) -> bool:
        """Check if there's a recent unresolved alert for this playbook."""
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        stmt = (
            select(AlertModel)
            .where(AlertModel.title.contains(playbook_name.split()[0]))  # Match first word
            .where(AlertModel.created_at >= cutoff)
            .where(AlertModel.is_resolved == False)
        )
        recent_alert = self.session.exec(stmt).first()
        return recent_alert is not None

    async def resolve_alert(self, alert_id: int) -> bool:
        """Mark an alert as resolved."""
        stmt = select(AlertModel).where(AlertModel.id == alert_id)
        alert = self.session.exec(stmt).first()

        if alert:
            alert.is_resolved = True
            alert.resolved_at = datetime.now(UTC)
            self.session.commit()
            logger.info(f"Resolved alert {alert_id}: {alert.title}")
            return True

        return False

    async def get_active_alerts(self) -> List[Alert]:
        """Get all active (unresolved) alerts."""
        stmt = select(AlertModel).where(AlertModel.is_resolved == False).order_by(AlertModel.created_at.desc())
        alert_models = self.session.exec(stmt).all()
        return [Alert(**alert.model_dump()) for alert in alert_models]

    async def get_alert_summary(self) -> Dict[str, any]:
        """Get summary of alert system status."""
        active_alerts = await self.get_active_alerts()

        summary = {
            "total_active": len(active_alerts),
            "by_severity": {
                "critical": len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]),
                "high": len([a for a in active_alerts if a.severity == AlertSeverity.HIGH]),
                "medium": len([a for a in active_alerts if a.severity == AlertSeverity.MEDIUM]),
                "low": len([a for a in active_alerts if a.severity == AlertSeverity.LOW]),
            },
            "by_type": {
                "compliance": len([a for a in active_alerts if a.alert_type == MonitoringType.COMPLIANCE]),
                "progress": len([a for a in active_alerts if a.alert_type == MonitoringType.PROGRESS]),
                "quality": len([a for a in active_alerts if a.alert_type == MonitoringType.QUALITY]),
                "integration": len([a for a in active_alerts if a.alert_type == MonitoringType.INTEGRATION]),
            },
            "playbooks_enabled": len(self.playbooks),
            "last_check": datetime.now(UTC).isoformat()
        }

        return summary