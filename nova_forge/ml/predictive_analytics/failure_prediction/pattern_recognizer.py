"""
Failure Pattern Recognizer

Advanced ML-based failure pattern recognition system for Nova Forge.
Identifies patterns leading to system failures and predicts potential
failure scenarios using ensemble machine learning techniques.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import defaultdict, deque
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.cluster import DBSCAN
from sklearn.metrics import accuracy_score, precision_score, recall_score
import joblib


@dataclass
class SystemState:
    """System state snapshot for failure analysis."""
    timestamp: datetime
    service_name: str
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    network_io: float
    response_time: float
    error_rate: float
    throughput: float
    queue_depth: int
    active_connections: int
    heap_usage: Optional[float] = None
    gc_frequency: Optional[float] = None
    thread_count: Optional[int] = None
    database_connections: Optional[int] = None
    cache_hit_rate: Optional[float] = None


@dataclass
class FailureEvent:
    """Failure event data container."""
    timestamp: datetime
    service_name: str
    failure_type: str  # 'crash', 'timeout', 'resource_exhaustion', 'cascade'
    severity: str  # 'minor', 'major', 'critical'
    duration: float  # seconds
    affected_users: int
    root_cause: Optional[str] = None
    recovery_time: Optional[float] = None


@dataclass
class FailurePattern:
    """Identified failure pattern."""
    pattern_id: str
    pattern_type: str
    confidence: float
    preconditions: Dict[str, Any]
    leading_indicators: List[str]
    typical_duration: float
    mitigation_strategies: List[str]
    historical_frequency: float


@dataclass
class FailurePrediction:
    """Failure prediction result."""
    timestamp: datetime
    service_name: str
    predicted_failure_type: str
    probability: float
    time_to_failure: Optional[float]  # seconds
    confidence: float
    contributing_factors: Dict[str, float]
    recommended_actions: List[str]
    pattern_match: Optional[FailurePattern] = None


class FailurePatternRecognizer:
    """
    Advanced failure pattern recognition system using machine learning
    to identify and predict system failures.

    Features:
    - Multi-service failure pattern learning
    - Real-time failure prediction
    - Cascade failure detection
    - Root cause analysis
    - Mitigation recommendation
    """

    def __init__(self,
                 history_window: int = 7200,  # 2 hours
                 pattern_threshold: float = 0.8,
                 min_pattern_occurrences: int = 3):
        """
        Initialize failure pattern recognizer.

        Args:
            history_window: Window size for pattern analysis (seconds)
            pattern_threshold: Minimum confidence for pattern recognition
            min_pattern_occurrences: Minimum occurrences to consider a pattern
        """
        self.history_window = history_window
        self.pattern_threshold = pattern_threshold
        self.min_pattern_occurrences = min_pattern_occurrences

        # Data storage
        self.system_states = defaultdict(lambda: deque(maxlen=1000))
        self.failure_events = []
        self.identified_patterns = {}

        # ML Models
        self.failure_classifier = RandomForestClassifier(
            n_estimators=100,
            random_state=42,
            class_weight='balanced'
        )
        self.severity_predictor = GradientBoostingClassifier(
            n_estimators=100,
            random_state=42
        )

        # Preprocessing
        self.scaler = StandardScaler()
        self.label_encoder = LabelEncoder()

        # Pattern clustering
        self.pattern_clusterer = DBSCAN(eps=0.3, min_samples=3)

        # Training data
        self.training_features = []
        self.training_labels = []
        self.model_trained = False

        # Logger
        self.logger = logging.getLogger(__name__)

    def add_system_state(self, state: SystemState):
        """Add system state observation for pattern analysis."""
        try:
            # Add to service-specific history
            self.system_states[state.service_name].append(state)

            # Clean old data
            self._clean_old_data()

            # Analyze for pre-failure patterns if we have recent failures
            self._analyze_pre_failure_patterns(state)

        except Exception as e:
            self.logger.error(f"Error adding system state: {e}")

    def add_failure_event(self, failure: FailureEvent):
        """Add failure event for pattern learning."""
        try:
            self.failure_events.append(failure)

            # Extract training data from pre-failure period
            self._extract_training_data(failure)

            # Update pattern recognition if enough data
            if len(self.training_features) >= 50:
                self._update_pattern_models()

            # Identify new patterns
            self._identify_failure_patterns()

        except Exception as e:
            self.logger.error(f"Error adding failure event: {e}")

    def predict_failure(self, current_state: SystemState) -> Optional[FailurePrediction]:
        """
        Predict potential failure based on current system state.

        Args:
            current_state: Current system state

        Returns:
            FailurePrediction if failure is likely, None otherwise
        """
        try:
            if not self.model_trained:
                return None

            # Extract features from current state
            features = self._extract_features_from_state(current_state)
            if features is None:
                return None

            # Scale features
            features_scaled = self.scaler.transform([features])

            # Predict failure probability
            failure_proba = self.failure_classifier.predict_proba(features_scaled)[0]
            max_proba_idx = np.argmax(failure_proba)
            max_probability = failure_proba[max_proba_idx]

            # Only predict if probability is significant
            if max_probability < 0.3:
                return None

            # Get failure type
            failure_types = self.failure_classifier.classes_
            predicted_type = failure_types[max_proba_idx]

            # Predict severity
            severity_proba = self.severity_predictor.predict_proba(features_scaled)[0]
            severity_classes = self.severity_predictor.classes_
            predicted_severity = severity_classes[np.argmax(severity_proba)]

            # Calculate feature importance for explanation
            feature_importance = self._calculate_feature_importance(features)

            # Find matching patterns
            pattern_match = self._find_matching_pattern(current_state, predicted_type)

            # Estimate time to failure
            time_to_failure = self._estimate_time_to_failure(current_state, predicted_type)

            # Generate recommendations
            recommendations = self._generate_recommendations(
                current_state, predicted_type, feature_importance
            )

            return FailurePrediction(
                timestamp=current_state.timestamp,
                service_name=current_state.service_name,
                predicted_failure_type=predicted_type,
                probability=max_probability,
                time_to_failure=time_to_failure,
                confidence=max_probability * 0.9,  # Slightly conservative
                contributing_factors=feature_importance,
                recommended_actions=recommendations,
                pattern_match=pattern_match
            )

        except Exception as e:
            self.logger.error(f"Error predicting failure: {e}")
            return None

    def _clean_old_data(self):
        """Clean old system states outside the history window."""
        cutoff_time = datetime.now() - timedelta(seconds=self.history_window * 2)

        for service_name in self.system_states:
            states = self.system_states[service_name]
            # Remove old states
            while states and states[0].timestamp < cutoff_time:
                states.popleft()

        # Clean old failure events
        self.failure_events = [
            f for f in self.failure_events
            if f.timestamp > cutoff_time
        ]

    def _analyze_pre_failure_patterns(self, current_state: SystemState):
        """Analyze current state for pre-failure patterns."""
        try:
            # Get recent states for this service
            recent_states = list(self.system_states[current_state.service_name])[-20:]

            if len(recent_states) < 10:
                return

            # Extract features for pattern matching
            features = []
            for state in recent_states:
                feature_vector = self._extract_features_from_state(state)
                if feature_vector:
                    features.append(feature_vector)

            if len(features) < 5:
                return

            # Check against known patterns
            for pattern_id, pattern in self.identified_patterns.items():
                if pattern.pattern_type == 'pre_failure':
                    similarity = self._calculate_pattern_similarity(features, pattern)
                    if similarity > self.pattern_threshold:
                        self.logger.warning(
                            f"Pre-failure pattern detected for {current_state.service_name}: "
                            f"{pattern_id} (similarity: {similarity:.3f})"
                        )

        except Exception as e:
            self.logger.error(f"Error analyzing pre-failure patterns: {e}")

    def _extract_training_data(self, failure: FailureEvent):
        """Extract training data from pre-failure period."""
        try:
            # Get system states leading up to failure
            service_states = self.system_states[failure.service_name]

            # Find states in the 30 minutes before failure
            failure_time = failure.timestamp
            start_time = failure_time - timedelta(minutes=30)

            pre_failure_states = [
                state for state in service_states
                if start_time <= state.timestamp < failure_time
            ]

            # Extract features from pre-failure states
            for state in pre_failure_states[-10:]:  # Last 10 states before failure
                features = self._extract_features_from_state(state)
                if features:
                    self.training_features.append(features)
                    self.training_labels.append(failure.failure_type)

            # Also add normal states as negative examples
            normal_start = start_time - timedelta(hours=1)
            normal_states = [
                state for state in service_states
                if normal_start <= state.timestamp < start_time
            ]

            for state in normal_states[::5]:  # Sample every 5th state
                features = self._extract_features_from_state(state)
                if features:
                    self.training_features.append(features)
                    self.training_labels.append('normal')

        except Exception as e:
            self.logger.error(f"Error extracting training data: {e}")

    def _extract_features_from_state(self, state: SystemState) -> Optional[List[float]]:
        """Extract feature vector from system state."""
        try:
            features = [
                state.cpu_usage,
                state.memory_usage,
                state.disk_usage,
                state.network_io,
                state.response_time,
                state.error_rate,
                state.throughput,
                float(state.queue_depth),
                float(state.active_connections)
            ]

            # Add optional features with defaults
            features.extend([
                state.heap_usage or 0.0,
                state.gc_frequency or 0.0,
                float(state.thread_count or 0),
                float(state.database_connections or 0),
                state.cache_hit_rate or 1.0
            ])

            # Add derived features
            service_states = list(self.system_states[state.service_name])
            if len(service_states) > 1:
                # Trend features (rate of change)
                prev_state = service_states[-2]
                time_diff = (state.timestamp - prev_state.timestamp).total_seconds()

                if time_diff > 0:
                    cpu_trend = (state.cpu_usage - prev_state.cpu_usage) / time_diff
                    memory_trend = (state.memory_usage - prev_state.memory_usage) / time_diff
                    response_trend = (state.response_time - prev_state.response_time) / time_diff

                    features.extend([cpu_trend, memory_trend, response_trend])
                else:
                    features.extend([0.0, 0.0, 0.0])
            else:
                features.extend([0.0, 0.0, 0.0])

            return features

        except Exception as e:
            self.logger.error(f"Error extracting features: {e}")
            return None

    def _update_pattern_models(self):
        """Update ML models with latest training data."""
        try:
            if len(self.training_features) < 10:
                return

            # Prepare training data
            X = np.array(self.training_features)
            y = np.array(self.training_labels)

            # Scale features
            X_scaled = self.scaler.fit_transform(X)

            # Encode labels
            y_encoded = self.label_encoder.fit_transform(y)

            # Train failure classifier
            self.failure_classifier.fit(X_scaled, y_encoded)

            # Prepare severity data (only for actual failures)
            failure_indices = [i for i, label in enumerate(y) if label != 'normal']
            if len(failure_indices) > 5:
                X_severity = X_scaled[failure_indices]
                # For now, assign random severity - in real implementation,
                # this would come from actual failure severity data
                y_severity = np.random.choice(['minor', 'major', 'critical'],
                                            size=len(failure_indices))

                severity_encoded = LabelEncoder().fit_transform(y_severity)
                self.severity_predictor.fit(X_severity, severity_encoded)

            self.model_trained = True

            # Log model performance
            if len(set(y_encoded)) > 1:
                y_pred = self.failure_classifier.predict(X_scaled)
                accuracy = accuracy_score(y_encoded, y_pred)
                self.logger.info(f"Failure pattern model updated - Accuracy: {accuracy:.3f}")

        except Exception as e:
            self.logger.error(f"Error updating pattern models: {e}")

    def _identify_failure_patterns(self):
        """Identify recurring failure patterns."""
        try:
            if len(self.failure_events) < self.min_pattern_occurrences:
                return

            # Group failures by type and service
            failure_groups = defaultdict(list)
            for failure in self.failure_events:
                key = f"{failure.service_name}_{failure.failure_type}"
                failure_groups[key].append(failure)

            # Analyze each group for patterns
            for group_key, failures in failure_groups.items():
                if len(failures) >= self.min_pattern_occurrences:
                    pattern = self._analyze_failure_group(group_key, failures)
                    if pattern:
                        self.identified_patterns[pattern.pattern_id] = pattern

        except Exception as e:
            self.logger.error(f"Error identifying failure patterns: {e}")

    def _analyze_failure_group(self, group_key: str, failures: List[FailureEvent]) -> Optional[FailurePattern]:
        """Analyze a group of similar failures to identify patterns."""
        try:
            service_name, failure_type = group_key.split('_', 1)

            # Calculate pattern statistics
            durations = [f.duration for f in failures]
            affected_users = [f.affected_users for f in failures]

            # Extract pre-failure conditions
            preconditions = self._extract_preconditions(failures, service_name)

            # Identify leading indicators
            leading_indicators = self._identify_leading_indicators(failures, service_name)

            # Calculate frequency
            time_span = (failures[-1].timestamp - failures[0].timestamp).total_seconds()
            frequency = len(failures) / (time_span / 86400)  # per day

            pattern = FailurePattern(
                pattern_id=f"pattern_{group_key}_{len(failures)}",
                pattern_type=failure_type,
                confidence=min(1.0, len(failures) / 10.0),  # Higher confidence with more occurrences
                preconditions=preconditions,
                leading_indicators=leading_indicators,
                typical_duration=np.mean(durations),
                mitigation_strategies=self._generate_mitigation_strategies(failure_type, preconditions),
                historical_frequency=frequency
            )

            return pattern

        except Exception as e:
            self.logger.error(f"Error analyzing failure group: {e}")
            return None

    def _extract_preconditions(self, failures: List[FailureEvent], service_name: str) -> Dict[str, Any]:
        """Extract common preconditions from failure events."""
        preconditions = {}

        try:
            # Analyze system states before each failure
            pre_failure_metrics = defaultdict(list)

            for failure in failures:
                # Get states 5-15 minutes before failure
                start_time = failure.timestamp - timedelta(minutes=15)
                end_time = failure.timestamp - timedelta(minutes=5)

                service_states = self.system_states[service_name]
                relevant_states = [
                    state for state in service_states
                    if start_time <= state.timestamp <= end_time
                ]

                if relevant_states:
                    # Average metrics during pre-failure period
                    avg_cpu = np.mean([s.cpu_usage for s in relevant_states])
                    avg_memory = np.mean([s.memory_usage for s in relevant_states])
                    avg_response_time = np.mean([s.response_time for s in relevant_states])
                    avg_error_rate = np.mean([s.error_rate for s in relevant_states])

                    pre_failure_metrics['cpu_usage'].append(avg_cpu)
                    pre_failure_metrics['memory_usage'].append(avg_memory)
                    pre_failure_metrics['response_time'].append(avg_response_time)
                    pre_failure_metrics['error_rate'].append(avg_error_rate)

            # Calculate common preconditions
            for metric, values in pre_failure_metrics.items():
                if len(values) >= 2:
                    preconditions[f"avg_{metric}"] = np.mean(values)
                    preconditions[f"std_{metric}"] = np.std(values)

        except Exception as e:
            self.logger.error(f"Error extracting preconditions: {e}")

        return preconditions

    def _identify_leading_indicators(self, failures: List[FailureEvent], service_name: str) -> List[str]:
        """Identify leading indicators that precede failures."""
        indicators = []

        try:
            # Common patterns to look for
            common_patterns = [
                ("High CPU usage", "cpu_usage", 80),
                ("High memory usage", "memory_usage", 85),
                ("Increased response time", "response_time", 1000),
                ("Rising error rate", "error_rate", 0.05),
                ("Queue depth buildup", "queue_depth", 50)
            ]

            # Analyze each pattern
            for pattern_name, metric, threshold in common_patterns:
                violation_count = 0

                for failure in failures:
                    # Check 30 minutes before failure
                    start_time = failure.timestamp - timedelta(minutes=30)
                    service_states = self.system_states[service_name]

                    relevant_states = [
                        state for state in service_states
                        if start_time <= state.timestamp < failure.timestamp
                    ]

                    # Check if threshold was violated
                    for state in relevant_states:
                        value = getattr(state, metric, 0)
                        if value > threshold:
                            violation_count += 1
                            break

                # If pattern appears in majority of failures, it's an indicator
                if violation_count >= len(failures) * 0.6:  # 60% threshold
                    indicators.append(pattern_name)

        except Exception as e:
            self.logger.error(f"Error identifying leading indicators: {e}")

        return indicators

    def _generate_mitigation_strategies(self, failure_type: str, preconditions: Dict[str, Any]) -> List[str]:
        """Generate mitigation strategies based on failure type and preconditions."""
        strategies = []

        # Type-specific strategies
        if failure_type == 'resource_exhaustion':
            strategies.extend([
                "Implement resource monitoring and alerting",
                "Configure auto-scaling policies",
                "Optimize resource-intensive operations"
            ])
        elif failure_type == 'timeout':
            strategies.extend([
                "Increase timeout configurations",
                "Implement circuit breakers",
                "Optimize slow operations"
            ])
        elif failure_type == 'crash':
            strategies.extend([
                "Implement graceful degradation",
                "Add exception handling",
                "Configure process restart policies"
            ])

        # Precondition-specific strategies
        if 'avg_cpu_usage' in preconditions and preconditions['avg_cpu_usage'] > 80:
            strategies.append("Monitor and control CPU usage")

        if 'avg_memory_usage' in preconditions and preconditions['avg_memory_usage'] > 80:
            strategies.append("Implement memory management and garbage collection tuning")

        return strategies

    def _calculate_pattern_similarity(self, current_features: List[List[float]],
                                    pattern: FailurePattern) -> float:
        """Calculate similarity between current features and known pattern."""
        # Simplified similarity calculation
        # In a real implementation, this would be more sophisticated
        return 0.5  # Placeholder

    def _find_matching_pattern(self, state: SystemState, failure_type: str) -> Optional[FailurePattern]:
        """Find the best matching failure pattern."""
        best_match = None
        best_score = 0.0

        for pattern in self.identified_patterns.values():
            if pattern.pattern_type == failure_type:
                # Simple matching based on service name and type
                score = pattern.confidence
                if score > best_score:
                    best_score = score
                    best_match = pattern

        return best_match if best_score > 0.5 else None

    def _estimate_time_to_failure(self, state: SystemState, failure_type: str) -> Optional[float]:
        """Estimate time until failure occurs."""
        # This would use historical data to estimate timing
        # For now, return a placeholder based on severity indicators

        critical_indicators = 0
        if state.cpu_usage > 90:
            critical_indicators += 1
        if state.memory_usage > 90:
            critical_indicators += 1
        if state.error_rate > 0.1:
            critical_indicators += 1

        if critical_indicators >= 2:
            return 300.0  # 5 minutes
        elif critical_indicators == 1:
            return 900.0  # 15 minutes
        else:
            return 1800.0  # 30 minutes

    def _calculate_feature_importance(self, features: List[float]) -> Dict[str, float]:
        """Calculate feature importance for explanation."""
        feature_names = [
            'cpu_usage', 'memory_usage', 'disk_usage', 'network_io',
            'response_time', 'error_rate', 'throughput', 'queue_depth',
            'active_connections', 'heap_usage', 'gc_frequency',
            'thread_count', 'database_connections', 'cache_hit_rate',
            'cpu_trend', 'memory_trend', 'response_trend'
        ]

        if hasattr(self.failure_classifier, 'feature_importances_'):
            importances = self.failure_classifier.feature_importances_
            return dict(zip(feature_names[:len(importances)], importances))
        else:
            # Fallback: equal importance
            return {name: 1.0/len(feature_names) for name in feature_names}

    def _generate_recommendations(self, state: SystemState, failure_type: str,
                                feature_importance: Dict[str, float]) -> List[str]:
        """Generate recommendations based on prediction."""
        recommendations = []

        # Get top contributing factors
        top_factors = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:3]

        for factor, importance in top_factors:
            if factor == 'cpu_usage' and state.cpu_usage > 80:
                recommendations.append("Reduce CPU load or scale up resources")
            elif factor == 'memory_usage' and state.memory_usage > 80:
                recommendations.append("Optimize memory usage or increase memory allocation")
            elif factor == 'error_rate' and state.error_rate > 0.05:
                recommendations.append("Investigate and fix error conditions")
            elif factor == 'response_time' and state.response_time > 1000:
                recommendations.append("Optimize response times or increase timeout thresholds")

        # Add general recommendations
        if failure_type == 'resource_exhaustion':
            recommendations.append("Enable resource monitoring and auto-scaling")
        elif failure_type == 'timeout':
            recommendations.append("Review and optimize timeout configurations")

        return recommendations or ["Monitor system closely and investigate anomalies"]

    def get_pattern_summary(self) -> Dict[str, Any]:
        """Get comprehensive pattern analysis summary."""
        return {
            "total_patterns": len(self.identified_patterns),
            "total_failures": len(self.failure_events),
            "model_trained": self.model_trained,
            "training_samples": len(self.training_features),
            "patterns": {
                pattern_id: {
                    "type": pattern.pattern_type,
                    "confidence": pattern.confidence,
                    "frequency": pattern.historical_frequency,
                    "indicators": pattern.leading_indicators
                }
                for pattern_id, pattern in self.identified_patterns.items()
            }
        }