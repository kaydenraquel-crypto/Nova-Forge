"""Reliability engine API routes for circuit breakers, retry, and degradation."""

from __future__ import annotations

import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field

from ..services.circuit_breaker_service import CircuitBreakerService
from ..services.retry_service import IntelligentRetryService
from ..services.degradation_service import GracefulDegradationEngine
from ..models.circuit_breaker_models import (
    CircuitBreakerConfig,
    RetryConfig,
    DegradationConfig,
    DegradationLevel,
    RetryStrategy,
    FailureType,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.reliability.api")

router = APIRouter(prefix="/api/v1/reliability", tags=["reliability", "circuit-breakers", "retry", "degradation"])


# Pydantic models for API
class CircuitBreakerConfigRequest(BaseModel):
    failure_threshold: int = Field(5, ge=1, le=100)
    recovery_timeout: int = Field(60, ge=1, le=3600)
    success_threshold: int = Field(3, ge=1, le=20)
    timeout_ms: int = Field(5000, ge=100, le=60000)
    volume_threshold: int = Field(10, ge=1, le=1000)
    error_percentage_threshold: float = Field(50.0, ge=1.0, le=100.0)


class RetryConfigRequest(BaseModel):
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    max_attempts: int = Field(3, ge=1, le=10)
    base_delay_ms: int = Field(1000, ge=100, le=10000)
    max_delay_ms: int = Field(30000, ge=1000, le=300000)
    backoff_multiplier: float = Field(2.0, ge=1.1, le=10.0)
    jitter: bool = True


class ServiceHealthMetricsRequest(BaseModel):
    error_rate: float = Field(0.0, ge=0.0, le=1.0)
    response_time_p95: float = Field(0.0, ge=0.0)
    cpu_utilization: float = Field(0.0, ge=0.0, le=1.0)
    memory_utilization: float = Field(0.0, ge=0.0, le=1.0)
    dependency_failures: float = Field(0.0, ge=0.0, le=1.0)


class ForceDegradationRequest(BaseModel):
    level: DegradationLevel
    reason: str = Field(..., min_length=1, max_length=500)


# Dependency injection
async def get_circuit_breaker_service() -> CircuitBreakerService:
    """Get circuit breaker service instance."""
    session_manager = ForgeSessionManager()
    return CircuitBreakerService(session_manager)


async def get_retry_service() -> IntelligentRetryService:
    """Get retry service instance."""
    session_manager = ForgeSessionManager()
    return IntelligentRetryService(session_manager)


async def get_degradation_engine() -> GracefulDegradationEngine:
    """Get degradation engine instance."""
    session_manager = ForgeSessionManager()
    return GracefulDegradationEngine(session_manager)


# Circuit Breaker Endpoints

@router.get("/circuit-breakers", response_model=Dict[str, Any])
async def get_all_circuit_breaker_metrics(
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service)
) -> Dict[str, Any]:
    """Get metrics for all circuit breakers."""
    try:
        metrics = await cb_service.get_all_metrics()

        return {
            "status": "success",
            "circuit_breakers": [
                {
                    "breaker_id": metric.breaker_id,
                    "service_name": metric.service_name,
                    "operation_name": metric.operation_name,
                    "state": metric.state.value,
                    "failure_count": metric.failure_count,
                    "success_count": metric.success_count,
                    "total_calls": metric.total_calls,
                    "success_rate": metric.success_rate,
                    "failure_rate": metric.failure_rate,
                    "average_response_time": metric.average_response_time,
                    "last_failure_time": metric.last_failure_time.isoformat() if metric.last_failure_time else None,
                    "state_duration_seconds": metric.state_duration.total_seconds(),
                    "uptime_percentage": metric.uptime_percentage
                }
                for metric in metrics
            ],
            "total_count": len(metrics),
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get circuit breaker metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get circuit breaker metrics: {str(e)}")


@router.get("/circuit-breakers/services/{service_name}", response_model=Dict[str, Any])
async def get_service_circuit_breaker_metrics(
    service_name: str,
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service)
) -> Dict[str, Any]:
    """Get circuit breaker metrics for a specific service."""
    try:
        metrics = await cb_service.get_service_metrics(service_name)

        return {
            "status": "success",
            "service_name": service_name,
            "circuit_breakers": [
                {
                    "breaker_id": metric.breaker_id,
                    "operation_name": metric.operation_name,
                    "state": metric.state.value,
                    "failure_count": metric.failure_count,
                    "success_count": metric.success_count,
                    "total_calls": metric.total_calls,
                    "success_rate": metric.success_rate,
                    "failure_rate": metric.failure_rate,
                    "average_response_time": metric.average_response_time,
                    "last_failure_time": metric.last_failure_time.isoformat() if metric.last_failure_time else None,
                    "state_duration_seconds": metric.state_duration.total_seconds(),
                    "uptime_percentage": metric.uptime_percentage
                }
                for metric in metrics
            ],
            "total_count": len(metrics),
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get service circuit breaker metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get service metrics: {str(e)}")


@router.post("/circuit-breakers/{service_name}/{operation_name}/reset", response_model=Dict[str, Any])
async def reset_circuit_breaker(
    service_name: str,
    operation_name: str,
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service)
) -> Dict[str, Any]:
    """Reset a specific circuit breaker."""
    try:
        success = await cb_service.reset_circuit_breaker(service_name, operation_name)

        if not success:
            raise HTTPException(status_code=404, detail="Circuit breaker not found")

        return {
            "status": "success",
            "message": f"Circuit breaker for {service_name}:{operation_name} reset successfully",
            "service_name": service_name,
            "operation_name": operation_name,
            "reset_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reset circuit breaker: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset circuit breaker: {str(e)}")


