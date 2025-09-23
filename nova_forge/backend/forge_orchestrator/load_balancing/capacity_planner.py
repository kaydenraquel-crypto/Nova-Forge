"""
Capacity planning system for Nova Forge load balancer.

Provides intelligent capacity planning, resource forecasting, and auto-scaling
recommendations based on historical data and predictive analytics.
"""

from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import statistics
import math
from collections import defaultdict, deque

from .load_balancer import AgentLoadMetrics, LoadBalancingDecision

logger = logging.getLogger(__name__)


class ScalingDirection(Enum):
    """Direction for scaling operations."""
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    MAINTAIN = "maintain"


class ForecastMethod(Enum):
    """Methods for capacity forecasting."""
    LINEAR_REGRESSION = "linear_regression"
    EXPONENTIAL_SMOOTHING = "exponential_smoothing"
    SEASONAL_DECOMPOSITION = "seasonal_decomposition"
    MOVING_AVERAGE = "moving_average"


@dataclass
class ResourceForecast:
    """Resource usage forecast."""
    timestamp: datetime
    predicted_load: float
    confidence_interval: Tuple[float, float]
    method_used: ForecastMethod
    forecast_horizon: timedelta


@dataclass
class CapacityRecommendation:
    """Capacity scaling recommendation."""
    scaling_direction: ScalingDirection
    recommended_agents: int
    current_agents: int
    urgency: str  # LOW, MEDIUM, HIGH, CRITICAL
    reasoning: str
    estimated_cost_impact: Optional[float] = None
    implementation_timeline: Optional[timedelta] = None
    risk_assessment: Optional[str] = None


@dataclass
class CapacityPlan:
    """Comprehensive capacity planning result."""
    timestamp: datetime
    current_capacity: Dict[str, Any]
    forecasts: List[ResourceForecast]
    recommendations: List[CapacityRecommendation]
    bottlenecks: List[str]
    optimization_opportunities: List[str]
    cost_analysis: Optional[Dict[str, float]] = None


@dataclass
class UsagePattern:
    """Usage pattern analysis."""
    pattern_type: str  # daily, weekly, seasonal, burst, steady
    peak_hours: List[int]
    average_load: float
    peak_load: float
    variance: float
    seasonality_factor: float


