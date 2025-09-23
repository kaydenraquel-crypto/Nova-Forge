"""Multi-dimensional quota management service."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import asdict
from uuid import uuid4
import statistics
from collections import defaultdict

from sqlalchemy import func, and_, or_
from sqlalchemy.orm import Session

from ..models.quota_models import (
    ResourceQuotaModel,
    ResourceUsageModel,
    ResourceType,
    QuotaScope,
    QuotaStatus,
    QuotaDimension,
    QuotaViolation,
    UsagePattern,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.governance.quota")


class QuotaEngine:
    """Multi-dimensional quota management engine."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.enforcement_enabled = True
        self.violation_callbacks: List[callable] = []
        self.usage_cache: Dict[str, List[ResourceUsageModel]] = {}
        self.cache_ttl = timedelta(minutes=5)

    async def create_quota(
        self,
        name: str,
        scope: QuotaScope,
        scope_id: str,
        dimensions: List[QuotaDimension],
        description: Optional[str] = None,
        reset_period: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create a new multi-dimensional quota."""
        quota_id = str(uuid4())

        # Convert dimensions to JSON format
        dimensions_json = [
            {
                "resource_type": dim.resource_type.value,
                "limit": dim.limit,
                "unit": dim.unit,
                "current_usage": dim.current_usage,
                "reserved": dim.reserved,
                "metadata": dim.metadata
            }
            for dim in dimensions
        ]

        with self.session_manager.get_session() as session:
            quota = ResourceQuotaModel(
                quota_id=quota_id,
                name=name,
                description=description,
                scope=scope.value,
                scope_id=scope_id,
                dimensions=dimensions_json,
                reset_period=reset_period,
                expires_at=expires_at,
                tags=tags or [],
                metadata=metadata or {}
            )

            # Set next reset time if period is specified
            if reset_period:
                quota.next_reset = self._calculate_next_reset(datetime.now(UTC), reset_period)

            session.add(quota)
            session.commit()

            logger.info(f"Created quota {quota_id} for {scope.value}:{scope_id}")
            return quota_id

    async def update_quota(
        self,
        quota_id: str,
        dimensions: Optional[List[QuotaDimension]] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        enforcement_enabled: Optional[bool] = None,
        expires_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update an existing quota."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                return False

            if dimensions is not None:
                quota.dimensions = [
                    {
                        "resource_type": dim.resource_type.value,
                        "limit": dim.limit,
                        "unit": dim.unit,
                        "current_usage": dim.current_usage,
                        "reserved": dim.reserved,
                        "metadata": dim.metadata
                    }
                    for dim in dimensions
                ]

            if name is not None:
                quota.name = name
            if description is not None:
                quota.description = description
            if enforcement_enabled is not None:
                quota.enforcement_enabled = enforcement_enabled
            if expires_at is not None:
                quota.expires_at = expires_at
            if metadata is not None:
                quota.metadata.update(metadata)

            quota.updated_at = datetime.now(UTC)
            session.commit()

            logger.info(f"Updated quota {quota_id}")
            return True

    async def record_usage(
        self,
        quota_id: str,
        resource_type: ResourceType,
        amount_used: float,
        unit: str,
        resource_id: Optional[str] = None,
        operation: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        unit_cost: Optional[float] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, Optional[QuotaViolation]]:
        """Record resource usage and check for quota violations."""
        usage_id = str(uuid4())

        with self.session_manager.get_session() as session:
            # Get the quota
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                logger.error(f"Quota {quota_id} not found")
                return False, None

            # Check if quota is active and not expired
            if quota.status != QuotaStatus.ACTIVE.value:
                logger.warning(f"Quota {quota_id} is not active (status: {quota.status})")
                return False, None

            if quota.expires_at and datetime.now(UTC) > quota.expires_at:
                quota.status = QuotaStatus.EXPIRED.value
                session.commit()
                logger.warning(f"Quota {quota_id} has expired")
                return False, None

            # Find the relevant dimension
            dimension_data = None
            for dim in quota.dimensions:
                if dim["resource_type"] == resource_type.value:
                    dimension_data = dim
                    break

            if not dimension_data:
                logger.error(f"Resource type {resource_type.value} not found in quota {quota_id}")
                return False, None

            # Check if usage would exceed quota
            new_usage = dimension_data["current_usage"] + amount_used
            limit = dimension_data["limit"]

            violation = None
            if quota.enforcement_enabled and new_usage > limit:
                excess = new_usage - limit
                violation = QuotaViolation(
                    quota_id=quota_id,
                    resource_type=resource_type,
                    current_usage=new_usage,
                    limit=limit,
                    excess_amount=excess,
                    timestamp=datetime.now(UTC),
                    severity="critical",
                    message=f"Quota exceeded for {resource_type.value}: {new_usage:.2f} > {limit:.2f} {unit}",
                    context={
                        "operation": operation,
                        "resource_id": resource_id,
                        "correlation_id": correlation_id
                    }
                )

                # Update quota status
                quota.status = QuotaStatus.EXCEEDED.value
                session.commit()

                # Trigger violation callbacks
                for callback in self.violation_callbacks:
                    try:
                        await callback(violation)
                    except Exception as e:
                        logger.error(f"Violation callback failed: {e}")

                return False, violation

            # Record the usage
            usage_record = ResourceUsageModel(
                usage_id=usage_id,
                quota_id=quota_id,
                resource_type=resource_type.value,
                resource_id=resource_id,
                amount_used=amount_used,
                unit=unit,
                duration_seconds=duration_seconds,
                operation=operation,
                source="quota_engine",
                correlation_id=correlation_id,
                unit_cost=unit_cost,
                total_cost=unit_cost * amount_used if unit_cost else None,
                metadata=metadata or {},
                started_at=datetime.now(UTC)
            )

            session.add(usage_record)

            # Update quota dimension
            dimension_data["current_usage"] = new_usage
            quota.updated_at = datetime.now(UTC)

            # Check for warning threshold
            warning_threshold = quota.soft_limit_percentage / 100 * limit
            if new_usage > warning_threshold and quota.status == QuotaStatus.ACTIVE.value:
                quota.status = QuotaStatus.WARNING.value

                # Create warning violation
                violation = QuotaViolation(
                    quota_id=quota_id,
                    resource_type=resource_type,
                    current_usage=new_usage,
                    limit=limit,
                    excess_amount=new_usage - warning_threshold,
                    timestamp=datetime.now(UTC),
                    severity="warning",
                    message=f"Quota warning for {resource_type.value}: {new_usage:.2f} > {warning_threshold:.2f} {unit} (threshold)",
                    context={
                        "operation": operation,
                        "resource_id": resource_id,
                        "correlation_id": correlation_id
                    }
                )

            session.commit()

            logger.info(f"Recorded usage {usage_id} for quota {quota_id}: {amount_used} {unit}")
            return True, violation

    async def get_quota_status(self, quota_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a quota."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                return None

            # Calculate current utilization for each dimension
            dimensions_status = []
            for dim_data in quota.dimensions:
                dimension = QuotaDimension(
                    resource_type=ResourceType(dim_data["resource_type"]),
                    limit=dim_data["limit"],
                    unit=dim_data["unit"],
                    current_usage=dim_data["current_usage"],
                    reserved=dim_data.get("reserved", 0.0),
                    metadata=dim_data.get("metadata", {})
                )

                dimensions_status.append({
                    "resource_type": dimension.resource_type.value,
                    "limit": dimension.limit,
                    "current_usage": dimension.current_usage,
                    "available": dimension.available,
                    "utilization_percentage": dimension.utilization_percentage,
                    "is_exceeded": dimension.is_exceeded,
                    "unit": dimension.unit,
                    "reserved": dimension.reserved
                })

            return {
                "quota_id": quota.quota_id,
                "name": quota.name,
                "scope": quota.scope,
                "scope_id": quota.scope_id,
                "status": quota.status,
                "enforcement_enabled": quota.enforcement_enabled,
                "dimensions": dimensions_status,
                "reset_period": quota.reset_period,
                "next_reset": quota.next_reset.isoformat() if quota.next_reset else None,
                "expires_at": quota.expires_at.isoformat() if quota.expires_at else None,
                "created_at": quota.created_at.isoformat(),
                "updated_at": quota.updated_at.isoformat()
            }

    async def get_quotas_by_scope(
        self,
        scope: QuotaScope,
        scope_id: str,
        status_filter: Optional[QuotaStatus] = None
    ) -> List[Dict[str, Any]]:
        """Get all quotas for a specific scope."""
        with self.session_manager.get_session() as session:
            query = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.scope == scope.value,
                ResourceQuotaModel.scope_id == scope_id
            )

            if status_filter:
                query = query.filter(ResourceQuotaModel.status == status_filter.value)

            quotas = query.all()

            results = []
            for quota in quotas:
                status = await self.get_quota_status(quota.quota_id)
                if status:
                    results.append(status)

            return results

    async def reset_quota(self, quota_id: str) -> bool:
        """Reset quota usage counters."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                return False

            # Reset all dimensions
            for dim_data in quota.dimensions:
                dim_data["current_usage"] = 0.0

            # Update reset timestamp and calculate next reset
            quota.last_reset = datetime.now(UTC)
            if quota.reset_period:
                quota.next_reset = self._calculate_next_reset(quota.last_reset, quota.reset_period)

            # Reset status if it was exceeded
            if quota.status in [QuotaStatus.EXCEEDED.value, QuotaStatus.WARNING.value]:
                quota.status = QuotaStatus.ACTIVE.value

            quota.updated_at = datetime.now(UTC)
            session.commit()

            logger.info(f"Reset quota {quota_id}")
            return True

    async def reserve_resources(
        self,
        quota_id: str,
        resource_type: ResourceType,
        amount: float,
        reservation_id: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """Reserve resources in a quota."""
        if not reservation_id:
            reservation_id = str(uuid4())

        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                return False, None

            # Find the relevant dimension
            dimension_data = None
            for dim in quota.dimensions:
                if dim["resource_type"] == resource_type.value:
                    dimension_data = dim
                    break

            if not dimension_data:
                return False, None

            # Check if reservation is possible
            current_usage = dimension_data["current_usage"]
            current_reserved = dimension_data.get("reserved", 0.0)
            limit = dimension_data["limit"]

            if current_usage + current_reserved + amount > limit:
                return False, None

            # Make reservation
            dimension_data["reserved"] = current_reserved + amount

            # Store reservation metadata
            if "reservations" not in quota.metadata:
                quota.metadata["reservations"] = {}

            quota.metadata["reservations"][reservation_id] = {
                "resource_type": resource_type.value,
                "amount": amount,
                "timestamp": datetime.now(UTC).isoformat()
            }

            quota.updated_at = datetime.now(UTC)
            session.commit()

            logger.info(f"Reserved {amount} {resource_type.value} in quota {quota_id}")
            return True, reservation_id

    async def release_reservation(self, quota_id: str, reservation_id: str) -> bool:
        """Release a resource reservation."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.quota_id == quota_id
            ).first()

            if not quota:
                return False

            reservations = quota.metadata.get("reservations", {})
            if reservation_id not in reservations:
                return False

            reservation = reservations[reservation_id]
            resource_type = reservation["resource_type"]
            amount = reservation["amount"]

            # Find and update the dimension
            for dim in quota.dimensions:
                if dim["resource_type"] == resource_type:
                    dim["reserved"] = max(0, dim.get("reserved", 0.0) - amount)
                    break

            # Remove reservation record
            del reservations[reservation_id]
            quota.updated_at = datetime.now(UTC)
            session.commit()

            logger.info(f"Released reservation {reservation_id} from quota {quota_id}")
            return True

    async def analyze_usage_patterns(
        self,
        quota_id: str,
        days: int = 30
    ) -> List[UsagePattern]:
        """Analyze usage patterns for a quota."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        with self.session_manager.get_session() as session:
            # Get usage data
            usage_records = session.query(ResourceUsageModel).filter(
                ResourceUsageModel.quota_id == quota_id,
                ResourceUsageModel.started_at >= start_date,
                ResourceUsageModel.started_at <= end_date
            ).all()

            if not usage_records:
                return []

            patterns = []

            # Group by resource type
            usage_by_type = defaultdict(list)
            for record in usage_records:
                usage_by_type[record.resource_type].append(record)

            for resource_type, records in usage_by_type.items():
                pattern = await self._analyze_resource_pattern(
                    ResourceType(resource_type), records, days
                )
                patterns.append(pattern)

            return patterns

    async def _analyze_resource_pattern(
        self,
        resource_type: ResourceType,
        records: List[ResourceUsageModel],
        days: int
    ) -> UsagePattern:
        """Analyze usage pattern for a specific resource type."""
        # Calculate basic statistics
        amounts = [record.amount_used for record in records]

        if not amounts:
            return UsagePattern(
                resource_type=resource_type,
                pattern_type="no_data",
                confidence=0.0,
                peak_usage=0.0,
                average_usage=0.0,
                peak_times=[],
                recommendations=["No usage data available for analysis"]
            )

        average_usage = statistics.mean(amounts)
        peak_usage = max(amounts)

        # Analyze time patterns
        usage_by_hour = defaultdict(list)
        for record in records:
            hour = record.started_at.hour
            usage_by_hour[hour].append(record.amount_used)

        # Find peak hours
        avg_by_hour = {
            hour: statistics.mean(amounts)
            for hour, amounts in usage_by_hour.items()
        }

        peak_hours = sorted(avg_by_hour.keys(), key=avg_by_hour.get, reverse=True)[:3]
        peak_times = [f"{hour:02d}:00-{hour+1:02d}:00" for hour in peak_hours]

        # Determine pattern type
        coefficient_of_variation = statistics.stdev(amounts) / average_usage if average_usage > 0 else 0

        if coefficient_of_variation < 0.1:
            pattern_type = "steady"
            confidence = 0.9
        elif coefficient_of_variation > 0.5:
            pattern_type = "irregular"
            confidence = 0.7
        else:
            # Check for cyclical patterns (simplified)
            if len(set(peak_hours)) <= 2:
                pattern_type = "cyclical"
                confidence = 0.8
            else:
                pattern_type = "spike"
                confidence = 0.6

        # Generate recommendations
        recommendations = []
        if pattern_type == "spike":
            recommendations.append("Consider implementing auto-scaling for spike handling")
            recommendations.append("Review resource allocation during peak hours")
        elif pattern_type == "steady":
            recommendations.append("Stable usage pattern - consider fixed allocation")
        elif pattern_type == "cyclical":
            recommendations.append("Predictable pattern - optimize for known peak times")
        elif pattern_type == "irregular":
            recommendations.append("Irregular usage - implement dynamic monitoring")

        return UsagePattern(
            resource_type=resource_type,
            pattern_type=pattern_type,
            confidence=confidence,
            peak_usage=peak_usage,
            average_usage=average_usage,
            peak_times=peak_times,
            recommendations=recommendations,
            metadata={
                "coefficient_of_variation": coefficient_of_variation,
                "total_records": len(records),
                "analysis_period_days": days
            }
        )

    def _calculate_next_reset(self, current_time: datetime, reset_period: str) -> datetime:
        """Calculate the next reset time based on period."""
        if reset_period == "daily":
            return current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        elif reset_period == "weekly":
            days_ahead = 6 - current_time.weekday()
            return (current_time + timedelta(days=days_ahead)).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        elif reset_period == "monthly":
            if current_time.month == 12:
                return current_time.replace(year=current_time.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
            else:
                return current_time.replace(month=current_time.month + 1, day=1, hour=0, minute=0, second=0, microsecond=0)
        elif reset_period == "yearly":
            return current_time.replace(year=current_time.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            return current_time  # No automatic reset

    def register_violation_callback(self, callback: callable) -> None:
        """Register a callback for quota violations."""
        self.violation_callbacks.append(callback)

    async def check_expired_quotas(self) -> List[str]:
        """Check for and update expired quotas."""
        with self.session_manager.get_session() as session:
            current_time = datetime.now(UTC)

            expired_quotas = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.expires_at.isnot(None),
                ResourceQuotaModel.expires_at <= current_time,
                ResourceQuotaModel.status != QuotaStatus.EXPIRED.value
            ).all()

            expired_ids = []
            for quota in expired_quotas:
                quota.status = QuotaStatus.EXPIRED.value
                quota.updated_at = current_time
                expired_ids.append(quota.quota_id)

            session.commit()

            if expired_ids:
                logger.info(f"Marked {len(expired_ids)} quotas as expired")

            return expired_ids

    async def process_scheduled_resets(self) -> List[str]:
        """Process quotas that are due for reset."""
        with self.session_manager.get_session() as session:
            current_time = datetime.now(UTC)

            reset_due_quotas = session.query(ResourceQuotaModel).filter(
                ResourceQuotaModel.next_reset.isnot(None),
                ResourceQuotaModel.next_reset <= current_time,
                ResourceQuotaModel.status.in_([QuotaStatus.ACTIVE.value, QuotaStatus.WARNING.value, QuotaStatus.EXCEEDED.value])
            ).all()

            reset_ids = []
            for quota in reset_due_quotas:
                await self.reset_quota(quota.quota_id)
                reset_ids.append(quota.quota_id)

            if reset_ids:
                logger.info(f"Reset {len(reset_ids)} quotas")

            return reset_ids