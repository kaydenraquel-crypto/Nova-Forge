"""
Failure Prediction Engine

ML-001-B: Advanced failure prediction with probability models and time-to-failure prediction.
Implements cascade failure detection, prediction confidence scoring, and validation.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
import warnings

# ML Libraries
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, mean_squared_error, r2_score
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.optimizers import Adam
import joblib

from .anomaly_detector import AnomalyDetector, AnomalyResult

warnings.filterwarnings('ignore')


@dataclass
class FailurePrediction:
    """Result of failure prediction."""
    component_id: str
    prediction_timestamp: datetime
    failure_probability: float
    predicted_failure_time: Optional[datetime]
    time_to_failure_hours: Optional[float]
    confidence_score: float
    failure_type: str
    severity_level: str
    contributing_factors: Dict[str, float]
    recommended_actions: List[str]
    cascade_risk_score: float = 0.0
    related_components: List[str] = field(default_factory=list)


@dataclass
class CascadeFailureAnalysis:
    """Analysis of potential cascade failures."""
    trigger_component: str
    affected_components: List[str]
    cascade_probability: float
    cascade_timeline: Dict[str, datetime]
    mitigation_strategies: List[str]
    business_impact_score: float


@dataclass
class PredictionMetrics:
    """Metrics for failure prediction model performance."""
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    auc_score: float
    mse_time_prediction: float
    r2_time_prediction: float
    calibration_score: float


class FailurePredictionEngine:
    """
    Advanced failure prediction engine using multiple ML models and techniques.

    Combines anomaly detection, time series forecasting, and dependency analysis
    to predict component failures and cascade effects.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize failure prediction engine."""
        self.config = config or self._get_default_config()
        self.logger = logging.getLogger(__name__)

        # Models
        self.failure_classifier = None
        self.time_to_failure_regressor = None
        self.cascade_predictor = None
        self.anomaly_detector = None

        # Scalers
        self.feature_scaler = StandardScaler()
        self.target_scaler = StandardScaler()

        # State
        self.is_trained = False
        self.component_dependencies = {}
        self.historical_patterns = {}
        self.prediction_metrics = None

        self.logger.info("Failure Prediction Engine initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "failure_threshold": 0.7,
            "time_horizon_hours": 168,  # 1 week
            "cascade_threshold": 0.5,
            "confidence_threshold": 0.6,
            "max_prediction_horizon": 720,  # 30 days
            "ensemble_voting": "soft",
            "models": {
                "failure_classifier": {
                    "type": "random_forest",
                    "params": {
                        "n_estimators": 100,
                        "max_depth": 10,
                        "random_state": 42
                    }
                },
                "time_predictor": {
                    "type": "gradient_boosting",
                    "params": {
                        "n_estimators": 100,
                        "learning_rate": 0.1,
                        "max_depth": 6,
                        "random_state": 42
                    }
                }
            }
        }

    async def train(
        self,
        training_data: pd.DataFrame,
        failure_labels: np.ndarray,
        time_to_failure: np.ndarray,
        component_dependencies: Optional[Dict[str, List[str]]] = None,
        validation_split: float = 0.2
    ) -> PredictionMetrics:
        """
        Train the failure prediction models.

        Args:
            training_data: Feature data for training
            failure_labels: Binary labels indicating failure (1) or normal (0)
            time_to_failure: Time to failure in hours (for failed components)
            component_dependencies: Component dependency graph
            validation_split: Fraction of data for validation

        Returns:
            PredictionMetrics: Training performance metrics
        """
        self.logger.info("Training failure prediction models")
        start_time = datetime.now()

        try:
            # Store component dependencies
            self.component_dependencies = component_dependencies or {}

            # Prepare data
            X = self.feature_scaler.fit_transform(training_data)
            y_failure = failure_labels
            y_time = time_to_failure

            # Split data
            X_train, X_val, y_fail_train, y_fail_val, y_time_train, y_time_val = train_test_split(
                X, y_failure, y_time, test_size=validation_split, random_state=42, stratify=y_failure
            )

            # Train failure classifier
            await self._train_failure_classifier(X_train, y_fail_train)

            # Train time-to-failure regressor (only on failure cases)
            failure_indices = y_fail_train == 1
            if np.sum(failure_indices) > 0:
                await self._train_time_predictor(
                    X_train[failure_indices],
                    y_time_train[failure_indices]
                )

            # Train cascade failure predictor
            await self._train_cascade_predictor(X_train, y_fail_train)

            # Validate models
            metrics = await self._validate_models(X_val, y_fail_val, y_time_val)

            self.is_trained = True
            training_time = (datetime.now() - start_time).total_seconds()

            self.logger.info(f"Training completed in {training_time:.2f}s")
            self.logger.info(f"Validation metrics: Accuracy={metrics.accuracy:.3f}, AUC={metrics.auc_score:.3f}")

            return metrics

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            raise

    async def predict_failure(
        self,
        component_data: Dict[str, Any],
        component_id: str,
        current_time: Optional[datetime] = None
    ) -> FailurePrediction:
        """
        Predict failure for a specific component.

        Args:
            component_data: Current component metrics and features
            component_id: Unique identifier for the component
            current_time: Current timestamp (uses now() if None)

        Returns:
            FailurePrediction: Comprehensive failure prediction
        """
        if not self.is_trained:
            raise ValueError("Models must be trained before prediction")

        current_time = current_time or datetime.now()

        try:
            # Prepare features
            features = self._prepare_features(component_data)
            X = self.feature_scaler.transform([features])

            # Predict failure probability
            failure_prob = await self._predict_failure_probability(X)

            # Predict time to failure if failure is likely
            predicted_failure_time = None
            time_to_failure_hours = None

            if failure_prob > self.config["failure_threshold"]:
                time_to_failure_hours = await self._predict_time_to_failure(X)
                if time_to_failure_hours is not None:
                    predicted_failure_time = current_time + timedelta(hours=time_to_failure_hours)

            # Calculate confidence score
            confidence_score = await self._calculate_confidence(X, failure_prob)

            # Determine failure type and severity
            failure_type = await self._classify_failure_type(component_data, failure_prob)
            severity_level = self._determine_severity_level(failure_prob, time_to_failure_hours)

            # Calculate contributing factors
            contributing_factors = await self._calculate_feature_importance(X, features, component_data)

            # Generate recommended actions
            recommended_actions = await self._generate_recommendations(
                failure_prob, failure_type, severity_level, contributing_factors
            )

            # Calculate cascade risk
            cascade_risk_score = await self._calculate_cascade_risk(component_id, failure_prob)

            # Find related components
            related_components = self.component_dependencies.get(component_id, [])

            return FailurePrediction(
                component_id=component_id,
                prediction_timestamp=current_time,
                failure_probability=failure_prob,
                predicted_failure_time=predicted_failure_time,
                time_to_failure_hours=time_to_failure_hours,
                confidence_score=confidence_score,
                failure_type=failure_type,
                severity_level=severity_level,
                contributing_factors=contributing_factors,
                recommended_actions=recommended_actions,
                cascade_risk_score=cascade_risk_score,
                related_components=related_components
            )

        except Exception as e:
            self.logger.error(f"Prediction failed for component {component_id}: {e}")
            raise

    async def predict_cascade_failure(
        self,
        trigger_component: str,
        trigger_failure_time: datetime,
        system_state: Dict[str, Dict[str, Any]]
    ) -> CascadeFailureAnalysis:
        """
        Analyze potential cascade failures from a trigger component.

        Args:
            trigger_component: Component that initially fails
            trigger_failure_time: When the trigger component fails
            system_state: Current state of all system components

        Returns:
            CascadeFailureAnalysis: Cascade failure analysis
        """
        self.logger.info(f"Analyzing cascade failure from {trigger_component}")

        try:
            affected_components = []
            cascade_timeline = {}
            cascade_probabilities = {}

            # Get dependent components
            dependent_components = self._get_dependent_components(trigger_component)

            # Analyze impact on each dependent component
            for component_id in dependent_components:
                if component_id in system_state:
                    # Modify component state to reflect trigger failure impact
                    modified_state = self._simulate_trigger_impact(
                        system_state[component_id],
                        trigger_component,
                        trigger_failure_time
                    )

                    # Predict failure probability for this component
                    prediction = await self.predict_failure(
                        modified_state,
                        component_id,
                        trigger_failure_time
                    )

                    if prediction.failure_probability > self.config["cascade_threshold"]:
                        affected_components.append(component_id)
                        cascade_probabilities[component_id] = prediction.failure_probability

                        if prediction.predicted_failure_time:
                            cascade_timeline[component_id] = prediction.predicted_failure_time

            # Calculate overall cascade probability
            if affected_components:
                cascade_probability = np.mean(list(cascade_probabilities.values()))
            else:
                cascade_probability = 0.0

            # Generate mitigation strategies
            mitigation_strategies = await self._generate_cascade_mitigation(
                trigger_component,
                affected_components,
                cascade_timeline
            )

            # Calculate business impact score
            business_impact_score = self._calculate_business_impact(
                trigger_component,
                affected_components,
                cascade_probability
            )

            return CascadeFailureAnalysis(
                trigger_component=trigger_component,
                affected_components=affected_components,
                cascade_probability=cascade_probability,
                cascade_timeline=cascade_timeline,
                mitigation_strategies=mitigation_strategies,
                business_impact_score=business_impact_score
            )

        except Exception as e:
            self.logger.error(f"Cascade analysis failed: {e}")
            raise

    async def batch_predict(
        self,
        components_data: Dict[str, Dict[str, Any]],
        current_time: Optional[datetime] = None
    ) -> Dict[str, FailurePrediction]:
        """
        Predict failures for multiple components in batch.

        Args:
            components_data: Dictionary mapping component IDs to their data
            current_time: Current timestamp

        Returns:
            Dictionary mapping component IDs to predictions
        """
        self.logger.info(f"Batch prediction for {len(components_data)} components")

        predictions = {}
        for component_id, component_data in components_data.items():
            try:
                prediction = await self.predict_failure(
                    component_data,
                    component_id,
                    current_time
                )
                predictions[component_id] = prediction
            except Exception as e:
                self.logger.error(f"Failed to predict for {component_id}: {e}")

        return predictions

    # Private training methods

    async def _train_failure_classifier(self, X_train: np.ndarray, y_train: np.ndarray) -> None:
        """Train the failure classification model."""
        model_config = self.config["models"]["failure_classifier"]

        if model_config["type"] == "random_forest":
            self.failure_classifier = RandomForestClassifier(**model_config["params"])
        elif model_config["type"] == "logistic_regression":
            self.failure_classifier = LogisticRegression(**model_config["params"])
        else:
            raise ValueError(f"Unknown classifier type: {model_config['type']}")

        self.failure_classifier.fit(X_train, y_train)
        self.logger.debug("Failure classifier trained")

    async def _train_time_predictor(self, X_train: np.ndarray, y_train: np.ndarray) -> None:
        """Train the time-to-failure regression model."""
        model_config = self.config["models"]["time_predictor"]

        if model_config["type"] == "gradient_boosting":
            self.time_to_failure_regressor = GradientBoostingRegressor(**model_config["params"])
        elif model_config["type"] == "svr":
            self.time_to_failure_regressor = SVR(**model_config["params"])
        else:
            raise ValueError(f"Unknown regressor type: {model_config['type']}")

        # Scale targets
        y_scaled = self.target_scaler.fit_transform(y_train.reshape(-1, 1)).ravel()
        self.time_to_failure_regressor.fit(X_train, y_scaled)
        self.logger.debug("Time-to-failure regressor trained")

    async def _train_cascade_predictor(self, X_train: np.ndarray, y_train: np.ndarray) -> None:
        """Train the cascade failure prediction model."""
        # For simplicity, using the same classifier for cascade prediction
        # In practice, this could be a more sophisticated model
        self.cascade_predictor = RandomForestClassifier(
            n_estimators=50,
            max_depth=8,
            random_state=42
        )
        self.cascade_predictor.fit(X_train, y_train)
        self.logger.debug("Cascade predictor trained")

    async def _validate_models(
        self,
        X_val: np.ndarray,
        y_fail_val: np.ndarray,
        y_time_val: np.ndarray
    ) -> PredictionMetrics:
        """Validate trained models and calculate metrics."""
        # Failure classification metrics
        fail_probs = self.failure_classifier.predict_proba(X_val)[:, 1]
        fail_preds = self.failure_classifier.predict(X_val)

        from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score

        accuracy = accuracy_score(y_fail_val, fail_preds)
        precision = precision_score(y_fail_val, fail_preds)
        recall = recall_score(y_fail_val, fail_preds)
        f1 = f1_score(y_fail_val, fail_preds)
        auc = roc_auc_score(y_fail_val, fail_probs)

        # Time prediction metrics (only for failure cases)
        failure_indices = y_fail_val == 1
        mse_time = 0.0
        r2_time = 0.0

        if np.sum(failure_indices) > 0 and self.time_to_failure_regressor is not None:
            X_fail_val = X_val[failure_indices]
            y_time_fail_val = y_time_val[failure_indices]

            time_preds_scaled = self.time_to_failure_regressor.predict(X_fail_val)
            time_preds = self.target_scaler.inverse_transform(time_preds_scaled.reshape(-1, 1)).ravel()

            mse_time = mean_squared_error(y_time_fail_val, time_preds)
            r2_time = r2_score(y_time_fail_val, time_preds)

        # Calibration score (simplified)
        calibration_score = self._calculate_calibration_score(y_fail_val, fail_probs)

        self.prediction_metrics = PredictionMetrics(
            accuracy=accuracy,
            precision=precision,
            recall=recall,
            f1_score=f1,
            auc_score=auc,
            mse_time_prediction=mse_time,
            r2_time_prediction=r2_time,
            calibration_score=calibration_score
        )

        return self.prediction_metrics

    # Private prediction methods

    async def _predict_failure_probability(self, X: np.ndarray) -> float:
        """Predict failure probability."""
        prob = self.failure_classifier.predict_proba(X)[0, 1]
        return float(prob)

    async def _predict_time_to_failure(self, X: np.ndarray) -> Optional[float]:
        """Predict time to failure in hours."""
        if self.time_to_failure_regressor is None:
            return None

        try:
            time_scaled = self.time_to_failure_regressor.predict(X)[0]
            time_hours = self.target_scaler.inverse_transform([[time_scaled]])[0, 0]
            return max(0.0, float(time_hours))
        except Exception as e:
            self.logger.warning(f"Time prediction failed: {e}")
            return None

    async def _calculate_confidence(self, X: np.ndarray, failure_prob: float) -> float:
        """Calculate prediction confidence score."""
        # Use feature uncertainty and model agreement
        # Simplified implementation
        if hasattr(self.failure_classifier, 'predict_proba'):
            proba = self.failure_classifier.predict_proba(X)[0]
            # Confidence is higher when probabilities are extreme (close to 0 or 1)
            confidence = max(proba) * 2 - 1  # Scale to [0, 1]
            return float(np.clip(confidence, 0, 1))
        else:
            return 0.5

    async def _classify_failure_type(
        self,
        component_data: Dict[str, Any],
        failure_prob: float
    ) -> str:
        """Classify the type of potential failure."""
        # Simplified failure type classification based on features
        # In practice, this could use dedicated classifiers

        # Check for performance degradation indicators
        if component_data.get('cpu_usage', 0) > 0.8:
            return "performance_degradation"
        elif component_data.get('memory_usage', 0) > 0.9:
            return "memory_exhaustion"
        elif component_data.get('disk_usage', 0) > 0.95:
            return "storage_exhaustion"
        elif component_data.get('network_errors', 0) > 100:
            return "network_failure"
        elif component_data.get('error_rate', 0) > 0.1:
            return "software_error"
        else:
            return "hardware_failure"

    def _determine_severity_level(
        self,
        failure_prob: float,
        time_to_failure_hours: Optional[float]
    ) -> str:
        """Determine severity level based on probability and time."""
        if failure_prob > 0.9:
            return "critical"
        elif failure_prob > 0.7:
            if time_to_failure_hours and time_to_failure_hours < 24:
                return "critical"
            else:
                return "high"
        elif failure_prob > 0.5:
            return "medium"
        else:
            return "low"

    async def _calculate_feature_importance(
        self,
        X: np.ndarray,
        features: List[float],
        component_data: Dict[str, Any]
    ) -> Dict[str, float]:
        """Calculate contributing factors using feature importance."""
        if hasattr(self.failure_classifier, 'feature_importances_'):
            importances = self.failure_classifier.feature_importances_
            feature_names = list(component_data.keys())

            contributions = {}
            for i, (name, importance) in enumerate(zip(feature_names, importances)):
                if i < len(features):
                    # Weight by actual feature value and importance
                    contribution = abs(features[i]) * importance
                    contributions[name] = float(contribution)

            # Normalize
            total = sum(contributions.values())
            if total > 0:
                contributions = {k: v/total for k, v in contributions.items()}

            return contributions
        else:
            # Fallback: equal weights
            return {k: 1.0/len(component_data) for k in component_data.keys()}

    async def _generate_recommendations(
        self,
        failure_prob: float,
        failure_type: str,
        severity_level: str,
        contributing_factors: Dict[str, float]
    ) -> List[str]:
        """Generate recommended actions based on prediction."""
        recommendations = []

        if failure_prob > 0.8:
            recommendations.append("Immediate investigation required")

        if severity_level in ["critical", "high"]:
            recommendations.append("Consider preventive maintenance")
            recommendations.append("Prepare backup systems")

        # Type-specific recommendations
        if failure_type == "performance_degradation":
            recommendations.append("Monitor system load and consider scaling")
        elif failure_type == "memory_exhaustion":
            recommendations.append("Increase memory allocation or optimize memory usage")
        elif failure_type == "storage_exhaustion":
            recommendations.append("Clean up disk space or expand storage")
        elif failure_type == "network_failure":
            recommendations.append("Check network connectivity and configuration")

        # Factor-specific recommendations
        top_factors = sorted(contributing_factors.items(), key=lambda x: x[1], reverse=True)[:3]
        for factor, _ in top_factors:
            if "cpu" in factor.lower():
                recommendations.append(f"Monitor and optimize {factor}")
            elif "memory" in factor.lower():
                recommendations.append(f"Review memory usage for {factor}")

        return list(set(recommendations))  # Remove duplicates

    async def _calculate_cascade_risk(self, component_id: str, failure_prob: float) -> float:
        """Calculate cascade failure risk score."""
        # Consider component criticality and dependencies
        dependent_count = len(self.component_dependencies.get(component_id, []))

        # Risk increases with failure probability and number of dependents
        base_risk = failure_prob
        dependency_factor = min(dependent_count * 0.1, 0.5)  # Cap at 0.5

        cascade_risk = base_risk + dependency_factor
        return min(cascade_risk, 1.0)

    # Helper methods

    def _prepare_features(self, component_data: Dict[str, Any]) -> List[float]:
        """Prepare feature vector from component data."""
        # Convert component data to feature vector
        # This should match the training data format
        feature_names = [
            'cpu_usage', 'memory_usage', 'disk_usage', 'network_latency',
            'error_rate', 'response_time', 'throughput', 'uptime'
        ]

        features = []
        for name in feature_names:
            value = component_data.get(name, 0.0)
            features.append(float(value))

        return features

    def _get_dependent_components(self, component_id: str) -> List[str]:
        """Get components that depend on the given component."""
        dependents = []
        for comp_id, dependencies in self.component_dependencies.items():
            if component_id in dependencies:
                dependents.append(comp_id)
        return dependents

    def _simulate_trigger_impact(
        self,
        component_state: Dict[str, Any],
        trigger_component: str,
        trigger_time: datetime
    ) -> Dict[str, Any]:
        """Simulate the impact of trigger failure on component state."""
        # Modify component state to reflect trigger failure impact
        modified_state = component_state.copy()

        # Increase error rates and response times
        modified_state['error_rate'] = modified_state.get('error_rate', 0) * 1.5
        modified_state['response_time'] = modified_state.get('response_time', 0) * 1.3
        modified_state['network_latency'] = modified_state.get('network_latency', 0) * 1.2

        return modified_state

    async def _generate_cascade_mitigation(
        self,
        trigger_component: str,
        affected_components: List[str],
        cascade_timeline: Dict[str, datetime]
    ) -> List[str]:
        """Generate cascade failure mitigation strategies."""
        strategies = []

        strategies.append(f"Isolate {trigger_component} to prevent cascade")
        strategies.append("Activate redundant systems for affected components")

        if cascade_timeline:
            earliest_cascade = min(cascade_timeline.values())
            strategies.append(f"Priority intervention before {earliest_cascade}")

        if len(affected_components) > 3:
            strategies.append("Consider system-wide maintenance window")

        strategies.append("Monitor system stability after intervention")

        return strategies

    def _calculate_business_impact(
        self,
        trigger_component: str,
        affected_components: List[str],
        cascade_probability: float
    ) -> float:
        """Calculate business impact score of cascade failure."""
        # Simplified business impact calculation
        base_impact = 0.3  # Base impact for any failure

        # Impact increases with number of affected components
        component_impact = min(len(affected_components) * 0.1, 0.4)

        # Impact increases with cascade probability
        probability_impact = cascade_probability * 0.3

        total_impact = base_impact + component_impact + probability_impact
        return min(total_impact, 1.0)

    def _calculate_calibration_score(self, y_true: np.ndarray, y_prob: np.ndarray) -> float:
        """Calculate model calibration score."""
        # Simplified calibration score
        # In practice, you might use Brier score or reliability diagrams

        bins = np.linspace(0, 1, 11)
        calibration_error = 0.0

        for i in range(len(bins) - 1):
            bin_mask = (y_prob >= bins[i]) & (y_prob < bins[i + 1])
            if np.sum(bin_mask) > 0:
                bin_accuracy = np.mean(y_true[bin_mask])
                bin_confidence = np.mean(y_prob[bin_mask])
                calibration_error += abs(bin_accuracy - bin_confidence)

        # Return 1 - error (higher is better)
        return max(0, 1 - calibration_error / 10)

    # Model persistence methods

    async def save_models(self, base_path: str) -> None:
        """Save trained models to files."""
        import os
        os.makedirs(base_path, exist_ok=True)

        model_data = {
            "config": self.config,
            "is_trained": self.is_trained,
            "component_dependencies": self.component_dependencies,
            "prediction_metrics": self.prediction_metrics,
            "failure_classifier": self.failure_classifier,
            "time_to_failure_regressor": self.time_to_failure_regressor,
            "cascade_predictor": self.cascade_predictor,
            "feature_scaler": self.feature_scaler,
            "target_scaler": self.target_scaler
        }

        model_file = os.path.join(base_path, "failure_prediction_models.pkl")
        joblib.dump(model_data, model_file)
        self.logger.info(f"Models saved to {model_file}")

    async def load_models(self, base_path: str) -> None:
        """Load trained models from files."""
        import os
        model_file = os.path.join(base_path, "failure_prediction_models.pkl")

        if not os.path.exists(model_file):
            raise FileNotFoundError(f"Model file not found: {model_file}")

        model_data = joblib.load(model_file)

        self.config = model_data["config"]
        self.is_trained = model_data["is_trained"]
        self.component_dependencies = model_data["component_dependencies"]
        self.prediction_metrics = model_data["prediction_metrics"]
        self.failure_classifier = model_data["failure_classifier"]
        self.time_to_failure_regressor = model_data["time_to_failure_regressor"]
        self.cascade_predictor = model_data["cascade_predictor"]
        self.feature_scaler = model_data["feature_scaler"]
        self.target_scaler = model_data["target_scaler"]

        self.logger.info(f"Models loaded from {model_file}")

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the trained models."""
        return {
            "is_trained": self.is_trained,
            "config": self.config,
            "metrics": self.prediction_metrics.__dict__ if self.prediction_metrics else None,
            "component_count": len(self.component_dependencies),
            "dependency_count": sum(len(deps) for deps in self.component_dependencies.values())
        }