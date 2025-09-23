"""Database health check and performance monitoring API routes."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database.performance import (
    ConnectionManager,
    QueryOptimizer,
    IndexAnalyzer,
    IndexRecommendation,
)
from ..forge_orchestrator.persistence.database import get_session
from ..forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.api.database_health")

router = APIRouter(prefix="/api/v1/database", tags=["database", "health", "performance"])


@router.get("/health")
async def get_database_health(session: Session = Depends(get_session)):
    """Get comprehensive database health status."""
    try:
        # Basic connectivity test
        session.execute("SELECT 1")

        # Get connection pool status (if available)
        pool_status = {}
        try:
            engine = session.get_bind()
            if hasattr(engine, 'pool'):
                pool = engine.pool
                pool_status = {
                    "pool_size": getattr(pool, "size", lambda: "unknown")(),
                    "checked_in": getattr(pool, "checkedin", lambda: "unknown")(),
                    "checked_out": getattr(pool, "checkedout", lambda: "unknown")(),
                    "overflow": getattr(pool, "overflow", lambda: "unknown")(),
                    "invalid": getattr(pool, "invalid", lambda: "unknown")(),
                }
        except Exception as e:
            logger.warning(f"Could not get pool status: {e}")
            pool_status = {"error": "Pool status unavailable"}

        return {
            "status": "healthy",
            "database_connection": "ok",
            "pool_status": pool_status,
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Database unhealthy: {str(e)}")


@router.get("/performance/status")
async def get_performance_status(session: Session = Depends(get_session)):
    """Get database performance metrics and status."""
    try:
        engine = session.get_bind()
        optimizer = QueryOptimizer(engine)
        analyzer = IndexAnalyzer(engine)

        # Get basic performance metrics
        stats = optimizer.get_query_statistics()

        # Analyze index usage
        index_stats = analyzer.analyze_existing_indexes(session)

        # Check for duplicate indexes
        duplicates = analyzer.find_duplicate_indexes(session)

        return {
            "query_statistics": stats,
            "index_count": len(index_stats),
            "duplicate_indexes": len(duplicates),
            "performance_score": 85,  # Would calculate based on actual metrics
            "recommendations_count": len(duplicates),
            "status": "good" if len(duplicates) < 5 else "needs_attention"
        }

    except Exception as e:
        logger.error(f"Performance status check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Performance check failed: {str(e)}")


@router.post("/performance/analyze-query")
async def analyze_query_performance(
    query: str,
    session: Session = Depends(get_session)
):
    """Analyze a specific query for performance optimization."""
    try:
        engine = session.get_bind()
        optimizer = QueryOptimizer(engine)

        # Analyze the query
        analysis_result = optimizer.optimize_query(query)

        return {
            "query": query,
            "analysis": {
                "complexity_score": analysis_result["analysis"].complexity_score,
                "performance_rating": analysis_result["analysis"].performance_rating,
                "bottlenecks": analysis_result["analysis"].bottlenecks,
                "optimization_suggestions": analysis_result["optimizations"],
            },
            "execution_plan": {
                "execution_time": analysis_result["execution_plan"].execution_time,
                "table_scans": analysis_result["execution_plan"].table_scans,
                "index_usage": analysis_result["execution_plan"].index_usage,
                "suggestions": analysis_result["execution_plan"].suggestions,
            },
            "performance_score": analysis_result["performance_score"],
            "estimated_improvement": analysis_result["estimated_improvement"],
        }

    except Exception as e:
        logger.error(f"Query analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Query analysis failed: {str(e)}")


@router.get("/indexes/analysis")
async def get_index_analysis(
    table_name: Optional[str] = Query(None, description="Specific table to analyze"),
    session: Session = Depends(get_session)
):
    """Get comprehensive index analysis and recommendations."""
    try:
        engine = session.get_bind()
        analyzer = IndexAnalyzer(engine)

        # Get existing index usage
        existing_indexes = analyzer.analyze_existing_indexes(session)

        # Find duplicate indexes
        duplicates = analyzer.find_duplicate_indexes(session)

        # Get recommendations for missing indexes
        recommendations = analyzer.recommend_missing_indexes(session)

        # Filter by table if specified
        if table_name:
            existing_indexes = [idx for idx in existing_indexes if idx.table_name == table_name]
            duplicates = [dup for dup in duplicates if dup.get('table') == table_name]
            recommendations = [rec for rec in recommendations if rec.table_name == table_name]

        return {
            "existing_indexes": [
                {
                    "index_name": idx.index_name,
                    "table_name": idx.table_name,
                    "columns": idx.columns,
                    "scans": idx.scans,
                    "tuples_read": idx.tuples_read,
                    "tuples_fetched": idx.tuples_fetched,
                }
                for idx in existing_indexes
            ],
            "duplicate_indexes": duplicates,
            "recommendations": [
                {
                    "table_name": rec.table_name,
                    "columns": rec.column_names,
                    "index_type": rec.index_type,
                    "priority": rec.priority,
                    "reason": rec.reason,
                    "estimated_benefit": rec.estimated_benefit,
                    "creation_cost": rec.creation_cost,
                }
                for rec in recommendations
            ],
            "summary": {
                "total_indexes": len(existing_indexes),
                "duplicate_count": len(duplicates),
                "recommendations_count": len(recommendations),
                "high_priority_recommendations": len([r for r in recommendations if r.priority == "high"]),
            }
        }

    except Exception as e:
        logger.error(f"Index analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Index analysis failed: {str(e)}")


@router.post("/indexes/generate-script")
async def generate_index_script(
    priority_filter: Optional[str] = Query(None, description="Filter by priority: high, medium, low"),
    session: Session = Depends(get_session)
):
    """Generate SQL script for creating recommended indexes."""
    try:
        engine = session.get_bind()
        analyzer = IndexAnalyzer(engine)

        # Get recommendations
        recommendations = analyzer.recommend_missing_indexes(session)

        # Filter by priority if specified
        if priority_filter:
            recommendations = [r for r in recommendations if r.priority == priority_filter]

        # Generate script
        script = analyzer.generate_index_creation_script(recommendations)

        return {
            "script": script,
            "recommendations_count": len(recommendations),
            "priority_filter": priority_filter,
        }

    except Exception as e:
        logger.error(f"Index script generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Script generation failed: {str(e)}")


@router.get("/size-analysis")
async def get_database_size_analysis(session: Session = Depends(get_session)):
    """Get database size analysis including table and index sizes."""
    try:
        engine = session.get_bind()
        analyzer = IndexAnalyzer(engine)

        # Get size analysis
        size_analysis = analyzer.analyze_index_size_impact(session)

        return {
            "total_index_size": size_analysis.get("total_index_size", 0),
            "table_sizes": size_analysis.get("table_sizes", {}),
            "index_overhead": size_analysis.get("index_overhead", {}),
            "analysis_timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Size analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Size analysis failed: {str(e)}")


@router.post("/indexes/{index_name}/validate")
async def validate_index_effectiveness(
    index_name: str,
    table_name: str = Query(..., description="Table name for the index"),
    session: Session = Depends(get_session)
):
    """Validate the effectiveness of a specific index."""
    try:
        engine = session.get_bind()
        analyzer = IndexAnalyzer(engine)

        # Validate index
        validation = analyzer.validate_index_effectiveness(session, table_name, index_name)

        return validation

    except Exception as e:
        logger.error(f"Index validation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Index validation failed: {str(e)}")


@router.get("/connection-pool/stats")
async def get_connection_pool_stats(session: Session = Depends(get_session)):
    """Get detailed connection pool statistics."""
    try:
        engine = session.get_bind()

        stats = {
            "pool_type": str(type(engine.pool).__name__),
            "dialect": engine.dialect.name,
            "driver": getattr(engine.dialect, 'driver', 'unknown'),
        }

        # Get pool-specific stats if available
        if hasattr(engine, 'pool'):
            pool = engine.pool
            stats.update({
                "pool_size": getattr(pool, "size", lambda: "unknown")(),
                "checked_in": getattr(pool, "checkedin", lambda: "unknown")(),
                "checked_out": getattr(pool, "checkedout", lambda: "unknown")(),
                "overflow": getattr(pool, "overflow", lambda: "unknown")(),
                "invalid": getattr(pool, "invalid", lambda: "unknown")(),
                "total_connections": getattr(pool, "size", lambda: 0)() + getattr(pool, "overflow", lambda: 0)(),
            })

            # Calculate utilization
            checked_out = getattr(pool, "checkedout", lambda: 0)()
            total = stats.get("total_connections", 1)
            stats["utilization"] = checked_out / max(total, 1)

        return {
            "pool_stats": stats,
            "timestamp": "2025-09-22T17:45:00Z",  # Would use actual timestamp
            "status": "healthy" if stats.get("utilization", 0) < 0.8 else "high_utilization"
        }

    except Exception as e:
        logger.error(f"Connection pool stats failed: {e}")
        raise HTTPException(status_code=500, detail=f"Pool stats failed: {str(e)}")


@router.post("/optimize/vacuum")
async def optimize_database(
    analyze: bool = Query(True, description="Run ANALYZE after vacuum"),
    session: Session = Depends(get_session)
):
    """Perform database optimization operations."""
    try:
        engine = session.get_bind()
        results = []

        if engine.dialect.name == 'sqlite':
            # SQLite optimization
            session.execute("VACUUM")
            results.append("VACUUM completed")

            if analyze:
                session.execute("ANALYZE")
                results.append("ANALYZE completed")

        elif engine.dialect.name == 'postgresql':
            # PostgreSQL optimization
            session.execute("VACUUM")
            results.append("VACUUM completed")

            if analyze:
                session.execute("ANALYZE")
                results.append("ANALYZE completed")

        else:
            results.append(f"Optimization not implemented for {engine.dialect.name}")

        return {
            "operations": results,
            "status": "completed",
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Database optimization failed: {e}")
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")


# Include the router in the main app
__all__ = ["router"]