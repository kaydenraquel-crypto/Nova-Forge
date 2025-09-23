"""Resource quota management API routes."""

from __future__ import annotations

import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...forge_orchestrator.persistence.database import get_session
from ..services.quota_service import QuotaEngine
from ..services.cost_service import CostCalculationEngine, CostForecastingEngine, BudgetManagementService
from ..models.quota_models import (
    ResourceType,
    QuotaScope,
    QuotaStatus,
    QuotaDimension,
    ForecastMethod,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.governance.quota_api")

router = APIRouter(prefix="/api/v1/governance", tags=["governance", "quotas"])


# Pydantic models for API
class QuotaDimensionRequest(BaseModel):
    resource_type: ResourceType
    limit: float = Field(..., gt=0, description="Resource limit")
    unit: str = Field(..., description="Unit of measurement")
    reserved: float = Field(0.0, ge=0, description="Reserved amount")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CreateQuotaRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    scope: QuotaScope
    scope_id: str = Field(..., min_length=1, max_length=255)
    dimensions: List[QuotaDimensionRequest] = Field(..., min_items=1)
    description: Optional[str] = Field(None, max_length=1000)
    reset_period: Optional[str] = Field(None, regex="^(daily|weekly|monthly|yearly|never)$")
    expires_at: Optional[datetime] = None
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class UpdateQuotaRequest(BaseModel):
    dimensions: Optional[List[QuotaDimensionRequest]] = None
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    enforcement_enabled: Optional[bool] = None
    expires_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None


class RecordUsageRequest(BaseModel):
    resource_type: ResourceType
    amount_used: float = Field(..., gt=0)
    unit: str
    resource_id: Optional[str] = None
    operation: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, gt=0)
    unit_cost: Optional[float] = Field(None, ge=0)
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReserveResourcesRequest(BaseModel):
    resource_type: ResourceType
    amount: float = Field(..., gt=0)
    reservation_id: Optional[str] = None


class CreateBudgetRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    scope: str
    scope_id: str
    total_amount: float = Field(..., gt=0)
    period_start: datetime
    period_end: datetime
    category_allocations: Dict[str, float] = Field(default_factory=dict)
    warning_threshold: float = Field(80.0, ge=0, le=100)
    critical_threshold: float = Field(95.0, ge=0, le=100)


# Dependency injection
async def get_quota_engine() -> QuotaEngine:
    """Get quota engine instance."""
    session_manager = ForgeSessionManager()
    return QuotaEngine(session_manager)


async def get_cost_engine() -> CostCalculationEngine:
    """Get cost calculation engine instance."""
    session_manager = ForgeSessionManager()
    engine = CostCalculationEngine(session_manager)
    await engine.load_cost_rates()
    return engine


async def get_forecast_engine() -> CostForecastingEngine:
    """Get cost forecasting engine instance."""
    session_manager = ForgeSessionManager()
    return CostForecastingEngine(session_manager)


async def get_budget_service() -> BudgetManagementService:
    """Get budget management service instance."""
    session_manager = ForgeSessionManager()
    return BudgetManagementService(session_manager)


# Quota Management Endpoints

