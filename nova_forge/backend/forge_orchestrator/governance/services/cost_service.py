"""Real-time cost tracking and forecasting service."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4
import statistics
from collections import defaultdict

from sqlalchemy import func, and_, or_
from sqlalchemy.orm import Session

from ..models.quota_models import (
    CostAllocationModel,
    BudgetModel,
    ResourceUsageModel,
    CostCategory,
    CostForecast,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.governance.cost")


class ForecastMethod(str, Enum):
    """Cost forecasting methods."""
    LINEAR_TREND = "linear_trend"
    MOVING_AVERAGE = "moving_average"
    EXPONENTIAL_SMOOTHING = "exponential_smoothing"
    SEASONAL = "seasonal"
    HYBRID = "hybrid"


@dataclass
class CostRate:
    """Cost rate definition for resources."""
    resource_type: str
    unit: str
    rate_per_unit: float
    currency: str = "USD"
    effective_from: datetime = field(default_factory=lambda: datetime.now(UTC))
    effective_to: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CostSummary:
    """Cost summary for a period."""
    period_start: datetime
    period_end: datetime
    total_cost: float
    currency: str
    category_breakdown: Dict[str, float]
    resource_breakdown: Dict[str, float]
    scope_breakdown: Dict[str, float]
    variance_from_budget: Optional[float] = None
    variance_percentage: Optional[float] = None


@dataclass
class BudgetAlert:
    """Budget alert information."""
    budget_id: str
    alert_type: str  # warning, critical, exceeded
    current_spend: float
    budget_amount: float
    percentage_used: float
    projected_overspend: Optional[float]
    message: str
    timestamp: datetime


class CostCalculationEngine:
    """Real-time cost calculation engine."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.cost_rates: Dict[str, List[CostRate]] = defaultdict(list)
        self.calculation_cache: Dict[str, Tuple[datetime, float]] = {}
        self.cache_ttl = timedelta(minutes=5)

    async def load_cost_rates(self) -> None:
        """Load cost rates from configuration or database."""
        # Default cost rates (would typically come from configuration)
        default_rates = [
            CostRate("cpu_core", "core-hour", 0.15),
            CostRate("memory_gb", "gb-hour", 0.05),
            CostRate("storage_gb", "gb-month", 0.02),
            CostRate("network_bandwidth", "gb-transfer", 0.01),
            CostRate("gpu_unit", "gpu-hour", 2.50),
            CostRate("database_connection", "connection-hour", 0.10),
            CostRate("api_request", "request", 0.0001),
            CostRate("execution_minute", "minute", 0.02),
            CostRate("workflow_execution", "execution", 0.50),
            CostRate("agent_slot", "slot-hour", 0.30),
        ]

        for rate in default_rates:
            self.cost_rates[rate.resource_type].append(rate)

        logger.info(f"Loaded {len(default_rates)} default cost rates")

    async def calculate_usage_cost(
        self,
        resource_type: str,
        amount: float,
        unit: str,
        duration_seconds: Optional[int] = None,
        timestamp: Optional[datetime] = None
    ) -> float:
        """Calculate cost for resource usage."""
        if not timestamp:
            timestamp = datetime.now(UTC)

        # Find applicable cost rate
        rates = self.cost_rates.get(resource_type, [])
        applicable_rate = None

        for rate in rates:
            if (rate.effective_from <= timestamp and
                (rate.effective_to is None or rate.effective_to >= timestamp)):
                applicable_rate = rate
                break

        if not applicable_rate:
            logger.warning(f"No cost rate found for {resource_type}")
            return 0.0

        # Calculate cost based on unit and duration
        if duration_seconds and "hour" in applicable_rate.unit:
            # Convert seconds to hours for hourly rates
            hours = duration_seconds / 3600
            cost = amount * hours * applicable_rate.rate_per_unit
        elif duration_seconds and "minute" in applicable_rate.unit:
            # Convert seconds to minutes for minute rates
            minutes = duration_seconds / 60
            cost = amount * minutes * applicable_rate.rate_per_unit
        else:
            # Direct unit calculation
            cost = amount * applicable_rate.rate_per_unit

        return round(cost, 4)

    async def process_usage_for_costing(
        self,
        quota_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> float:
        """Process usage records and calculate costs."""
        with self.session_manager.get_session() as session:
            usage_records = session.query(ResourceUsageModel).filter(
                ResourceUsageModel.quota_id == quota_id,
                ResourceUsageModel.started_at >= start_date,
                ResourceUsageModel.started_at <= end_date
            ).all()

            total_cost = 0.0

            for record in usage_records:
                # Calculate cost if not already calculated
                if record.total_cost is None:
                    cost = await self.calculate_usage_cost(
                        record.resource_type,
                        record.amount_used,
                        record.unit,
                        record.duration_seconds,
                        record.started_at
                    )

                    # Update the record with calculated cost
                    record.unit_cost = cost / record.amount_used if record.amount_used > 0 else 0
                    record.total_cost = cost

                    total_cost += cost
                else:
                    total_cost += record.total_cost

            session.commit()
            return total_cost

    async def get_real_time_cost(
        self,
        scope: str,
        scope_id: str,
        period_hours: int = 24
    ) -> Dict[str, Any]:
        """Get real-time cost information for a scope."""
        end_time = datetime.now(UTC)
        start_time = end_time - timedelta(hours=period_hours)

        cache_key = f"{scope}:{scope_id}:{period_hours}"
        if cache_key in self.calculation_cache:
            cached_time, cached_cost = self.calculation_cache[cache_key]
            if (datetime.now(UTC) - cached_time) < self.cache_ttl:
                return {
                    "scope": scope,
                    "scope_id": scope_id,
                    "period_hours": period_hours,
                    "total_cost": cached_cost,
                    "cost_per_hour": cached_cost / period_hours,
                    "cached": True,
                    "calculated_at": cached_time.isoformat()
                }

        with self.session_manager.get_session() as session:
            # Get all usage records for the scope in the time period
            # This would need to join with quota table to filter by scope
            usage_query = session.query(ResourceUsageModel).join(
                ResourceUsageModel.quota
            ).filter(
                ResourceUsageModel.quota.has(scope=scope),
                ResourceUsageModel.quota.has(scope_id=scope_id),
                ResourceUsageModel.started_at >= start_time,
                ResourceUsageModel.started_at <= end_time
            )

            usage_records = usage_query.all()

            # Calculate costs by category
            costs_by_category = defaultdict(float)
            costs_by_resource = defaultdict(float)
            total_cost = 0.0

            for record in usage_records:
                cost = record.total_cost
                if cost is None:
                    cost = await self.calculate_usage_cost(
                        record.resource_type,
                        record.amount_used,
                        record.unit,
                        record.duration_seconds,
                        record.started_at
                    )

                category = self._map_resource_to_category(record.resource_type)
                costs_by_category[category] += cost
                costs_by_resource[record.resource_type] += cost
                total_cost += cost

            # Cache the result
            self.calculation_cache[cache_key] = (datetime.now(UTC), total_cost)

            return {
                "scope": scope,
                "scope_id": scope_id,
                "period_hours": period_hours,
                "total_cost": round(total_cost, 2),
                "cost_per_hour": round(total_cost / period_hours, 2),
                "category_breakdown": {k: round(v, 2) for k, v in costs_by_category.items()},
                "resource_breakdown": {k: round(v, 2) for k, v in costs_by_resource.items()},
                "currency": "USD",
                "calculated_at": datetime.now(UTC).isoformat(),
                "cached": False
            }

    def _map_resource_to_category(self, resource_type: str) -> str:
        """Map resource type to cost category."""
        mapping = {
            "cpu_core": CostCategory.COMPUTE.value,
            "memory_gb": CostCategory.COMPUTE.value,
            "gpu_unit": CostCategory.COMPUTE.value,
            "storage_gb": CostCategory.STORAGE.value,
            "network_bandwidth": CostCategory.NETWORK.value,
            "database_connection": CostCategory.INFRASTRUCTURE.value,
            "api_request": CostCategory.OPERATIONAL.value,
            "execution_minute": CostCategory.OPERATIONAL.value,
            "workflow_execution": CostCategory.OPERATIONAL.value,
            "agent_slot": CostCategory.OPERATIONAL.value,
        }
        return mapping.get(resource_type, CostCategory.OPERATIONAL.value)


class CostForecastingEngine:
    """Cost forecasting and prediction engine."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.forecast_cache: Dict[str, Tuple[datetime, CostForecast]] = {}
        self.cache_ttl = timedelta(hours=1)

    async def forecast_costs(
        self,
        scope: str,
        scope_id: str,
        forecast_days: int = 30,
        method: ForecastMethod = ForecastMethod.HYBRID,
        confidence_level: float = 0.8
    ) -> CostForecast:
        """Generate cost forecast for a scope."""
        cache_key = f"{scope}:{scope_id}:{forecast_days}:{method.value}"
        if cache_key in self.forecast_cache:
            cached_time, cached_forecast = self.forecast_cache[cache_key]
            if (datetime.now(UTC) - cached_time) < self.cache_ttl:
                return cached_forecast

        # Get historical cost data
        historical_days = min(forecast_days * 3, 90)  # Use 3x forecast period or 90 days max
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=historical_days)

        historical_data = await self._get_historical_costs(scope, scope_id, start_date, end_date)

        if len(historical_data) < 7:  # Need at least a week of data
            return CostForecast(
                period=f"{forecast_days} days",
                total_forecast=0.0,
                category_forecasts={},
                confidence_interval=(0.0, 0.0),
                assumptions=["Insufficient historical data for forecasting"],
                risk_factors=["No historical baseline"],
                methodology="insufficient_data",
                generated_at=datetime.now(UTC)
            )

        # Apply forecasting method
        if method == ForecastMethod.LINEAR_TREND:
            forecast = await self._linear_trend_forecast(historical_data, forecast_days)
        elif method == ForecastMethod.MOVING_AVERAGE:
            forecast = await self._moving_average_forecast(historical_data, forecast_days)
        elif method == ForecastMethod.EXPONENTIAL_SMOOTHING:
            forecast = await self._exponential_smoothing_forecast(historical_data, forecast_days)
        elif method == ForecastMethod.SEASONAL:
            forecast = await self._seasonal_forecast(historical_data, forecast_days)
        else:  # HYBRID
            forecast = await self._hybrid_forecast(historical_data, forecast_days)

        # Cache the forecast
        self.forecast_cache[cache_key] = (datetime.now(UTC), forecast)

        return forecast

    async def _get_historical_costs(
        self,
        scope: str,
        scope_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[Tuple[datetime, float, Dict[str, float]]]:
        """Get historical daily cost data."""
        with self.session_manager.get_session() as session:
            # Group costs by day
            daily_costs = []
            current_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

            while current_date < end_date:
                next_date = current_date + timedelta(days=1)

                # Get usage for this day
                usage_query = session.query(ResourceUsageModel).join(
                    ResourceUsageModel.quota
                ).filter(
                    ResourceUsageModel.quota.has(scope=scope),
                    ResourceUsageModel.quota.has(scope_id=scope_id),
                    ResourceUsageModel.started_at >= current_date,
                    ResourceUsageModel.started_at < next_date
                )

                usage_records = usage_query.all()

                # Calculate daily cost by category
                daily_total = 0.0
                category_costs = defaultdict(float)

                for record in usage_records:
                    cost = record.total_cost or 0.0
                    daily_total += cost

                    category = self._map_resource_to_category(record.resource_type)
                    category_costs[category] += cost

                daily_costs.append((current_date, daily_total, dict(category_costs)))
                current_date = next_date

            return daily_costs

    async def _linear_trend_forecast(
        self,
        historical_data: List[Tuple[datetime, float, Dict[str, float]]],
        forecast_days: int
    ) -> CostForecast:
        """Generate forecast using linear trend analysis."""
        # Extract daily totals
        daily_costs = [data[1] for data in historical_data]

        if len(daily_costs) < 2:
            return self._no_data_forecast(forecast_days)

        # Calculate linear trend
        n = len(daily_costs)
        x_values = list(range(n))
        y_values = daily_costs

        # Simple linear regression
        x_mean = sum(x_values) / n
        y_mean = sum(y_values) / n

        numerator = sum((x_values[i] - x_mean) * (y_values[i] - y_mean) for i in range(n))
        denominator = sum((x_values[i] - x_mean) ** 2 for i in range(n))

        slope = numerator / denominator if denominator != 0 else 0
        intercept = y_mean - slope * x_mean

        # Project future costs
        future_daily_costs = []
        for day in range(n, n + forecast_days):
            projected_cost = max(0, slope * day + intercept)
            future_daily_costs.append(projected_cost)

        total_forecast = sum(future_daily_costs)

        # Calculate confidence interval (simplified)
        residuals = [y_values[i] - (slope * x_values[i] + intercept) for i in range(n)]
        mse = sum(r**2 for r in residuals) / n if n > 0 else 0
        std_error = (mse ** 0.5)

        confidence_margin = 1.96 * std_error * (forecast_days ** 0.5)  # 95% confidence
        confidence_interval = (
            max(0, total_forecast - confidence_margin),
            total_forecast + confidence_margin
        )

        # Generate category forecasts (simplified proportional distribution)
        last_day_categories = historical_data[-1][2] if historical_data else {}
        total_last_day = sum(last_day_categories.values())

        category_forecasts = {}
        if total_last_day > 0:
            for category, amount in last_day_categories.items():
                proportion = amount / total_last_day
                category_forecasts[category] = total_forecast * proportion

        return CostForecast(
            period=f"{forecast_days} days",
            total_forecast=round(total_forecast, 2),
            category_forecasts={k: round(v, 2) for k, v in category_forecasts.items()},
            confidence_interval=(round(confidence_interval[0], 2), round(confidence_interval[1], 2)),
            assumptions=[
                "Linear cost trend continues",
                "No significant usage pattern changes",
                "Current cost rates remain stable"
            ],
            risk_factors=[
                "Sudden increase in resource usage",
                "Changes in cost rates",
                "New resource types introduced"
            ],
            methodology="linear_trend",
            generated_at=datetime.now(UTC)
        )

    async def _moving_average_forecast(
        self,
        historical_data: List[Tuple[datetime, float, Dict[str, float]]],
        forecast_days: int
    ) -> CostForecast:
        """Generate forecast using moving average."""
        daily_costs = [data[1] for data in historical_data]
        window_size = min(7, len(daily_costs))  # 7-day moving average

        if len(daily_costs) < window_size:
            return self._no_data_forecast(forecast_days)

        # Calculate moving average
        recent_costs = daily_costs[-window_size:]
        avg_daily_cost = sum(recent_costs) / len(recent_costs)

        total_forecast = avg_daily_cost * forecast_days

        # Simple confidence interval based on variance
        variance = statistics.variance(recent_costs) if len(recent_costs) > 1 else 0
        std_dev = variance ** 0.5
        confidence_margin = 1.96 * std_dev * (forecast_days ** 0.5)

        confidence_interval = (
            max(0, total_forecast - confidence_margin),
            total_forecast + confidence_margin
        )

        # Category forecasts
        recent_categories = defaultdict(float)
        for data in historical_data[-window_size:]:
            for category, amount in data[2].items():
                recent_categories[category] += amount

        category_forecasts = {}
        total_recent = sum(recent_categories.values())
        if total_recent > 0:
            for category, amount in recent_categories.items():
                proportion = amount / total_recent
                category_forecasts[category] = total_forecast * proportion

        return CostForecast(
            period=f"{forecast_days} days",
            total_forecast=round(total_forecast, 2),
            category_forecasts={k: round(v, 2) for k, v in category_forecasts.items()},
            confidence_interval=(round(confidence_interval[0], 2), round(confidence_interval[1], 2)),
            assumptions=[
                f"Recent {window_size}-day average continues",
                "No seasonal variations",
                "Stable usage patterns"
            ],
            risk_factors=[
                "Usage spikes or drops",
                "Seasonal changes not accounted for"
            ],
            methodology="moving_average",
            generated_at=datetime.now(UTC)
        )

    async def _exponential_smoothing_forecast(
        self,
        historical_data: List[Tuple[datetime, float, Dict[str, float]]],
        forecast_days: int
    ) -> CostForecast:
        """Generate forecast using exponential smoothing."""
        daily_costs = [data[1] for data in historical_data]

        if len(daily_costs) < 2:
            return self._no_data_forecast(forecast_days)

        # Exponential smoothing with alpha = 0.3
        alpha = 0.3
        smoothed = [daily_costs[0]]

        for i in range(1, len(daily_costs)):
            smoothed_value = alpha * daily_costs[i] + (1 - alpha) * smoothed[i-1]
            smoothed.append(smoothed_value)

        # Use last smoothed value for forecast
        forecast_daily = smoothed[-1]
        total_forecast = forecast_daily * forecast_days

        # Confidence interval based on smoothing error
        errors = [abs(daily_costs[i] - smoothed[i]) for i in range(len(daily_costs))]
        avg_error = sum(errors) / len(errors)
        confidence_margin = 1.96 * avg_error * (forecast_days ** 0.5)

        confidence_interval = (
            max(0, total_forecast - confidence_margin),
            total_forecast + confidence_margin
        )

        return CostForecast(
            period=f"{forecast_days} days",
            total_forecast=round(total_forecast, 2),
            category_forecasts={},  # Simplified for now
            confidence_interval=(round(confidence_interval[0], 2), round(confidence_interval[1], 2)),
            assumptions=[
                "Exponentially weighted recent trends continue",
                "Recent data more important than older data"
            ],
            risk_factors=[
                "Sudden trend changes",
                "Cyclical patterns not captured"
            ],
            methodology="exponential_smoothing",
            generated_at=datetime.now(UTC)
        )

    async def _seasonal_forecast(
        self,
        historical_data: List[Tuple[datetime, float, Dict[str, float]]],
        forecast_days: int
    ) -> CostForecast:
        """Generate forecast considering seasonal patterns."""
        # For now, fall back to moving average
        # Real seasonal analysis would require more sophisticated time series analysis
        return await self._moving_average_forecast(historical_data, forecast_days)

    async def _hybrid_forecast(
        self,
        historical_data: List[Tuple[datetime, float, Dict[str, float]]],
        forecast_days: int
    ) -> CostForecast:
        """Generate forecast using hybrid approach."""
        # Combine linear trend and moving average
        linear_forecast = await self._linear_trend_forecast(historical_data, forecast_days)
        ma_forecast = await self._moving_average_forecast(historical_data, forecast_days)

        # Weighted average (70% linear, 30% moving average)
        total_forecast = 0.7 * linear_forecast.total_forecast + 0.3 * ma_forecast.total_forecast

        # Wider confidence interval to account for model uncertainty
        lower_bound = min(linear_forecast.confidence_interval[0], ma_forecast.confidence_interval[0])
        upper_bound = max(linear_forecast.confidence_interval[1], ma_forecast.confidence_interval[1])

        return CostForecast(
            period=f"{forecast_days} days",
            total_forecast=round(total_forecast, 2),
            category_forecasts=linear_forecast.category_forecasts,
            confidence_interval=(round(lower_bound, 2), round(upper_bound, 2)),
            assumptions=[
                "Combination of trend and average patterns",
                "Models complement each other"
            ],
            risk_factors=[
                "Model assumptions may not hold",
                "Unforeseen usage changes"
            ],
            methodology="hybrid",
            generated_at=datetime.now(UTC)
        )

    def _no_data_forecast(self, forecast_days: int) -> CostForecast:
        """Return a forecast indicating insufficient data."""
        return CostForecast(
            period=f"{forecast_days} days",
            total_forecast=0.0,
            category_forecasts={},
            confidence_interval=(0.0, 0.0),
            assumptions=["No historical data available"],
            risk_factors=["Cannot predict without baseline"],
            methodology="no_data",
            generated_at=datetime.now(UTC)
        )

    def _map_resource_to_category(self, resource_type: str) -> str:
        """Map resource type to cost category."""
        mapping = {
            "cpu_core": CostCategory.COMPUTE.value,
            "memory_gb": CostCategory.COMPUTE.value,
            "gpu_unit": CostCategory.COMPUTE.value,
            "storage_gb": CostCategory.STORAGE.value,
            "network_bandwidth": CostCategory.NETWORK.value,
            "database_connection": CostCategory.INFRASTRUCTURE.value,
            "api_request": CostCategory.OPERATIONAL.value,
            "execution_minute": CostCategory.OPERATIONAL.value,
            "workflow_execution": CostCategory.OPERATIONAL.value,
            "agent_slot": CostCategory.OPERATIONAL.value,
        }
        return mapping.get(resource_type, CostCategory.OPERATIONAL.value)


class BudgetManagementService:
    """Budget management and alerting service."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.alert_callbacks: List[callable] = []

    async def create_budget(
        self,
        name: str,
        scope: str,
        scope_id: str,
        total_amount: float,
        period_start: datetime,
        period_end: datetime,
        category_allocations: Optional[Dict[str, float]] = None,
        warning_threshold: float = 80.0,
        critical_threshold: float = 95.0
    ) -> str:
        """Create a new budget."""
        budget_id = str(uuid4())

        with self.session_manager.get_session() as session:
            budget = BudgetModel(
                budget_id=budget_id,
                name=name,
                scope=scope,
                scope_id=scope_id,
                total_amount=total_amount,
                period_start=period_start,
                period_end=period_end,
                category_allocations=category_allocations or {},
                warning_threshold=warning_threshold,
                critical_threshold=critical_threshold
            )

            session.add(budget)
            session.commit()

            logger.info(f"Created budget {budget_id}: {name}")
            return budget_id

    async def check_budget_alerts(self, budget_id: str) -> List[BudgetAlert]:
        """Check for budget alerts."""
        with self.session_manager.get_session() as session:
            budget = session.query(BudgetModel).filter(
                BudgetModel.budget_id == budget_id
            ).first()

            if not budget:
                return []

            # Calculate current spend
            current_spend = await self._calculate_current_spend(budget)

            alerts = []
            percentage_used = (current_spend / budget.total_amount) * 100 if budget.total_amount > 0 else 0

            # Check thresholds
            if percentage_used >= budget.critical_threshold:
                alerts.append(BudgetAlert(
                    budget_id=budget_id,
                    alert_type="critical",
                    current_spend=current_spend,
                    budget_amount=budget.total_amount,
                    percentage_used=percentage_used,
                    projected_overspend=await self._calculate_projected_overspend(budget),
                    message=f"Budget {budget.name} is at {percentage_used:.1f}% - Critical threshold exceeded",
                    timestamp=datetime.now(UTC)
                ))
            elif percentage_used >= budget.warning_threshold:
                alerts.append(BudgetAlert(
                    budget_id=budget_id,
                    alert_type="warning",
                    current_spend=current_spend,
                    budget_amount=budget.total_amount,
                    percentage_used=percentage_used,
                    projected_overspend=None,
                    message=f"Budget {budget.name} is at {percentage_used:.1f}% - Warning threshold reached",
                    timestamp=datetime.now(UTC)
                ))

            # Trigger alert callbacks
            for alert in alerts:
                for callback in self.alert_callbacks:
                    try:
                        await callback(alert)
                    except Exception as e:
                        logger.error(f"Budget alert callback failed: {e}")

            return alerts

    async def _calculate_current_spend(self, budget: BudgetModel) -> float:
        """Calculate current spend for a budget period."""
        with self.session_manager.get_session() as session:
            # Get cost allocations for the budget period
            allocations = session.query(CostAllocationModel).join(
                CostAllocationModel.quota
            ).filter(
                CostAllocationModel.quota.has(scope=budget.scope),
                CostAllocationModel.quota.has(scope_id=budget.scope_id),
                CostAllocationModel.period_start >= budget.period_start,
                CostAllocationModel.period_end <= budget.period_end,
                CostAllocationModel.approved == True
            ).all()

            return sum(allocation.amount for allocation in allocations)

    async def _calculate_projected_overspend(self, budget: BudgetModel) -> Optional[float]:
        """Calculate projected overspend for the budget period."""
        current_time = datetime.now(UTC)
        if current_time >= budget.period_end:
            return None

        total_period_days = (budget.period_end - budget.period_start).days
        elapsed_days = (current_time - budget.period_start).days
        remaining_days = total_period_days - elapsed_days

        if remaining_days <= 0:
            return None

        current_spend = await self._calculate_current_spend(budget)
        daily_burn_rate = current_spend / elapsed_days if elapsed_days > 0 else 0

        projected_total = current_spend + (daily_burn_rate * remaining_days)
        overspend = max(0, projected_total - budget.total_amount)

        return overspend if overspend > 0 else None

    def register_alert_callback(self, callback: callable) -> None:
        """Register a callback for budget alerts."""
        self.alert_callbacks.append(callback)