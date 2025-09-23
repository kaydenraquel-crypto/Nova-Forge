"""API routes for monitoring system."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, WebSocket, status
from sqlmodel import Session

from ..persistence.database import get_session
from ..schemas.monitoring import (
    Alert,
    AlertCreate,
    ComplianceCheck,
    DailyReport,
    IntegrationHealth,
    MonitoringDashboard,
    MonitoringMetric,
    ProgressTracking,
    QualityMetric,
    SystemHealth,
)
from ..services.monitoring_service import MonitoringService
from ..services.alert_system import AlertSystem
from ..services.daily_automation import DailyOrchestrationRoutine
from ..services.monitoring_websocket import MonitoringWebSocketHandler

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


def get_monitoring_service(session: Session = Depends(get_session)) -> MonitoringService:
    """Get monitoring service instance."""
    return MonitoringService(session)


def get_alert_system(session: Session = Depends(get_session)) -> AlertSystem:
    """Get alert system instance."""
    return AlertSystem(session)


def get_automation_routine(session: Session = Depends(get_session)) -> DailyOrchestrationRoutine:
    """Get daily automation routine instance."""
    return DailyOrchestrationRoutine(session)


@router.get("/dashboard", response_model=MonitoringDashboard)
async def get_monitoring_dashboard(
    service: MonitoringService = Depends(get_monitoring_service),
) -> MonitoringDashboard:
    """Get complete monitoring dashboard data."""
    return await service.run_full_monitoring_cycle()


@router.get("/health", response_model=SystemHealth)
async def get_system_health(
    service: MonitoringService = Depends(get_monitoring_service),
) -> SystemHealth:
    """Get system health overview."""
    return await service.get_system_health()


@router.get("/alerts", response_model=List[Alert])
async def get_active_alerts(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[Alert]:
    """Get all active alerts."""
    return await service.get_active_alerts()


@router.post("/alerts", response_model=Alert, status_code=status.HTTP_201_CREATED)
async def create_alert(
    alert_data: AlertCreate,
    service: MonitoringService = Depends(get_monitoring_service),
) -> Alert:
    """Create a new monitoring alert."""
    return await service.create_alert(alert_data)


@router.put("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: int,
    service: MonitoringService = Depends(get_monitoring_service),
) -> dict:
    """Mark an alert as resolved."""
    success = await service.resolve_alert(alert_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
    return {"message": "Alert resolved successfully"}


@router.get("/compliance", response_model=List[ComplianceCheck])
async def get_compliance_checks(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[ComplianceCheck]:
    """Get latest compliance check results."""
    return await service.compliance_monitor.scan_compliance()


@router.get("/progress", response_model=ProgressTracking)
async def get_progress_tracking(
    service: MonitoringService = Depends(get_monitoring_service),
) -> ProgressTracking:
    """Get latest progress tracking data."""
    return await service.progress_tracker.track_progress()


@router.get("/quality", response_model=List[QualityMetric])
async def get_quality_metrics(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[QualityMetric]:
    """Get latest quality metrics."""
    return await service.quality_guardian.check_quality()


@router.get("/integration", response_model=List[IntegrationHealth])
async def get_integration_health(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[IntegrationHealth]:
    """Get integration health status."""
    return await service.integration_coordinator.check_integration()


@router.get("/reports/daily", response_model=Optional[DailyReport])
async def get_latest_daily_report(
    service: MonitoringService = Depends(get_monitoring_service),
) -> Optional[DailyReport]:
    """Get the latest daily monitoring report."""
    return await service.get_latest_daily_report()


@router.post("/reports/daily", response_model=DailyReport)
async def generate_daily_report(
    service: MonitoringService = Depends(get_monitoring_service),
) -> DailyReport:
    """Generate a new daily monitoring report."""
    return await service.generate_daily_report()


@router.post("/scan/compliance", response_model=List[ComplianceCheck])
async def trigger_compliance_scan(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[ComplianceCheck]:
    """Trigger a manual compliance scan."""
    return await service.compliance_monitor.scan_compliance()


@router.post("/scan/quality", response_model=List[QualityMetric])
async def trigger_quality_scan(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[QualityMetric]:
    """Trigger a manual quality scan."""
    return await service.quality_guardian.check_quality()


@router.post("/scan/integration", response_model=List[IntegrationHealth])
async def trigger_integration_scan(
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[IntegrationHealth]:
    """Trigger a manual integration health check."""
    return await service.integration_coordinator.check_integration()


# Alert System Routes

@router.get("/alerts/summary")
async def get_alert_summary(
    alert_system: AlertSystem = Depends(get_alert_system),
) -> dict:
    """Get alert system summary and statistics."""
    return await alert_system.get_alert_summary()


@router.post("/alerts/check")
async def run_alert_checks(
    alert_system: AlertSystem = Depends(get_alert_system),
) -> List[Alert]:
    """Manually trigger alert checks across all playbooks."""
    return await alert_system.run_alert_checks()


# Daily Automation Routes

@router.post("/automation/daily-kickoff")
async def run_daily_kickoff(
    automation: DailyOrchestrationRoutine = Depends(get_automation_routine),
) -> dict:
    """Manually trigger daily kickoff routine."""
    return await automation.daily_kickoff()


@router.post("/automation/morning-check")
async def run_morning_check(
    automation: DailyOrchestrationRoutine = Depends(get_automation_routine),
) -> dict:
    """Manually trigger morning check routine."""
    return await automation.morning_check()


@router.post("/automation/midday-sync")
async def run_midday_sync(
    automation: DailyOrchestrationRoutine = Depends(get_automation_routine),
) -> dict:
    """Manually trigger midday sync routine."""
    return await automation.midday_sync()


@router.post("/automation/evening-review")
async def run_evening_review(
    automation: DailyOrchestrationRoutine = Depends(get_automation_routine),
) -> dict:
    """Manually trigger evening review routine."""
    return await automation.evening_review()


# WebSocket Routes

@router.websocket("/ws")
async def monitoring_websocket_endpoint(
    websocket: WebSocket,
    session: Session = Depends(get_session),
) -> None:
    """WebSocket endpoint for real-time monitoring updates."""
    handler = MonitoringWebSocketHandler(session)
    await handler.handle_connection(websocket)


@router.websocket("/ws/dashboard")
async def dashboard_websocket_endpoint(
    websocket: WebSocket,
    session: Session = Depends(get_session),
) -> None:
    """WebSocket endpoint specifically for dashboard updates."""
    handler = MonitoringWebSocketHandler(session)
    await handler.handle_connection(websocket, ["dashboard"])


@router.websocket("/ws/alerts")
async def alerts_websocket_endpoint(
    websocket: WebSocket,
    session: Session = Depends(get_session),
) -> None:
    """WebSocket endpoint specifically for alert updates."""
    handler = MonitoringWebSocketHandler(session)
    await handler.handle_connection(websocket, ["alerts"])


@router.get("/ws/stats")
async def get_websocket_stats() -> dict:
    """Get WebSocket connection statistics."""
    from ..services.monitoring_websocket import websocket_manager
    return await websocket_manager.get_connection_stats()