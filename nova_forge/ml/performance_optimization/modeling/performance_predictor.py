"""
Performance Prediction Engine

ML-004-A: Advanced performance prediction models for bottleneck detection,
capacity forecasting, and optimization recommendation.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score
import warnings

warnings.filterwarnings('ignore')


@dataclass
class PerformancePrediction:
    """Performance prediction result."""
    component_id: str
    prediction_time: datetime
    predicted_metrics: Dict[str, float]
    confidence_intervals: Dict[str, Tuple[float, float]]
    bottleneck_probability: float
    capacity_forecast: Dict[str, float]
    optimization_recommendations: List[str]
    performance_score: float


@dataclass
class CapacityForecast:
    """Capacity forecasting result."""
    resource_type: str
    current_usage: float
    predicted_usage: Dict[str, float]  # time_horizon -> usage
    capacity_exhaustion_date: Optional[datetime]
    scaling_recommendations: List[str]


class PerformancePredictor:
    """
    AI-powered performance prediction engine.

    Predicts system performance metrics, identifies potential bottlenecks,
    and provides optimization recommendations.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize performance predictor."""
        self.config = config or self._get_default_config()
        self.logger = logging.getLogger(__name__)

        # Models for different metrics
        self.metric_models = {}
        self.bottleneck_classifier = None
        self.capacity_forecaster = None

        # Scalers and preprocessing
        self.feature_scaler = StandardScaler()
        self.target_scalers = {}

        # Performance baselines and thresholds
        self.performance_baselines = {}
        self.bottleneck_thresholds = {}

        self.is_trained = False
        self.logger.info("Performance Predictor initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "prediction_horizon_hours": [1, 6, 24, 168],  # 1h, 6h, 1d, 1w
            "metrics_to_predict": [
                "response_time", "throughput", "cpu_usage",
                "memory_usage", "disk_io", "network_latency"
            ],
            "bottleneck_threshold": 0.8,
            "confidence_level": 0.95,
            "model_type": "gradient_boosting",
            "capacity_thresholds": {
                "cpu_usage": 0.8,
                "memory_usage": 0.85,
                "disk_usage": 0.9,
                "network_bandwidth": 0.75
            }
        }

    async def train(
        self,
        training_data: pd.DataFrame,
        performance_labels: Dict[str, np.ndarray],
        bottleneck_labels: Optional[np.ndarray] = None
    ) -> Dict[str, float]:
        """
        Train performance prediction models.

        Args:
            training_data: Historical performance data
            performance_labels: Target performance metrics
            bottleneck_labels: Binary labels for bottleneck detection

        Returns:
            Training metrics
        """
        self.logger.info("Training performance prediction models")

        try:
            # Prepare features
            X = self.feature_scaler.fit_transform(training_data)

            # Train models for each metric
            metrics = {}
            for metric in self.config["metrics_to_predict"]:
                if metric in performance_labels:
                    model_metrics = await self._train_metric_model(
                        X, performance_labels[metric], metric
                    )
                    metrics[f"{metric}_r2"] = model_metrics["r2"]
                    metrics[f"{metric}_rmse"] = model_metrics["rmse"]

            # Train bottleneck classifier if labels available
            if bottleneck_labels is not None:
                bottleneck_metrics = await self._train_bottleneck_classifier(
                    X, bottleneck_labels
                )
                metrics.update(bottleneck_metrics)

            # Train capacity forecaster
            capacity_metrics = await self._train_capacity_forecaster(
                training_data, performance_labels
            )
            metrics.update(capacity_metrics)

            # Calculate performance baselines
            self._calculate_performance_baselines(training_data, performance_labels)

            self.is_trained = True
            self.logger.info("Performance models training completed")

            return metrics

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            raise

    async def predict_performance(
        self,
        component_data: Dict[str, Any],
        component_id: str,
        prediction_horizons: Optional[List[int]] = None
    ) -> PerformancePrediction:
        """
        Predict performance metrics for a component.

        Args:
            component_data: Current component metrics
            component_id: Component identifier
            prediction_horizons: Hours ahead to predict

        Returns:
            PerformancePrediction: Comprehensive prediction result
        """
        if not self.is_trained:
            raise ValueError("Models must be trained before prediction")

        horizons = prediction_horizons or self.config["prediction_horizon_hours"]

        try:
            # Prepare features
            features = self._prepare_features(component_data)
            X = self.feature_scaler.transform([features])

            # Predict metrics
            predicted_metrics = {}
            confidence_intervals = {}

            for metric in self.config["metrics_to_predict"]:
                if metric in self.metric_models:
                    prediction, confidence = await self._predict_metric(X, metric)
                    predicted_metrics[metric] = prediction
                    confidence_intervals[metric] = confidence

            # Predict bottleneck probability
            bottleneck_prob = await self._predict_bottleneck_probability(X)

            # Generate capacity forecast
            capacity_forecast = await self._forecast_capacity(
                component_data, predicted_metrics, horizons
            )

            # Generate optimization recommendations
            recommendations = await self._generate_optimization_recommendations(
                component_data, predicted_metrics, bottleneck_prob
            )

            # Calculate overall performance score
            performance_score = self._calculate_performance_score(
                predicted_metrics, component_id
            )

            return PerformancePrediction(
                component_id=component_id,
                prediction_time=datetime.now(),
                predicted_metrics=predicted_metrics,
                confidence_intervals=confidence_intervals,
                bottleneck_probability=bottleneck_prob,
                capacity_forecast=capacity_forecast,
                optimization_recommendations=recommendations,
                performance_score=performance_score
            )

        except Exception as e:
            self.logger.error(f"Performance prediction failed: {e}")
            raise

    async def forecast_capacity(
        self,
        historical_data: pd.DataFrame,
        resource_type: str,
        forecast_days: int = 30
    ) -> CapacityForecast:
        """
        Forecast resource capacity requirements.

        Args:
            historical_data: Historical resource usage data
            resource_type: Type of resource (cpu, memory, disk, network)
            forecast_days: Days ahead to forecast

        Returns:
            CapacityForecast: Capacity forecasting result
        """
        try:
            # Calculate current usage
            current_usage = historical_data[resource_type].iloc[-1]

            # Predict future usage
            predicted_usage = {}
            for days in [1, 7, 14, 30]:
                if days <= forecast_days:
                    # Simple trend-based forecasting
                    # In practice, this would use more sophisticated models
                    trend = self._calculate_trend(historical_data[resource_type])
                    predicted = current_usage + (trend * days * 24)  # Hourly trend
                    predicted_usage[f"{days}d"] = max(0, min(predicted, 1.0))

            # Estimate capacity exhaustion date
            exhaustion_date = None
            threshold = self.config["capacity_thresholds"].get(resource_type, 0.9)

            if current_usage < threshold:
                trend = self._calculate_trend(historical_data[resource_type])
                if trend > 0:
                    hours_to_exhaustion = (threshold - current_usage) / trend
                    exhaustion_date = datetime.now() + timedelta(hours=hours_to_exhaustion)

            # Generate scaling recommendations
            scaling_recommendations = self._generate_scaling_recommendations(
                resource_type, current_usage, predicted_usage, exhaustion_date
            )

            return CapacityForecast(
                resource_type=resource_type,
                current_usage=current_usage,
                predicted_usage=predicted_usage,
                capacity_exhaustion_date=exhaustion_date,
                scaling_recommendations=scaling_recommendations
            )

        except Exception as e:
            self.logger.error(f"Capacity forecasting failed: {e}")
            raise

    # Private training methods

    async def _train_metric_model(
        self,
        X: np.ndarray,
        y: np.ndarray,
        metric_name: str
    ) -> Dict[str, float]:
        """Train model for a specific performance metric."""
        # Create and train model
        if self.config["model_type"] == "gradient_boosting":
            model = GradientBoostingRegressor(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=6,
                random_state=42
            )
        elif self.config["model_type"] == "random_forest":
            model = RandomForestRegressor(
                n_estimators=100,
                max_depth=10,
                random_state=42
            )
        else:
            model = MLPRegressor(
                hidden_layer_sizes=(100, 50),
                max_iter=500,
                random_state=42
            )

        # Scale targets
        scaler = StandardScaler()
        y_scaled = scaler.fit_transform(y.reshape(-1, 1)).ravel()

        # Train model
        model.fit(X, y_scaled)

        # Store model and scaler
        self.metric_models[metric_name] = model
        self.target_scalers[metric_name] = scaler

        # Calculate metrics
        y_pred_scaled = model.predict(X)
        y_pred = scaler.inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()

        r2 = r2_score(y, y_pred)
        rmse = np.sqrt(mean_squared_error(y, y_pred))

        return {"r2": r2, "rmse": rmse}

    async def _train_bottleneck_classifier(
        self,
        X: np.ndarray,
        y: np.ndarray
    ) -> Dict[str, float]:
        """Train bottleneck detection classifier."""
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import accuracy_score, precision_score, recall_score

        self.bottleneck_classifier = RandomForestClassifier(
            n_estimators=100,
            max_depth=8,
            random_state=42
        )

        self.bottleneck_classifier.fit(X, y)

        # Calculate metrics
        y_pred = self.bottleneck_classifier.predict(X)
        accuracy = accuracy_score(y, y_pred)
        precision = precision_score(y, y_pred, average='weighted')
        recall = recall_score(y, y_pred, average='weighted')

        return {
            "bottleneck_accuracy": accuracy,
            "bottleneck_precision": precision,
            "bottleneck_recall": recall
        }

    async def _train_capacity_forecaster(
        self,
        data: pd.DataFrame,
        labels: Dict[str, np.ndarray]
    ) -> Dict[str, float]:
        """Train capacity forecasting model."""
        # Simple implementation - in practice would be more sophisticated
        self.capacity_forecaster = GradientBoostingRegressor(
            n_estimators=50,
            learning_rate=0.1,
            max_depth=4,
            random_state=42
        )

        # Use CPU usage as example capacity metric
        if "cpu_usage" in labels:
            X = self.feature_scaler.transform(data)
            y = labels["cpu_usage"]

            self.capacity_forecaster.fit(X, y)

            y_pred = self.capacity_forecaster.predict(X)
            r2 = r2_score(y, y_pred)

            return {"capacity_forecaster_r2": r2}

        return {"capacity_forecaster_r2": 0.0}

    # Prediction methods

    async def _predict_metric(
        self,
        X: np.ndarray,
        metric_name: str
    ) -> Tuple[float, Tuple[float, float]]:
        """Predict a specific performance metric with confidence interval."""
        if metric_name not in self.metric_models:
            return 0.0, (0.0, 0.0)

        model = self.metric_models[metric_name]
        scaler = self.target_scalers[metric_name]

        # Get prediction
        pred_scaled = model.predict(X)[0]
        prediction = scaler.inverse_transform([[pred_scaled]])[0, 0]

        # Calculate confidence interval (simplified)
        # In practice, this would use model uncertainty estimation
        confidence_width = 0.1 * abs(prediction)
        confidence_interval = (
            prediction - confidence_width,
            prediction + confidence_width
        )

        return float(prediction), confidence_interval

    async def _predict_bottleneck_probability(self, X: np.ndarray) -> float:
        """Predict probability of bottleneck occurrence."""
        if self.bottleneck_classifier is None:
            return 0.0

        try:
            prob = self.bottleneck_classifier.predict_proba(X)[0, 1]
            return float(prob)
        except:
            return 0.0

    async def _forecast_capacity(
        self,
        current_data: Dict[str, Any],
        predicted_metrics: Dict[str, float],
        horizons: List[int]
    ) -> Dict[str, float]:
        """Forecast capacity requirements."""
        capacity_forecast = {}

        for resource in ["cpu_usage", "memory_usage", "disk_usage"]:
            if resource in predicted_metrics:
                current_usage = current_data.get(resource, 0)
                predicted_usage = predicted_metrics[resource]

                # Simple linear extrapolation
                trend = (predicted_usage - current_usage) / 1  # per hour

                for horizon in horizons:
                    forecast_key = f"{resource}_{horizon}h"
                    forecast_value = current_usage + (trend * horizon)
                    capacity_forecast[forecast_key] = max(0, min(forecast_value, 1.0))

        return capacity_forecast

    async def _generate_optimization_recommendations(
        self,
        current_data: Dict[str, Any],
        predicted_metrics: Dict[str, float],
        bottleneck_prob: float
    ) -> List[str]:
        """Generate optimization recommendations."""
        recommendations = []

        # High-level recommendations based on predictions
        if bottleneck_prob > 0.7:
            recommendations.append("High bottleneck probability detected - consider scaling")

        # Metric-specific recommendations
        for metric, value in predicted_metrics.items():
            if metric == "response_time" and value > 5000:  # 5 seconds
                recommendations.append("High response time predicted - optimize queries or add caching")
            elif metric == "cpu_usage" and value > 0.8:
                recommendations.append("High CPU usage predicted - consider CPU optimization or scaling")
            elif metric == "memory_usage" and value > 0.9:
                recommendations.append("High memory usage predicted - check for memory leaks or scale memory")

        # Resource utilization recommendations
        cpu_current = current_data.get("cpu_usage", 0)
        cpu_predicted = predicted_metrics.get("cpu_usage", 0)

        if cpu_predicted > cpu_current * 1.5:
            recommendations.append("Significant CPU increase predicted - prepare for scaling")

        return recommendations

    # Helper methods

    def _prepare_features(self, component_data: Dict[str, Any]) -> List[float]:
        """Prepare feature vector from component data."""
        feature_names = [
            'cpu_usage', 'memory_usage', 'disk_usage', 'network_latency',
            'throughput', 'response_time', 'error_rate', 'connection_count'
        ]

        features = []
        for name in feature_names:
            value = component_data.get(name, 0.0)
            features.append(float(value))

        return features

    def _calculate_performance_baselines(
        self,
        data: pd.DataFrame,
        labels: Dict[str, np.ndarray]
    ) -> None:
        """Calculate performance baselines from training data."""
        for metric, values in labels.items():
            self.performance_baselines[metric] = {
                "mean": np.mean(values),
                "std": np.std(values),
                "p50": np.percentile(values, 50),
                "p95": np.percentile(values, 95),
                "p99": np.percentile(values, 99)
            }

    def _calculate_performance_score(
        self,
        predicted_metrics: Dict[str, float],
        component_id: str
    ) -> float:
        """Calculate overall performance score."""
        scores = []

        for metric, value in predicted_metrics.items():
            if metric in self.performance_baselines:
                baseline = self.performance_baselines[metric]

                # Score based on how far from baseline mean (normalized by std)
                if baseline["std"] > 0:
                    z_score = abs(value - baseline["mean"]) / baseline["std"]
                    # Convert to 0-1 score (higher is better)
                    score = max(0, 1 - (z_score / 3))  # 3-sigma rule
                    scores.append(score)

        return np.mean(scores) if scores else 0.5

    def _calculate_trend(self, series: pd.Series) -> float:
        """Calculate trend in time series."""
        if len(series) < 2:
            return 0.0

        x = np.arange(len(series))
        coeffs = np.polyfit(x, series.values, 1)
        return coeffs[0]  # Slope

    def _generate_scaling_recommendations(
        self,
        resource_type: str,
        current_usage: float,
        predicted_usage: Dict[str, float],
        exhaustion_date: Optional[datetime]
    ) -> List[str]:
        """Generate scaling recommendations."""
        recommendations = []

        threshold = self.config["capacity_thresholds"].get(resource_type, 0.9)

        if current_usage > threshold:
            recommendations.append(f"Immediate scaling required for {resource_type}")

        if exhaustion_date:
            days_until_exhaustion = (exhaustion_date - datetime.now()).days
            if days_until_exhaustion < 7:
                recommendations.append(f"Scale {resource_type} within {days_until_exhaustion} days")
            elif days_until_exhaustion < 30:
                recommendations.append(f"Plan scaling for {resource_type} within a month")

        # Check predicted usage
        max_predicted = max(predicted_usage.values()) if predicted_usage else 0
        if max_predicted > threshold:
            recommendations.append(f"Scaling recommended for {resource_type} based on forecasts")

        return recommendations

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about trained models."""
        return {
            "is_trained": self.is_trained,
            "models_trained": list(self.metric_models.keys()),
            "bottleneck_classifier_available": self.bottleneck_classifier is not None,
            "capacity_forecaster_available": self.capacity_forecaster is not None,
            "performance_baselines": list(self.performance_baselines.keys()),
            "config": self.config
        }