"""
Cascade Failure Detector

Advanced system for detecting and predicting cascade failures in
distributed Nova Forge infrastructure using network analysis and ML.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
import networkx as nx
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import defaultdict, deque
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import DBSCAN
import warnings
warnings.filterwarnings('ignore')


@dataclass
class ServiceNode:
    """Service node in the dependency graph."""
    service_id: str
    service_name: str
    service_type: str  # 'api', 'database', 'cache', 'queue', 'storage'
    current_health: float  # 0-1
    load: float
    capacity: float
    dependencies: List[str]  # List of service IDs this depends on
    dependents: List[str]   # List of service IDs that depend on this


@dataclass
class ServiceFailure:
    """Service failure event."""
    timestamp: datetime
    service_id: str
    failure_type: str  # 'outage', 'degradation', 'timeout', 'overload'
    severity: float  # 0-1
    duration: Optional[float] = None  # seconds
    root_cause: Optional[str] = None


@dataclass
class CascadeEvent:
    """Cascade failure event."""
    initial_failure: ServiceFailure
    affected_services: List[ServiceFailure]
    propagation_path: List[str]  # Service IDs in order of failure
    total_duration: float
    impact_score: float
    mitigation_applied: bool = False


@dataclass
class CascadePrediction:
    """Cascade failure prediction."""
    timestamp: datetime
    trigger_service: str
    predicted_cascade_probability: float
    at_risk_services: List[Tuple[str, float]]  # (service_id, failure_probability)
    propagation_timeline: List[Tuple[str, float]]  # (service_id, estimated_time_minutes)
    total_impact_score: float
    recommended_mitigations: List[str]
    confidence: float


class CascadeFailureDetector:
    """
    Advanced cascade failure detection and prediction system using
    network analysis and machine learning.

    Features:
    - Service dependency graph analysis
    - Cascade propagation modeling
    - Real-time cascade detection
    - Proactive cascade prevention
    - Impact assessment and mitigation
    """

    def __init__(self,
                 cascade_threshold: float = 0.7,
                 propagation_timeout: int = 3600,  # 1 hour
                 min_cascade_size: int = 2):
        """
        Initialize cascade failure detector.

        Args:
            cascade_threshold: Probability threshold for cascade prediction
            propagation_timeout: Maximum time for cascade propagation (seconds)
            min_cascade_size: Minimum number of services for cascade classification
        """
        self.cascade_threshold = cascade_threshold
        self.propagation_timeout = propagation_timeout
        self.min_cascade_size = min_cascade_size

        # Service dependency graph
        self.dependency_graph = nx.DiGraph()
        self.service_nodes = {}

        # Historical data
        self.service_failures = deque(maxlen=1000)
        self.cascade_events = []

        # ML Models
        self.cascade_classifier = RandomForestClassifier(
            n_estimators=100,
            random_state=42,
            class_weight='balanced'
        )

        # Preprocessing
        self.scaler = StandardScaler()

        # Training data
        self.training_features = []
        self.training_labels = []
        self.model_trained = False

        # Active cascade tracking
        self.active_cascades = {}
        self.cascade_timeline = defaultdict(list)

        # Centrality measures cache
        self.centrality_cache = {}
        self.centrality_cache_time = None

        # Logger
        self.logger = logging.getLogger(__name__)

    def update_service_topology(self, services: List[ServiceNode]):
        """Update the service dependency topology."""
        try:
            # Clear existing graph
            self.dependency_graph.clear()
            self.service_nodes.clear()

            # Add nodes
            for service in services:
                self.dependency_graph.add_node(
                    service.service_id,
                    name=service.service_name,
                    type=service.service_type,
                    health=service.current_health,
                    load=service.load,
                    capacity=service.capacity
                )
                self.service_nodes[service.service_id] = service

            # Add edges (dependencies)
            for service in services:
                for dependency in service.dependencies:
                    if dependency in self.service_nodes:
                        self.dependency_graph.add_edge(service.service_id, dependency)

            # Invalidate centrality cache
            self.centrality_cache_time = None

            self.logger.info(f"Updated service topology: {len(services)} services, "
                           f"{self.dependency_graph.number_of_edges()} dependencies")

        except Exception as e:
            self.logger.error(f"Error updating service topology: {e}")

    def add_service_failure(self, failure: ServiceFailure) -> Optional[CascadePrediction]:
        """
        Add service failure and analyze for cascade potential.

        Args:
            failure: Service failure event

        Returns:
            CascadePrediction if cascade risk detected, None otherwise
        """
        try:
            # Add to failure history
            self.service_failures.append(failure)

            # Update active cascade tracking
            self._update_cascade_tracking(failure)

            # Analyze cascade potential
            cascade_prediction = self._analyze_cascade_potential(failure)

            # Extract training data if cascade detected
            self._extract_cascade_training_data(failure)

            # Update models if enough data
            if len(self.training_features) >= 30:
                self._update_cascade_models()

            return cascade_prediction

        except Exception as e:
            self.logger.error(f"Error processing service failure: {e}")
            return None

    def predict_cascade_risk(self, potential_failure: ServiceFailure) -> Optional[CascadePrediction]:
        """
        Predict cascade risk for a potential service failure.

        Args:
            potential_failure: Hypothetical service failure

        Returns:
            CascadePrediction if cascade risk exists, None otherwise
        """
        try:
            return self._analyze_cascade_potential(potential_failure, hypothetical=True)

        except Exception as e:
            self.logger.error(f"Error predicting cascade risk: {e}")
            return None

    def _update_cascade_tracking(self, failure: ServiceFailure):
        """Update active cascade event tracking."""
        current_time = failure.timestamp

        # Check if this failure is part of an existing cascade
        cascade_window = timedelta(seconds=self.propagation_timeout)

        for cascade_id, cascade_data in list(self.active_cascades.items()):
            cascade_start = cascade_data['start_time']

            # Remove expired cascades
            if current_time - cascade_start > cascade_window:
                self._finalize_cascade(cascade_id)
                continue

            # Check if current failure is connected to existing cascade
            affected_services = cascade_data['affected_services']
            if self._is_connected_failure(failure, affected_services):
                cascade_data['affected_services'].append(failure)
                cascade_data['last_failure_time'] = current_time
                self.logger.info(f"Failure added to existing cascade {cascade_id}")
                return

        # Start new potential cascade
        cascade_id = f"cascade_{current_time.isoformat()}_{failure.service_id}"
        self.active_cascades[cascade_id] = {
            'start_time': current_time,
            'last_failure_time': current_time,
            'initial_failure': failure,
            'affected_services': [failure],
            'propagation_path': [failure.service_id]
        }

    def _is_connected_failure(self, failure: ServiceFailure, existing_failures: List[ServiceFailure]) -> bool:
        """Check if a failure is connected to existing cascade failures."""
        try:
            # Check if failed service is dependent on any previously failed services
            for existing_failure in existing_failures:
                if self._services_connected(existing_failure.service_id, failure.service_id):
                    return True

            # Check temporal proximity (failures close in time)
            if existing_failures:
                last_failure_time = max(f.timestamp for f in existing_failures)
                time_diff = (failure.timestamp - last_failure_time).total_seconds()
                if time_diff <= 300:  # 5 minutes
                    return True

            return False

        except Exception as e:
            self.logger.error(f"Error checking connected failure: {e}")
            return False

    def _services_connected(self, service1: str, service2: str) -> bool:
        """Check if two services are connected in dependency graph."""
        try:
            if service1 not in self.dependency_graph or service2 not in self.dependency_graph:
                return False

            # Check direct dependency
            if self.dependency_graph.has_edge(service2, service1):
                return True

            # Check indirect dependency (within 3 hops)
            try:
                path_length = nx.shortest_path_length(
                    self.dependency_graph, service2, service1
                )
                return path_length <= 3
            except nx.NetworkXNoPath:
                return False

        except Exception as e:
            self.logger.error(f"Error checking service connection: {e}")
            return False

    def _analyze_cascade_potential(self, failure: ServiceFailure, hypothetical: bool = False) -> Optional[CascadePrediction]:
        """Analyze potential for cascade failure."""
        try:
            if failure.service_id not in self.dependency_graph:
                return None

            # Calculate network features
            network_features = self._calculate_network_features(failure.service_id)

            # Calculate propagation probability
            propagation_features = self._calculate_propagation_features(failure)

            # Combine features
            all_features = network_features + propagation_features

            # Predict cascade probability using ML model
            if self.model_trained:
                features_scaled = self.scaler.transform([all_features])
                cascade_probability = self.cascade_classifier.predict_proba(features_scaled)[0][1]
            else:
                # Fallback heuristic
                cascade_probability = self._heuristic_cascade_probability(failure)

            # Only predict if probability is significant
            if cascade_probability < self.cascade_threshold:
                return None

            # Identify at-risk services
            at_risk_services = self._identify_at_risk_services(failure)

            # Calculate propagation timeline
            propagation_timeline = self._calculate_propagation_timeline(failure, at_risk_services)

            # Calculate total impact
            total_impact = self._calculate_total_impact(failure, at_risk_services)

            # Generate mitigation recommendations
            mitigations = self._generate_cascade_mitigations(failure, at_risk_services)

            # Calculate confidence
            confidence = self._calculate_prediction_confidence(cascade_probability, all_features)

            return CascadePrediction(
                timestamp=failure.timestamp,
                trigger_service=failure.service_id,
                predicted_cascade_probability=cascade_probability,
                at_risk_services=at_risk_services,
                propagation_timeline=propagation_timeline,
                total_impact_score=total_impact,
                recommended_mitigations=mitigations,
                confidence=confidence
            )

        except Exception as e:
            self.logger.error(f"Error analyzing cascade potential: {e}")
            return None

    def _calculate_network_features(self, service_id: str) -> List[float]:
        """Calculate network topology features for a service."""
        try:
            # Update centrality measures if needed
            self._update_centrality_cache()

            features = []

            # Basic connectivity
            in_degree = self.dependency_graph.in_degree(service_id)
            out_degree = self.dependency_graph.out_degree(service_id)
            features.extend([float(in_degree), float(out_degree)])

            # Centrality measures
            betweenness = self.centrality_cache.get('betweenness', {}).get(service_id, 0.0)
            closeness = self.centrality_cache.get('closeness', {}).get(service_id, 0.0)
            pagerank = self.centrality_cache.get('pagerank', {}).get(service_id, 0.0)
            features.extend([betweenness, closeness, pagerank])

            # Clustering coefficient
            clustering = nx.clustering(self.dependency_graph.to_undirected(), service_id)
            features.append(clustering)

            # Downstream impact (number of services that depend on this one)
            downstream_count = len(list(nx.descendants(self.dependency_graph, service_id)))
            features.append(float(downstream_count))

            return features

        except Exception as e:
            self.logger.error(f"Error calculating network features: {e}")
            return [0.0] * 7  # Return zeros for 7 features

    def _calculate_propagation_features(self, failure: ServiceFailure) -> List[float]:
        """Calculate failure propagation features."""
        try:
            features = []

            # Failure characteristics
            features.extend([
                failure.severity,
                1.0 if failure.failure_type == 'outage' else 0.5,  # Outage more likely to cascade
                failure.duration or 0.0
            ])

            # Service characteristics
            if failure.service_id in self.service_nodes:
                service = self.service_nodes[failure.service_id]
                features.extend([
                    service.current_health,
                    service.load / (service.capacity + 1e-8),  # Load ratio
                    1.0 if service.service_type in ['database', 'api'] else 0.5  # Critical service types
                ])
            else:
                features.extend([0.5, 0.5, 0.5])

            # Historical context
            recent_failures = [
                f for f in self.service_failures
                if (failure.timestamp - f.timestamp).total_seconds() <= 3600  # Last hour
            ]
            features.append(float(len(recent_failures)))

            return features

        except Exception as e:
            self.logger.error(f"Error calculating propagation features: {e}")
            return [0.0] * 7  # Return zeros for 7 features

    def _heuristic_cascade_probability(self, failure: ServiceFailure) -> float:
        """Calculate cascade probability using heuristics."""
        try:
            probability = 0.0

            # Base probability from failure severity
            probability += failure.severity * 0.3

            # Network position factor
            if failure.service_id in self.dependency_graph:
                out_degree = self.dependency_graph.out_degree(failure.service_id)
                probability += min(0.4, out_degree * 0.1)

            # Service type factor
            if failure.service_id in self.service_nodes:
                service = self.service_nodes[failure.service_id]
                if service.service_type in ['database', 'api']:
                    probability += 0.2

            # Failure type factor
            if failure.failure_type == 'outage':
                probability += 0.3

            return min(1.0, probability)

        except Exception as e:
            self.logger.error(f"Error calculating heuristic probability: {e}")
            return 0.5

    def _identify_at_risk_services(self, failure: ServiceFailure) -> List[Tuple[str, float]]:
        """Identify services at risk of cascade failure."""
        try:
            at_risk = []

            if failure.service_id not in self.dependency_graph:
                return at_risk

            # Get all dependent services (direct and indirect)
            dependent_services = list(nx.descendants(self.dependency_graph, failure.service_id))

            for service_id in dependent_services:
                if service_id in self.service_nodes:
                    service = self.service_nodes[service_id]

                    # Calculate failure probability for this service
                    risk_factors = []

                    # Distance from failed service
                    try:
                        distance = nx.shortest_path_length(
                            self.dependency_graph, failure.service_id, service_id
                        )
                        distance_factor = 1.0 / distance  # Closer = higher risk
                        risk_factors.append(distance_factor)
                    except nx.NetworkXNoPath:
                        risk_factors.append(0.1)

                    # Service health
                    health_factor = 1.0 - service.current_health
                    risk_factors.append(health_factor)

                    # Load factor
                    load_factor = service.load / (service.capacity + 1e-8)
                    risk_factors.append(min(1.0, load_factor))

                    # Combine risk factors
                    failure_probability = np.mean(risk_factors) * failure.severity

                    if failure_probability > 0.3:  # Threshold for inclusion
                        at_risk.append((service_id, failure_probability))

            # Sort by probability (highest first)
            at_risk.sort(key=lambda x: x[1], reverse=True)

            return at_risk[:10]  # Top 10 at-risk services

        except Exception as e:
            self.logger.error(f"Error identifying at-risk services: {e}")
            return []

    def _calculate_propagation_timeline(self, failure: ServiceFailure,
                                      at_risk_services: List[Tuple[str, float]]) -> List[Tuple[str, float]]:
        """Calculate expected propagation timeline."""
        try:
            timeline = []

            for service_id, probability in at_risk_services:
                # Estimate propagation time based on dependency distance and service characteristics
                try:
                    distance = nx.shortest_path_length(
                        self.dependency_graph, failure.service_id, service_id
                    )
                except nx.NetworkXNoPath:
                    distance = 5  # Default for disconnected services

                # Base propagation time increases with distance
                base_time = distance * 5.0  # 5 minutes per hop

                # Adjust based on service characteristics
                if service_id in self.service_nodes:
                    service = self.service_nodes[service_id]

                    # Healthier services take longer to fail
                    health_factor = service.current_health
                    time_adjustment = base_time * health_factor

                    # High load services fail faster
                    load_factor = service.load / (service.capacity + 1e-8)
                    time_adjustment *= (1.0 - min(0.5, load_factor))

                    estimated_time = max(1.0, base_time + time_adjustment)
                else:
                    estimated_time = base_time

                timeline.append((service_id, estimated_time))

            # Sort by time (earliest first)
            timeline.sort(key=lambda x: x[1])

            return timeline

        except Exception as e:
            self.logger.error(f"Error calculating propagation timeline: {e}")
            return []

    def _calculate_total_impact(self, failure: ServiceFailure,
                              at_risk_services: List[Tuple[str, float]]) -> float:
        """Calculate total impact score of potential cascade."""
        try:
            # Base impact from initial failure
            impact = failure.severity * 0.3

            # Add impact from at-risk services
            for service_id, probability in at_risk_services:
                if service_id in self.service_nodes:
                    service = self.service_nodes[service_id]

                    # Service criticality factor
                    criticality = 0.5
                    if service.service_type in ['database', 'api']:
                        criticality = 1.0
                    elif service.service_type in ['cache', 'queue']:
                        criticality = 0.7

                    # Dependent services factor
                    dependents_count = len(list(nx.descendants(self.dependency_graph, service_id)))
                    dependents_factor = min(1.0, dependents_count / 10.0)

                    service_impact = probability * criticality * (1.0 + dependents_factor)
                    impact += service_impact * 0.1  # Scale down individual contributions

            return min(1.0, impact)

        except Exception as e:
            self.logger.error(f"Error calculating total impact: {e}")
            return 0.5

    def _generate_cascade_mitigations(self, failure: ServiceFailure,
                                    at_risk_services: List[Tuple[str, float]]) -> List[str]:
        """Generate cascade mitigation recommendations."""
        mitigations = []

        # Immediate actions
        if failure.severity > 0.8:
            mitigations.append("Initiate emergency response protocol")

        mitigations.append(f"Isolate failed service: {failure.service_id}")

        # Service-specific mitigations
        high_risk_services = [s for s, p in at_risk_services if p > 0.7]
        if high_risk_services:
            mitigations.append(f"Preemptively scale up high-risk services: {', '.join(high_risk_services[:3])}")

        # Circuit breaker recommendations
        mitigations.append("Enable circuit breakers for dependent services")

        # Load balancing
        mitigations.append("Redistribute load from at-risk services")

        # Monitoring
        mitigations.append("Increase monitoring frequency for at-risk services")

        return mitigations

    def _calculate_prediction_confidence(self, probability: float, features: List[float]) -> float:
        """Calculate confidence in cascade prediction."""
        try:
            # Base confidence on model training
            if self.model_trained:
                model_confidence = 0.8
            else:
                model_confidence = 0.5

            # Adjust for feature quality
            feature_completeness = sum(1 for f in features if f != 0.0) / len(features)
            feature_confidence = feature_completeness

            # Adjust for probability magnitude
            prob_confidence = probability if probability > 0.5 else 0.5

            # Combined confidence
            confidence = 0.5 * model_confidence + 0.3 * feature_confidence + 0.2 * prob_confidence

            return max(0.1, min(1.0, confidence))

        except Exception as e:
            self.logger.error(f"Error calculating prediction confidence: {e}")
            return 0.5

    def _update_centrality_cache(self):
        """Update network centrality measures cache."""
        try:
            current_time = datetime.now()

            # Update cache every 10 minutes
            if (self.centrality_cache_time is None or
                (current_time - self.centrality_cache_time).total_seconds() > 600):

                if self.dependency_graph.number_of_nodes() > 0:
                    self.centrality_cache = {
                        'betweenness': nx.betweenness_centrality(self.dependency_graph),
                        'closeness': nx.closeness_centrality(self.dependency_graph),
                        'pagerank': nx.pagerank(self.dependency_graph)
                    }
                    self.centrality_cache_time = current_time

        except Exception as e:
            self.logger.error(f"Error updating centrality cache: {e}")

    def _finalize_cascade(self, cascade_id: str):
        """Finalize and record a cascade event."""
        try:
            cascade_data = self.active_cascades.pop(cascade_id)

            # Only record if it's a real cascade (multiple services)
            if len(cascade_data['affected_services']) >= self.min_cascade_size:
                cascade_event = CascadeEvent(
                    initial_failure=cascade_data['initial_failure'],
                    affected_services=cascade_data['affected_services'],
                    propagation_path=cascade_data['propagation_path'],
                    total_duration=(cascade_data['last_failure_time'] -
                                  cascade_data['start_time']).total_seconds(),
                    impact_score=self._calculate_cascade_impact(cascade_data['affected_services'])
                )

                self.cascade_events.append(cascade_event)
                self.logger.info(f"Cascade event recorded: {len(cascade_data['affected_services'])} services affected")

        except Exception as e:
            self.logger.error(f"Error finalizing cascade: {e}")

    def _calculate_cascade_impact(self, failures: List[ServiceFailure]) -> float:
        """Calculate the impact score of a cascade event."""
        if not failures:
            return 0.0

        # Sum weighted severity of all failures
        total_impact = sum(f.severity for f in failures) / len(failures)
        return min(1.0, total_impact)

    def _extract_cascade_training_data(self, failure: ServiceFailure):
        """Extract training data for cascade prediction model."""
        try:
            # Check if this failure led to a cascade within the next hour
            future_failures = [
                f for f in self.service_failures
                if (f.timestamp > failure.timestamp and
                    (f.timestamp - failure.timestamp).total_seconds() <= 3600)
            ]

            # Count connected failures
            connected_failures = 0
            for future_failure in future_failures:
                if self._services_connected(failure.service_id, future_failure.service_id):
                    connected_failures += 1

            # Label as cascade if multiple connected failures
            is_cascade = connected_failures >= 1

            # Extract features
            network_features = self._calculate_network_features(failure.service_id)
            propagation_features = self._calculate_propagation_features(failure)
            all_features = network_features + propagation_features

            self.training_features.append(all_features)
            self.training_labels.append(1 if is_cascade else 0)

        except Exception as e:
            self.logger.error(f"Error extracting cascade training data: {e}")

    def _update_cascade_models(self):
        """Update cascade prediction models with latest training data."""
        try:
            if len(self.training_features) < 10:
                return

            X = np.array(self.training_features)
            y = np.array(self.training_labels)

            # Scale features
            X_scaled = self.scaler.fit_transform(X)

            # Train cascade classifier
            self.cascade_classifier.fit(X_scaled, y)

            self.model_trained = True

            # Log model performance
            if len(set(y)) > 1:  # Check if we have both classes
                from sklearn.metrics import accuracy_score
                y_pred = self.cascade_classifier.predict(X_scaled)
                accuracy = accuracy_score(y, y_pred)
                self.logger.info(f"Cascade prediction model updated - Accuracy: {accuracy:.3f}")

        except Exception as e:
            self.logger.error(f"Error updating cascade models: {e}")

    def get_cascade_summary(self) -> Dict[str, Any]:
        """Get comprehensive cascade analysis summary."""
        return {
            "services_monitored": len(self.service_nodes),
            "dependency_edges": self.dependency_graph.number_of_edges(),
            "active_cascades": len(self.active_cascades),
            "historical_cascades": len(self.cascade_events),
            "model_trained": self.model_trained,
            "training_samples": len(self.training_features),
            "recent_failures": len([
                f for f in self.service_failures
                if (datetime.now() - f.timestamp).total_seconds() <= 3600
            ])
        }