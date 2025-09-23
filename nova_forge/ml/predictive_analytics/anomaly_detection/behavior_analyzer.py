"""
System Behavior Analyzer

Advanced ML-based system behavior analysis for anomaly detection.
Implements multiple anomaly detection algorithms with real-time
monitoring and adaptive threshold management.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from pyod.models.auto_encoder import AutoEncoder
from pyod.models.lof import LOF
from pyod.models.knn import KNN
import joblib
import json


@dataclass
class AnomalyResult:
    """Anomaly detection result container."""
    timestamp: datetime
    anomaly_score: float
    is_anomaly: bool
    confidence: float
    feature_importance: Dict[str, float]
    algorithm_used: str
    metadata: Dict[str, Any]


@dataclass
class SystemMetrics:
    """System metrics container for behavior analysis."""
    timestamp: datetime
    cpu_usage: float
    memory_usage: float
    disk_io: float
    network_io: float
    response_time: float
    error_rate: float
    throughput: float
    active_connections: int
    queue_depth: int
    custom_metrics: Optional[Dict[str, float]] = None


class BehaviorAnalyzer:
    """
    Advanced system behavior analyzer with multiple anomaly detection algorithms.

    Features:
    - Multi-algorithm ensemble detection
    - Adaptive threshold management
    - Real-time analysis capability
    - Feature importance analysis
    - Historical pattern learning
    """

    def __init__(self,
                 window_size: int = 100,
                 contamination: float = 0.1,
                 ensemble_weights: Optional[Dict[str, float]] = None):
        """
        Initialize behavior analyzer.

        Args:
            window_size: Size of sliding window for analysis
            contamination: Expected proportion of anomalies
            ensemble_weights: Weights for ensemble algorithms
        """
        self.window_size = window_size
        self.contamination = contamination
        self.ensemble_weights = ensemble_weights or {
            'isolation_forest': 0.3,
            'local_outlier_factor': 0.25,
            'autoencoder': 0.25,
            'knn': 0.2
        }

        # Initialize models
        self.models = {}
        self.scaler = StandardScaler()
        self.pca = PCA(n_components=0.95)  # Keep 95% variance

        # Data storage
        self.metrics_buffer = []
        self.anomaly_history = []

        # Adaptive thresholds
        self.adaptive_thresholds = {}
        self.threshold_window = 1000

        # Logger
        self.logger = logging.getLogger(__name__)

        self._initialize_models()

    def _initialize_models(self):
        """Initialize anomaly detection models."""
        try:
            # Isolation Forest
            self.models['isolation_forest'] = IsolationForest(
                contamination=self.contamination,
                random_state=42,
                n_estimators=100
            )

            # Local Outlier Factor
            self.models['local_outlier_factor'] = LOF(
                contamination=self.contamination,
                n_neighbors=20
            )

            # AutoEncoder
            self.models['autoencoder'] = AutoEncoder(
                contamination=self.contamination,
                epochs=100,
                batch_size=32,
                hidden_neurons=[64, 32, 16, 32, 64]
            )

            # K-Nearest Neighbors
            self.models['knn'] = KNN(
                contamination=self.contamination,
                n_neighbors=10
            )

            self.logger.info("Anomaly detection models initialized successfully")

        except Exception as e:
            self.logger.error(f"Error initializing models: {e}")
            raise

    def add_metrics(self, metrics: SystemMetrics) -> Optional[AnomalyResult]:
        """
        Add new system metrics and analyze for anomalies.

        Args:
            metrics: System metrics to analyze

        Returns:
            AnomalyResult if analysis performed, None if not enough data
        """
        try:
            # Add to buffer
            self.metrics_buffer.append(metrics)

            # Maintain buffer size
            if len(self.metrics_buffer) > self.threshold_window:
                self.metrics_buffer.pop(0)

            # Check if we have enough data for analysis
            if len(self.metrics_buffer) < self.window_size:
                return None

            # Perform anomaly detection
            return self._analyze_current_window()

        except Exception as e:
            self.logger.error(f"Error adding metrics: {e}")
            return None

    def _analyze_current_window(self) -> AnomalyResult:
        """Analyze current window for anomalies."""
        try:
            # Extract features from current window
            features = self._extract_features()

            # Get latest metrics for analysis
            current_metrics = features[-1:]

            # Scale features
            if not hasattr(self.scaler, 'scale_'):
                features_scaled = self.scaler.fit_transform(features)
            else:
                features_scaled = self.scaler.transform(features)

            current_scaled = features_scaled[-1:]

            # Apply PCA if needed
            if features_scaled.shape[1] > 10:
                if not hasattr(self.pca, 'components_'):
                    features_pca = self.pca.fit_transform(features_scaled)
                else:
                    features_pca = self.pca.transform(features_scaled)
                current_scaled = features_pca[-1:]

            # Ensemble anomaly detection
            anomaly_scores = {}
            anomaly_labels = {}

            # Get recent data for training (if needed)
            recent_data = features_scaled[-self.window_size:]

            for name, model in self.models.items():
                try:
                    # Train/fit model on recent data
                    if name == 'isolation_forest':
                        model.fit(recent_data)
                        score = model.decision_function(current_scaled)[0]
                        label = model.predict(current_scaled)[0] == -1
                    else:
                        model.fit(recent_data)
                        score = model.decision_function(current_scaled)[0]
                        label = model.predict(current_scaled)[0] == 1

                    anomaly_scores[name] = score
                    anomaly_labels[name] = label

                except Exception as e:
                    self.logger.warning(f"Error with {name} model: {e}")
                    continue

            # Calculate ensemble results
            ensemble_score = self._calculate_ensemble_score(anomaly_scores)
            ensemble_label = self._calculate_ensemble_label(anomaly_labels)
            confidence = self._calculate_confidence(anomaly_scores)

            # Feature importance analysis
            feature_importance = self._calculate_feature_importance(
                current_metrics, anomaly_scores
            )

            # Update adaptive thresholds
            self._update_adaptive_thresholds(ensemble_score)

            # Create result
            result = AnomalyResult(
                timestamp=self.metrics_buffer[-1].timestamp,
                anomaly_score=ensemble_score,
                is_anomaly=ensemble_label,
                confidence=confidence,
                feature_importance=feature_importance,
                algorithm_used="ensemble",
                metadata={
                    'individual_scores': anomaly_scores,
                    'individual_labels': anomaly_labels,
                    'window_size': len(self.metrics_buffer),
                    'features_count': features.shape[1]
                }
            )

            # Store in history
            self.anomaly_history.append(result)
            if len(self.anomaly_history) > self.threshold_window:
                self.anomaly_history.pop(0)

            return result

        except Exception as e:
            self.logger.error(f"Error in anomaly analysis: {e}")
            raise

    def _extract_features(self) -> np.ndarray:
        """Extract feature matrix from metrics buffer."""
        features = []

        for metrics in self.metrics_buffer[-self.window_size:]:
            feature_vector = [
                metrics.cpu_usage,
                metrics.memory_usage,
                metrics.disk_io,
                metrics.network_io,
                metrics.response_time,
                metrics.error_rate,
                metrics.throughput,
                metrics.active_connections,
                metrics.queue_depth
            ]

            # Add custom metrics if available
            if metrics.custom_metrics:
                feature_vector.extend(metrics.custom_metrics.values())

            features.append(feature_vector)

        return np.array(features)

    def _calculate_ensemble_score(self, scores: Dict[str, float]) -> float:
        """Calculate weighted ensemble anomaly score."""
        if not scores:
            return 0.0

        weighted_sum = 0.0
        total_weight = 0.0

        for name, score in scores.items():
            weight = self.ensemble_weights.get(name, 0.25)
            weighted_sum += score * weight
            total_weight += weight

        return weighted_sum / total_weight if total_weight > 0 else 0.0

    def _calculate_ensemble_label(self, labels: Dict[str, bool]) -> bool:
        """Calculate ensemble anomaly label (majority voting)."""
        if not labels:
            return False

        anomaly_count = sum(labels.values())
        return anomaly_count > len(labels) / 2

    def _calculate_confidence(self, scores: Dict[str, float]) -> float:
        """Calculate confidence in anomaly detection."""
        if not scores:
            return 0.0

        score_values = list(scores.values())
        if len(score_values) == 1:
            return abs(score_values[0])

        # Use standard deviation as confidence measure
        std_dev = np.std(score_values)
        mean_score = np.mean(score_values)

        # Higher agreement (lower std) = higher confidence
        confidence = 1.0 - min(std_dev / (abs(mean_score) + 1e-8), 1.0)
        return max(0.0, min(1.0, confidence))

    def _calculate_feature_importance(self,
                                    current_metrics: np.ndarray,
                                    scores: Dict[str, float]) -> Dict[str, float]:
        """Calculate feature importance for anomaly detection."""
        feature_names = [
            'cpu_usage', 'memory_usage', 'disk_io', 'network_io',
            'response_time', 'error_rate', 'throughput',
            'active_connections', 'queue_depth'
        ]

        # Simple approach: use variance from historical mean
        if len(self.metrics_buffer) < 10:
            return {name: 1.0 / len(feature_names) for name in feature_names}

        try:
            # Calculate historical statistics
            historical_features = self._extract_features()[:-1]  # Exclude current
            historical_mean = np.mean(historical_features, axis=0)
            historical_std = np.std(historical_features, axis=0)

            # Calculate deviation from historical norm
            current_features = current_metrics[0]
            deviations = np.abs(current_features - historical_mean) / (historical_std + 1e-8)

            # Normalize to probabilities
            total_deviation = np.sum(deviations)
            if total_deviation > 0:
                importances = deviations / total_deviation
            else:
                importances = np.ones(len(feature_names)) / len(feature_names)

            return dict(zip(feature_names, importances))

        except Exception as e:
            self.logger.warning(f"Error calculating feature importance: {e}")
            return {name: 1.0 / len(feature_names) for name in feature_names}

    def _update_adaptive_thresholds(self, score: float):
        """Update adaptive anomaly thresholds."""
        if 'scores' not in self.adaptive_thresholds:
            self.adaptive_thresholds['scores'] = []

        self.adaptive_thresholds['scores'].append(score)

        # Maintain window size
        if len(self.adaptive_thresholds['scores']) > self.threshold_window:
            self.adaptive_thresholds['scores'].pop(0)

        # Calculate percentile-based thresholds
        scores = self.adaptive_thresholds['scores']
        if len(scores) >= 50:  # Minimum data for reliable thresholds
            self.adaptive_thresholds['p95'] = np.percentile(scores, 95)
            self.adaptive_thresholds['p99'] = np.percentile(scores, 99)
            self.adaptive_thresholds['mean'] = np.mean(scores)
            self.adaptive_thresholds['std'] = np.std(scores)

    def get_anomaly_threshold(self, severity: str = 'medium') -> float:
        """Get adaptive anomaly threshold for given severity."""
        if 'p95' not in self.adaptive_thresholds:
            # Default thresholds
            return {'low': 0.3, 'medium': 0.5, 'high': 0.7}.get(severity, 0.5)

        thresholds = {
            'low': self.adaptive_thresholds['p95'],
            'medium': self.adaptive_thresholds['p99'],
            'high': self.adaptive_thresholds['p99'] + self.adaptive_thresholds['std']
        }

        return thresholds.get(severity, self.adaptive_thresholds['p99'])

    def get_system_health_score(self) -> Dict[str, Any]:
        """Calculate overall system health score."""
        if len(self.anomaly_history) < 10:
            return {
                'health_score': 1.0,
                'status': 'healthy',
                'confidence': 0.5,
                'recent_anomalies': 0
            }

        # Analyze recent anomalies
        recent_window = 50
        recent_anomalies = self.anomaly_history[-recent_window:]

        anomaly_count = sum(1 for a in recent_anomalies if a.is_anomaly)
        anomaly_rate = anomaly_count / len(recent_anomalies)

        # Calculate health score (inverse of anomaly rate)
        health_score = max(0.0, 1.0 - (anomaly_rate * 2))  # Amplify anomaly impact

        # Determine status
        if health_score >= 0.8:
            status = 'healthy'
        elif health_score >= 0.6:
            status = 'warning'
        elif health_score >= 0.4:
            status = 'degraded'
        else:
            status = 'critical'

        # Calculate confidence based on data volume and consistency
        confidence = min(1.0, len(self.anomaly_history) / 100)

        return {
            'health_score': health_score,
            'status': status,
            'confidence': confidence,
            'recent_anomalies': anomaly_count,
            'anomaly_rate': anomaly_rate,
            'total_analyzed': len(self.anomaly_history)
        }

    def save_model(self, filepath: str):
        """Save trained models and scaler."""
        try:
            model_data = {
                'models': self.models,
                'scaler': self.scaler,
                'pca': self.pca,
                'adaptive_thresholds': self.adaptive_thresholds,
                'ensemble_weights': self.ensemble_weights,
                'window_size': self.window_size,
                'contamination': self.contamination
            }

            joblib.dump(model_data, filepath)
            self.logger.info(f"Model saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Error saving model: {e}")
            raise

    def load_model(self, filepath: str):
        """Load trained models and scaler."""
        try:
            model_data = joblib.load(filepath)

            self.models = model_data['models']
            self.scaler = model_data['scaler']
            self.pca = model_data['pca']
            self.adaptive_thresholds = model_data['adaptive_thresholds']
            self.ensemble_weights = model_data['ensemble_weights']
            self.window_size = model_data['window_size']
            self.contamination = model_data['contamination']

            self.logger.info(f"Model loaded from {filepath}")

        except Exception as e:
            self.logger.error(f"Error loading model: {e}")
            raise

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive analysis statistics."""
        return {
            'buffer_size': len(self.metrics_buffer),
            'anomaly_history_size': len(self.anomaly_history),
            'window_size': self.window_size,
            'contamination': self.contamination,
            'ensemble_weights': self.ensemble_weights,
            'adaptive_thresholds': self.adaptive_thresholds,
            'models_initialized': len(self.models),
            'health_score': self.get_system_health_score()
        }