@router.post("/circuit-breakers/reset-all", response_model=Dict[str, Any])
async def reset_all_circuit_breakers(
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service)
) -> Dict[str, Any]:
    """Reset all circuit breakers."""
    try:
        count = await cb_service.reset_all_circuit_breakers()

        return {
            "status": "success",
            "message": f"Reset {count} circuit breakers",
            "reset_count": count,
            "reset_at": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to reset all circuit breakers: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset circuit breakers: {str(e)}")


@router.get("/circuit-breakers/services/{service_name}/reliability-score", response_model=Dict[str, Any])
async def get_service_reliability_score(
    service_name: str,
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service)
) -> Dict[str, Any]:
    """Get reliability score for a service."""
    try:
        score = await cb_service.calculate_service_reliability_score(service_name)

        return {
            "status": "success",
            "reliability_score": {
                "service_name": score.service_name,
                "overall_score": score.overall_score,
                "uptime_score": score.uptime_score,
                "performance_score": score.performance_score,
                "error_rate_score": score.error_rate_score,
                "recovery_score": score.recovery_score,
                "factors": score.factors,
                "recommendations": score.recommendations,
                "calculated_at": score.calculated_at.isoformat()
            }
        }

    except Exception as e:
        logger.error(f"Failed to get reliability score: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get reliability score: {str(e)}")


# Retry Service Endpoints

