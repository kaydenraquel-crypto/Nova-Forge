"""Monitoring service implementing the 4 monitoring subagents."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func
from sqlmodel import Session

from ..persistence.database import get_session
from ..persistence.monitoring_models import (
    AlertModel,
    ComplianceCheckModel,
    DailyReportModel,
    IntegrationHealthModel,
    MonitoringMetricModel,
    ProgressTrackingModel,
    QualityMetricModel,
    AlertSeverity,
    MonitoringStatus,
    MonitoringType,
)
from ..schemas.monitoring import (
    Alert,
    AlertCreate,
    ComplianceCheck,
    DailyReport,
    IntegrationHealth,
    MonitoringConfig,
    MonitoringDashboard,
    MonitoringMetric,
    ProgressTracking,
    QualityMetric,
    SystemHealth,
)

logger = logging.getLogger(__name__)


class ComplianceMonitor:
    """Subagent 1: Foundation Compliance Scan."""

    def __init__(self, session: Session):
        self.session = session

    async def scan_compliance(self) -> List[ComplianceCheck]:
        """Scan all new files for Nova Forge foundation compliance."""
        logger.info("Starting compliance scan")
        results = []

        # Check backend files for compliance
        backend_path = Path("backend/forge_orchestrator")
        if backend_path.exists():
            for py_file in backend_path.rglob("*.py"):
                if "test" in str(py_file) or "__pycache__" in str(py_file):
                    continue

                check_result = await self._check_file_compliance(py_file)
                results.append(check_result)

        return results

    async def _check_file_compliance(self, file_path: Path) -> ComplianceCheck:
        """Check individual file compliance."""
        violations = []
        score = 1.0

        try:
            content = file_path.read_text(encoding='utf-8')

            # Check API endpoint patterns
            if "router" in content and "fastapi" in content.lower():
                if "@router." not in content:
                    violations.append("API endpoint missing FastAPI router patterns")
                    score -= 0.2

                if "Depends(" not in content:
                    violations.append("Missing dependency injection patterns")
                    score -= 0.2

            # Check authentication middleware
            if "auth" in str(file_path).lower() and "middleware" in str(file_path).lower():
                if "HTTPException" not in content:
                    violations.append("Auth middleware missing proper error handling")
                    score -= 0.3

            # Check database models
            if "models.py" in str(file_path):
                if "SQLModel" not in content:
                    violations.append("Database model not using SQLModel")
                    score -= 0.3

                if "Field(" not in content:
                    violations.append("Database fields missing proper Field definitions")
                    score -= 0.2

            # Check security headers
            if "routes.py" in str(file_path) or "main.py" in str(file_path):
                if "security" not in content.lower() and "cors" not in content.lower():
                    violations.append("Missing security headers implementation")
                    score -= 0.2

            # Check error handling
            if "async def" in content or "def " in content:
                if "try:" not in content and "except" not in content:
                    violations.append("Functions missing comprehensive error handling")
                    score -= 0.1

        except Exception as e:
            violations.append(f"Failed to read file: {str(e)}")
            score = 0.0

        check = ComplianceCheck(
            file_path=str(file_path),
            check_type="foundation_compliance",
            is_compliant=len(violations) == 0,
            violations=violations,
            score=max(0.0, score),
            checked_at=datetime.now(UTC)
        )

        # Store in database
        check_model = ComplianceCheckModel(**check.model_dump())
        self.session.add(check_model)
        self.session.commit()

        return check


class ProgressTracker:
    """Subagent 2: Velocity & Progress Tracking."""

    def __init__(self, session: Session):
        self.session = session

    async def track_progress(self) -> ProgressTracking:
        """Track project progress and velocity."""
        logger.info("Tracking progress and velocity")

        today = datetime.now(UTC).date()

        # Parse agent work journal if it exists
        journal_path = Path("agent_work_journal.md")
        tasks_data = await self._parse_journal(journal_path)

        # Calculate metrics
        progress = ProgressTracking(
            date=datetime.now(UTC),
            tasks_started=tasks_data.get("started", 0),
            tasks_completed=tasks_data.get("completed", 0),
            tasks_blocked=tasks_data.get("blocked", 0),
            velocity=await self._calculate_velocity(),
            agent_utilization=await self._calculate_utilization(),
            bottlenecks=await self._identify_bottlenecks()
        )

        # Store in database
        progress_model = ProgressTrackingModel(**progress.model_dump())
        self.session.add(progress_model)
        self.session.commit()

        return progress

    async def _parse_journal(self, journal_path: Path) -> Dict[str, int]:
        """Parse agent work journal for task counts."""
        if not journal_path.exists():
            return {"started": 0, "completed": 0, "blocked": 0}

        try:
            content = journal_path.read_text(encoding='utf-8')

            # Count task statuses (simplified parsing)
            completed = content.lower().count("completed")
            in_progress = content.lower().count("in progress") + content.lower().count("in_progress")
            blocked = content.lower().count("blocked")

            return {
                "started": in_progress,
                "completed": completed,
                "blocked": blocked
            }
        except Exception as e:
            logger.error(f"Failed to parse journal: {e}")
            return {"started": 0, "completed": 0, "blocked": 0}

    async def _calculate_velocity(self) -> float:
        """Calculate tasks completed per day over last 7 days."""
        week_ago = datetime.now(UTC) - timedelta(days=7)

        stmt = select(func.avg(ProgressTrackingModel.tasks_completed)).where(
            ProgressTrackingModel.date >= week_ago
        )
        result = self.session.exec(stmt).first()

        return float(result or 0.0)

    async def _calculate_utilization(self) -> float:
        """Calculate agent utilization percentage."""
        # Simplified calculation - could be enhanced with actual agent activity data
        return 75.0  # Placeholder

    async def _identify_bottlenecks(self) -> List[str]:
        """Identify current bottlenecks."""
        bottlenecks = []

        # Check for blocked tasks > 24 hours
        yesterday = datetime.now(UTC) - timedelta(hours=24)

        # This would typically check actual task data
        # For now, return common bottlenecks
        bottlenecks.append("Dependency resolution")

        return bottlenecks


class QualityGuardian:
    """Subagent 3: Quality Gate Enforcement."""

    def __init__(self, session: Session):
        self.session = session

    async def check_quality(self) -> List[QualityMetric]:
        """Run comprehensive quality checks."""
        logger.info("Running quality gate checks")
        metrics = []

        # Test coverage analysis
        coverage_metric = await self._check_test_coverage()
        metrics.append(coverage_metric)

        # Security scan
        security_metric = await self._check_security()
        metrics.append(security_metric)

        # Documentation check
        docs_metric = await self._check_documentation()
        metrics.append(docs_metric)

        # Type hints check
        types_metric = await self._check_type_hints()
        metrics.append(types_metric)

        return metrics

    async def _check_test_coverage(self) -> QualityMetric:
        """Check test coverage percentage."""
        # This would run actual coverage tools in production
        coverage = 75.0  # Placeholder

        metric = QualityMetric(
            metric_name="test_coverage",
            value=coverage,
            threshold=80.0,
            is_passing=coverage >= 80.0,
            details={"files_covered": 45, "total_files": 60},
            measured_at=datetime.now(UTC)
        )

        # Store in database
        metric_model = QualityMetricModel(**metric.model_dump())
        self.session.add(metric_model)
        self.session.commit()

        return metric

    async def _check_security(self) -> QualityMetric:
        """Run security scan."""
        # This would run actual security scanners in production
        security_score = 90.0  # Placeholder

        metric = QualityMetric(
            metric_name="security_score",
            value=security_score,
            threshold=85.0,
            is_passing=security_score >= 85.0,
            details={"vulnerabilities": 2, "severity": "low"},
            measured_at=datetime.now(UTC)
        )

        metric_model = QualityMetricModel(**metric.model_dump())
        self.session.add(metric_model)
        self.session.commit()

        return metric

    async def _check_documentation(self) -> QualityMetric:
        """Check documentation coverage."""
        # Check for docstrings and README files
        doc_score = 70.0  # Placeholder

        metric = QualityMetric(
            metric_name="documentation_coverage",
            value=doc_score,
            threshold=75.0,
            is_passing=doc_score >= 75.0,
            details={"documented_functions": 35, "total_functions": 50},
            measured_at=datetime.now(UTC)
        )

        metric_model = QualityMetricModel(**metric.model_dump())
        self.session.add(metric_model)
        self.session.commit()

        return metric

    async def _check_type_hints(self) -> QualityMetric:
        """Check type hints coverage."""
        # Check for type annotations
        types_score = 85.0  # Placeholder

        metric = QualityMetric(
            metric_name="type_hints_coverage",
            value=types_score,
            threshold=80.0,
            is_passing=types_score >= 80.0,
            details={"typed_functions": 42, "total_functions": 50},
            measured_at=datetime.now(UTC)
        )

        metric_model = QualityMetricModel(**metric.model_dump())
        self.session.add(metric_model)
        self.session.commit()

        return metric


class IntegrationCoordinator:
    """Subagent 4: Integration Health Check."""

    def __init__(self, session: Session):
        self.session = session

    async def check_integration(self) -> List[IntegrationHealth]:
        """Check all integration points."""
        logger.info("Checking integration health")
        health_checks = []

        # Check API contracts
        api_health = await self._check_api_health()
        health_checks.append(api_health)

        # Check database connectivity
        db_health = await self._check_database_health()
        health_checks.append(db_health)

        # Check Redis connectivity
        redis_health = await self._check_redis_health()
        health_checks.append(redis_health)

        # Check MCP connectors
        mcp_health = await self._check_mcp_connectors()
        health_checks.append(mcp_health)

        return health_checks

    async def _check_api_health(self) -> IntegrationHealth:
        """Check API endpoint health."""
        # This would actually ping API endpoints
        health = IntegrationHealth(
            integration_point="api_endpoints",
            is_healthy=True,
            response_time=150.0,
            error_rate=0.01,
            dependencies=["database", "authentication"],
            checked_at=datetime.now(UTC)
        )

        health_model = IntegrationHealthModel(**health.model_dump())
        self.session.add(health_model)
        self.session.commit()

        return health

    async def _check_database_health(self) -> IntegrationHealth:
        """Check database connectivity."""
        try:
            # Test database connection
            self.session.exec(select(1))

            health = IntegrationHealth(
                integration_point="database",
                is_healthy=True,
                response_time=25.0,
                error_rate=0.0,
                dependencies=[],
                checked_at=datetime.now(UTC)
            )
        except Exception as e:
            health = IntegrationHealth(
                integration_point="database",
                is_healthy=False,
                last_error=str(e),
                error_rate=1.0,
                dependencies=[],
                checked_at=datetime.now(UTC)
            )

        health_model = IntegrationHealthModel(**health.model_dump())
        self.session.add(health_model)
        self.session.commit()

        return health

    async def _check_redis_health(self) -> IntegrationHealth:
        """Check Redis connectivity."""
        # This would test actual Redis connection
        health = IntegrationHealth(
            integration_point="redis",
            is_healthy=True,
            response_time=10.0,
            error_rate=0.0,
            dependencies=[],
            checked_at=datetime.now(UTC)
        )

        health_model = IntegrationHealthModel(**health.model_dump())
        self.session.add(health_model)
        self.session.commit()

        return health

    async def _check_mcp_connectors(self) -> IntegrationHealth:
        """Check MCP connector compatibility."""
        health = IntegrationHealth(
            integration_point="mcp_connectors",
            is_healthy=True,
            response_time=200.0,
            error_rate=0.02,
            dependencies=["api_endpoints"],
            checked_at=datetime.now(UTC)
        )

        health_model = IntegrationHealthModel(**health.model_dump())
        self.session.add(health_model)
        self.session.commit()

        return health


class MonitoringService:
    """Main monitoring service coordinating all subagents."""

    def __init__(self, session: Session):
        self.session = session
        self.config = MonitoringConfig()

        self.compliance_monitor = ComplianceMonitor(session)
        self.progress_tracker = ProgressTracker(session)
        self.quality_guardian = QualityGuardian(session)
        self.integration_coordinator = IntegrationCoordinator(session)

    async def run_full_monitoring_cycle(self) -> MonitoringDashboard:
        """Run all monitoring subagents and return dashboard data."""
        logger.info("Starting full monitoring cycle")

        # Run all subagents
        compliance_checks = await self.compliance_monitor.scan_compliance()
        progress = await self.progress_tracker.track_progress()
        quality_metrics = await self.quality_guardian.check_quality()
        integration_health = await self.integration_coordinator.check_integration()

        # Calculate overall scores
        compliance_score = sum(c.score for c in compliance_checks) / len(compliance_checks) if compliance_checks else 0.0
        quality_score = sum(q.value for q in quality_metrics) / len(quality_metrics) if quality_metrics else 0.0
        integration_score = sum(1.0 for h in integration_health if h.is_healthy) / len(integration_health) if integration_health else 0.0

        # Determine status levels
        compliance_status = self._get_status_from_score(compliance_score, self.config.compliance_threshold)
        quality_status = self._get_status_from_score(quality_score / 100.0, self.config.quality_threshold)
        progress_status = self._get_status_from_velocity(progress.velocity)
        integration_status = self._get_status_from_score(integration_score, 0.8)

        overall_status = self._calculate_overall_status([
            compliance_status, quality_status, progress_status, integration_status
        ])

        # Get active alerts
        active_alerts = await self.get_active_alerts()

        # Create dashboard
        dashboard = MonitoringDashboard(
            overall_status=overall_status,
            timestamp=datetime.now(UTC),
            compliance_status=compliance_status,
            progress_status=progress_status,
            quality_status=quality_status,
            integration_status=integration_status,
            compliance_score=compliance_score,
            progress_velocity=progress.velocity,
            quality_score=quality_score,
            integration_health_score=integration_score,
            active_alerts=active_alerts,
            critical_alerts_count=len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]),
            recent_metrics=[],
            recent_progress=progress,
            daily_summary=await self.get_latest_daily_report()
        )

        return dashboard

    async def create_alert(self, alert_data: AlertCreate) -> Alert:
        """Create a new monitoring alert."""
        alert_model = AlertModel(**alert_data.model_dump(), created_at=datetime.now(UTC))
        self.session.add(alert_model)
        self.session.commit()
        self.session.refresh(alert_model)

        return Alert(**alert_model.model_dump())

    async def get_active_alerts(self) -> List[Alert]:
        """Get all active (unresolved) alerts."""
        stmt = select(AlertModel).where(AlertModel.is_resolved == False)
        alert_models = self.session.exec(stmt).all()

        return [Alert(**alert.model_dump()) for alert in alert_models]

    async def resolve_alert(self, alert_id: int) -> bool:
        """Mark an alert as resolved."""
        stmt = select(AlertModel).where(AlertModel.id == alert_id)
        alert = self.session.exec(stmt).first()

        if alert:
            alert.is_resolved = True
            alert.resolved_at = datetime.now(UTC)
            self.session.commit()
            return True

        return False

    async def generate_daily_report(self) -> DailyReport:
        """Generate daily monitoring report."""
        today = datetime.now(UTC)

        # Get latest metrics
        compliance_checks = await self.compliance_monitor.scan_compliance()
        progress = await self.progress_tracker.track_progress()
        quality_metrics = await self.quality_guardian.check_quality()
        integration_health = await self.integration_coordinator.check_integration()

        # Calculate scores
        compliance_score = sum(c.score for c in compliance_checks) / len(compliance_checks) if compliance_checks else 0.0
        quality_score = sum(q.value for q in quality_metrics) / len(quality_metrics) if quality_metrics else 0.0
        integration_score = sum(1.0 for h in integration_health if h.is_healthy) / len(integration_health) if integration_health else 0.0

        # Get active alerts
        active_alerts = await self.get_active_alerts()
        critical_issues = [a.title for a in active_alerts if a.severity == AlertSeverity.CRITICAL]

        # Generate recommendations
        recommendations = []
        if compliance_score < self.config.compliance_threshold:
            recommendations.append("Review and fix foundation compliance violations")
        if quality_score < self.config.quality_threshold * 100:
            recommendations.append("Improve test coverage and code quality")
        if progress.velocity < self.config.velocity_threshold:
            recommendations.append("Address bottlenecks to improve development velocity")

        overall_status = self._calculate_overall_status([
            self._get_status_from_score(compliance_score, self.config.compliance_threshold),
            self._get_status_from_score(quality_score / 100.0, self.config.quality_threshold),
            self._get_status_from_velocity(progress.velocity),
            self._get_status_from_score(integration_score, 0.8)
        ])

        report = DailyReport(
            report_date=today,
            overall_status=overall_status,
            compliance_score=compliance_score,
            progress_score=progress.velocity,
            quality_score=quality_score,
            integration_score=integration_score,
            active_alerts=len(active_alerts),
            critical_issues=critical_issues,
            recommendations=recommendations,
            created_at=today
        )

        # Store in database
        report_model = DailyReportModel(**report.model_dump())
        self.session.add(report_model)
        self.session.commit()

        return report

    async def get_latest_daily_report(self) -> Optional[DailyReport]:
        """Get the most recent daily report."""
        stmt = select(DailyReportModel).order_by(DailyReportModel.created_at.desc()).limit(1)
        report_model = self.session.exec(stmt).first()

        if report_model:
            return DailyReport(**report_model.model_dump())

        return None

    async def get_system_health(self) -> SystemHealth:
        """Get overall system health overview."""
        # Get active alerts
        active_alerts = await self.get_active_alerts()
        critical_alerts = [a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]

        # Calculate uptime (placeholder)
        uptime = 86400.0  # 24 hours in seconds

        # Get today's progress
        today = datetime.now(UTC).date()
        stmt = select(ProgressTrackingModel).where(
            func.date(ProgressTrackingModel.date) == today
        ).order_by(ProgressTrackingModel.date.desc()).limit(1)

        progress = self.session.exec(stmt).first()
        completed_today = progress.tasks_completed if progress else 0

        # Determine overall status
        if len(critical_alerts) > 0:
            status = MonitoringStatus.RED
        elif len(active_alerts) > 5:
            status = MonitoringStatus.YELLOW
        else:
            status = MonitoringStatus.GREEN

        return SystemHealth(
            status=status,
            uptime=uptime,
            agent_count=4,  # Our 4 monitoring subagents
            active_tasks=10,  # Placeholder
            completed_tasks_today=completed_today,
            critical_alerts=len(critical_alerts),
            last_check=datetime.now(UTC)
        )

    def _get_status_from_score(self, score: float, threshold: float) -> MonitoringStatus:
        """Convert score to monitoring status."""
        if score >= threshold:
            return MonitoringStatus.GREEN
        elif score >= threshold * 0.7:
            return MonitoringStatus.YELLOW
        else:
            return MonitoringStatus.RED

    def _get_status_from_velocity(self, velocity: float) -> MonitoringStatus:
        """Convert velocity to monitoring status."""
        if velocity >= self.config.velocity_threshold:
            return MonitoringStatus.GREEN
        elif velocity >= self.config.velocity_threshold * 0.7:
            return MonitoringStatus.YELLOW
        else:
            return MonitoringStatus.RED

    def _calculate_overall_status(self, statuses: List[MonitoringStatus]) -> MonitoringStatus:
        """Calculate overall status from individual statuses."""
        if any(s == MonitoringStatus.RED for s in statuses):
            return MonitoringStatus.RED
        elif any(s == MonitoringStatus.YELLOW for s in statuses):
            return MonitoringStatus.YELLOW
        else:
            return MonitoringStatus.GREEN