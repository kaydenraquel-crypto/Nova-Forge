"""
Time-to-Failure Predictor

Advanced ML-based system for predicting remaining useful life (RUL)
and time-to-failure for Nova Forge infrastructure components.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import defaultdict, deque
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error
from scipy import signal
import joblib


@dataclass
class ComponentHealth:
    """Component health metrics for TTF prediction."""
    timestamp: datetime
    component_id: str
    component_type: str  # 'cpu', 'memory', 'disk', 'network', 'service'
    health_score: float  # 0-1, where 1 is perfect health
    utilization: float
    temperature: Optional[float] = None
    error_count: int = 0
    performance_index: float = 1.0
    age_days: float = 0.0
    maintenance_cycles: int = 0
    stress_factor: float = 0.0  # Cumulative stress


@dataclass
class DegradationPattern:
    """Identified degradation pattern."""
    pattern_id: str
    component_type: str
    degradation_rate: float  # per day
    typical_lifespan: float  # days
    failure_indicators: List[str]
    confidence: float


@dataclass
class TTFPrediction:
    """Time-to-failure prediction result."""
    timestamp: datetime
    component_id: str
    component_type: str
    predicted_ttf: float  # days
    confidence: float
    health_trajectory: List[Tuple[datetime, float]]
    risk_level: str  # 'low', 'medium', 'high', 'critical'
    contributing_factors: Dict[str, float]
    recommended_maintenance: List[str]
    uncertainty_range: Tuple[float, float]  # min, max TTF


class TimeToFailurePredictor:
    """
    Advanced time-to-failure prediction system using multiple ML algorithms
    and degradation modeling techniques.

    Features:
    - Multi-component TTF prediction
    - Degradation pattern recognition
    - Uncertainty quantification
    - Maintenance scheduling optimization
    - Stress accumulation modeling
    """

    def __init__(self,
                 prediction_horizon: int = 30,  # days
                 min_history_days: int = 7,
                 confidence_threshold: float = 0.7):
        """
        Initialize TTF predictor.

        Args:
            prediction_horizon: Maximum prediction horizon in days
            min_history_days: Minimum history required for prediction
            confidence_threshold: Minimum confidence for predictions
        """
        self.prediction_horizon = prediction_horizon
        self.min_history_days = min_history_days
        self.confidence_threshold = confidence_threshold

        # Data storage
        self.component_histories = defaultdict(lambda: deque(maxlen=1000))
        self.degradation_patterns = {}
        self.failure_histories = {}

        # ML Models
        self.ttf_regressor = GradientBoostingRegressor(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=6,
            random_state=42
        )
        self.health_predictor = RandomForestRegressor(
            n_estimators=100,
            random_state=42
        )

        # Preprocessing
        self.scaler = StandardScaler()
        self.health_scaler = MinMaxScaler()

        # Training data
        self.training_features = []
        self.training_targets = []
        self.model_trained = False

        # Degradation models
        self.degradation_models = {}

        # Logger
        self.logger = logging.getLogger(__name__)

    def add_component_health(self, health: ComponentHealth):
        """Add component health observation."""
        try:
            component_key = f"{health.component_type}_{health.component_id}"
            self.component_histories[component_key].append(health)

            # Update degradation tracking
            self._update_degradation_tracking(component_key, health)

            # Clean old data
            self._clean_old_data()

        except Exception as e:
            self.logger.error(f"Error adding component health: {e}")

    def predict_ttf(self, component_id: str, component_type: str) -> Optional[TTFPrediction]:
        """
        Predict time-to-failure for a component.

        Args:
            component_id: Component identifier
            component_type: Type of component

        Returns:
            TTFPrediction if prediction possible, None otherwise
        """
        try:
            component_key = f"{component_type}_{component_id}"
            history = list(self.component_histories[component_key])

            if len(history) < self.min_history_days:
                return None

            # Extract features and current state
            features = self._extract_ttf_features(history)
            if features is None:
                return None

            current_health = history[-1]

            # Predict using different approaches
            ml_prediction = self._predict_ml_ttf(features, component_type)
            degradation_prediction = self._predict_degradation_ttf(history, component_type)
            physics_prediction = self._predict_physics_ttf(history, component_type)

            # Ensemble prediction
            ensemble_ttf = self._ensemble_ttf_predictions([
                ml_prediction, degradation_prediction, physics_prediction
            ])

            if ensemble_ttf is None:
                return None

            # Calculate confidence
            confidence = self._calculate_ttf_confidence(
                history, ensemble_ttf, [ml_prediction, degradation_prediction, physics_prediction]
            )

            if confidence < self.confidence_threshold:
                return None

            # Generate health trajectory
            trajectory = self._generate_health_trajectory(history, ensemble_ttf)

            # Calculate risk level
            risk_level = self._calculate_risk_level(ensemble_ttf, current_health.health_score)

            # Identify contributing factors
            contributing_factors = self._identify_contributing_factors(features, history)

            # Generate maintenance recommendations
            maintenance_recommendations = self._generate_maintenance_recommendations(
                component_type, ensemble_ttf, risk_level
            )

            # Calculate uncertainty range
            uncertainty_range = self._calculate_uncertainty_range(
                ensemble_ttf, confidence, [ml_prediction, degradation_prediction, physics_prediction]
            )

            return TTFPrediction(
                timestamp=current_health.timestamp,
                component_id=component_id,
                component_type=component_type,
                predicted_ttf=ensemble_ttf,
                confidence=confidence,
                health_trajectory=trajectory,
                risk_level=risk_level,
                contributing_factors=contributing_factors,
                recommended_maintenance=maintenance_recommendations,
                uncertainty_range=uncertainty_range
            )

        except Exception as e:
            self.logger.error(f"Error predicting TTF: {e}")
            return None

    def add_failure_event(self, component_id: str, component_type: str,
                         failure_time: datetime, failure_cause: str):
        """Add actual failure event for model training."""
        try:
            component_key = f"{component_type}_{component_id}"

            # Record failure
            self.failure_histories[component_key] = {
                'failure_time': failure_time,
                'failure_cause': failure_cause
            }

            # Extract training data from pre-failure period
            self._extract_ttf_training_data(component_key, failure_time)

            # Update models if enough training data
            if len(self.training_features) >= 50:
                self._update_ttf_models()

        except Exception as e:
            self.logger.error(f"Error adding failure event: {e}")

    def _extract_ttf_features(self, history: List[ComponentHealth]) -> Optional[np.ndarray]:
        """Extract features for TTF prediction."""
        try:
            if len(history) < 3:
                return None

            current = history[-1]
            recent = history[-min(7, len(history)):]  # Last week

            # Basic health metrics
            features = [
                current.health_score,
                current.utilization,
                current.performance_index,
                current.age_days,
                current.maintenance_cycles,
                current.stress_factor,
                current.error_count
            ]

            # Trend features
            health_trend = self._calculate_trend([h.health_score for h in recent])
            utilization_trend = self._calculate_trend([h.utilization for h in recent])
            performance_trend = self._calculate_trend([h.performance_index for h in recent])

            features.extend([health_trend, utilization_trend, performance_trend])

            # Statistical features
            health_values = [h.health_score for h in recent]
            features.extend([
                np.mean(health_values),
                np.std(health_values),
                np.min(health_values),
                np.max(health_values)
            ])

            # Degradation rate
            if len(history) >= 14:
                two_weeks_ago = history[-14].health_score
                degradation_rate = (two_weeks_ago - current.health_score) / 14
                features.append(degradation_rate)
            else:
                features.append(0.0)

            # Stress accumulation rate
            stress_values = [h.stress_factor for h in recent]
            stress_rate = np.mean(np.diff(stress_values)) if len(stress_values) > 1 else 0.0
            features.append(stress_rate)

            return np.array(features)

        except Exception as e:
            self.logger.error(f"Error extracting TTF features: {e}")
            return None

    def _calculate_trend(self, values: List[float]) -> float:
        """Calculate trend (slope) of values over time."""
        if len(values) < 2:
            return 0.0

        x = np.arange(len(values))
        slope, _ = np.polyfit(x, values, 1)
        return slope

    def _predict_ml_ttf(self, features: np.ndarray, component_type: str) -> Optional[float]:
        """Predict TTF using ML model."""
        try:
            if not self.model_trained:
                return None

            # Scale features
            features_scaled = self.scaler.transform([features])

            # Predict TTF
            ttf_prediction = self.ttf_regressor.predict(features_scaled)[0]

            # Ensure reasonable bounds
            return max(0.1, min(self.prediction_horizon, ttf_prediction))

        except Exception as e:
            self.logger.error(f"Error in ML TTF prediction: {e}")
            return None

    def _predict_degradation_ttf(self, history: List[ComponentHealth], component_type: str) -> Optional[float]:
        """Predict TTF using degradation modeling."""
        try:
            if len(history) < 5:
                return None

            # Calculate current degradation rate
            recent_health = [h.health_score for h in history[-7:]]
            if len(recent_health) < 2:
                return None

            # Fit linear degradation model
            x = np.arange(len(recent_health))
            slope, intercept = np.polyfit(x, recent_health, 1)

            # Predict when health will reach failure threshold (e.g., 0.2)
            failure_threshold = 0.2
            current_health = recent_health[-1]

            if slope >= 0:  # Health improving or stable
                return self.prediction_horizon  # Assume long life

            # Calculate time to reach threshold
            ttf = (failure_threshold - current_health) / slope

            return max(0.1, min(self.prediction_horizon, ttf))

        except Exception as e:
            self.logger.error(f"Error in degradation TTF prediction: {e}")
            return None

    def _predict_physics_ttf(self, history: List[ComponentHealth], component_type: str) -> Optional[float]:
        """Predict TTF using physics-based models."""
        try:
            if component_type not in ['cpu', 'memory', 'disk']:
                return None

            current = history[-1]

            # Component-specific physics models
            if component_type == 'cpu':
                # Temperature and stress-based model
                temp_factor = (current.temperature or 70) / 70  # Normalized temperature
                stress_factor = current.stress_factor
                base_life = 365 * 5  # 5 years base life

                # Arrhenius equation approximation
                ttf = base_life / (temp_factor ** 2 * (1 + stress_factor))

            elif component_type == 'memory':
                # Error rate and utilization based
                error_factor = 1 + (current.error_count / 100)
                util_factor = 1 + (current.utilization / 100)
                base_life = 365 * 8  # 8 years base life

                ttf = base_life / (error_factor * util_factor)

            elif component_type == 'disk':
                # Age and utilization based
                age_factor = 1 + (current.age_days / 365)
                util_factor = 1 + (current.utilization / 100)
                base_life = 365 * 3  # 3 years base life

                ttf = base_life / (age_factor * util_factor)

            else:
                return None

            return max(1.0, min(self.prediction_horizon, ttf))

        except Exception as e:
            self.logger.error(f"Error in physics TTF prediction: {e}")
            return None

    def _ensemble_ttf_predictions(self, predictions: List[Optional[float]]) -> Optional[float]:
        """Combine multiple TTF predictions using ensemble method."""
        valid_predictions = [p for p in predictions if p is not None]

        if not valid_predictions:
            return None

        if len(valid_predictions) == 1:
            return valid_predictions[0]

        # Weighted average with more weight on closer predictions
        weights = []
        for pred in valid_predictions:
            # Give more weight to shorter predictions (conservative approach)
            weight = 1.0 / (1.0 + pred / 30.0)  # Weight decreases with longer predictions
            weights.append(weight)

        # Normalize weights
        total_weight = sum(weights)
        weights = [w / total_weight for w in weights]

        # Calculate weighted average
        ensemble_ttf = sum(p * w for p, w in zip(valid_predictions, weights))

        return ensemble_ttf

    def _calculate_ttf_confidence(self, history: List[ComponentHealth], predicted_ttf: float,
                                 individual_predictions: List[Optional[float]]) -> float:
        """Calculate confidence in TTF prediction."""
        try:
            # Base confidence on data quality and consistency
            data_quality = min(1.0, len(history) / 30.0)  # More data = higher confidence

            # Agreement between different prediction methods
            valid_preds = [p for p in individual_predictions if p is not None]
            if len(valid_preds) <= 1:
                agreement = 0.5
            else:
                # Calculate coefficient of variation
                mean_pred = np.mean(valid_preds)
                std_pred = np.std(valid_preds)
                cv = std_pred / (mean_pred + 1e-8)
                agreement = max(0.0, 1.0 - cv)

            # Health score consistency
            recent_health = [h.health_score for h in history[-7:]]
            health_consistency = 1.0 - np.std(recent_health)

            # Combined confidence
            confidence = 0.4 * data_quality + 0.4 * agreement + 0.2 * health_consistency

            return max(0.1, min(1.0, confidence))

        except Exception as e:
            self.logger.error(f"Error calculating TTF confidence: {e}")
            return 0.5

    def _generate_health_trajectory(self, history: List[ComponentHealth],
                                  predicted_ttf: float) -> List[Tuple[datetime, float]]:
        """Generate predicted health trajectory."""
        try:
            trajectory = []
            current = history[-1]
            current_health = current.health_score

            # Calculate degradation rate
            if predicted_ttf > 0:
                degradation_rate = (current_health - 0.2) / predicted_ttf  # Degrade to 20% health

                # Generate daily predictions
                for days in range(0, min(int(predicted_ttf) + 1, 30)):
                    future_time = current.timestamp + timedelta(days=days)
                    future_health = max(0.0, current_health - (degradation_rate * days))
                    trajectory.append((future_time, future_health))

            return trajectory

        except Exception as e:
            self.logger.error(f"Error generating health trajectory: {e}")
            return []

    def _calculate_risk_level(self, predicted_ttf: float, current_health: float) -> str:
        """Calculate risk level based on TTF and current health."""
        # Combine TTF and health score
        if predicted_ttf <= 1 or current_health <= 0.3:
            return 'critical'
        elif predicted_ttf <= 3 or current_health <= 0.5:
            return 'high'
        elif predicted_ttf <= 7 or current_health <= 0.7:
            return 'medium'
        else:
            return 'low'

    def _identify_contributing_factors(self, features: np.ndarray,
                                     history: List[ComponentHealth]) -> Dict[str, float]:
        """Identify factors contributing to failure risk."""
        feature_names = [
            'health_score', 'utilization', 'performance_index', 'age_days',
            'maintenance_cycles', 'stress_factor', 'error_count',
            'health_trend', 'utilization_trend', 'performance_trend',
            'health_mean', 'health_std', 'health_min', 'health_max',
            'degradation_rate', 'stress_rate'
        ]

        # Simple importance based on deviation from normal ranges
        importance = {}
        current = history[-1]

        if current.health_score < 0.7:
            importance['Low Health Score'] = 1.0 - current.health_score

        if current.utilization > 0.8:
            importance['High Utilization'] = current.utilization - 0.8

        if current.stress_factor > 0.5:
            importance['High Stress'] = current.stress_factor - 0.5

        if current.error_count > 10:
            importance['Error Count'] = min(1.0, current.error_count / 100)

        # Normalize
        if importance:
            total = sum(importance.values())
            importance = {k: v/total for k, v in importance.items()}

        return importance

    def _generate_maintenance_recommendations(self, component_type: str,
                                           predicted_ttf: float, risk_level: str) -> List[str]:
        """Generate maintenance recommendations."""
        recommendations = []

        if risk_level == 'critical':
            recommendations.append("Immediate replacement required")
            recommendations.append("Initiate emergency maintenance procedure")

        elif risk_level == 'high':
            recommendations.append("Schedule urgent maintenance within 24 hours")
            recommendations.append("Prepare replacement components")

        elif risk_level == 'medium':
            recommendations.append("Schedule maintenance within next week")
            recommendations.append("Monitor closely for degradation")

        else:  # low risk
            recommendations.append("Continue normal monitoring")
            recommendations.append("Schedule routine maintenance as planned")

        # Component-specific recommendations
        if component_type == 'cpu':
            recommendations.append("Monitor temperature and reduce workload if needed")
        elif component_type == 'memory':
            recommendations.append("Check for memory leaks and optimize usage")
        elif component_type == 'disk':
            recommendations.append("Verify disk health and backup critical data")

        return recommendations

    def _calculate_uncertainty_range(self, predicted_ttf: float, confidence: float,
                                   individual_predictions: List[Optional[float]]) -> Tuple[float, float]:
        """Calculate uncertainty range for TTF prediction."""
        try:
            valid_preds = [p for p in individual_predictions if p is not None]

            if len(valid_preds) <= 1:
                # Use confidence to estimate uncertainty
                uncertainty = predicted_ttf * (1.0 - confidence) * 0.5
                return (max(0.1, predicted_ttf - uncertainty),
                       predicted_ttf + uncertainty)

            # Use prediction variance
            std_dev = np.std(valid_preds)
            uncertainty_factor = 1.96  # 95% confidence interval

            min_ttf = max(0.1, predicted_ttf - uncertainty_factor * std_dev)
            max_ttf = predicted_ttf + uncertainty_factor * std_dev

            return (min_ttf, max_ttf)

        except Exception as e:
            self.logger.error(f"Error calculating uncertainty range: {e}")
            return (predicted_ttf * 0.8, predicted_ttf * 1.2)

    def _update_degradation_tracking(self, component_key: str, health: ComponentHealth):
        """Update degradation tracking for component."""
        # This would update degradation models based on new observations
        pass

    def _clean_old_data(self):
        """Clean old component health data."""
        cutoff_time = datetime.now() - timedelta(days=90)  # Keep 90 days

        for component_key in self.component_histories:
            history = self.component_histories[component_key]
            # Remove old entries
            while history and history[0].timestamp < cutoff_time:
                history.popleft()

    def _extract_ttf_training_data(self, component_key: str, failure_time: datetime):
        """Extract training data from component failure."""
        try:
            history = list(self.component_histories[component_key])

            # Find data points before failure
            pre_failure_data = [
                h for h in history
                if h.timestamp < failure_time
            ]

            # Extract features and targets for different time horizons
            for days_before in [1, 3, 7, 14, 30]:
                target_time = failure_time - timedelta(days=days_before)

                # Find closest data point to target time
                closest_data = min(
                    pre_failure_data,
                    key=lambda h: abs((h.timestamp - target_time).total_seconds())
                )

                # Extract features
                history_before_target = [
                    h for h in pre_failure_data
                    if h.timestamp <= closest_data.timestamp
                ]

                if len(history_before_target) >= 3:
                    features = self._extract_ttf_features(history_before_target)
                    if features is not None:
                        self.training_features.append(features)
                        self.training_targets.append(days_before)

        except Exception as e:
            self.logger.error(f"Error extracting TTF training data: {e}")

    def _update_ttf_models(self):
        """Update TTF models with latest training data."""
        try:
            if len(self.training_features) < 10:
                return

            X = np.array(self.training_features)
            y = np.array(self.training_targets)

            # Scale features
            X_scaled = self.scaler.fit_transform(X)

            # Train TTF regressor
            self.ttf_regressor.fit(X_scaled, y)

            self.model_trained = True

            # Evaluate model
            y_pred = self.ttf_regressor.predict(X_scaled)
            mae = mean_absolute_error(y, y_pred)
            rmse = np.sqrt(mean_squared_error(y, y_pred))

            self.logger.info(f"TTF model updated - MAE: {mae:.2f} days, RMSE: {rmse:.2f} days")

        except Exception as e:
            self.logger.error(f"Error updating TTF models: {e}")

    def get_component_summary(self) -> Dict[str, Any]:
        """Get comprehensive component analysis summary."""
        active_components = len(self.component_histories)
        trained_model = self.model_trained
        training_samples = len(self.training_features)

        # Calculate risk distribution
        risk_distribution = {'low': 0, 'medium': 0, 'high': 0, 'critical': 0}

        for component_key, history in self.component_histories.items():
            if history:
                current_health = history[-1].health_score
                if current_health >= 0.8:
                    risk_distribution['low'] += 1
                elif current_health >= 0.6:
                    risk_distribution['medium'] += 1
                elif current_health >= 0.4:
                    risk_distribution['high'] += 1
                else:
                    risk_distribution['critical'] += 1

        return {
            "active_components": active_components,
            "model_trained": trained_model,
            "training_samples": training_samples,
            "risk_distribution": risk_distribution,
            "identified_patterns": len(self.degradation_patterns),
            "prediction_horizon_days": self.prediction_horizon
        }