class CapacityPlanner:
    """
    Intelligent capacity planning system for Nova Forge.

    Analyzes historical usage patterns, predicts future resource needs,
    and provides actionable scaling recommendations.
    """

    def __init__(self, history_retention_days: int = 30):
        self.history_retention_days = history_retention_days
        self.load_history: deque = deque(maxlen=history_retention_days * 24 * 60)  # 1-minute resolution
        self.agent_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=history_retention_days * 24 * 6)  # 10-minute resolution
        )
        self.decision_history: deque = deque(maxlen=10000)
        self.scaling_events: List[Dict[str, Any]] = []
        self.usage_patterns: Optional[UsagePattern] = None
        self.last_analysis: Optional[datetime] = None

    async def record_system_load(self, total_load: float, active_agents: int, timestamp: Optional[datetime] = None) -> None:
        """Record system-wide load metrics."""
        record_time = timestamp or datetime.now()

        load_record = {
            'timestamp': record_time,
            'total_load': total_load,
            'active_agents': active_agents,
            'average_load_per_agent': total_load / max(active_agents, 1),
            'utilization': total_load / max(active_agents, 1)
        }

        self.load_history.append(load_record)

        # Clean old records
        cutoff_time = record_time - timedelta(days=self.history_retention_days)
        while self.load_history and self.load_history[0]['timestamp'] < cutoff_time:
            self.load_history.popleft()

    async def record_agent_metrics(self, agent_id: str, metrics: AgentLoadMetrics) -> None:
        """Record individual agent metrics."""
        agent_record = {
            'timestamp': metrics.last_heartbeat,
            'load': metrics.current_load,
            'connections': metrics.active_connections,
            'response_time': metrics.average_response_time,
            'cpu_usage': metrics.cpu_usage,
            'memory_usage': metrics.memory_usage,
            'health_score': metrics.health_score
        }

        self.agent_history[agent_id].append(agent_record)

    async def record_scaling_event(self, event_type: str, agents_before: int, agents_after: int, reason: str) -> None:
        """Record a scaling event for analysis."""
        event = {
            'timestamp': datetime.now(),
            'event_type': event_type,
            'agents_before': agents_before,
            'agents_after': agents_after,
            'reason': reason,
            'scaling_factor': agents_after / max(agents_before, 1)
        }

        self.scaling_events.append(event)

        # Keep only recent events
        cutoff_time = datetime.now() - timedelta(days=self.history_retention_days)
        self.scaling_events = [
            event for event in self.scaling_events
            if event['timestamp'] >= cutoff_time
        ]

    async def analyze_capacity_needs(self, forecast_horizon_hours: int = 24) -> CapacityPlan:
        """
        Perform comprehensive capacity analysis and planning.

        Args:
            forecast_horizon_hours: How far ahead to forecast

        Returns:
            Complete capacity plan with recommendations
        """
        try:
            current_time = datetime.now()

            # Analyze current capacity
            current_capacity = await self._analyze_current_capacity()

            # Detect usage patterns
            await self._analyze_usage_patterns()

            # Generate forecasts
            forecasts = await self._generate_forecasts(forecast_horizon_hours)

            # Identify bottlenecks
            bottlenecks = await self._identify_bottlenecks()

            # Generate recommendations
            recommendations = await self._generate_recommendations(forecasts, current_capacity)

            # Find optimization opportunities
            optimizations = await self._find_optimization_opportunities()

            # Calculate cost analysis
            cost_analysis = await self._calculate_cost_analysis(recommendations)

            self.last_analysis = current_time

            return CapacityPlan(
                timestamp=current_time,
                current_capacity=current_capacity,
                forecasts=forecasts,
                recommendations=recommendations,
                bottlenecks=bottlenecks,
                optimization_opportunities=optimizations,
                cost_analysis=cost_analysis
            )

        except Exception as e:
            logger.error(f"Error in capacity analysis: {e}")
            raise

    async def get_immediate_scaling_recommendation(self) -> Optional[CapacityRecommendation]:
        """Get immediate scaling recommendation based on current conditions."""
        if not self.load_history:
            return None

        # Analyze recent load (last 10 minutes)
        recent_cutoff = datetime.now() - timedelta(minutes=10)
        recent_loads = [
            record for record in self.load_history
            if record['timestamp'] >= recent_cutoff
        ]

        if not recent_loads:
            return None

        # Calculate current metrics
        current_avg_load = statistics.mean(record['utilization'] for record in recent_loads)
        current_agents = recent_loads[-1]['active_agents']

        # Scaling thresholds
        scale_up_threshold = 0.8
        scale_down_threshold = 0.3
        critical_threshold = 0.95

        if current_avg_load >= critical_threshold:
            return CapacityRecommendation(
                scaling_direction=ScalingDirection.SCALE_UP,
                recommended_agents=max(current_agents + 2, int(current_agents * 1.5)),
                current_agents=current_agents,
                urgency="CRITICAL",
                reasoning=f"System overloaded: {current_avg_load:.1%} utilization",
                implementation_timeline=timedelta(minutes=5)
            )
        elif current_avg_load >= scale_up_threshold:
            return CapacityRecommendation(
                scaling_direction=ScalingDirection.SCALE_UP,
                recommended_agents=current_agents + 1,
                current_agents=current_agents,
                urgency="HIGH" if current_avg_load > 0.9 else "MEDIUM",
                reasoning=f"High utilization: {current_avg_load:.1%}",
                implementation_timeline=timedelta(minutes=10)
            )
        elif current_avg_load <= scale_down_threshold and current_agents > 1:
            # Check if consistently low for a while
            extended_cutoff = datetime.now() - timedelta(minutes=30)
            extended_loads = [
                record for record in self.load_history
                if record['timestamp'] >= extended_cutoff
            ]

            if extended_loads:
                extended_avg = statistics.mean(record['utilization'] for record in extended_loads)
                if extended_avg <= scale_down_threshold:
                    return CapacityRecommendation(
                        scaling_direction=ScalingDirection.SCALE_DOWN,
                        recommended_agents=current_agents - 1,
                        current_agents=current_agents,
                        urgency="LOW",
                        reasoning=f"Sustained low utilization: {extended_avg:.1%}",
                        implementation_timeline=timedelta(minutes=15)
                    )

        return CapacityRecommendation(
            scaling_direction=ScalingDirection.MAINTAIN,
            recommended_agents=current_agents,
            current_agents=current_agents,
            urgency="LOW",
            reasoning=f"Optimal utilization: {current_avg_load:.1%}"
        )

    async def predict_peak_capacity_needs(self, days_ahead: int = 7) -> Dict[str, Any]:
        """Predict peak capacity needs for the next N days."""
        if not self.usage_patterns:
            await self._analyze_usage_patterns()

        predictions = {}

        for day in range(1, days_ahead + 1):
            target_date = datetime.now() + timedelta(days=day)

            # Get historical data for same day of week
            day_of_week = target_date.weekday()
            historical_peaks = []

            for record in self.load_history:
                if record['timestamp'].weekday() == day_of_week:
                    historical_peaks.append(record['utilization'])

            if historical_peaks:
                # Predict based on historical patterns
                predicted_peak = max(historical_peaks) * (1 + self.usage_patterns.seasonality_factor)
                predicted_avg = statistics.mean(historical_peaks) * (1 + self.usage_patterns.seasonality_factor)

                # Calculate required agents
                current_agents = self.load_history[-1]['active_agents'] if self.load_history else 1
                required_agents_peak = math.ceil(predicted_peak * current_agents / 0.8)  # 80% target utilization
                required_agents_avg = math.ceil(predicted_avg * current_agents / 0.6)  # 60% target utilization

                predictions[target_date.strftime('%Y-%m-%d')] = {
                    'predicted_peak_utilization': predicted_peak,
                    'predicted_avg_utilization': predicted_avg,
                    'required_agents_for_peak': required_agents_peak,
                    'required_agents_for_avg': required_agents_avg,
                    'confidence': len(historical_peaks) / 10.0  # More data = higher confidence
                }

        return predictions

    async def _analyze_current_capacity(self) -> Dict[str, Any]:
        """Analyze current system capacity."""
        if not self.load_history:
            return {'error': 'No load history available'}

        recent_record = self.load_history[-1]
        recent_window = datetime.now() - timedelta(hours=1)

        recent_loads = [
            record for record in self.load_history
            if record['timestamp'] >= recent_window
        ]

        if not recent_loads:
            return {'error': 'No recent load data'}

        current_utilization = statistics.mean(record['utilization'] for record in recent_loads)
        peak_utilization = max(record['utilization'] for record in recent_loads)

        return {
            'active_agents': recent_record['active_agents'],
            'current_utilization': current_utilization,
            'peak_utilization_1h': peak_utilization,
            'available_capacity': max(0, 1.0 - current_utilization),
            'capacity_status': self._categorize_capacity_status(current_utilization),
            'agent_efficiency': sum(
                len([r for r in self.agent_history[agent_id] if r['health_score'] > 0.7])
                for agent_id in self.agent_history
            ) / max(len(self.agent_history), 1)
        }

    def _categorize_capacity_status(self, utilization: float) -> str:
        """Categorize capacity status based on utilization."""
        if utilization >= 0.9:
            return "critical"
        elif utilization >= 0.8:
            return "high"
        elif utilization >= 0.6:
            return "optimal"
        elif utilization >= 0.3:
            return "low"
        else:
            return "idle"

    async def _analyze_usage_patterns(self) -> None:
        """Analyze usage patterns from historical data."""
        if not self.load_history or len(self.load_history) < 24:
            return

        # Group by hour to find peak hours
        hourly_loads = defaultdict(list)
        daily_loads = []

        for record in self.load_history:
            hour = record['timestamp'].hour
            hourly_loads[hour].append(record['utilization'])
            daily_loads.append(record['utilization'])

        # Calculate hourly averages
        hourly_averages = {
            hour: statistics.mean(loads)
            for hour, loads in hourly_loads.items()
            if loads
        }

        # Find peak hours
        peak_hours = sorted(
            hourly_averages.keys(),
            key=lambda h: hourly_averages[h],
            reverse=True
        )[:4]  # Top 4 peak hours

        # Calculate pattern metrics
        if daily_loads:
            avg_load = statistics.mean(daily_loads)
            peak_load = max(daily_loads)
            variance = statistics.variance(daily_loads) if len(daily_loads) > 1 else 0

            # Simple seasonality detection
            seasonality_factor = 0.0
            if len(self.load_history) >= 168:  # At least a week of data
                weekly_pattern = []
                for day in range(7):
                    day_loads = [
                        record['utilization'] for record in self.load_history
                        if record['timestamp'].weekday() == day
                    ]
                    if day_loads:
                        weekly_pattern.append(statistics.mean(day_loads))

                if len(weekly_pattern) == 7:
                    seasonality_factor = (max(weekly_pattern) - min(weekly_pattern)) / avg_load

            self.usage_patterns = UsagePattern(
                pattern_type=self._classify_pattern_type(variance, seasonality_factor),
                peak_hours=peak_hours,
                average_load=avg_load,
                peak_load=peak_load,
                variance=variance,
                seasonality_factor=seasonality_factor
            )

    def _classify_pattern_type(self, variance: float, seasonality: float) -> str:
        """Classify the usage pattern type."""
        if variance < 0.1:
            return "steady"
        elif seasonality > 0.3:
            return "seasonal"
        elif variance > 0.5:
            return "burst"
        else:
            return "daily"

    async def _generate_forecasts(self, horizon_hours: int) -> List[ResourceForecast]:
        """Generate capacity forecasts using multiple methods."""
        forecasts = []

        if not self.load_history or len(self.load_history) < 10:
            return forecasts

        # Get recent data for forecasting
        recent_data = list(self.load_history)[-min(len(self.load_history), 1000):]
        utilizations = [record['utilization'] for record in recent_data]

        # Generate forecasts at different time intervals
        forecast_points = [1, 6, 12, 24] if horizon_hours >= 24 else [1, 6, 12]
        forecast_points = [h for h in forecast_points if h <= horizon_hours]

        for hours_ahead in forecast_points:
            target_time = datetime.now() + timedelta(hours=hours_ahead)

            # Simple moving average forecast
            window_size = min(24, len(utilizations))
            if window_size > 0:
                recent_avg = statistics.mean(utilizations[-window_size:])

                # Apply seasonal adjustment if available
                seasonal_factor = 1.0
                if self.usage_patterns:
                    target_hour = target_time.hour
                    if target_hour in self.usage_patterns.peak_hours:
                        seasonal_factor = 1.2
                    elif target_hour < 6 or target_hour > 22:  # Night hours
                        seasonal_factor = 0.8

                predicted_load = recent_avg * seasonal_factor

                # Calculate confidence interval (simple approach)
                if len(utilizations) > 1:
                    variance = statistics.variance(utilizations[-window_size:])
                    std_dev = math.sqrt(variance)
                    confidence_interval = (
                        max(0, predicted_load - std_dev),
                        min(1, predicted_load + std_dev)
                    )
                else:
                    confidence_interval = (predicted_load * 0.8, predicted_load * 1.2)

                forecasts.append(ResourceForecast(
                    timestamp=target_time,
                    predicted_load=predicted_load,
                    confidence_interval=confidence_interval,
                    method_used=ForecastMethod.MOVING_AVERAGE,
                    forecast_horizon=timedelta(hours=hours_ahead)
                ))

        return forecasts

    async def _identify_bottlenecks(self) -> List[str]:
        """Identify current and potential system bottlenecks."""
        bottlenecks = []

        # Analyze agent performance
        for agent_id, history in self.agent_history.items():
            if not history:
                continue

            recent_records = list(history)[-10:]  # Last 10 records

            # Check for consistent poor performance
            avg_health = statistics.mean(record['health_score'] for record in recent_records)
            avg_response_time = statistics.mean(record['response_time'] for record in recent_records)

            if avg_health < 0.5:
                bottlenecks.append(f"Agent {agent_id}: Low health score ({avg_health:.2f})")

            if avg_response_time > 5000:  # 5 seconds
                bottlenecks.append(f"Agent {agent_id}: High response time ({avg_response_time:.0f}ms)")

        # Check for system-wide issues
        if self.load_history:
            recent_loads = list(self.load_history)[-60:]  # Last hour
            avg_utilization = statistics.mean(record['utilization'] for record in recent_loads)

            if avg_utilization > 0.9:
                bottlenecks.append("System: High overall utilization")

            # Check for uneven load distribution
            if len(self.agent_history) > 1:
                current_loads = []
                for agent_id, history in self.agent_history.items():
                    if history:
                        current_loads.append(history[-1]['load'])

                if current_loads:
                    load_variance = statistics.variance(current_loads)
                    if load_variance > 0.3:
                        bottlenecks.append("System: Uneven load distribution across agents")

        return bottlenecks

    async def _generate_recommendations(self, forecasts: List[ResourceForecast], current_capacity: Dict[str, Any]) -> List[CapacityRecommendation]:
        """Generate capacity scaling recommendations."""
        recommendations = []

        if not forecasts or 'active_agents' not in current_capacity:
            return recommendations

        current_agents = current_capacity['active_agents']

        # Check each forecast
        for forecast in forecasts:
            if forecast.predicted_load > 0.8:  # High load predicted
                required_agents = math.ceil(forecast.predicted_load * current_agents / 0.7)  # Target 70% utilization

                if required_agents > current_agents:
                    urgency = "HIGH" if forecast.predicted_load > 0.9 else "MEDIUM"
                    recommendations.append(CapacityRecommendation(
                        scaling_direction=ScalingDirection.SCALE_UP,
                        recommended_agents=required_agents,
                        current_agents=current_agents,
                        urgency=urgency,
                        reasoning=f"Predicted load {forecast.predicted_load:.1%} in {forecast.forecast_horizon}",
                        implementation_timeline=forecast.forecast_horizon * 0.8  # Implement before peak
                    ))

            elif forecast.predicted_load < 0.3 and current_agents > 1:  # Low load predicted
                required_agents = max(1, math.ceil(forecast.predicted_load * current_agents / 0.5))

                if required_agents < current_agents:
                    recommendations.append(CapacityRecommendation(
                        scaling_direction=ScalingDirection.SCALE_DOWN,
                        recommended_agents=required_agents,
                        current_agents=current_agents,
                        urgency="LOW",
                        reasoning=f"Predicted low load {forecast.predicted_load:.1%} in {forecast.forecast_horizon}",
                        implementation_timeline=forecast.forecast_horizon * 0.5
                    ))

        return recommendations

    async def _find_optimization_opportunities(self) -> List[str]:
        """Identify optimization opportunities."""
        opportunities = []

        # Check for idle agents
        idle_agents = []
        for agent_id, history in self.agent_history.items():
            if history:
                recent_load = statistics.mean(record['load'] for record in list(history)[-5:])
                if recent_load < 0.1:
                    idle_agents.append(agent_id)

        if idle_agents:
            opportunities.append(f"Consider shutting down idle agents: {', '.join(idle_agents[:3])}")

        # Check for scheduling optimization
        if self.usage_patterns and self.usage_patterns.pattern_type == "seasonal":
            opportunities.append("Implement predictive scaling based on seasonal patterns")

        # Check for load balancing optimization
        if len(self.agent_history) > 1:
            health_scores = []
            for agent_id, history in self.agent_history.items():
                if history:
                    health_scores.append(history[-1]['health_score'])

            if health_scores:
                health_variance = statistics.variance(health_scores)
                if health_variance > 0.2:
                    opportunities.append("Optimize load balancing to improve agent health distribution")

        return opportunities

    async def _calculate_cost_analysis(self, recommendations: List[CapacityRecommendation]) -> Dict[str, float]:
        """Calculate cost analysis for capacity recommendations."""
        # Simplified cost calculation
        cost_per_agent_hour = 0.50  # Example cost

        total_cost_current = 0.0
        total_cost_recommended = 0.0

        for recommendation in recommendations:
            hours_affected = 24  # Assume 24-hour period
            current_cost = recommendation.current_agents * cost_per_agent_hour * hours_affected
            recommended_cost = recommendation.recommended_agents * cost_per_agent_hour * hours_affected

            total_cost_current += current_cost
            total_cost_recommended += recommended_cost

        return {
            'current_daily_cost': total_cost_current,
            'recommended_daily_cost': total_cost_recommended,
            'cost_difference': total_cost_recommended - total_cost_current,
            'cost_per_agent_hour': cost_per_agent_hour
        }