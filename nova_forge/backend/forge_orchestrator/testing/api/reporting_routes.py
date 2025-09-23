"""Test reporting API routes for Nova Forge."""

from __future__ import annotations

import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...forge_orchestrator.persistence.database import get_session
from ..services.reporting_service import TestReportingService, ReportType
from ..services.test_orchestrator import TestOrchestrator
from ..dependencies import get_test_orchestrator
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.testing.reporting_api")

router = APIRouter(prefix="/api/v1/testing/reports", tags=["testing", "reporting"])


async def get_reporting_service() -> TestReportingService:
    """Get test reporting service instance."""
    # This would be injected properly in production
    session_manager = ForgeSessionManager()
    return TestReportingService(session_manager)


@router.get("/dashboard")
async def get_dashboard_metrics(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Get key metrics for testing dashboard."""
    try:
        dashboard_data = await reporting_service.get_dashboard_metrics(days)

        return {
            "status": "success",
            "data": dashboard_data,
            "generated_at": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get dashboard metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard metrics: {str(e)}")


@router.post("/generate/{report_type}")
async def generate_report(
    report_type: ReportType,
    start_date: Optional[datetime] = Query(None, description="Start date for report (ISO format)"),
    end_date: Optional[datetime] = Query(None, description="End date for report (ISO format)"),
    days: int = Query(30, ge=1, le=365, description="Number of days if dates not specified"),
    test_suite_ids: Optional[List[int]] = Query(None, description="Filter by test suite IDs"),
    environment_ids: Optional[List[int]] = Query(None, description="Filter by environment IDs"),
    triggered_by: Optional[str] = Query(None, description="Filter by trigger source"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Generate a specific type of test report."""
    try:
        # Set default dates if not provided
        if not end_date:
            end_date = datetime.now(UTC)
        if not start_date:
            start_date = end_date - timedelta(days=days)

        # Build filters
        filters = {}
        if test_suite_ids:
            filters["test_suite_ids"] = test_suite_ids
        if environment_ids:
            filters["environment_ids"] = environment_ids
        if triggered_by:
            filters["triggered_by"] = triggered_by

        # Generate report based on type
        if report_type == ReportType.EXECUTION_SUMMARY:
            report = await reporting_service.generate_execution_summary_report(
                start_date, end_date, filters
            )
        elif report_type == ReportType.FAILURE_ANALYSIS:
            report = await reporting_service.generate_failure_analysis_report(
                start_date, end_date, filters
            )
        elif report_type == ReportType.PERFORMANCE_TRENDS:
            report = await reporting_service.generate_performance_trends_report(
                days=days, granularity="daily"
            )
        else:
            raise HTTPException(status_code=400, detail=f"Report type {report_type} not implemented")

        # Convert report to API response format
        return {
            "status": "success",
            "report": {
                "report_id": report.report_id,
                "report_type": report.report_type.value,
                "generated_at": report.generated_at.isoformat(),
                "time_period": {
                    "start": report.time_period[0].isoformat(),
                    "end": report.time_period[1].isoformat()
                },
                "summary": report.summary,
                "metrics": [
                    {
                        "name": metric.name,
                        "value": metric.value,
                        "unit": metric.unit,
                        "timestamp": metric.timestamp.isoformat(),
                        "metadata": metric.metadata
                    }
                    for metric in report.metrics
                ],
                "trends": [
                    {
                        "metric_name": trend.metric_name,
                        "direction": trend.direction.value,
                        "change_rate": trend.change_rate,
                        "confidence": trend.confidence,
                        "summary": trend.summary,
                        "data_points": [
                            {
                                "timestamp": point[0].isoformat(),
                                "value": point[1]
                            }
                            for point in trend.data_points
                        ]
                    }
                    for trend in report.trends
                ],
                "insights": report.insights,
                "recommendations": report.recommendations,
                "raw_data": report.raw_data
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to generate {report_type} report: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}")


@router.get("/metrics/trends/{metric_name}")
async def get_metric_trend(
    metric_name: str,
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    granularity: str = Query("daily", regex="^(hourly|daily|weekly)$", description="Data granularity"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Get trend analysis for a specific metric."""
    try:
        trend = await reporting_service.analytics_engine.analyze_trends(
            metric_name, days, granularity
        )

        return {
            "status": "success",
            "trend": {
                "metric_name": trend.metric_name,
                "direction": trend.direction.value,
                "change_rate": trend.change_rate,
                "confidence": trend.confidence,
                "summary": trend.summary,
                "data_points": [
                    {
                        "timestamp": point[0].isoformat(),
                        "value": point[1]
                    }
                    for point in trend.data_points
                ],
                "analysis_period": f"{days} days",
                "granularity": granularity
            }
        }

    except Exception as e:
        logger.error(f"Failed to get trend for metric {metric_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get metric trend: {str(e)}")


@router.get("/metrics/current")
async def get_current_metrics(
    days: int = Query(7, ge=1, le=90, description="Number of days for current metrics"),
    test_suite_ids: Optional[List[int]] = Query(None, description="Filter by test suite IDs"),
    environment_ids: Optional[List[int]] = Query(None, description="Filter by environment IDs"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Get current test metrics for the specified period."""
    try:
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        # Build filters
        filters = {}
        if test_suite_ids:
            filters["test_suite_ids"] = test_suite_ids
        if environment_ids:
            filters["environment_ids"] = environment_ids

        metrics = await reporting_service.analytics_engine.calculate_test_metrics(
            start_date, end_date, filters
        )

        return {
            "status": "success",
            "metrics": [
                {
                    "name": metric.name,
                    "value": metric.value,
                    "unit": metric.unit,
                    "timestamp": metric.timestamp.isoformat(),
                    "metadata": metric.metadata
                }
                for metric in metrics
            ],
            "time_period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            },
            "filters_applied": filters
        }

    except Exception as e:
        logger.error(f"Failed to get current metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get current metrics: {str(e)}")


@router.get("/insights")
async def get_test_insights(
    days: int = Query(30, ge=1, le=90, description="Number of days to analyze"),
    test_suite_ids: Optional[List[int]] = Query(None, description="Filter by test suite IDs"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Get automated insights and recommendations for test performance."""
    try:
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        # Build filters
        filters = {}
        if test_suite_ids:
            filters["test_suite_ids"] = test_suite_ids

        # Get metrics and trends
        metrics = await reporting_service.analytics_engine.calculate_test_metrics(
            start_date, end_date, filters
        )

        # Analyze trends for key metrics
        key_metrics = ["success_rate", "avg_execution_duration", "total_executions"]
        trends = []
        for metric_name in key_metrics:
            try:
                trend = await reporting_service.analytics_engine.analyze_trends(metric_name, days)
                trends.append(trend)
            except Exception as e:
                logger.warning(f"Failed to analyze trend for {metric_name}: {e}")

        # Generate insights and recommendations
        insights = await reporting_service.analytics_engine.generate_insights(metrics, trends)
        recommendations = await reporting_service.analytics_engine.generate_recommendations(
            metrics, trends, insights
        )

        return {
            "status": "success",
            "insights": {
                "automated_insights": insights,
                "recommendations": recommendations,
                "analysis_period": f"{days} days",
                "metrics_analyzed": len(metrics),
                "trends_analyzed": len(trends),
                "confidence_score": sum(t.confidence for t in trends) / len(trends) if trends else 0.0
            },
            "supporting_data": {
                "key_metrics": [
                    {
                        "name": metric.name,
                        "value": metric.value,
                        "unit": metric.unit
                    }
                    for metric in metrics
                    if metric.name in key_metrics
                ],
                "trend_directions": {
                    trend.metric_name: trend.direction.value
                    for trend in trends
                }
            }
        }

    except Exception as e:
        logger.error(f"Failed to get test insights: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get test insights: {str(e)}")


@router.get("/performance/benchmarks")
async def get_performance_benchmarks(
    days: int = Query(30, ge=1, le=90, description="Number of days for benchmark calculation"),
    percentile: int = Query(95, ge=50, le=99, description="Percentile for performance benchmarks"),
    reporting_service: TestReportingService = Depends(get_reporting_service)
) -> Dict[str, Any]:
    """Get performance benchmarks and thresholds."""
    try:
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        metrics = await reporting_service.analytics_engine.calculate_test_metrics(
            start_date, end_date
        )

        # Extract performance-related metrics
        performance_metrics = [
            m for m in metrics
            if "duration" in m.name or "execution" in m.name
        ]

        # Calculate benchmarks
        benchmarks = {}
        for metric in performance_metrics:
            if metric.unit == "seconds":
                # Set thresholds based on current performance
                benchmarks[metric.name] = {
                    "current_value": metric.value,
                    "unit": metric.unit,
                    "warning_threshold": metric.value * 1.2,  # 20% above current
                    "critical_threshold": metric.value * 1.5,  # 50% above current
                    "target_value": metric.value * 0.8,  # 20% improvement target
                    "percentile": percentile
                }

        # Get success rate benchmarks
        success_metric = next((m for m in metrics if m.name == "success_rate"), None)
        if success_metric:
            benchmarks["success_rate"] = {
                "current_value": success_metric.value,
                "unit": success_metric.unit,
                "warning_threshold": 85.0,  # Below 85% is warning
                "critical_threshold": 75.0,  # Below 75% is critical
                "target_value": 95.0,  # Target 95% success rate
                "percentile": percentile
            }

        return {
            "status": "success",
            "benchmarks": benchmarks,
            "calculation_period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            },
            "percentile_used": percentile,
            "last_updated": datetime.now(UTC).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get performance benchmarks: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get performance benchmarks: {str(e)}")


@router.get("/health")
async def get_reporting_health() -> Dict[str, Any]:
    """Get health status of the reporting service."""
    try:
        return {
            "status": "healthy",
            "service": "test_reporting",
            "version": "1.0.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "capabilities": [
                "execution_summary_reports",
                "failure_analysis_reports",
                "performance_trends_analysis",
                "real_time_metrics",
                "automated_insights",
                "performance_benchmarks"
            ]
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Reporting service unhealthy")


# Include the router in the main app
__all__ = ["router"]