@router.post("/quotas", response_model=Dict[str, Any])
async def create_quota(
    request: CreateQuotaRequest,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Create a new resource quota."""
    try:
        # Convert request dimensions to QuotaDimension objects
        dimensions = [
            QuotaDimension(
                resource_type=dim.resource_type,
                limit=dim.limit,
                unit=dim.unit,
                reserved=dim.reserved,
                metadata=dim.metadata
            )
            for dim in request.dimensions
        ]

        quota_id = await quota_engine.create_quota(
            name=request.name,
            scope=request.scope,
            scope_id=request.scope_id,
            dimensions=dimensions,
            description=request.description,
            reset_period=request.reset_period,
            expires_at=request.expires_at,
            tags=request.tags,
            metadata=request.metadata
        )

        return {
            "status": "success",
            "quota_id": quota_id,
            "message": f"Quota '{request.name}' created successfully"
        }

    except Exception as e:
        logger.error(f"Failed to create quota: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create quota: {str(e)}")


@router.get("/quotas/{quota_id}", response_model=Dict[str, Any])
async def get_quota_status(
    quota_id: str,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Get current status of a quota."""
    try:
        status = await quota_engine.get_quota_status(quota_id)

        if not status:
            raise HTTPException(status_code=404, detail="Quota not found")

        return {
            "status": "success",
            "quota": status
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get quota status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get quota status: {str(e)}")


@router.put("/quotas/{quota_id}", response_model=Dict[str, Any])
async def update_quota(
    quota_id: str,
    request: UpdateQuotaRequest,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Update an existing quota."""
    try:
        dimensions = None
        if request.dimensions:
            dimensions = [
                QuotaDimension(
                    resource_type=dim.resource_type,
                    limit=dim.limit,
                    unit=dim.unit,
                    reserved=dim.reserved,
                    metadata=dim.metadata
                )
                for dim in request.dimensions
            ]

        success = await quota_engine.update_quota(
            quota_id=quota_id,
            dimensions=dimensions,
            name=request.name,
            description=request.description,
            enforcement_enabled=request.enforcement_enabled,
            expires_at=request.expires_at,
            metadata=request.metadata
        )

        if not success:
            raise HTTPException(status_code=404, detail="Quota not found")

        return {
            "status": "success",
            "message": "Quota updated successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update quota: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update quota: {str(e)}")


@router.get("/quotas", response_model=Dict[str, Any])
async def list_quotas(
    scope: QuotaScope = Query(..., description="Quota scope"),
    scope_id: str = Query(..., description="Scope identifier"),
    status_filter: Optional[QuotaStatus] = Query(None, description="Filter by status"),
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """List quotas for a specific scope."""
    try:
        quotas = await quota_engine.get_quotas_by_scope(scope, scope_id, status_filter)

        return {
            "status": "success",
            "quotas": quotas,
            "total_count": len(quotas),
            "filters": {
                "scope": scope.value,
                "scope_id": scope_id,
                "status_filter": status_filter.value if status_filter else None
            }
        }

    except Exception as e:
        logger.error(f"Failed to list quotas: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list quotas: {str(e)}")


@router.post("/quotas/{quota_id}/usage", response_model=Dict[str, Any])
async def record_usage(
    quota_id: str,
    request: RecordUsageRequest,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Record resource usage against a quota."""
    try:
        success, violation = await quota_engine.record_usage(
            quota_id=quota_id,
            resource_type=request.resource_type,
            amount_used=request.amount_used,
            unit=request.unit,
            resource_id=request.resource_id,
            operation=request.operation,
            duration_seconds=request.duration_seconds,
            unit_cost=request.unit_cost,
            correlation_id=request.correlation_id,
            metadata=request.metadata
        )

        response = {
            "status": "success" if success else "quota_exceeded",
            "usage_recorded": success,
            "quota_id": quota_id,
            "amount_used": request.amount_used,
            "resource_type": request.resource_type.value
        }

        if violation:
            response["violation"] = {
                "severity": violation.severity,
                "message": violation.message,
                "current_usage": violation.current_usage,
                "limit": violation.limit,
                "excess_amount": violation.excess_amount,
                "timestamp": violation.timestamp.isoformat()
            }

        return response

    except Exception as e:
        logger.error(f"Failed to record usage: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to record usage: {str(e)}")


@router.post("/quotas/{quota_id}/reset", response_model=Dict[str, Any])
async def reset_quota(
    quota_id: str,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Reset quota usage counters."""
    try:
        success = await quota_engine.reset_quota(quota_id)

        if not success:
            raise HTTPException(status_code=404, detail="Quota not found")

        return {
            "status": "success",
            "message": "Quota reset successfully",
            "quota_id": quota_id,
            "reset_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reset quota: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset quota: {str(e)}")


@router.post("/quotas/{quota_id}/reserve", response_model=Dict[str, Any])
async def reserve_resources(
    quota_id: str,
    request: ReserveResourcesRequest,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Reserve resources in a quota."""
    try:
        success, reservation_id = await quota_engine.reserve_resources(
            quota_id=quota_id,
            resource_type=request.resource_type,
            amount=request.amount,
            reservation_id=request.reservation_id
        )

        if not success:
            raise HTTPException(status_code=400, detail="Cannot reserve resources - quota limit exceeded")

        return {
            "status": "success",
            "reservation_id": reservation_id,
            "quota_id": quota_id,
            "resource_type": request.resource_type.value,
            "amount_reserved": request.amount,
            "reserved_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reserve resources: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reserve resources: {str(e)}")


@router.delete("/quotas/{quota_id}/reservations/{reservation_id}", response_model=Dict[str, Any])
async def release_reservation(
    quota_id: str,
    reservation_id: str,
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Release a resource reservation."""
    try:
        success = await quota_engine.release_reservation(quota_id, reservation_id)

        if not success:
            raise HTTPException(status_code=404, detail="Reservation not found")

        return {
            "status": "success",
            "message": "Reservation released successfully",
            "reservation_id": reservation_id,
            "released_at": datetime.now(UTC).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to release reservation: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to release reservation: {str(e)}")


@router.get("/quotas/{quota_id}/analytics", response_model=Dict[str, Any])
async def get_usage_analytics(
    quota_id: str,
    days: int = Query(30, ge=1, le=90, description="Days to analyze"),
    quota_engine: QuotaEngine = Depends(get_quota_engine)
) -> Dict[str, Any]:
    """Get usage pattern analytics for a quota."""
    try:
        patterns = await quota_engine.analyze_usage_patterns(quota_id, days)

        return {
            "status": "success",
            "quota_id": quota_id,
            "analysis_period_days": days,
            "patterns": [
                {
                    "resource_type": pattern.resource_type.value,
                    "pattern_type": pattern.pattern_type,
                    "confidence": pattern.confidence,
                    "peak_usage": pattern.peak_usage,
                    "average_usage": pattern.average_usage,
                    "peak_times": pattern.peak_times,
                    "recommendations": pattern.recommendations,
                    "metadata": pattern.metadata
                }
                for pattern in patterns
            ],
            "generated_at": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get usage analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get usage analytics: {str(e)}")


# Cost Management Endpoints

@router.get("/costs/real-time", response_model=Dict[str, Any])
async def get_real_time_costs(
    scope: str = Query(..., description="Cost scope"),
    scope_id: str = Query(..., description="Scope identifier"),
    period_hours: int = Query(24, ge=1, le=168, description="Period in hours"),
    cost_engine: CostCalculationEngine = Depends(get_cost_engine)
) -> Dict[str, Any]:
    """Get real-time cost information."""
    try:
        cost_data = await cost_engine.get_real_time_cost(scope, scope_id, period_hours)

        return {
            "status": "success",
            "costs": cost_data
        }

    except Exception as e:
        logger.error(f"Failed to get real-time costs: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get real-time costs: {str(e)}")


@router.get("/costs/forecast", response_model=Dict[str, Any])
async def get_cost_forecast(
    scope: str = Query(..., description="Forecast scope"),
    scope_id: str = Query(..., description="Scope identifier"),
    forecast_days: int = Query(30, ge=1, le=365, description="Days to forecast"),
    method: ForecastMethod = Query(ForecastMethod.HYBRID, description="Forecasting method"),
    forecast_engine: CostForecastingEngine = Depends(get_forecast_engine)
) -> Dict[str, Any]:
    """Get cost forecast."""
    try:
        forecast = await forecast_engine.forecast_costs(
            scope, scope_id, forecast_days, method
        )

        return {
            "status": "success",
            "forecast": {
                "period": forecast.period,
                "total_forecast": forecast.total_forecast,
                "category_forecasts": forecast.category_forecasts,
                "confidence_interval": {
                    "lower": forecast.confidence_interval[0],
                    "upper": forecast.confidence_interval[1]
                },
                "assumptions": forecast.assumptions,
                "risk_factors": forecast.risk_factors,
                "methodology": forecast.methodology,
                "generated_at": forecast.generated_at.isoformat()
            }
        }

    except Exception as e:
        logger.error(f"Failed to get cost forecast: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get cost forecast: {str(e)}")


# Budget Management Endpoints

@router.post("/budgets", response_model=Dict[str, Any])
async def create_budget(
    request: CreateBudgetRequest,
    budget_service: BudgetManagementService = Depends(get_budget_service)
) -> Dict[str, Any]:
    """Create a new budget."""
    try:
        budget_id = await budget_service.create_budget(
            name=request.name,
            scope=request.scope,
            scope_id=request.scope_id,
            total_amount=request.total_amount,
            period_start=request.period_start,
            period_end=request.period_end,
            category_allocations=request.category_allocations,
            warning_threshold=request.warning_threshold,
            critical_threshold=request.critical_threshold
        )

        return {
            "status": "success",
            "budget_id": budget_id,
            "message": f"Budget '{request.name}' created successfully"
        }

    except Exception as e:
        logger.error(f"Failed to create budget: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create budget: {str(e)}")


@router.get("/budgets/{budget_id}/alerts", response_model=Dict[str, Any])
async def check_budget_alerts(
    budget_id: str,
    budget_service: BudgetManagementService = Depends(get_budget_service)
) -> Dict[str, Any]:
    """Check budget alerts."""
    try:
        alerts = await budget_service.check_budget_alerts(budget_id)

        return {
            "status": "success",
            "budget_id": budget_id,
            "alerts": [
                {
                    "alert_type": alert.alert_type,
                    "current_spend": alert.current_spend,
                    "budget_amount": alert.budget_amount,
                    "percentage_used": alert.percentage_used,
                    "projected_overspend": alert.projected_overspend,
                    "message": alert.message,
                    "timestamp": alert.timestamp.isoformat()
                }
                for alert in alerts
            ],
            "alert_count": len(alerts)
        }

    except Exception as e:
        logger.error(f"Failed to check budget alerts: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to check budget alerts: {str(e)}")


@router.get("/health", response_model=Dict[str, Any])
async def get_governance_health() -> Dict[str, Any]:
    """Get health status of governance services."""
    try:
        return {
            "status": "healthy",
            "service": "governance",
            "version": "1.0.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "capabilities": [
                "multi_dimensional_quotas",
                "real_time_cost_tracking",
                "cost_forecasting",
                "budget_management",
                "usage_analytics",
                "resource_reservations"
            ]
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Governance service unhealthy")


# Include the router in the main app
__all__ = ["router"]