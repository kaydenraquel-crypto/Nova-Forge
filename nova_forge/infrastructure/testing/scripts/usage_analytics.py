#!/usr/bin/env python3
"""
Nova Forge Test Environment Usage Analytics

Advanced analytics for test environment usage patterns, optimization opportunities,
and resource forecasting.
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import redis
import yaml
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TestEnvironmentAnalytics:
    """Provides advanced analytics for test environment usage and optimization."""

    def __init__(self, config_path: str = "config/analytics.yaml"):
        """Initialize analytics engine with configuration."""
        self.config = self._load_config(config_path)
        self.redis_client = self._init_redis_client()
        self.scaler = StandardScaler()

    def _load_config(self, config_path: str) -> Dict:
        """Load analytics configuration."""
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {config_path} not found, using defaults")
            return self._default_config()

    def _default_config(self) -> Dict:
        """Return default configuration."""
        return {
            "analytics": {
                "retention_days": 30,
                "min_data_points": 10,
                "forecast_horizon_days": 7,
                "clustering_enabled": True,
                "anomaly_detection": True
            },
            "optimization": {
                "resource_efficiency_threshold": 0.7,
                "cost_optimization_enabled": True,
                "auto_scaling_recommendations": True
            },
            "reporting": {
                "daily_report": True,
                "weekly_summary": True,
                "trend_analysis": True
            }
        }

    def _init_redis_client(self):
        """Initialize Redis client for data access."""
        redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
        return redis.from_url(redis_url)

    async def analyze_usage_patterns(self) -> Dict:
        """Analyze usage patterns across all test environments."""
        logger.info("Starting usage pattern analysis")

        # Collect historical data
        usage_data = await self._collect_usage_data()

        if len(usage_data) < self.config["analytics"]["min_data_points"]:
            logger.warning("Insufficient data for pattern analysis")
            return {"status": "insufficient_data", "data_points": len(usage_data)}

        # Convert to DataFrame for analysis
        df = pd.DataFrame(usage_data)

        # Perform various analyses
        analyses = {
            "temporal_patterns": await self._analyze_temporal_patterns(df),
            "resource_patterns": await self._analyze_resource_patterns(df),
            "test_type_patterns": await self._analyze_test_type_patterns(df),
            "efficiency_analysis": await self._analyze_efficiency(df),
            "cost_analysis": await self._analyze_costs(df)
        }

        # Generate recommendations
        recommendations = await self._generate_usage_recommendations(analyses)

        return {
            "status": "success",
            "data_points": len(usage_data),
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "analyses": analyses,
            "recommendations": recommendations
        }

    async def _collect_usage_data(self) -> List[Dict]:
        """Collect historical usage data from Redis."""
        usage_data = []

        # Get all environment keys
        env_keys = self.redis_client.keys("test_env:*")

        for env_key in env_keys:
            env_id = env_key.decode().split(":")[-1]

            # Get environment metadata
            env_data = self.redis_client.hget("test_environments", env_id)
            if not env_data:
                continue

            try:
                env_metadata = json.loads(env_data)

                # Get resource usage history
                resource_history = self.redis_client.lrange(f"resources:{env_id}", 0, -1)

                # Get health history
                health_history = self.redis_client.lrange(f"health:{env_id}", 0, -1)

                # Combine data
                for i, resource_entry in enumerate(resource_history):
                    resource_data = json.loads(resource_entry)

                    usage_record = {
                        "environment_id": env_id,
                        "test_id": env_metadata.get("test_id"),
                        "template": env_metadata.get("template", "standard"),
                        "created_at": env_metadata.get("created_at"),
                        "timestamp": resource_data.get("timestamp"),
                        "cpu_usage": resource_data.get("cpu_usage", 0),
                        "memory_usage": resource_data.get("memory_usage", 0),
                        "duration": self._calculate_duration(
                            env_metadata.get("created_at"),
                            resource_data.get("timestamp")
                        )
                    }

                    # Add health data if available
                    if i < len(health_history):
                        health_data = json.loads(health_history[i])
                        usage_record["health_score"] = health_data.get("score", 0)

                    usage_data.append(usage_record)

            except Exception as e:
                logger.warning(f"Failed to process environment {env_id}: {e}")
                continue

        return usage_data

    def _calculate_duration(self, start_time: str, end_time: str) -> float:
        """Calculate duration in minutes between two timestamps."""
        try:
            start = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            end = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            return (end - start).total_seconds() / 60
        except:
            return 0

    async def _analyze_temporal_patterns(self, df: pd.DataFrame) -> Dict:
        """Analyze temporal usage patterns."""
        # Convert timestamp to datetime
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['hour'] = df['timestamp'].dt.hour
        df['day_of_week'] = df['timestamp'].dt.dayofweek
        df['day_of_month'] = df['timestamp'].dt.day

        patterns = {
            "hourly_usage": df.groupby('hour').agg({
                'cpu_usage': ['mean', 'std'],
                'memory_usage': ['mean', 'std'],
                'environment_id': 'count'
            }).to_dict(),

            "daily_usage": df.groupby('day_of_week').agg({
                'cpu_usage': ['mean', 'std'],
                'memory_usage': ['mean', 'std'],
                'environment_id': 'count'
            }).to_dict(),

            "peak_hours": self._identify_peak_hours(df),
            "usage_trends": self._calculate_usage_trends(df)
        }

        return patterns

    def _identify_peak_hours(self, df: pd.DataFrame) -> Dict:
        """Identify peak usage hours."""
        hourly_usage = df.groupby('hour')['environment_id'].count()

        peak_hour = hourly_usage.idxmax()
        peak_count = hourly_usage.max()
        off_peak_hours = hourly_usage[hourly_usage < hourly_usage.mean() * 0.5].index.tolist()

        return {
            "peak_hour": int(peak_hour),
            "peak_environment_count": int(peak_count),
            "off_peak_hours": [int(h) for h in off_peak_hours],
            "average_environments_per_hour": float(hourly_usage.mean())
        }

    def _calculate_usage_trends(self, df: pd.DataFrame) -> Dict:
        """Calculate usage trends over time."""
        # Daily aggregation
        daily_stats = df.groupby(df['timestamp'].dt.date).agg({
            'environment_id': 'nunique',
            'cpu_usage': 'mean',
            'memory_usage': 'mean',
            'duration': 'mean'
        })

        # Calculate trends using linear regression
        trends = {}
        for column in ['environment_id', 'cpu_usage', 'memory_usage', 'duration']:
            if len(daily_stats) > 3:
                X = np.arange(len(daily_stats)).reshape(-1, 1)
                y = daily_stats[column].values

                model = LinearRegression()
                model.fit(X, y)

                trends[column] = {
                    "slope": float(model.coef_[0]),
                    "trend": "increasing" if model.coef_[0] > 0 else "decreasing",
                    "r_squared": float(model.score(X, y))
                }

        return trends

    async def _analyze_resource_patterns(self, df: pd.DataFrame) -> Dict:
        """Analyze resource usage patterns."""
        patterns = {
            "cpu_statistics": {
                "mean": float(df['cpu_usage'].mean()),
                "std": float(df['cpu_usage'].std()),
                "median": float(df['cpu_usage'].median()),
                "percentile_95": float(df['cpu_usage'].quantile(0.95)),
                "max": float(df['cpu_usage'].max())
            },
            "memory_statistics": {
                "mean": float(df['memory_usage'].mean()),
                "std": float(df['memory_usage'].std()),
                "median": float(df['memory_usage'].median()),
                "percentile_95": float(df['memory_usage'].quantile(0.95)),
                "max": float(df['memory_usage'].max())
            },
            "resource_correlation": float(df['cpu_usage'].corr(df['memory_usage'])),
            "efficiency_clusters": await self._identify_efficiency_clusters(df)
        }

        return patterns

    async def _identify_efficiency_clusters(self, df: pd.DataFrame) -> Dict:
        """Identify efficiency clusters using machine learning."""
        if not self.config["analytics"]["clustering_enabled"]:
            return {}

        try:
            # Prepare features for clustering
            features = df[['cpu_usage', 'memory_usage', 'duration']].dropna()

            if len(features) < 5:
                return {"status": "insufficient_data"}

            # Normalize features
            features_scaled = self.scaler.fit_transform(features)

            # Perform K-means clustering
            n_clusters = min(4, len(features) // 2)
            kmeans = KMeans(n_clusters=n_clusters, random_state=42)
            clusters = kmeans.fit_predict(features_scaled)

            # Analyze clusters
            cluster_analysis = {}
            for i in range(n_clusters):
                cluster_data = features[clusters == i]
                cluster_analysis[f"cluster_{i}"] = {
                    "size": int(len(cluster_data)),
                    "avg_cpu": float(cluster_data['cpu_usage'].mean()),
                    "avg_memory": float(cluster_data['memory_usage'].mean()),
                    "avg_duration": float(cluster_data['duration'].mean()),
                    "efficiency_score": self._calculate_efficiency_score(cluster_data)
                }

            return {
                "status": "success",
                "n_clusters": n_clusters,
                "clusters": cluster_analysis
            }

        except Exception as e:
            logger.error(f"Failed to perform clustering analysis: {e}")
            return {"status": "error", "error": str(e)}

    def _calculate_efficiency_score(self, cluster_data: pd.DataFrame) -> float:
        """Calculate efficiency score for a cluster."""
        # Simple efficiency metric: inverse of resource waste
        # Lower CPU/memory usage with shorter duration = higher efficiency
        avg_cpu = cluster_data['cpu_usage'].mean()
        avg_memory = cluster_data['memory_usage'].mean()
        avg_duration = cluster_data['duration'].mean()

        # Normalize to 0-1 scale (higher is better)
        cpu_efficiency = max(0, 1 - (avg_cpu / 100))
        memory_efficiency = max(0, 1 - (avg_memory / 100))
        duration_efficiency = max(0, 1 - min(avg_duration / 60, 1))  # Cap at 60 minutes

        return float((cpu_efficiency + memory_efficiency + duration_efficiency) / 3)

    async def _analyze_test_type_patterns(self, df: pd.DataFrame) -> Dict:
        """Analyze patterns by test type/template."""
        template_analysis = df.groupby('template').agg({
            'cpu_usage': ['mean', 'std', 'max'],
            'memory_usage': ['mean', 'std', 'max'],
            'duration': ['mean', 'std', 'max'],
            'health_score': ['mean', 'std'],
            'environment_id': 'count'
        })

        patterns = {}
        for template in template_analysis.index:
            patterns[template] = {
                "usage_count": int(template_analysis.loc[template, ('environment_id', 'count')]),
                "avg_cpu": float(template_analysis.loc[template, ('cpu_usage', 'mean')]),
                "avg_memory": float(template_analysis.loc[template, ('memory_usage', 'mean')]),
                "avg_duration": float(template_analysis.loc[template, ('duration', 'mean')]),
                "avg_health": float(template_analysis.loc[template, ('health_score', 'mean')]),
                "resource_variability": {
                    "cpu_std": float(template_analysis.loc[template, ('cpu_usage', 'std')]),
                    "memory_std": float(template_analysis.loc[template, ('memory_usage', 'std')])
                }
            }

        return patterns

    async def _analyze_efficiency(self, df: pd.DataFrame) -> Dict:
        """Analyze overall efficiency metrics."""
        # Calculate efficiency metrics
        df['cpu_efficiency'] = 100 - df['cpu_usage']  # Higher unused capacity = lower efficiency
        df['memory_efficiency'] = 100 - df['memory_usage']
        df['overall_efficiency'] = (df['cpu_efficiency'] + df['memory_efficiency']) / 2

        efficiency_analysis = {
            "overall_efficiency": {
                "mean": float(df['overall_efficiency'].mean()),
                "std": float(df['overall_efficiency'].std()),
                "median": float(df['overall_efficiency'].median())
            },
            "resource_waste": {
                "avg_unused_cpu": float(df['cpu_efficiency'].mean()),
                "avg_unused_memory": float(df['memory_efficiency'].mean())
            },
            "optimization_potential": self._calculate_optimization_potential(df),
            "efficiency_distribution": self._analyze_efficiency_distribution(df)
        }

        return efficiency_analysis

    def _calculate_optimization_potential(self, df: pd.DataFrame) -> Dict:
        """Calculate potential optimization savings."""
        # Identify over-provisioned environments
        low_cpu_threshold = 30  # Less than 30% CPU usage
        low_memory_threshold = 30  # Less than 30% memory usage

        over_provisioned = df[
            (df['cpu_usage'] < low_cpu_threshold) &
            (df['memory_usage'] < low_memory_threshold)
        ]

        optimization_potential = {
            "over_provisioned_percentage": float(len(over_provisioned) / len(df) * 100),
            "potential_cpu_savings": float(
                (low_cpu_threshold - over_provisioned['cpu_usage'].mean())
                if len(over_provisioned) > 0 else 0
            ),
            "potential_memory_savings": float(
                (low_memory_threshold - over_provisioned['memory_usage'].mean())
                if len(over_provisioned) > 0 else 0
            )
        }

        return optimization_potential

    def _analyze_efficiency_distribution(self, df: pd.DataFrame) -> Dict:
        """Analyze distribution of efficiency scores."""
        efficiency_ranges = {
            "high_efficiency": len(df[df['overall_efficiency'] >= 70]),
            "medium_efficiency": len(df[(df['overall_efficiency'] >= 40) & (df['overall_efficiency'] < 70)]),
            "low_efficiency": len(df[df['overall_efficiency'] < 40])
        }

        total = len(df)
        distribution = {
            k: {"count": v, "percentage": float(v / total * 100)}
            for k, v in efficiency_ranges.items()
        }

        return distribution

    async def _analyze_costs(self, df: pd.DataFrame) -> Dict:
        """Analyze cost patterns and optimization opportunities."""
        # Simple cost model based on resource usage and duration
        # In a real implementation, this would use actual cloud pricing

        # Assumed pricing (per hour)
        cpu_cost_per_core_hour = 0.05  # $0.05 per core hour
        memory_cost_per_gb_hour = 0.01  # $0.01 per GB hour

        df['estimated_cpu_cost'] = (df['cpu_usage'] / 100) * (df['duration'] / 60) * cpu_cost_per_core_hour
        df['estimated_memory_cost'] = (df['memory_usage'] / 1024) * (df['duration'] / 60) * memory_cost_per_gb_hour
        df['total_estimated_cost'] = df['estimated_cpu_cost'] + df['estimated_memory_cost']

        cost_analysis = {
            "total_estimated_cost": float(df['total_estimated_cost'].sum()),
            "average_cost_per_environment": float(df['total_estimated_cost'].mean()),
            "cost_breakdown": {
                "cpu_costs": float(df['estimated_cpu_cost'].sum()),
                "memory_costs": float(df['estimated_memory_cost'].sum())
            },
            "cost_by_template": df.groupby('template')['total_estimated_cost'].agg(['sum', 'mean']).to_dict(),
            "optimization_savings": self._calculate_cost_optimization_savings(df)
        }

        return cost_analysis

    def _calculate_cost_optimization_savings(self, df: pd.DataFrame) -> Dict:
        """Calculate potential cost savings from optimization."""
        # Identify waste based on low resource utilization
        wasteful_environments = df[
            (df['cpu_usage'] < 25) | (df['memory_usage'] < 25)
        ]

        if len(wasteful_environments) == 0:
            return {"potential_savings": 0, "percentage": 0}

        # Calculate potential savings if these environments were rightsized
        potential_savings = wasteful_environments['total_estimated_cost'].sum() * 0.3  # Assume 30% savings

        return {
            "potential_savings": float(potential_savings),
            "percentage": float(potential_savings / df['total_estimated_cost'].sum() * 100),
            "wasteful_environment_count": len(wasteful_environments)
        }

    async def _generate_usage_recommendations(self, analyses: Dict) -> List[Dict]:
        """Generate actionable recommendations based on analysis."""
        recommendations = []

        # Temporal recommendations
        if "temporal_patterns" in analyses:
            peak_hours = analyses["temporal_patterns"].get("peak_hours", {})
            if peak_hours.get("off_peak_hours"):
                recommendations.append({
                    "type": "scheduling",
                    "priority": "medium",
                    "title": "Optimize test scheduling",
                    "description": f"Consider scheduling non-critical tests during off-peak hours: {peak_hours['off_peak_hours']}",
                    "impact": "resource_optimization",
                    "estimated_savings": "15-25%"
                })

        # Resource recommendations
        if "resource_patterns" in analyses:
            efficiency_clusters = analyses["resource_patterns"].get("efficiency_clusters", {})
            if efficiency_clusters.get("status") == "success":
                for cluster_id, cluster_data in efficiency_clusters.get("clusters", {}).items():
                    if cluster_data["efficiency_score"] < 0.5:
                        recommendations.append({
                            "type": "resource_optimization",
                            "priority": "high",
                            "title": f"Optimize {cluster_id} resource allocation",
                            "description": f"Cluster with {cluster_data['size']} environments has low efficiency score ({cluster_data['efficiency_score']:.2f})",
                            "impact": "cost_reduction",
                            "estimated_savings": "20-35%"
                        })

        # Cost recommendations
        if "cost_analysis" in analyses:
            cost_optimization = analyses["cost_analysis"].get("optimization_savings", {})
            if cost_optimization.get("percentage", 0) > 10:
                recommendations.append({
                    "type": "cost_optimization",
                    "priority": "high",
                    "title": "Rightsize over-provisioned environments",
                    "description": f"Potential savings of {cost_optimization['percentage']:.1f}% by optimizing {cost_optimization['wasteful_environment_count']} environments",
                    "impact": "cost_reduction",
                    "estimated_savings": f"{cost_optimization['percentage']:.1f}%"
                })

        # Template recommendations
        if "test_type_patterns" in analyses:
            for template, data in analyses["test_type_patterns"].items():
                if data["avg_cpu"] < 30 and data["avg_memory"] < 30:
                    recommendations.append({
                        "type": "template_optimization",
                        "priority": "medium",
                        "title": f"Optimize {template} template",
                        "description": f"Template shows low resource utilization (CPU: {data['avg_cpu']:.1f}%, Memory: {data['avg_memory']:.1f}%)",
                        "impact": "resource_optimization",
                        "estimated_savings": "25-40%"
                    })

        return recommendations

    async def forecast_usage(self, days_ahead: int = 7) -> Dict:
        """Forecast future usage patterns."""
        logger.info(f"Generating usage forecast for {days_ahead} days ahead")

        try:
            # Collect recent usage data
            usage_data = await self._collect_usage_data()

            if len(usage_data) < 7:  # Need at least a week of data
                return {"status": "insufficient_data", "message": "Need at least 7 days of data for forecasting"}

            df = pd.DataFrame(usage_data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])

            # Daily aggregation
            daily_stats = df.groupby(df['timestamp'].dt.date).agg({
                'environment_id': 'nunique',
                'cpu_usage': 'mean',
                'memory_usage': 'mean',
                'duration': 'mean'
            }).reset_index()

            forecast = {}

            # Forecast each metric
            for column in ['environment_id', 'cpu_usage', 'memory_usage', 'duration']:
                if len(daily_stats) >= 3:
                    # Simple linear regression forecast
                    X = np.arange(len(daily_stats)).reshape(-1, 1)
                    y = daily_stats[column].values

                    model = LinearRegression()
                    model.fit(X, y)

                    # Predict future values
                    future_X = np.arange(len(daily_stats), len(daily_stats) + days_ahead).reshape(-1, 1)
                    predictions = model.predict(future_X)

                    forecast[column] = {
                        "predictions": [max(0, float(p)) for p in predictions],  # Ensure non-negative
                        "confidence": float(model.score(X, y)),
                        "trend": "increasing" if model.coef_[0] > 0 else "decreasing"
                    }

            # Generate forecast summary
            forecast_summary = {
                "status": "success",
                "forecast_horizon_days": days_ahead,
                "generated_at": datetime.utcnow().isoformat(),
                "metrics": forecast,
                "insights": self._generate_forecast_insights(forecast)
            }

            # Store forecast
            self.redis_client.set(
                f"forecast:latest",
                json.dumps(forecast_summary),
                ex=86400  # Expire in 24 hours
            )

            return forecast_summary

        except Exception as e:
            logger.error(f"Failed to generate forecast: {e}")
            return {"status": "error", "error": str(e)}

    def _generate_forecast_insights(self, forecast: Dict) -> List[str]:
        """Generate insights from forecast data."""
        insights = []

        # Environment count insights
        if "environment_id" in forecast:
            env_forecast = forecast["environment_id"]
            if env_forecast["trend"] == "increasing":
                avg_increase = np.mean(np.diff(env_forecast["predictions"]))
                insights.append(f"Expected increase of {avg_increase:.1f} environments per day")
            else:
                insights.append("Environment usage is expected to remain stable or decrease")

        # Resource usage insights
        if "cpu_usage" in forecast and "memory_usage" in forecast:
            cpu_trend = forecast["cpu_usage"]["trend"]
            memory_trend = forecast["memory_usage"]["trend"]

            if cpu_trend == "increasing" and memory_trend == "increasing":
                insights.append("Both CPU and memory usage trending upward - consider scaling resources")
            elif cpu_trend == "decreasing" or memory_trend == "decreasing":
                insights.append("Resource usage trending downward - optimization opportunity")

        return insights

    async def generate_daily_report(self) -> Dict:
        """Generate daily usage analytics report."""
        logger.info("Generating daily usage analytics report")

        # Get yesterday's data
        yesterday = datetime.utcnow() - timedelta(days=1)
        usage_data = await self._collect_usage_data()

        # Filter for yesterday
        df = pd.DataFrame(usage_data)
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            yesterday_data = df[df['timestamp'].dt.date == yesterday.date()]
        else:
            yesterday_data = df

        if yesterday_data.empty:
            return {"status": "no_data", "date": yesterday.date().isoformat()}

        # Calculate daily metrics
        daily_metrics = {
            "date": yesterday.date().isoformat(),
            "total_environments": int(yesterday_data['environment_id'].nunique()),
            "avg_cpu_usage": float(yesterday_data['cpu_usage'].mean()),
            "avg_memory_usage": float(yesterday_data['memory_usage'].mean()),
            "avg_duration": float(yesterday_data['duration'].mean()),
            "total_test_time": float(yesterday_data['duration'].sum()),
            "peak_concurrent_environments": int(yesterday_data.groupby('timestamp')['environment_id'].nunique().max()),
            "efficiency_score": float((200 - yesterday_data['cpu_usage'].mean() - yesterday_data['memory_usage'].mean()) / 2)
        }

        # Store daily report
        self.redis_client.lpush(
            "daily_reports",
            json.dumps({
                "generated_at": datetime.utcnow().isoformat(),
                "metrics": daily_metrics
            })
        )

        # Keep only last 30 days
        self.redis_client.ltrim("daily_reports", 0, 29)

        return {
            "status": "success",
            "metrics": daily_metrics,
            "generated_at": datetime.utcnow().isoformat()
        }


async def main():
    """Main function for running analytics."""
    analytics = TestEnvironmentAnalytics()

    # Run various analytics
    usage_analysis = await analytics.analyze_usage_patterns()
    print("Usage Analysis:", json.dumps(usage_analysis, indent=2))

    forecast = await analytics.forecast_usage(7)
    print("7-day Forecast:", json.dumps(forecast, indent=2))

    daily_report = await analytics.generate_daily_report()
    print("Daily Report:", json.dumps(daily_report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())