@router.get("/retry/metrics", response_model=Dict[str, Any])
async def get_retry_metrics(
    service_name: Optional[str] = Query(None, description="Filter by service name"),
    operation_name: Optional[str] = Query(None, description="Filter by operation name"),
    days: int = Query(7, ge=1, le=30, description="Days to analyze"),
    retry_service: IntelligentRetryService = Depends(get_retry_service)
) -> Dict[str, Any]:
    """Get retry metrics."""
    try:
        if service_name:
            metrics = await retry_service.get_service_metrics(service_name, days)
        else:
            metrics = await retry_service.get_all_metrics(days)

        return {
            "status": "success",
            "retry_metrics": [
                {
                    "service_name": metric.service_name,
                    "operation_name": metric.operation_name,
                    "total_executions": metric.total_executions,
                    "successful_executions": metric.successful_executions,
                    "failed_executions": metric.failed_executions,
                    "success_rate": metric.success_rate,
                    "average_attempts": metric.average_attempts,
                    "average_duration_ms": metric.average_duration_ms,
                    "common_failure_types": [
                        {"failure_type": ft.value, "count": count}
                        for ft, count in metric.common_failure_types
                    ]
                }
                for metric in metrics
            ],
            "analysis_period_days": days,
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get retry metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get retry metrics: {str(e)}")


@router.get("/retry/budget", response_model=Dict[str, Any])
async def get_retry_budget_status(
    retry_service: IntelligentRetryService = Depends(get_retry_service)
) -> Dict[str, Any]:
    """Get retry budget status for all services."""
    try:
        budget_status = await retry_service.get_budget_status()

        return {
            "status": "success",
            "budget_status": budget_status,
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get retry budget status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get retry budget status: {str(e)}")


@router.put("/retry/budget/{service_name}", response_model=Dict[str, Any])
async def adjust_retry_budget(
    service_name: str,
    budget: float = Body(..., ge=0.0, le=100.0, description="New budget value (0-100)"),
    retry_service: IntelligentRetryService = Depends(get_retry_service)
) -> Dict[str, Any]:
    """Adjust retry budget for a service."""
    try:
        await retry_service.adjust_service_budget(service_name, budget)

        return {
            "status": "success",
            "message": f"Retry budget for {service_name} adjusted to {budget}",
            "service_name": service_name,
            "new_budget": budget,
            "updated_at": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to adjust retry budget: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to adjust retry budget: {str(e)}")


# Degradation Engine Endpoints

@router.post("/degradation/services/{service_name}/health", response_model=Dict[str, Any])
async def update_service_health(
    service_name: str,
    metrics: ServiceHealthMetricsRequest,
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Update health metrics for a service."""
    try:
        await degradation_engine.update_service_health(service_name, metrics.dict())

        return {
            "status": "success",
            "message": f"Health metrics updated for {service_name}",
            "service_name": service_name,
            "updated_at": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to update service health: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update service health: {str(e)}")


@router.get("/degradation/services", response_model=Dict[str, Any])
async def get_all_service_degradation_status(
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Get degradation status for all services."""
    try:
        status = await degradation_engine.get_all_service_status()

        return {
            "status": "success",
            "services": status,
            "total_services": len(status),
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get service degradation status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get degradation status: {str(e)}")


@router.get("/degradation/services/{service_name}", response_model=Dict[str, Any])
async def get_service_degradation_status(
    service_name: str,
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Get degradation status for a specific service."""
    try:
        status = await degradation_engine.get_service_status(service_name)

        if not status:
            raise HTTPException(status_code=404, detail="Service not found")

        return {
            "status": "success",
            "service_status": status
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get service degradation status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get degradation status: {str(e)}")


@router.post("/degradation/services/{service_name}/force", response_model=Dict[str, Any])
async def force_service_degradation(
    service_name: str,
    request: ForceDegradationRequest,
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Force a service to a specific degradation level."""
    try:
        success = await degradation_engine.force_degradation(
            service_name, request.level, request.reason
        )

        if not success:
            raise HTTPException(status_code=400, detail="Failed to force degradation")

        return {
            "status": "success",
            "message": f"Forced {service_name} to degradation level {request.level.value}",
            "service_name": service_name,
            "degradation_level": request.level.value,
            "reason": request.reason,
            "forced_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to force degradation: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to force degradation: {str(e)}")


@router.post("/degradation/services/{service_name}/recover", response_model=Dict[str, Any])
async def force_service_recovery(
    service_name: str,
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Force recovery of a service to normal operation."""
    try:
        success = await degradation_engine.force_recovery(service_name)

        if not success:
            raise HTTPException(status_code=400, detail="Failed to force recovery")

        return {
            "status": "success",
            "message": f"Forced recovery of {service_name} to normal operation",
            "service_name": service_name,
            "recovered_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to force recovery: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to force recovery: {str(e)}")


@router.get("/degradation/services/{service_name}/metrics", response_model=Dict[str, Any])
async def get_service_degradation_metrics(
    service_name: str,
    days: int = Query(7, ge=1, le=30, description="Days to analyze"),
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Get degradation metrics for a service."""
    try:
        metrics = await degradation_engine.get_degradation_metrics(service_name, days)

        return {
            "status": "success",
            "degradation_metrics": {
                "service_name": metrics.service_name,
                "current_level": metrics.current_level.value,
                "total_events": metrics.total_events,
                "total_duration_hours": metrics.total_duration_hours,
                "average_event_duration": metrics.average_event_duration,
                "recovery_rate": metrics.recovery_rate,
                "impact_summary": metrics.impact_summary
            },
            "analysis_period_days": days,
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get degradation metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get degradation metrics: {str(e)}")


# Health and Status Endpoints

@router.get("/health", response_model=Dict[str, Any])
async def get_reliability_health() -> Dict[str, Any]:
    """Get health status of reliability services."""
    try:
        return {
            "status": "healthy",
            "service": "reliability_engine",
            "version": "1.0.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "capabilities": [
                "adaptive_circuit_breakers",
                "intelligent_retry",
                "graceful_degradation",
                "reliability_scoring",
                "budget_management",
                "health_monitoring"
            ],
            "components": {
                "circuit_breakers": "operational",
                "retry_service": "operational",
                "degradation_engine": "operational"
            }
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Reliability service unhealthy")


@router.get("/overview", response_model=Dict[str, Any])
async def get_reliability_overview(
    cb_service: CircuitBreakerService = Depends(get_circuit_breaker_service),
    retry_service: IntelligentRetryService = Depends(get_retry_service),
    degradation_engine: GracefulDegradationEngine = Depends(get_degradation_engine)
) -> Dict[str, Any]:
    """Get comprehensive reliability overview."""
    try:
        # Get circuit breaker metrics
        cb_metrics = await cb_service.get_all_metrics()

        # Get retry metrics
        retry_metrics = await retry_service.get_all_metrics(days=7)

        # Get degradation status
        degradation_status = await degradation_engine.get_all_service_status()

        # Aggregate statistics
        total_circuit_breakers = len(cb_metrics)
        open_circuit_breakers = len([m for m in cb_metrics if m.state.value == "open"])

        total_retry_executions = sum(m.total_executions for m in retry_metrics)
        overall_retry_success_rate = (
            sum(m.successful_executions for m in retry_metrics) / total_retry_executions * 100
            if total_retry_executions > 0 else 100
        )

        degraded_services = len([s for s in degradation_status.values() if s["current_level"] != "none"])

        return {
            "status": "success",
            "overview": {
                "circuit_breakers": {
                    "total": total_circuit_breakers,
                    "open": open_circuit_breakers,
                    "health_percentage": ((total_circuit_breakers - open_circuit_breakers) / total_circuit_breakers * 100) if total_circuit_breakers > 0 else 100
                },
                "retry_service": {
                    "total_executions_7d": total_retry_executions,
                    "overall_success_rate": round(overall_retry_success_rate, 1),
                    "services_with_retries": len(retry_metrics)
                },
                "degradation": {
                    "total_services": len(degradation_status),
                    "degraded_services": degraded_services,
                    "healthy_services": len(degradation_status) - degraded_services
                },
                "overall_health_score": round(
                    ((total_circuit_breakers - open_circuit_breakers) / max(total_circuit_breakers, 1) * 40) +
                    (overall_retry_success_rate * 0.3) +
                    ((len(degradation_status) - degraded_services) / max(len(degradation_status), 1) * 30),
                    1
                )
            },
            "timestamp": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get reliability overview: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get reliability overview: {str(e)}")


# Include the router in the main app
__all__ = ["router"]