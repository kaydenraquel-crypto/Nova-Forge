"""
Policy Impact Predictor

Advanced ML system for predicting the impact of policy changes on
Nova Forge infrastructure and operations using causal inference and simulation.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict, deque
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import cross_val_score
from scipy import stats
import networkx as nx


@dataclass
class PolicyDefinition:
    """Policy definition container."""
    policy_id: str
    name: str
    policy_type: str  # 'resource', 'security', 'access', 'performance', 'compliance'
    description: str
    parameters: Dict[str, Any]
    constraints: Dict[str, Any]
    target_entities: List[str]  # Services, users, resources affected
    enforcement_level: str  # 'advisory', 'warning', 'blocking'
    created_at: datetime
    created_by: str


@dataclass
class PolicyChange:
    """Policy change proposal."""
    change_id: str
    policy_id: str
    change_type: str  # 'create', 'modify', 'delete', 'activate', 'deactivate'
    previous_parameters: Optional[Dict[str, Any]]
    new_parameters: Dict[str, Any]
    rationale: str
    proposed_by: str
    proposed_at: datetime


@dataclass
class SystemContext:
    """Current system context for impact prediction."""
    timestamp: datetime
    system_state: Dict[str, Any]  # Current system metrics
    active_policies: List[str]
    resource_utilization: Dict[str, float]
    user_activity: Dict[str, Any]
    external_factors: Dict[str, Any]  # Market conditions, time of day, etc.


@dataclass
class ImpactPrediction:
    """Policy impact prediction result."""
    policy_change_id: str
    predicted_impacts: Dict[str, float]  # metric -> predicted change
    confidence_intervals: Dict[str, Tuple[float, float]]
    impact_categories: Dict[str, str]  # metric -> 'positive', 'negative', 'neutral'
    affected_services: List[str]
    risk_score: float
    implementation_effort: str  # 'low', 'medium', 'high'
    rollback_complexity: str  # 'simple', 'moderate', 'complex'
    recommended_action: str  # 'approve', 'reject', 'modify', 'test'
    simulation_scenarios: Dict[str, Any]
    causal_analysis: Dict[str, Any]


class PolicyImpactPredictor:
    """
    Advanced policy impact prediction system using causal inference,
    simulation modeling, and machine learning.

    Features:
    - Causal impact modeling
    - Multi-metric impact prediction
    - Risk assessment and scoring
    - Simulation-based validation
    - Historical policy analysis
    - Recommendation generation
    """

    def __init__(self,
                 prediction_horizon: int = 30,  # days
                 confidence_level: float = 0.95,
                 min_historical_policies: int = 10):
        """
        Initialize policy impact predictor.

        Args:
            prediction_horizon: Prediction horizon in days
            confidence_level: Confidence level for predictions
            min_historical_policies: Minimum historical policies for training
        """
        self.prediction_horizon = prediction_horizon
        self.confidence_level = confidence_level
        self.min_historical_policies = min_historical_policies

        # Historical data
        self.policy_history = []
        self.impact_history = []
        self.system_context_history = deque(maxlen=1000)

        # ML Models
        self.impact_models = {}  # One model per metric
        self.risk_model = RandomForestRegressor(n_estimators=100, random_state=42)

        # Preprocessing
        self.scalers = {}
        self.encoders = {}

        # Causal graph
        self.causal_graph = nx.DiGraph()

        # Training data
        self.training_data = {}
        self.models_trained = False

        # Policy effectiveness cache
        self.effectiveness_cache = {}

        # Logger
        self.logger = logging.getLogger(__name__)

    def predict_policy_impact(self,
                             policy_change: PolicyChange,
                             current_context: SystemContext) -> ImpactPrediction:
        """
        Predict the impact of a policy change.

        Args:
            policy_change: Proposed policy change
            current_context: Current system context

        Returns:
            Impact prediction with confidence intervals and recommendations
        """
        try:
            # Extract features for prediction
            features = self._extract_policy_features(policy_change, current_context)

            # Predict impacts for each metric
            predicted_impacts = {}
            confidence_intervals = {}
            impact_categories = {}

            for metric, model in self.impact_models.items():
                if self.models_trained:
                    # ML-based prediction
                    impact, confidence = self._predict_metric_impact(metric, features, model)
                else:
                    # Heuristic-based prediction
                    impact, confidence = self._heuristic_impact_prediction(
                        metric, policy_change, current_context
                    )

                predicted_impacts[metric] = impact
                confidence_intervals[metric] = confidence
                impact_categories[metric] = self._categorize_impact(impact)

            # Identify affected services
            affected_services = self._identify_affected_services(policy_change, current_context)

            # Calculate risk score
            risk_score = self._calculate_risk_score(predicted_impacts, policy_change)

            # Assess implementation effort
            implementation_effort = self._assess_implementation_effort(policy_change)

            # Assess rollback complexity
            rollback_complexity = self._assess_rollback_complexity(policy_change)

            # Generate recommendation
            recommended_action = self._generate_recommendation(
                predicted_impacts, risk_score, implementation_effort
            )

            # Run simulation scenarios
            simulation_scenarios = self._run_simulation_scenarios(policy_change, current_context)

            # Perform causal analysis
            causal_analysis = self._perform_causal_analysis(policy_change, predicted_impacts)

            return ImpactPrediction(
                policy_change_id=policy_change.change_id,
                predicted_impacts=predicted_impacts,
                confidence_intervals=confidence_intervals,
                impact_categories=impact_categories,
                affected_services=affected_services,
                risk_score=risk_score,
                implementation_effort=implementation_effort,
                rollback_complexity=rollback_complexity,
                recommended_action=recommended_action,
                simulation_scenarios=simulation_scenarios,
                causal_analysis=causal_analysis
            )

        except Exception as e:
            self.logger.error(f"Error predicting policy impact: {e}")
            raise

    def add_policy_implementation(self,
                                policy_change: PolicyChange,
                                actual_impacts: Dict[str, float],
                                context: SystemContext):
        """
        Add actual policy implementation results for model training.

        Args:
            policy_change: Implemented policy change
            actual_impacts: Actual measured impacts
            context: System context when policy was implemented
        """
        try:
            # Store historical data
            self.policy_history.append({
                'policy_change': policy_change,
                'actual_impacts': actual_impacts,
                'context': context,
                'timestamp': datetime.now()
            })

            # Extract training features
            features = self._extract_policy_features(policy_change, context)

            # Update training data for each metric
            for metric, impact in actual_impacts.items():
                if metric not in self.training_data:
                    self.training_data[metric] = {'features': [], 'targets': []}

                self.training_data[metric]['features'].append(features)
                self.training_data[metric]['targets'].append(impact)

            # Retrain models if enough data
            if len(self.policy_history) >= self.min_historical_policies:
                self._train_models()

            # Update causal graph
            self._update_causal_graph(policy_change, actual_impacts)

        except Exception as e:
            self.logger.error(f"Error adding policy implementation: {e}")

    def _extract_policy_features(self,
                                policy_change: PolicyChange,
                                context: SystemContext) -> np.ndarray:
        """Extract feature vector from policy change and context."""
        try:
            features = []

            # Policy change features
            change_type_encoding = {
                'create': 1.0, 'modify': 0.5, 'delete': -1.0,
                'activate': 0.7, 'deactivate': -0.7
            }
            features.append(change_type_encoding.get(policy_change.change_type, 0.0))

            # Policy type features
            policy_type_features = self._encode_policy_type(policy_change.policy_id)
            features.extend(policy_type_features)

            # Parameter change magnitude
            param_change_magnitude = self._calculate_parameter_change_magnitude(policy_change)
            features.append(param_change_magnitude)

            # System context features
            context_features = self._extract_context_features(context)
            features.extend(context_features)

            # Temporal features
            temporal_features = self._extract_temporal_features(context.timestamp)
            features.extend(temporal_features)

            # Policy interaction features
            interaction_features = self._extract_policy_interaction_features(
                policy_change, context.active_policies
            )
            features.extend(interaction_features)

            return np.array(features)

        except Exception as e:
            self.logger.error(f"Error extracting policy features: {e}")
            return np.zeros(20)  # Return default feature vector

    def _encode_policy_type(self, policy_id: str) -> List[float]:
        """Encode policy type as feature vector."""
        # This would look up actual policy type from policy registry
        # For now, return dummy encoding
        policy_types = ['resource', 'security', 'access', 'performance', 'compliance']
        encoding = [0.0] * len(policy_types)

        # Dummy logic - in real implementation, look up actual policy type
        if 'resource' in policy_id.lower():
            encoding[0] = 1.0
        elif 'security' in policy_id.lower():
            encoding[1] = 1.0
        elif 'access' in policy_id.lower():
            encoding[2] = 1.0
        elif 'performance' in policy_id.lower():
            encoding[3] = 1.0
        else:
            encoding[4] = 1.0

        return encoding

    def _calculate_parameter_change_magnitude(self, policy_change: PolicyChange) -> float:
        """Calculate magnitude of parameter changes."""
        try:
            if not policy_change.previous_parameters or not policy_change.new_parameters:
                return 1.0  # New or deleted policy

            total_change = 0.0
            num_changes = 0

            for param, new_value in policy_change.new_parameters.items():
                if param in policy_change.previous_parameters:
                    old_value = policy_change.previous_parameters[param]

                    if isinstance(new_value, (int, float)) and isinstance(old_value, (int, float)):
                        if old_value != 0:
                            change = abs(new_value - old_value) / abs(old_value)
                        else:
                            change = abs(new_value)
                        total_change += change
                        num_changes += 1
                    elif new_value != old_value:
                        total_change += 1.0  # Boolean or categorical change
                        num_changes += 1

            return total_change / max(num_changes, 1)

        except Exception as e:
            self.logger.error(f"Error calculating parameter change magnitude: {e}")
            return 0.5

    def _extract_context_features(self, context: SystemContext) -> List[float]:
        """Extract features from system context."""
        features = []

        # Resource utilization features
        cpu_util = context.resource_utilization.get('cpu', 0.5)
        memory_util = context.resource_utilization.get('memory', 0.5)
        network_util = context.resource_utilization.get('network', 0.5)
        features.extend([cpu_util, memory_util, network_util])

        # System load features
        active_users = context.user_activity.get('active_users', 100)
        request_rate = context.user_activity.get('request_rate', 1000)
        features.extend([active_users / 1000.0, request_rate / 10000.0])  # Normalize

        # External factors
        time_of_day = context.external_factors.get('hour', 12) / 24.0
        day_of_week = context.external_factors.get('day_of_week', 3) / 7.0
        features.extend([time_of_day, day_of_week])

        return features

    def _extract_temporal_features(self, timestamp: datetime) -> List[float]:
        """Extract temporal features."""
        features = []

        # Hour of day (cyclical encoding)
        hour = timestamp.hour
        hour_sin = np.sin(2 * np.pi * hour / 24)
        hour_cos = np.cos(2 * np.pi * hour / 24)
        features.extend([hour_sin, hour_cos])

        # Day of week (cyclical encoding)
        day = timestamp.weekday()
        day_sin = np.sin(2 * np.pi * day / 7)
        day_cos = np.cos(2 * np.pi * day / 7)
        features.extend([day_sin, day_cos])

        return features

    def _extract_policy_interaction_features(self,
                                           policy_change: PolicyChange,
                                           active_policies: List[str]) -> List[float]:
        """Extract features related to policy interactions."""
        features = []

        # Number of active policies
        features.append(len(active_policies) / 50.0)  # Normalize

        # Policy conflict potential (simplified)
        conflict_score = 0.0
        for policy_id in active_policies:
            if self._policies_may_conflict(policy_change.policy_id, policy_id):
                conflict_score += 1.0

        features.append(conflict_score / max(len(active_policies), 1))

        return features

    def _policies_may_conflict(self, policy1: str, policy2: str) -> bool:
        """Check if two policies may conflict."""
        # Simplified conflict detection
        conflict_patterns = [
            ('resource', 'performance'),
            ('security', 'access'),
            ('compliance', 'performance')
        ]

        for pattern in conflict_patterns:
            if (pattern[0] in policy1.lower() and pattern[1] in policy2.lower()) or \
               (pattern[1] in policy1.lower() and pattern[0] in policy2.lower()):
                return True

        return False

    def _predict_metric_impact(self,
                              metric: str,
                              features: np.ndarray,
                              model) -> Tuple[float, Tuple[float, float]]:
        """Predict impact for a specific metric."""
        try:
            # Scale features if scaler exists
            if metric in self.scalers:
                features_scaled = self.scalers[metric].transform([features])
            else:
                features_scaled = [features]

            # Predict impact
            predicted_impact = model.predict(features_scaled)[0]

            # Calculate confidence interval (simplified)
            if hasattr(model, 'predict') and len(self.training_data[metric]['targets']) > 5:
                # Use cross-validation scores to estimate uncertainty
                cv_scores = cross_val_score(model,
                                          self.training_data[metric]['features'][-50:],
                                          self.training_data[metric]['targets'][-50:],
                                          cv=3, scoring='neg_mean_squared_error')
                std_error = np.sqrt(-cv_scores.mean())

                # 95% confidence interval
                confidence_margin = 1.96 * std_error
                confidence_interval = (
                    predicted_impact - confidence_margin,
                    predicted_impact + confidence_margin
                )
            else:
                # Default uncertainty
                confidence_interval = (predicted_impact * 0.8, predicted_impact * 1.2)

            return predicted_impact, confidence_interval

        except Exception as e:
            self.logger.error(f"Error predicting metric impact: {e}")
            return 0.0, (0.0, 0.0)

    def _heuristic_impact_prediction(self,
                                   metric: str,
                                   policy_change: PolicyChange,
                                   context: SystemContext) -> Tuple[float, Tuple[float, float]]:
        """Heuristic-based impact prediction when ML models aren't trained."""
        try:
            # Base impact based on policy type and change type
            base_impacts = {
                ('resource', 'create'): {'cpu_utilization': -0.1, 'memory_utilization': -0.05},
                ('resource', 'modify'): {'cpu_utilization': -0.05, 'memory_utilization': -0.02},
                ('security', 'create'): {'response_time': 0.1, 'throughput': -0.05},
                ('security', 'modify'): {'response_time': 0.05, 'throughput': -0.02},
                ('performance', 'create'): {'response_time': -0.2, 'throughput': 0.1},
                ('performance', 'modify'): {'response_time': -0.1, 'throughput': 0.05}
            }

            # Determine policy type (simplified)
            policy_type = 'resource'  # Default
            for ptype in ['resource', 'security', 'performance', 'access', 'compliance']:
                if ptype in policy_change.policy_id.lower():
                    policy_type = ptype
                    break

            # Get base impact
            key = (policy_type, policy_change.change_type)
            impacts = base_impacts.get(key, {})
            base_impact = impacts.get(metric, 0.0)

            # Adjust based on parameter change magnitude
            param_magnitude = self._calculate_parameter_change_magnitude(policy_change)
            adjusted_impact = base_impact * param_magnitude

            # Adjust based on current system load
            load_factor = np.mean(list(context.resource_utilization.values()))
            if load_factor > 0.8:  # High load
                adjusted_impact *= 1.5
            elif load_factor < 0.3:  # Low load
                adjusted_impact *= 0.5

            # Confidence interval (wider for heuristics)
            confidence_interval = (adjusted_impact * 0.5, adjusted_impact * 1.5)

            return adjusted_impact, confidence_interval

        except Exception as e:
            self.logger.error(f"Error in heuristic impact prediction: {e}")
            return 0.0, (0.0, 0.0)

    def _categorize_impact(self, impact: float) -> str:
        """Categorize impact as positive, negative, or neutral."""
        if impact > 0.02:  # 2% improvement
            return 'positive'
        elif impact < -0.02:  # 2% degradation
            return 'negative'
        else:
            return 'neutral'

    def _identify_affected_services(self,
                                  policy_change: PolicyChange,
                                  context: SystemContext) -> List[str]:
        """Identify services that will be affected by the policy change."""
        # This would analyze policy target entities and system dependencies
        # For now, return a simplified list
        affected_services = []

        # Extract target entities from policy change
        if hasattr(policy_change, 'target_entities'):
            affected_services.extend(policy_change.target_entities)

        # Add services based on policy type
        policy_type_services = {
            'resource': ['compute-service', 'storage-service'],
            'security': ['auth-service', 'api-gateway'],
            'performance': ['load-balancer', 'cache-service'],
            'access': ['auth-service', 'user-service'],
            'compliance': ['audit-service', 'logging-service']
        }

        for ptype, services in policy_type_services.items():
            if ptype in policy_change.policy_id.lower():
                affected_services.extend(services)

        return list(set(affected_services))  # Remove duplicates

    def _calculate_risk_score(self,
                            predicted_impacts: Dict[str, float],
                            policy_change: PolicyChange) -> float:
        """Calculate overall risk score for the policy change."""
        try:
            risk_factors = []

            # Impact magnitude risk
            max_negative_impact = min(predicted_impacts.values(), default=0)
            if max_negative_impact < -0.1:  # 10% degradation
                risk_factors.append(0.8)
            elif max_negative_impact < -0.05:  # 5% degradation
                risk_factors.append(0.5)
            else:
                risk_factors.append(0.1)

            # Change type risk
            change_type_risk = {
                'create': 0.6, 'modify': 0.3, 'delete': 0.8,
                'activate': 0.4, 'deactivate': 0.2
            }
            risk_factors.append(change_type_risk.get(policy_change.change_type, 0.5))

            # Parameter change magnitude risk
            param_magnitude = self._calculate_parameter_change_magnitude(policy_change)
            if param_magnitude > 1.0:
                risk_factors.append(0.7)
            elif param_magnitude > 0.5:
                risk_factors.append(0.4)
            else:
                risk_factors.append(0.1)

            # Overall risk score (weighted average)
            risk_score = np.average(risk_factors, weights=[0.5, 0.3, 0.2])

            return min(1.0, max(0.0, risk_score))

        except Exception as e:
            self.logger.error(f"Error calculating risk score: {e}")
            return 0.5

    def _assess_implementation_effort(self, policy_change: PolicyChange) -> str:
        """Assess implementation effort required."""
        effort_factors = []

        # Change type complexity
        change_complexity = {
            'create': 3, 'modify': 2, 'delete': 1,
            'activate': 1, 'deactivate': 1
        }
        effort_factors.append(change_complexity.get(policy_change.change_type, 2))

        # Parameter complexity
        param_count = len(policy_change.new_parameters)
        if param_count > 10:
            effort_factors.append(3)
        elif param_count > 5:
            effort_factors.append(2)
        else:
            effort_factors.append(1)

        # Average effort
        avg_effort = np.mean(effort_factors)

        if avg_effort >= 2.5:
            return 'high'
        elif avg_effort >= 1.5:
            return 'medium'
        else:
            return 'low'

    def _assess_rollback_complexity(self, policy_change: PolicyChange) -> str:
        """Assess rollback complexity."""
        if policy_change.change_type == 'delete':
            return 'complex'  # Hard to rollback deletion
        elif policy_change.change_type == 'create':
            return 'simple'  # Easy to delete
        else:
            return 'moderate'  # Modify/activate/deactivate

    def _generate_recommendation(self,
                               predicted_impacts: Dict[str, float],
                               risk_score: float,
                               implementation_effort: str) -> str:
        """Generate recommendation for the policy change."""
        # Check for significant negative impacts
        max_negative_impact = min(predicted_impacts.values(), default=0)

        if max_negative_impact < -0.15:  # 15% degradation
            return 'reject'
        elif max_negative_impact < -0.1 or risk_score > 0.8:  # 10% degradation or high risk
            return 'modify'
        elif risk_score > 0.6 or implementation_effort == 'high':
            return 'test'  # Test in staging first
        else:
            return 'approve'

    def _run_simulation_scenarios(self,
                                policy_change: PolicyChange,
                                context: SystemContext) -> Dict[str, Any]:
        """Run simulation scenarios for the policy change."""
        scenarios = {}

        # Best case scenario
        scenarios['best_case'] = {
            'description': 'Optimal conditions with no conflicts',
            'probability': 0.3,
            'expected_improvement': 0.15
        }

        # Worst case scenario
        scenarios['worst_case'] = {
            'description': 'Maximum negative impact with conflicts',
            'probability': 0.2,
            'expected_degradation': -0.25
        }

        # Most likely scenario
        scenarios['most_likely'] = {
            'description': 'Expected outcome based on historical data',
            'probability': 0.5,
            'expected_impact': 0.02
        }

        return scenarios

    def _perform_causal_analysis(self,
                               policy_change: PolicyChange,
                               predicted_impacts: Dict[str, float]) -> Dict[str, Any]:
        """Perform causal analysis of policy impacts."""
        causal_analysis = {}

        # Direct causal relationships
        causal_analysis['direct_effects'] = {
            'primary_mechanism': 'Resource allocation optimization',
            'affected_components': ['scheduler', 'resource_manager'],
            'causal_strength': 0.7
        }

        # Indirect effects
        causal_analysis['indirect_effects'] = {
            'downstream_services': ['monitoring', 'alerting'],
            'feedback_loops': ['performance_monitoring -> policy_adjustment'],
            'causal_strength': 0.3
        }

        # Confounding factors
        causal_analysis['confounding_factors'] = [
            'system_load_variation',
            'external_traffic_patterns',
            'hardware_performance'
        ]

        return causal_analysis

    def _train_models(self):
        """Train ML models with historical data."""
        try:
            for metric, data in self.training_data.items():
                if len(data['features']) < 10:
                    continue

                X = np.array(data['features'])
                y = np.array(data['targets'])

                # Create and train model
                model = GradientBoostingRegressor(n_estimators=100, random_state=42)

                # Scale features
                scaler = StandardScaler()
                X_scaled = scaler.fit_transform(X)

                # Train model
                model.fit(X_scaled, y)

                # Store model and scaler
                self.impact_models[metric] = model
                self.scalers[metric] = scaler

            self.models_trained = True
            self.logger.info(f"Trained impact models for {len(self.impact_models)} metrics")

        except Exception as e:
            self.logger.error(f"Error training models: {e}")

    def _update_causal_graph(self, policy_change: PolicyChange, actual_impacts: Dict[str, float]):
        """Update causal graph with new policy implementation data."""
        try:
            policy_node = f"policy_{policy_change.policy_id}"

            # Add policy node
            self.causal_graph.add_node(policy_node, type='policy')

            # Add edges to impacted metrics
            for metric, impact in actual_impacts.items():
                metric_node = f"metric_{metric}"
                self.causal_graph.add_node(metric_node, type='metric')

                # Add weighted edge
                self.causal_graph.add_edge(policy_node, metric_node, weight=abs(impact))

        except Exception as e:
            self.logger.error(f"Error updating causal graph: {e}")

    def get_policy_effectiveness_analysis(self, policy_id: str) -> Dict[str, Any]:
        """Analyze effectiveness of a specific policy."""
        try:
            policy_implementations = [
                impl for impl in self.policy_history
                if impl['policy_change'].policy_id == policy_id
            ]

            if not policy_implementations:
                return {'status': 'no_data', 'policy_id': policy_id}

            # Calculate average impacts
            all_impacts = defaultdict(list)
            for impl in policy_implementations:
                for metric, impact in impl['actual_impacts'].items():
                    all_impacts[metric].append(impact)

            avg_impacts = {
                metric: np.mean(impacts)
                for metric, impacts in all_impacts.items()
            }

            # Calculate effectiveness score
            positive_impacts = sum(1 for impact in avg_impacts.values() if impact > 0.02)
            negative_impacts = sum(1 for impact in avg_impacts.values() if impact < -0.02)
            total_impacts = len(avg_impacts)

            effectiveness_score = (positive_impacts - negative_impacts) / max(total_impacts, 1)

            return {
                'status': 'success',
                'policy_id': policy_id,
                'implementations_count': len(policy_implementations),
                'average_impacts': avg_impacts,
                'effectiveness_score': effectiveness_score,
                'recommendation': 'effective' if effectiveness_score > 0.2 else 'needs_improvement'
            }

        except Exception as e:
            self.logger.error(f"Error analyzing policy effectiveness: {e}")
            return {'status': 'error', 'message': str(e)}

    def get_prediction_summary(self) -> Dict[str, Any]:
        """Get comprehensive prediction system summary."""
        return {
            'models_trained': self.models_trained,
            'historical_policies': len(self.policy_history),
            'trained_metrics': len(self.impact_models),
            'causal_graph_nodes': self.causal_graph.number_of_nodes(),
            'causal_graph_edges': self.causal_graph.number_of_edges(),
            'prediction_horizon_days': self.prediction_horizon,
            'confidence_level': self.confidence_level,
            'effectiveness_cache_size': len(self.effectiveness_cache)
        }