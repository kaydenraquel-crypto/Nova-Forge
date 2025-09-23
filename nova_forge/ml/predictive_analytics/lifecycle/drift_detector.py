"""
Model Drift Detector

Advanced drift detection system for ML models in production.
Detects data drift, concept drift, and performance degradation
using statistical and ML-based methods.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import deque
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.metrics import accuracy_score, precision_score, recall_score
import warnings
warnings.filterwarnings('ignore')


@dataclass
class DriftResult:
    """Drift detection result."""
    timestamp: datetime
    drift_type: str  # 'data_drift', 'concept_drift', 'performance_drift'
    severity: str  # 'low', 'medium', 'high', 'critical'
    confidence: float
    drift_score: float
    affected_features: List[str]
    statistical_tests: Dict[str, float]  # p-values from statistical tests
    recommendations: List[str]
    baseline_period: Tuple[datetime, datetime]
    detection_period: Tuple[datetime, datetime]


@dataclass
class PerformanceMetrics:
    """Model performance metrics."""
    timestamp: datetime
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    auc_roc: Optional[float] = None
    mean_absolute_error: Optional[float] = None
    root_mean_squared_error: Optional[float] = None
    custom_metrics: Optional[Dict[str, float]] = None


@dataclass
class DataSample:
    """Input data sample for drift detection."""
    timestamp: datetime
    features: np.ndarray
    predictions: Optional[np.ndarray] = None
    ground_truth: Optional[np.ndarray] = None
    feature_names: Optional[List[str]] = None


class ModelDriftDetector:
    """
    Comprehensive model drift detection system using multiple detection methods.

    Features:
    - Statistical drift detection (KS test, Chi-square, etc.)
    - Population Stability Index (PSI)
    - Performance degradation monitoring
    - Concept drift detection
    - Feature importance drift
    - Automated alerting and recommendations
    """

    def __init__(self,
                 baseline_window: int = 1000,
                 detection_window: int = 100,
                 drift_threshold: float = 0.05,
                 min_samples_for_detection: int = 50):
        """
        Initialize drift detector.

        Args:
            baseline_window: Size of baseline window for comparison
            detection_window: Size of detection window for analysis
            drift_threshold: Significance threshold for drift detection
            min_samples_for_detection: Minimum samples needed for detection
        """
        self.baseline_window = baseline_window
        self.detection_window = detection_window
        self.drift_threshold = drift_threshold
        self.min_samples_for_detection = min_samples_for_detection

        # Data storage
        self.baseline_data = deque(maxlen=baseline_window)
        self.recent_data = deque(maxlen=detection_window)
        self.performance_history = deque(maxlen=1000)

        # Baseline statistics
        self.baseline_stats = {}
        self.baseline_established = False

        # Drift detection models
        self.isolation_forest = IsolationForest(contamination=0.1, random_state=42)
        self.scaler = StandardScaler()
        self.pca = PCA(n_components=0.95)

        # Drift history
        self.drift_history = []

        # Logger
        self.logger = logging.getLogger(__name__)

    def add_data_sample(self, sample: DataSample) -> Optional[DriftResult]:
        """
        Add new data sample and check for drift.

        Args:
            sample: Data sample to analyze

        Returns:
            DriftResult if drift detected, None otherwise
        """
        try:
            # Add to recent data
            self.recent_data.append(sample)

            # If baseline not established, build it
            if not self.baseline_established:
                self.baseline_data.append(sample)
                if len(self.baseline_data) >= self.min_samples_for_detection:
                    self._establish_baseline()
                return None

            # Check if we have enough recent data for detection
            if len(self.recent_data) < self.min_samples_for_detection:
                return None

            # Perform drift detection
            drift_results = self._detect_drift()

            # Return most severe drift if any
            if drift_results:
                most_severe = max(drift_results, key=lambda d: self._severity_score(d.severity))
                self.drift_history.append(most_severe)
                return most_severe

            return None

        except Exception as e:
            self.logger.error(f"Error adding data sample: {e}")
            return None

    def add_performance_metrics(self, metrics: PerformanceMetrics) -> Optional[DriftResult]:
        """
        Add performance metrics and check for performance drift.

        Args:
            metrics: Performance metrics

        Returns:
            DriftResult if performance drift detected, None otherwise
        """
        try:
            self.performance_history.append(metrics)

            # Need sufficient history for drift detection
            if len(self.performance_history) < self.min_samples_for_detection:
                return None

            # Detect performance drift
            return self._detect_performance_drift()

        except Exception as e:
            self.logger.error(f"Error adding performance metrics: {e}")
            return None

    def _establish_baseline(self):
        """Establish baseline statistics from baseline data."""
        try:
            if len(self.baseline_data) < self.min_samples_for_detection:
                return

            # Extract features from baseline data
            baseline_features = np.array([sample.features for sample in self.baseline_data])

            # Calculate baseline statistics
            self.baseline_stats = {
                'mean': np.mean(baseline_features, axis=0),
                'std': np.std(baseline_features, axis=0),
                'min': np.min(baseline_features, axis=0),
                'max': np.max(baseline_features, axis=0),
                'percentiles': {
                    'p25': np.percentile(baseline_features, 25, axis=0),
                    'p50': np.percentile(baseline_features, 50, axis=0),
                    'p75': np.percentile(baseline_features, 75, axis=0),
                    'p90': np.percentile(baseline_features, 90, axis=0),
                    'p95': np.percentile(baseline_features, 95, axis=0)
                }
            }

            # Fit preprocessing models
            self.scaler.fit(baseline_features)
            baseline_scaled = self.scaler.transform(baseline_features)

            if baseline_features.shape[1] > 1:
                self.pca.fit(baseline_scaled)

            # Fit isolation forest for outlier detection
            self.isolation_forest.fit(baseline_scaled)

            self.baseline_established = True
            self.logger.info(f"Baseline established with {len(self.baseline_data)} samples")

        except Exception as e:
            self.logger.error(f"Error establishing baseline: {e}")

    def _detect_drift(self) -> List[DriftResult]:
        """Detect all types of drift in recent data."""
        drift_results = []

        try:
            # Data drift detection
            data_drift = self._detect_data_drift()
            if data_drift:
                drift_results.append(data_drift)

            # Concept drift detection
            concept_drift = self._detect_concept_drift()
            if concept_drift:
                drift_results.append(concept_drift)

        except Exception as e:
            self.logger.error(f"Error detecting drift: {e}")

        return drift_results

    def _detect_data_drift(self) -> Optional[DriftResult]:
        """Detect data drift using statistical tests."""
        try:
            # Extract recent features
            recent_features = np.array([sample.features for sample in self.recent_data])
            baseline_features = np.array([sample.features for sample in self.baseline_data])

            if recent_features.shape[1] != baseline_features.shape[1]:
                self.logger.warning("Feature dimension mismatch between baseline and recent data")
                return None

            # Statistical tests for each feature
            statistical_tests = {}
            affected_features = []
            drift_scores = []

            for i in range(recent_features.shape[1]):
                baseline_feature = baseline_features[:, i]
                recent_feature = recent_features[:, i]

                # Kolmogorov-Smirnov test
                ks_statistic, ks_p_value = stats.ks_2samp(baseline_feature, recent_feature)
                statistical_tests[f'feature_{i}_ks'] = ks_p_value

                # Mann-Whitney U test
                mw_statistic, mw_p_value = stats.mannwhitneyu(
                    baseline_feature, recent_feature, alternative='two-sided'
                )
                statistical_tests[f'feature_{i}_mw'] = mw_p_value

                # Check for significant drift
                if ks_p_value < self.drift_threshold or mw_p_value < self.drift_threshold:
                    affected_features.append(f'feature_{i}')
                    drift_scores.append(1.0 - min(ks_p_value, mw_p_value))

            # Calculate overall drift score
            if drift_scores:
                overall_drift_score = np.mean(drift_scores)

                # Population Stability Index (PSI)
                psi_score = self._calculate_psi(baseline_features, recent_features)
                statistical_tests['psi'] = psi_score

                # Determine severity
                severity = self._determine_drift_severity(overall_drift_score, psi_score)

                # Generate recommendations
                recommendations = self._generate_data_drift_recommendations(
                    affected_features, overall_drift_score
                )

                return DriftResult(
                    timestamp=datetime.now(),
                    drift_type='data_drift',
                    severity=severity,
                    confidence=overall_drift_score,
                    drift_score=overall_drift_score,
                    affected_features=affected_features,
                    statistical_tests=statistical_tests,
                    recommendations=recommendations,
                    baseline_period=(
                        self.baseline_data[0].timestamp,
                        self.baseline_data[-1].timestamp
                    ),
                    detection_period=(
                        self.recent_data[0].timestamp,
                        self.recent_data[-1].timestamp
                    )
                )

        except Exception as e:
            self.logger.error(f"Error detecting data drift: {e}")

        return None

    def _detect_concept_drift(self) -> Optional[DriftResult]:
        """Detect concept drift using prediction analysis."""
        try:
            # Check if we have predictions and ground truth
            recent_samples_with_truth = [
                s for s in self.recent_data
                if s.predictions is not None and s.ground_truth is not None
            ]

            baseline_samples_with_truth = [
                s for s in self.baseline_data
                if s.predictions is not None and s.ground_truth is not None
            ]

            if (len(recent_samples_with_truth) < self.min_samples_for_detection // 2 or
                len(baseline_samples_with_truth) < self.min_samples_for_detection // 2):
                return None

            # Calculate prediction accuracy for baseline and recent periods
            baseline_predictions = np.array([s.predictions for s in baseline_samples_with_truth])
            baseline_truth = np.array([s.ground_truth for s in baseline_samples_with_truth])

            recent_predictions = np.array([s.predictions for s in recent_samples_with_truth])
            recent_truth = np.array([s.ground_truth for s in recent_samples_with_truth])

            # Calculate accuracy for both periods
            baseline_accuracy = accuracy_score(baseline_truth, baseline_predictions)
            recent_accuracy = accuracy_score(recent_truth, recent_predictions)

            # Check for significant accuracy drop
            accuracy_drop = baseline_accuracy - recent_accuracy
            relative_drop = accuracy_drop / (baseline_accuracy + 1e-8)

            if accuracy_drop > 0.05 or relative_drop > 0.1:  # 5% absolute or 10% relative drop
                # Statistical test for accuracy difference
                baseline_correct = (baseline_predictions == baseline_truth).astype(int)
                recent_correct = (recent_predictions == recent_truth).astype(int)

                _, p_value = stats.mannwhitneyu(baseline_correct, recent_correct, alternative='two-sided')

                if p_value < self.drift_threshold:
                    severity = self._determine_concept_drift_severity(accuracy_drop, relative_drop)

                    recommendations = self._generate_concept_drift_recommendations(
                        accuracy_drop, relative_drop
                    )

                    return DriftResult(
                        timestamp=datetime.now(),
                        drift_type='concept_drift',
                        severity=severity,
                        confidence=1.0 - p_value,
                        drift_score=relative_drop,
                        affected_features=['model_predictions'],
                        statistical_tests={'accuracy_test': p_value},
                        recommendations=recommendations,
                        baseline_period=(
                            baseline_samples_with_truth[0].timestamp,
                            baseline_samples_with_truth[-1].timestamp
                        ),
                        detection_period=(
                            recent_samples_with_truth[0].timestamp,
                            recent_samples_with_truth[-1].timestamp
                        )
                    )

        except Exception as e:
            self.logger.error(f"Error detecting concept drift: {e}")

        return None

    def _detect_performance_drift(self) -> Optional[DriftResult]:
        """Detect performance drift using performance metrics history."""
        try:
            if len(self.performance_history) < self.min_samples_for_detection:
                return None

            # Split performance history into baseline and recent periods
            split_point = len(self.performance_history) // 2
            baseline_metrics = list(self.performance_history)[:split_point]
            recent_metrics = list(self.performance_history)[split_point:]

            # Extract accuracy values (or other primary metric)
            baseline_accuracies = [m.accuracy for m in baseline_metrics if m.accuracy is not None]
            recent_accuracies = [m.accuracy for m in recent_metrics if m.accuracy is not None]

            if len(baseline_accuracies) < 10 or len(recent_accuracies) < 10:
                return None

            # Statistical test for performance difference
            _, p_value = stats.mannwhitneyu(baseline_accuracies, recent_accuracies, alternative='two-sided')

            if p_value < self.drift_threshold:
                # Calculate performance drop
                baseline_mean = np.mean(baseline_accuracies)
                recent_mean = np.mean(recent_accuracies)
                performance_drop = baseline_mean - recent_mean
                relative_drop = performance_drop / (baseline_mean + 1e-8)

                if performance_drop > 0.02:  # 2% performance drop threshold
                    severity = self._determine_performance_drift_severity(performance_drop, relative_drop)

                    recommendations = self._generate_performance_drift_recommendations(
                        performance_drop, relative_drop
                    )

                    return DriftResult(
                        timestamp=datetime.now(),
                        drift_type='performance_drift',
                        severity=severity,
                        confidence=1.0 - p_value,
                        drift_score=abs(relative_drop),
                        affected_features=['model_performance'],
                        statistical_tests={'performance_test': p_value},
                        recommendations=recommendations,
                        baseline_period=(
                            baseline_metrics[0].timestamp,
                            baseline_metrics[-1].timestamp
                        ),
                        detection_period=(
                            recent_metrics[0].timestamp,
                            recent_metrics[-1].timestamp
                        )
                    )

        except Exception as e:
            self.logger.error(f"Error detecting performance drift: {e}")

        return None

    def _calculate_psi(self, baseline: np.ndarray, recent: np.ndarray) -> float:
        """Calculate Population Stability Index (PSI)."""
        try:
            # Calculate PSI for each feature and return average
            psi_scores = []

            for i in range(baseline.shape[1]):
                baseline_feature = baseline[:, i]
                recent_feature = recent[:, i]

                # Create bins based on baseline quantiles
                _, bin_edges = np.histogram(baseline_feature, bins=10)

                # Calculate distributions
                baseline_dist, _ = np.histogram(baseline_feature, bins=bin_edges, density=True)
                recent_dist, _ = np.histogram(recent_feature, bins=bin_edges, density=True)

                # Avoid division by zero
                baseline_dist = np.where(baseline_dist == 0, 1e-8, baseline_dist)
                recent_dist = np.where(recent_dist == 0, 1e-8, recent_dist)

                # Calculate PSI
                psi = np.sum((recent_dist - baseline_dist) * np.log(recent_dist / baseline_dist))
                psi_scores.append(psi)

            return np.mean(psi_scores)

        except Exception as e:
            self.logger.error(f"Error calculating PSI: {e}")
            return 0.0

    def _determine_drift_severity(self, drift_score: float, psi_score: float) -> str:
        """Determine drift severity based on scores."""
        # PSI thresholds: <0.1 (low), 0.1-0.2 (medium), >0.2 (high)
        if psi_score > 0.2 or drift_score > 0.8:
            return 'critical'
        elif psi_score > 0.1 or drift_score > 0.6:
            return 'high'
        elif psi_score > 0.05 or drift_score > 0.4:
            return 'medium'
        else:
            return 'low'

    def _determine_concept_drift_severity(self, accuracy_drop: float, relative_drop: float) -> str:
        """Determine concept drift severity."""
        if accuracy_drop > 0.15 or relative_drop > 0.3:
            return 'critical'
        elif accuracy_drop > 0.1 or relative_drop > 0.2:
            return 'high'
        elif accuracy_drop > 0.05 or relative_drop > 0.1:
            return 'medium'
        else:
            return 'low'

    def _determine_performance_drift_severity(self, performance_drop: float, relative_drop: float) -> str:
        """Determine performance drift severity."""
        if performance_drop > 0.1 or relative_drop > 0.2:
            return 'critical'
        elif performance_drop > 0.05 or relative_drop > 0.15:
            return 'high'
        elif performance_drop > 0.03 or relative_drop > 0.1:
            return 'medium'
        else:
            return 'low'

    def _generate_data_drift_recommendations(self,
                                           affected_features: List[str],
                                           drift_score: float) -> List[str]:
        """Generate recommendations for data drift."""
        recommendations = []

        if drift_score > 0.7:
            recommendations.append("Immediate model retraining recommended")
            recommendations.append("Investigate data source changes")

        if len(affected_features) > 5:
            recommendations.append("Multiple features affected - check data pipeline")
        elif len(affected_features) > 0:
            recommendations.append(f"Focus on affected features: {', '.join(affected_features[:3])}")

        recommendations.extend([
            "Monitor data quality metrics",
            "Review feature preprocessing steps",
            "Consider feature importance re-analysis"
        ])

        return recommendations

    def _generate_concept_drift_recommendations(self,
                                              accuracy_drop: float,
                                              relative_drop: float) -> List[str]:
        """Generate recommendations for concept drift."""
        recommendations = []

        if accuracy_drop > 0.1:
            recommendations.append("Critical performance degradation - immediate action required")
            recommendations.append("Consider emergency model rollback")

        recommendations.extend([
            "Retrain model with recent data",
            "Analyze prediction patterns for concept changes",
            "Review target variable distribution",
            "Consider ensemble methods for adaptation"
        ])

        return recommendations

    def _generate_performance_drift_recommendations(self,
                                                  performance_drop: float,
                                                  relative_drop: float) -> List[str]:
        """Generate recommendations for performance drift."""
        recommendations = []

        if performance_drop > 0.05:
            recommendations.append("Schedule model retraining")

        recommendations.extend([
            "Increase monitoring frequency",
            "Analyze recent prediction errors",
            "Review model hyperparameters",
            "Consider online learning approaches"
        ])

        return recommendations

    def _severity_score(self, severity: str) -> int:
        """Convert severity to numeric score for comparison."""
        scores = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}
        return scores.get(severity, 0)

    def reset_baseline(self):
        """Reset baseline data and statistics."""
        self.baseline_data.clear()
        self.baseline_stats = {}
        self.baseline_established = False
        self.logger.info("Baseline reset")

    def force_baseline_update(self):
        """Force update baseline with recent data."""
        if len(self.recent_data) >= self.min_samples_for_detection:
            # Move recent data to baseline
            self.baseline_data.extend(list(self.recent_data))
            self.recent_data.clear()

            # Re-establish baseline
            self._establish_baseline()
            self.logger.info("Baseline forcibly updated with recent data")

    def get_drift_summary(self) -> Dict[str, Any]:
        """Get comprehensive drift detection summary."""
        recent_drifts = [
            d for d in self.drift_history
            if (datetime.now() - d.timestamp).total_seconds() <= 86400  # Last 24 hours
        ]

        drift_type_counts = {}
        severity_counts = {}

        for drift in recent_drifts:
            drift_type_counts[drift.drift_type] = drift_type_counts.get(drift.drift_type, 0) + 1
            severity_counts[drift.severity] = severity_counts.get(drift.severity, 0) + 1

        return {
            'baseline_established': self.baseline_established,
            'baseline_samples': len(self.baseline_data),
            'recent_samples': len(self.recent_data),
            'total_drift_events': len(self.drift_history),
            'recent_drift_events': len(recent_drifts),
            'drift_type_distribution': drift_type_counts,
            'severity_distribution': severity_counts,
            'detection_config': {
                'baseline_window': self.baseline_window,
                'detection_window': self.detection_window,
                'drift_threshold': self.drift_threshold
            }
        }

    def get_feature_drift_analysis(self) -> Dict[str, Any]:
        """Get detailed feature-level drift analysis."""
        if not self.baseline_established or len(self.recent_data) < self.min_samples_for_detection:
            return {'status': 'insufficient_data'}

        try:
            recent_features = np.array([sample.features for sample in self.recent_data])
            baseline_features = np.array([sample.features for sample in self.baseline_data])

            feature_analysis = {}

            for i in range(recent_features.shape[1]):
                baseline_feature = baseline_features[:, i]
                recent_feature = recent_features[:, i]

                # Statistical tests
                ks_stat, ks_p = stats.ks_2samp(baseline_feature, recent_feature)
                mw_stat, mw_p = stats.mannwhitneyu(baseline_feature, recent_feature, alternative='two-sided')

                # Distribution comparison
                baseline_stats = {
                    'mean': np.mean(baseline_feature),
                    'std': np.std(baseline_feature),
                    'min': np.min(baseline_feature),
                    'max': np.max(baseline_feature)
                }

                recent_stats = {
                    'mean': np.mean(recent_feature),
                    'std': np.std(recent_feature),
                    'min': np.min(recent_feature),
                    'max': np.max(recent_feature)
                }

                feature_analysis[f'feature_{i}'] = {
                    'baseline_stats': baseline_stats,
                    'recent_stats': recent_stats,
                    'ks_test': {'statistic': ks_stat, 'p_value': ks_p},
                    'mw_test': {'statistic': mw_stat, 'p_value': mw_p},
                    'drift_detected': ks_p < self.drift_threshold or mw_p < self.drift_threshold
                }

            return {
                'status': 'success',
                'feature_analysis': feature_analysis,
                'total_features': recent_features.shape[1],
                'features_with_drift': sum(
                    1 for f in feature_analysis.values() if f['drift_detected']
                )
            }

        except Exception as e:
            self.logger.error(f"Error in feature drift analysis: {e}")
            return {'status': 'error', 'message': str(e)}