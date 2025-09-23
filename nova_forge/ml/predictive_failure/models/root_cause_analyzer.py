"""
Root Cause Analysis with Causal Inference

ML-001-C: Advanced root cause analysis using causal inference algorithms,
dependency graph analysis, and automated investigation capabilities.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import networkx as nx
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler
import warnings

warnings.filterwarnings('ignore')


@dataclass
class CausalRelationship:
    """Represents a causal relationship between variables."""
    cause: str
    effect: str
    strength: float  # 0-1, strength of causal relationship
    confidence: float  # 0-1, confidence in the relationship
    lag_hours: float  # Time lag between cause and effect
    relationship_type: str  # "linear", "nonlinear", "threshold"


@dataclass
class RootCause:
    """Identified root cause of a failure."""
    cause_id: str
    cause_name: str
    probability: float
    impact_score: float
    evidence: List[str]
    causal_path: List[str]
    time_discovered: datetime
    intervention_suggestions: List[str]


@dataclass
class InvestigationResult:
    """Result of automated root cause investigation."""
    incident_id: str
    failure_component: str
    failure_time: datetime
    investigation_time: datetime
    root_causes: List[RootCause]
    dependency_analysis: Dict[str, Any]
    correlation_analysis: Dict[str, float]
    causal_graph: Dict[str, List[str]]
    investigation_confidence: float
    recommended_actions: List[str]


class RootCauseAnalyzer:
    """
    Advanced root cause analyzer using causal inference and dependency analysis.

    Implements multiple techniques:
    - Causal discovery algorithms
    - Dependency graph analysis
    - Correlation and temporal analysis
    - Automated investigation workflows
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize root cause analyzer."""
        self.config = config or self._get_default_config()
        self.logger = logging.getLogger(__name__)

        # Causal models and data structures
        self.causal_graph = nx.DiGraph()
        self.dependency_graph = nx.DiGraph()
        self.causal_relationships = {}
        self.historical_incidents = []

        # ML models for causal inference
        self.causal_models = {}
        self.feature_scaler = StandardScaler()

        # Investigation state
        self.investigation_cache = {}

        self.logger.info("Root Cause Analyzer initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "causal_discovery": {
                "method": "pc_algorithm",  # "pc_algorithm", "ges", "lingam"
                "significance_level": 0.05,
                "max_lag_hours": 24,
                "min_causal_strength": 0.3
            },
            "correlation_threshold": 0.5,
            "dependency_analysis": {
                "max_depth": 5,
                "min_impact_score": 0.2
            },
            "investigation": {
                "max_investigation_time": 300,  # seconds
                "min_confidence_threshold": 0.6,
                "evidence_weight_threshold": 0.4
            }
        }

    async def build_causal_graph(
        self,
        historical_data: pd.DataFrame,
        component_dependencies: Dict[str, List[str]],
        incident_data: Optional[pd.DataFrame] = None
    ) -> None:
        """
        Build causal graph from historical data and dependencies.

        Args:
            historical_data: Time series data with component metrics
            component_dependencies: Known component dependencies
            incident_data: Historical incident data with causes
        """
        self.logger.info("Building causal graph from historical data")

        try:
            # Store dependency graph
            self._build_dependency_graph(component_dependencies)

            # Discover causal relationships from data
            causal_relationships = await self._discover_causal_relationships(historical_data)

            # Build causal graph
            await self._construct_causal_graph(causal_relationships)

            # Enhance with incident data if available
            if incident_data is not None:
                await self._enhance_with_incident_data(incident_data)

            # Validate and prune graph
            await self._validate_causal_graph()

            self.logger.info(f"Causal graph built with {len(self.causal_graph.nodes)} nodes and {len(self.causal_graph.edges)} edges")

        except Exception as e:
            self.logger.error(f"Failed to build causal graph: {e}")
            raise

    async def investigate_failure(
        self,
        failure_component: str,
        failure_time: datetime,
        system_state_history: pd.DataFrame,
        incident_context: Optional[Dict[str, Any]] = None
    ) -> InvestigationResult:
        """
        Investigate root cause of a component failure.

        Args:
            failure_component: Component that failed
            failure_time: When the failure occurred
            system_state_history: Historical system state leading to failure
            incident_context: Additional context about the incident

        Returns:
            InvestigationResult: Comprehensive investigation result
        """
        self.logger.info(f"Investigating failure of {failure_component} at {failure_time}")
        investigation_start = datetime.now()

        try:
            incident_id = f"{failure_component}_{failure_time.isoformat()}"

            # Check cache first
            if incident_id in self.investigation_cache:
                self.logger.info("Returning cached investigation result")
                return self.investigation_cache[incident_id]

            # Perform dependency analysis
            dependency_analysis = await self._analyze_dependencies(
                failure_component, system_state_history, failure_time
            )

            # Perform correlation analysis
            correlation_analysis = await self._analyze_correlations(
                failure_component, system_state_history, failure_time
            )

            # Discover causal paths
            causal_paths = await self._discover_causal_paths(
                failure_component, system_state_history, failure_time
            )

            # Identify root causes
            root_causes = await self._identify_root_causes(
                failure_component,
                dependency_analysis,
                correlation_analysis,
                causal_paths,
                system_state_history,
                failure_time
            )

            # Calculate investigation confidence
            investigation_confidence = self._calculate_investigation_confidence(
                root_causes, dependency_analysis, correlation_analysis
            )

            # Generate recommended actions
            recommended_actions = await self._generate_investigation_actions(
                root_causes, failure_component, incident_context
            )

            result = InvestigationResult(
                incident_id=incident_id,
                failure_component=failure_component,
                failure_time=failure_time,
                investigation_time=investigation_start,
                root_causes=root_causes,
                dependency_analysis=dependency_analysis,
                correlation_analysis=correlation_analysis,
                causal_graph=self._export_causal_subgraph(failure_component),
                investigation_confidence=investigation_confidence,
                recommended_actions=recommended_actions
            )

            # Cache result
            self.investigation_cache[incident_id] = result

            investigation_time = (datetime.now() - investigation_start).total_seconds()
            self.logger.info(f"Investigation completed in {investigation_time:.2f}s with confidence {investigation_confidence:.3f}")

            return result

        except Exception as e:
            self.logger.error(f"Investigation failed: {e}")
            raise

    async def discover_temporal_patterns(
        self,
        component_data: pd.DataFrame,
        failure_events: pd.DataFrame,
        time_window_hours: int = 24
    ) -> Dict[str, List[Tuple[str, float, float]]]:
        """
        Discover temporal patterns leading to failures.

        Args:
            component_data: Time series component metrics
            failure_events: Failure event data
            time_window_hours: Hours before failure to analyze

        Returns:
            Dictionary mapping components to patterns (metric, lag_hours, strength)
        """
        self.logger.info("Discovering temporal patterns")

        patterns = defaultdict(list)

        try:
            for _, failure in failure_events.iterrows():
                component = failure['component']
                failure_time = pd.to_datetime(failure['timestamp'])

                # Get data window before failure
                window_start = failure_time - timedelta(hours=time_window_hours)
                window_data = component_data[
                    (component_data['timestamp'] >= window_start) &
                    (component_data['timestamp'] < failure_time)
                ]

                if len(window_data) < 5:  # Need minimum data points
                    continue

                # Analyze each metric for patterns
                metrics = [col for col in window_data.columns if col not in ['timestamp', 'component']]

                for metric in metrics:
                    pattern_strength = await self._analyze_temporal_pattern(
                        window_data[metric].values,
                        failure_time,
                        window_data['timestamp'].values
                    )

                    if pattern_strength > self.config['causal_discovery']['min_causal_strength']:
                        # Calculate lag (simplified - using trend analysis)
                        lag_hours = self._calculate_pattern_lag(
                            window_data[metric].values,
                            window_data['timestamp'].values,
                            failure_time
                        )

                        patterns[component].append((metric, lag_hours, pattern_strength))

            # Sort patterns by strength
            for component in patterns:
                patterns[component].sort(key=lambda x: x[2], reverse=True)

            return dict(patterns)

        except Exception as e:
            self.logger.error(f"Temporal pattern discovery failed: {e}")
            return {}

    async def update_causal_knowledge(
        self,
        new_incident: Dict[str, Any],
        investigation_result: InvestigationResult,
        feedback: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Update causal knowledge based on new incident and investigation results.

        Args:
            new_incident: New incident data
            investigation_result: Result of investigation
            feedback: Optional feedback on investigation accuracy
        """
        self.logger.info("Updating causal knowledge base")

        try:
            # Store incident for future learning
            self.historical_incidents.append({
                'incident': new_incident,
                'investigation': investigation_result,
                'feedback': feedback,
                'timestamp': datetime.now()
            })

            # Update causal relationships based on confirmed root causes
            for root_cause in investigation_result.root_causes:
                if feedback is None or feedback.get(root_cause.cause_id, {}).get('correct', True):
                    await self._strengthen_causal_relationship(
                        root_cause.cause_id,
                        investigation_result.failure_component,
                        root_cause.probability,
                        root_cause.impact_score
                    )

            # Learn from incorrect predictions
            if feedback:
                await self._learn_from_feedback(investigation_result, feedback)

            self.logger.info("Causal knowledge updated")

        except Exception as e:
            self.logger.error(f"Failed to update causal knowledge: {e}")

    # Private methods for causal discovery

    async def _discover_causal_relationships(
        self,
        data: pd.DataFrame
    ) -> List[CausalRelationship]:
        """Discover causal relationships from historical data."""
        relationships = []

        try:
            # Prepare data
            feature_columns = [col for col in data.columns if col not in ['timestamp', 'component']]
            X = data[feature_columns].fillna(0)

            # Correlation-based causal discovery (simplified)
            correlations = X.corr()

            for i, var1 in enumerate(feature_columns):
                for j, var2 in enumerate(feature_columns):
                    if i != j and abs(correlations.iloc[i, j]) > self.config['correlation_threshold']:
                        # Determine causal direction using temporal precedence
                        lag, strength = await self._determine_causal_direction(
                            data, var1, var2
                        )

                        if strength > self.config['causal_discovery']['min_causal_strength']:
                            relationship = CausalRelationship(
                                cause=var1 if lag > 0 else var2,
                                effect=var2 if lag > 0 else var1,
                                strength=strength,
                                confidence=abs(correlations.iloc[i, j]),
                                lag_hours=abs(lag),
                                relationship_type="linear"
                            )
                            relationships.append(relationship)

            return relationships

        except Exception as e:
            self.logger.error(f"Causal discovery failed: {e}")
            return []

    async def _determine_causal_direction(
        self,
        data: pd.DataFrame,
        var1: str,
        var2: str
    ) -> Tuple[float, float]:
        """Determine causal direction between two variables."""
        try:
            # Use Granger causality test (simplified implementation)
            max_lag = min(24, len(data) // 10)  # Max 24 hours or 10% of data

            best_lag = 0
            best_strength = 0

            for lag in range(1, max_lag + 1):
                # Create lagged variables
                var1_lagged = data[var1].shift(lag)
                var2_current = data[var2]

                # Remove NaN values
                valid_indices = ~(var1_lagged.isna() | var2_current.isna())
                if valid_indices.sum() < 10:  # Need minimum data points
                    continue

                X_lag = var1_lagged[valid_indices].values.reshape(-1, 1)
                y_current = var2_current[valid_indices].values

                # Fit simple linear model
                model = LinearRegression()
                model.fit(X_lag, y_current)

                # R-squared as strength measure
                strength = model.score(X_lag, y_current)

                if strength > best_strength:
                    best_strength = strength
                    best_lag = lag

            return float(best_lag), float(best_strength)

        except Exception as e:
            self.logger.warning(f"Causal direction determination failed: {e}")
            return 0.0, 0.0

    def _build_dependency_graph(self, component_dependencies: Dict[str, List[str]]) -> None:
        """Build dependency graph from component relationships."""
        self.dependency_graph.clear()

        for component, dependencies in component_dependencies.items():
            self.dependency_graph.add_node(component)
            for dependency in dependencies:
                self.dependency_graph.add_node(dependency)
                self.dependency_graph.add_edge(dependency, component)

    async def _construct_causal_graph(self, relationships: List[CausalRelationship]) -> None:
        """Construct causal graph from discovered relationships."""
        self.causal_graph.clear()

        for rel in relationships:
            self.causal_graph.add_edge(
                rel.cause,
                rel.effect,
                strength=rel.strength,
                confidence=rel.confidence,
                lag_hours=rel.lag_hours,
                relationship_type=rel.relationship_type
            )

            # Store relationship
            key = (rel.cause, rel.effect)
            self.causal_relationships[key] = rel

    async def _enhance_with_incident_data(self, incident_data: pd.DataFrame) -> None:
        """Enhance causal graph with known incident causes."""
        for _, incident in incident_data.iterrows():
            root_cause = incident.get('root_cause')
            failed_component = incident.get('component')

            if root_cause and failed_component:
                # Add or strengthen edge
                if self.causal_graph.has_edge(root_cause, failed_component):
                    # Strengthen existing edge
                    edge_data = self.causal_graph[root_cause][failed_component]
                    edge_data['confidence'] = min(1.0, edge_data['confidence'] + 0.1)
                else:
                    # Add new edge
                    self.causal_graph.add_edge(
                        root_cause,
                        failed_component,
                        strength=0.8,
                        confidence=0.9,
                        lag_hours=0,
                        relationship_type="incident_based"
                    )

    async def _validate_causal_graph(self) -> None:
        """Validate and prune the causal graph."""
        # Remove weak relationships
        weak_edges = []
        for u, v, data in self.causal_graph.edges(data=True):
            if (data.get('strength', 0) < self.config['causal_discovery']['min_causal_strength'] or
                data.get('confidence', 0) < 0.3):
                weak_edges.append((u, v))

        for edge in weak_edges:
            self.causal_graph.remove_edge(*edge)

        # Remove cycles (causal graphs should be DAGs)
        try:
            cycles = list(nx.simple_cycles(self.causal_graph))
            for cycle in cycles:
                # Remove weakest edge in cycle
                weakest_edge = None
                min_strength = float('inf')

                for i in range(len(cycle)):
                    u, v = cycle[i], cycle[(i + 1) % len(cycle)]
                    if self.causal_graph.has_edge(u, v):
                        strength = self.causal_graph[u][v].get('strength', 0)
                        if strength < min_strength:
                            min_strength = strength
                            weakest_edge = (u, v)

                if weakest_edge:
                    self.causal_graph.remove_edge(*weakest_edge)
        except:
            pass  # Graph might already be acyclic

    # Investigation methods

    async def _analyze_dependencies(
        self,
        failure_component: str,
        system_state: pd.DataFrame,
        failure_time: datetime
    ) -> Dict[str, Any]:
        """Analyze component dependencies for root cause investigation."""
        analysis = {
            'upstream_components': [],
            'downstream_components': [],
            'dependency_scores': {},
            'critical_path': []
        }

        try:
            # Find upstream components (dependencies)
            if self.dependency_graph.has_node(failure_component):
                upstream = list(self.dependency_graph.predecessors(failure_component))
                downstream = list(self.dependency_graph.successors(failure_component))

                analysis['upstream_components'] = upstream
                analysis['downstream_components'] = downstream

                # Calculate dependency scores based on system state
                window_start = failure_time - timedelta(hours=2)
                window_data = system_state[
                    (system_state['timestamp'] >= window_start) &
                    (system_state['timestamp'] <= failure_time)
                ]

                for component in upstream:
                    score = self._calculate_dependency_score(
                        component, window_data, failure_time
                    )
                    analysis['dependency_scores'][component] = score

                # Find critical path
                analysis['critical_path'] = self._find_critical_path(
                    failure_component, analysis['dependency_scores']
                )

        except Exception as e:
            self.logger.error(f"Dependency analysis failed: {e}")

        return analysis

    async def _analyze_correlations(
        self,
        failure_component: str,
        system_state: pd.DataFrame,
        failure_time: datetime
    ) -> Dict[str, float]:
        """Analyze correlations between metrics and failure."""
        correlations = {}

        try:
            # Get data window before failure
            window_start = failure_time - timedelta(hours=4)
            window_data = system_state[
                (system_state['timestamp'] >= window_start) &
                (system_state['timestamp'] <= failure_time)
            ]

            if len(window_data) < 5:
                return correlations

            # Create failure indicator
            failure_indicator = np.zeros(len(window_data))
            failure_indicator[-1] = 1  # Last point is failure

            # Calculate correlations for all metrics
            metrics = [col for col in window_data.columns
                      if col not in ['timestamp', 'component'] and window_data[col].dtype in ['float64', 'int64']]

            for metric in metrics:
                if metric in window_data.columns:
                    values = window_data[metric].fillna(0).values
                    if len(values) > 1 and np.std(values) > 0:
                        correlation = np.corrcoef(values, failure_indicator)[0, 1]
                        if not np.isnan(correlation):
                            correlations[metric] = abs(correlation)

        except Exception as e:
            self.logger.error(f"Correlation analysis failed: {e}")

        return correlations

    async def _discover_causal_paths(
        self,
        failure_component: str,
        system_state: pd.DataFrame,
        failure_time: datetime
    ) -> List[List[str]]:
        """Discover causal paths leading to failure."""
        paths = []

        try:
            if not self.causal_graph.has_node(failure_component):
                return paths

            # Find all paths to failure component
            max_depth = self.config['dependency_analysis']['max_depth']

            for node in self.causal_graph.nodes():
                if node != failure_component and self.causal_graph.has_node(node):
                    try:
                        simple_paths = list(nx.all_simple_paths(
                            self.causal_graph,
                            node,
                            failure_component,
                            cutoff=max_depth
                        ))
                        paths.extend(simple_paths)
                    except:
                        continue

            # Filter and rank paths by causal strength
            scored_paths = []
            for path in paths:
                score = self._calculate_path_score(path)
                if score > self.config['dependency_analysis']['min_impact_score']:
                    scored_paths.append((path, score))

            # Sort by score and return top paths
            scored_paths.sort(key=lambda x: x[1], reverse=True)
            return [path for path, _ in scored_paths[:10]]

        except Exception as e:
            self.logger.error(f"Causal path discovery failed: {e}")
            return []

    async def _identify_root_causes(
        self,
        failure_component: str,
        dependency_analysis: Dict[str, Any],
        correlation_analysis: Dict[str, float],
        causal_paths: List[List[str]],
        system_state: pd.DataFrame,
        failure_time: datetime
    ) -> List[RootCause]:
        """Identify most likely root causes."""
        root_causes = []
        evidence_threshold = self.config['investigation']['evidence_weight_threshold']

        try:
            # Combine evidence from different analyses
            candidate_causes = {}

            # Evidence from dependency analysis
            for component, score in dependency_analysis.get('dependency_scores', {}).items():
                if score > evidence_threshold:
                    if component not in candidate_causes:
                        candidate_causes[component] = {
                            'evidence': [],
                            'scores': [],
                            'paths': []
                        }
                    candidate_causes[component]['evidence'].append(f"High dependency score: {score:.3f}")
                    candidate_causes[component]['scores'].append(score)

            # Evidence from correlation analysis
            for metric, correlation in correlation_analysis.items():
                component = metric.split('_')[0] if '_' in metric else 'system'
                if correlation > evidence_threshold:
                    if component not in candidate_causes:
                        candidate_causes[component] = {
                            'evidence': [],
                            'scores': [],
                            'paths': []
                        }
                    candidate_causes[component]['evidence'].append(f"High correlation in {metric}: {correlation:.3f}")
                    candidate_causes[component]['scores'].append(correlation)

            # Evidence from causal paths
            for path in causal_paths[:5]:  # Top 5 paths
                if len(path) > 1:
                    root_component = path[0]
                    path_score = self._calculate_path_score(path)

                    if root_component not in candidate_causes:
                        candidate_causes[root_component] = {
                            'evidence': [],
                            'scores': [],
                            'paths': []
                        }
                    candidate_causes[root_component]['evidence'].append(f"Causal path: {' → '.join(path)}")
                    candidate_causes[root_component]['scores'].append(path_score)
                    candidate_causes[root_component]['paths'].append(path)

            # Create RootCause objects
            for component, data in candidate_causes.items():
                if data['scores']:
                    probability = np.mean(data['scores'])
                    impact_score = max(data['scores'])

                    # Generate intervention suggestions
                    interventions = self._generate_interventions(component, data['evidence'])

                    # Select best causal path
                    causal_path = data['paths'][0] if data['paths'] else [component, failure_component]

                    root_cause = RootCause(
                        cause_id=component,
                        cause_name=component,
                        probability=probability,
                        impact_score=impact_score,
                        evidence=data['evidence'],
                        causal_path=causal_path,
                        time_discovered=datetime.now(),
                        intervention_suggestions=interventions
                    )
                    root_causes.append(root_cause)

            # Sort by probability and impact
            root_causes.sort(key=lambda x: x.probability * x.impact_score, reverse=True)
            return root_causes[:5]  # Return top 5

        except Exception as e:
            self.logger.error(f"Root cause identification failed: {e}")
            return []

    # Helper methods

    def _calculate_dependency_score(
        self,
        component: str,
        system_state: pd.DataFrame,
        failure_time: datetime
    ) -> float:
        """Calculate dependency score for a component."""
        try:
            component_data = system_state[system_state['component'] == component]
            if len(component_data) == 0:
                return 0.0

            # Look for anomalous behavior before failure
            metrics = ['cpu_usage', 'memory_usage', 'error_rate', 'response_time']
            scores = []

            for metric in metrics:
                if metric in component_data.columns:
                    values = component_data[metric].fillna(0).values
                    if len(values) > 1:
                        # Calculate trend and anomalies
                        trend_score = abs(np.polyfit(range(len(values)), values, 1)[0])
                        anomaly_score = np.std(values) / (np.mean(values) + 1e-8)
                        scores.append(min(trend_score + anomaly_score, 1.0))

            return np.mean(scores) if scores else 0.0

        except Exception as e:
            self.logger.warning(f"Dependency score calculation failed: {e}")
            return 0.0

    def _find_critical_path(
        self,
        failure_component: str,
        dependency_scores: Dict[str, float]
    ) -> List[str]:
        """Find critical dependency path to failure."""
        try:
            if not self.dependency_graph.has_node(failure_component):
                return []

            # Find path with highest cumulative score
            best_path = []
            best_score = 0

            for component, score in dependency_scores.items():
                if self.dependency_graph.has_node(component):
                    try:
                        paths = list(nx.all_simple_paths(
                            self.dependency_graph,
                            component,
                            failure_component,
                            cutoff=3
                        ))

                        for path in paths:
                            path_score = sum(dependency_scores.get(node, 0) for node in path)
                            if path_score > best_score:
                                best_score = path_score
                                best_path = path
                    except:
                        continue

            return best_path

        except Exception as e:
            self.logger.warning(f"Critical path finding failed: {e}")
            return []

    def _calculate_path_score(self, path: List[str]) -> float:
        """Calculate score for a causal path."""
        if len(path) < 2:
            return 0.0

        total_score = 0.0
        edge_count = 0

        for i in range(len(path) - 1):
            if self.causal_graph.has_edge(path[i], path[i + 1]):
                edge_data = self.causal_graph[path[i]][path[i + 1]]
                strength = edge_data.get('strength', 0)
                confidence = edge_data.get('confidence', 0)
                total_score += strength * confidence
                edge_count += 1

        return total_score / max(edge_count, 1)

    def _generate_interventions(self, component: str, evidence: List[str]) -> List[str]:
        """Generate intervention suggestions for a root cause."""
        interventions = []

        # Generic interventions
        interventions.append(f"Monitor {component} closely")
        interventions.append(f"Check {component} configuration")

        # Evidence-specific interventions
        for ev in evidence:
            if "cpu" in ev.lower():
                interventions.append("Consider CPU optimization or scaling")
            elif "memory" in ev.lower():
                interventions.append("Investigate memory leaks or increase allocation")
            elif "error" in ev.lower():
                interventions.append("Review error logs and fix underlying issues")
            elif "response_time" in ev.lower():
                interventions.append("Optimize performance or add caching")

        return list(set(interventions))  # Remove duplicates

    def _calculate_investigation_confidence(
        self,
        root_causes: List[RootCause],
        dependency_analysis: Dict[str, Any],
        correlation_analysis: Dict[str, float]
    ) -> float:
        """Calculate overall confidence in the investigation."""
        if not root_causes:
            return 0.0

        # Base confidence from root causes
        avg_probability = np.mean([rc.probability for rc in root_causes])

        # Evidence diversity bonus
        evidence_types = set()
        for rc in root_causes:
            for evidence in rc.evidence:
                if "dependency" in evidence.lower():
                    evidence_types.add("dependency")
                elif "correlation" in evidence.lower():
                    evidence_types.add("correlation")
                elif "causal" in evidence.lower():
                    evidence_types.add("causal")

        diversity_bonus = len(evidence_types) * 0.1

        # Convergence bonus (multiple analyses pointing to same cause)
        convergence_bonus = 0.0
        if len(dependency_analysis.get('dependency_scores', {})) > 0 and correlation_analysis:
            common_components = set(dependency_analysis['dependency_scores'].keys()) & set(
                metric.split('_')[0] for metric in correlation_analysis.keys()
            )
            if common_components:
                convergence_bonus = 0.2

        confidence = min(avg_probability + diversity_bonus + convergence_bonus, 1.0)
        return confidence

    async def _generate_investigation_actions(
        self,
        root_causes: List[RootCause],
        failure_component: str,
        incident_context: Optional[Dict[str, Any]]
    ) -> List[str]:
        """Generate recommended actions based on investigation."""
        actions = []

        if not root_causes:
            actions.append("Manual investigation required - automated analysis inconclusive")
            return actions

        # Primary actions based on top root cause
        top_cause = root_causes[0]
        actions.extend(top_cause.intervention_suggestions)

        # Secondary actions
        if len(root_causes) > 1:
            actions.append("Monitor secondary root causes for verification")

        # Context-specific actions
        if incident_context:
            severity = incident_context.get('severity', 'medium')
            if severity in ['high', 'critical']:
                actions.append("Consider immediate failover or service degradation")

        # Generic follow-up actions
        actions.append("Document findings for future reference")
        actions.append("Update monitoring and alerting based on discovered patterns")

        return actions

    async def _analyze_temporal_pattern(
        self,
        metric_values: np.ndarray,
        failure_time: datetime,
        timestamps: np.ndarray
    ) -> float:
        """Analyze temporal pattern strength in metric leading to failure."""
        if len(metric_values) < 3:
            return 0.0

        try:
            # Calculate trend strength
            x = np.arange(len(metric_values))
            coeffs = np.polyfit(x, metric_values, 1)
            trend_strength = abs(coeffs[0]) / (np.std(metric_values) + 1e-8)

            # Calculate volatility change
            mid_point = len(metric_values) // 2
            early_std = np.std(metric_values[:mid_point])
            late_std = np.std(metric_values[mid_point:])
            volatility_change = abs(late_std - early_std) / (early_std + 1e-8)

            # Combine measures
            pattern_strength = min((trend_strength + volatility_change) / 2, 1.0)
            return pattern_strength

        except Exception as e:
            self.logger.warning(f"Temporal pattern analysis failed: {e}")
            return 0.0

    def _calculate_pattern_lag(
        self,
        metric_values: np.ndarray,
        timestamps: np.ndarray,
        failure_time: datetime
    ) -> float:
        """Calculate lag time for temporal pattern."""
        # Simplified: find point of maximum change
        if len(metric_values) < 2:
            return 0.0

        try:
            changes = np.abs(np.diff(metric_values))
            max_change_idx = np.argmax(changes)

            # Convert index to time lag
            total_duration_hours = (failure_time - pd.to_datetime(timestamps[0])).total_seconds() / 3600
            lag_ratio = (len(metric_values) - max_change_idx) / len(metric_values)
            lag_hours = total_duration_hours * lag_ratio

            return max(0.0, lag_hours)

        except Exception as e:
            self.logger.warning(f"Pattern lag calculation failed: {e}")
            return 0.0

    async def _strengthen_causal_relationship(
        self,
        cause: str,
        effect: str,
        probability: float,
        impact: float
    ) -> None:
        """Strengthen a causal relationship based on confirmed evidence."""
        if self.causal_graph.has_edge(cause, effect):
            edge_data = self.causal_graph[cause][effect]
            edge_data['strength'] = min(1.0, edge_data['strength'] + 0.1)
            edge_data['confidence'] = min(1.0, edge_data['confidence'] + 0.05)
        else:
            self.causal_graph.add_edge(
                cause,
                effect,
                strength=probability,
                confidence=impact,
                lag_hours=0,
                relationship_type="learned"
            )

    async def _learn_from_feedback(
        self,
        investigation_result: InvestigationResult,
        feedback: Dict[str, Any]
    ) -> None:
        """Learn from feedback on investigation accuracy."""
        # Adjust causal relationships based on feedback
        for root_cause in investigation_result.root_causes:
            cause_feedback = feedback.get(root_cause.cause_id, {})
            if 'correct' in cause_feedback:
                if cause_feedback['correct']:
                    # Strengthen relationships in causal path
                    for i in range(len(root_cause.causal_path) - 1):
                        await self._strengthen_causal_relationship(
                            root_cause.causal_path[i],
                            root_cause.causal_path[i + 1],
                            0.1,
                            0.1
                        )
                else:
                    # Weaken relationships
                    for i in range(len(root_cause.causal_path) - 1):
                        cause_node = root_cause.causal_path[i]
                        effect_node = root_cause.causal_path[i + 1]
                        if self.causal_graph.has_edge(cause_node, effect_node):
                            edge_data = self.causal_graph[cause_node][effect_node]
                            edge_data['strength'] = max(0.0, edge_data['strength'] - 0.1)

    def _export_causal_subgraph(self, center_node: str) -> Dict[str, List[str]]:
        """Export causal subgraph around a center node."""
        subgraph = {}

        if self.causal_graph.has_node(center_node):
            # Get nodes within 2 hops
            nodes = set([center_node])
            nodes.update(self.causal_graph.predecessors(center_node))
            nodes.update(self.causal_graph.successors(center_node))

            for node in list(nodes):
                nodes.update(self.causal_graph.predecessors(node))
                nodes.update(self.causal_graph.successors(node))

            # Build adjacency list
            for node in nodes:
                subgraph[node] = list(self.causal_graph.successors(node))

        return subgraph

    def get_causal_graph_summary(self) -> Dict[str, Any]:
        """Get summary of the causal graph."""
        return {
            "nodes": len(self.causal_graph.nodes),
            "edges": len(self.causal_graph.edges),
            "is_dag": nx.is_directed_acyclic_graph(self.causal_graph),
            "components": nx.number_weakly_connected_components(self.causal_graph),
            "avg_degree": sum(dict(self.causal_graph.degree()).values()) / max(len(self.causal_graph.nodes), 1)
        }