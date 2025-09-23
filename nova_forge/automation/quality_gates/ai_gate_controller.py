"""
AI-Enhanced Quality Gate Controller for Nova Forge

Advanced quality gate management with adaptive thresholds, machine learning-based
adjustments, and intelligent policy enforcement for enterprise-grade quality assurance.
"""

import asyncio
import logging
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, asdict, field
from enum import Enum
import yaml

import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler


class GateStatus(Enum):
    """Enhanced status of quality gate evaluation."""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    BLOCKED = "blocked"
    BYPASSED = "bypassed"
    CONDITIONALLY_PASSED = "conditionally_passed"


class GatePolicy(Enum):
    """Quality gate enforcement policies."""
    STRICT = "strict"           # Must pass all gates
    PROGRESSIVE = "progressive" # Gradual improvement required
    ADAPTIVE = "adaptive"       # AI-adjusted thresholds
    EMERGENCY = "emergency"     # Relaxed for critical fixes
    LEARNING = "learning"       # Machine learning optimization


@dataclass
class EnhancedQualityGate:
    """Enhanced quality gate definition with AI capabilities."""
    id: str
    name: str
    description: str
    metric_type: str
    threshold_value: Union[int, float]
    comparison_operator: str  # "<=", ">=", "==", "!=", "<", ">"
    severity: str = "high"  # critical, high, medium, low
    enabled: bool = True
    bypass_conditions: List[str] = field(default_factory=list)
    adaptive_enabled: bool = True
    historical_weight: float = 0.3
    project_context_weight: float = 0.2
    ai_optimization: bool = True
    learning_rate: float = 0.1
    confidence_threshold: float = 0.7
    business_impact_weight: float = 0.2


@dataclass
class GateEvaluationResult:
    """Enhanced result of gate evaluation with AI insights."""
    gate_id: str
    gate_name: str
    status: GateStatus
    actual_value: Union[int, float]
    threshold_value: Union[int, float]
    adapted_threshold: Optional[Union[int, float]]
    message: str
    confidence: float = 1.0
    bypass_reason: Optional[str] = None
    recommendation: Optional[str] = None
    ai_insights: Optional[Dict[str, Any]] = None
    historical_context: Optional[Dict[str, Any]] = None
    business_impact: Optional[str] = None
    remediation_effort: Optional[str] = None


@dataclass
class QualityGateReport:
    """Comprehensive quality gate evaluation report."""
    id: str
    timestamp: str
    commit_hash: Optional[str]
    branch: str
    policy_used: GatePolicy
    overall_status: GateStatus
    gate_evaluations: List[GateEvaluationResult]
    metrics: Dict[str, Any]
    adaptive_adjustments: Dict[str, Any]
    ai_recommendations: List[str]
    compliance_summary: Optional[Dict[str, Any]] = None
    executive_summary: Optional[Dict[str, Any]] = None
    trend_analysis: Optional[Dict[str, Any]] = None


class ProjectIntelligenceAnalyzer:
    """Advanced project intelligence analyzer for context-aware quality gates."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    async def analyze_comprehensive_context(self, project_path: str) -> Dict[str, Any]:
        """Comprehensive project context analysis."""
        try:
            context = {
                "maturity_metrics": await self._analyze_project_maturity(project_path),
                "velocity_metrics": await self._analyze_development_velocity(project_path),
                "quality_trends": await self._analyze_quality_trends(project_path),
                "team_metrics": await self._analyze_team_metrics(project_path),
                "business_context": await self._analyze_business_context(project_path),
                "risk_assessment": await self._analyze_risk_factors(project_path),
                "compliance_status": await self._analyze_compliance_status(project_path)
            }

            # Calculate composite scores
            context["composite_maturity_score"] = self._calculate_composite_maturity(context)
            context["risk_score"] = self._calculate_risk_score(context)
            context["velocity_score"] = self._calculate_velocity_score(context)

            return context

        except Exception as e:
            self.logger.error(f"Error analyzing project context: {e}")
            return self._get_default_context()

    async def _analyze_project_maturity(self, project_path: str) -> Dict[str, float]:
        """Analyze comprehensive project maturity metrics."""
        try:
            maturity_metrics = {
                "code_maturity": 0.0,
                "architecture_maturity": 0.0,
                "testing_maturity": 0.0,
                "documentation_maturity": 0.0,
                "process_maturity": 0.0,
                "security_maturity": 0.0
            }

            # Code maturity analysis
            maturity_metrics["code_maturity"] = await self._analyze_code_maturity(project_path)

            # Architecture maturity
            maturity_metrics["architecture_maturity"] = await self._analyze_architecture_maturity(project_path)

            # Testing maturity
            maturity_metrics["testing_maturity"] = await self._analyze_testing_maturity(project_path)

            # Documentation maturity
            maturity_metrics["documentation_maturity"] = await self._analyze_documentation_maturity(project_path)

            # Process maturity
            maturity_metrics["process_maturity"] = await self._analyze_process_maturity(project_path)

            # Security maturity
            maturity_metrics["security_maturity"] = await self._analyze_security_maturity(project_path)

            return maturity_metrics

        except Exception as e:
            self.logger.debug(f"Error analyzing project maturity: {e}")
            return {metric: 0.5 for metric in ["code_maturity", "architecture_maturity", "testing_maturity",
                                             "documentation_maturity", "process_maturity", "security_maturity"]}

    async def _analyze_code_maturity(self, project_path: str) -> float:
        """Analyze code maturity indicators."""
        try:
            score = 0.0
            factors = 0

            # Code organization
            if self._has_proper_structure(project_path):
                score += 0.2
            factors += 1

            # Naming conventions
            if await self._follows_naming_conventions(project_path):
                score += 0.2
            factors += 1

            # Error handling
            error_handling_score = await self._analyze_error_handling(project_path)
            score += 0.2 * error_handling_score
            factors += 1

            # Code reusability
            reusability_score = await self._analyze_code_reusability(project_path)
            score += 0.2 * reusability_score
            factors += 1

            # Performance considerations
            performance_score = await self._analyze_performance_patterns(project_path)
            score += 0.2 * performance_score
            factors += 1

            return score / factors if factors > 0 else 0.5

        except Exception as e:
            self.logger.debug(f"Error analyzing code maturity: {e}")
            return 0.5

    def _has_proper_structure(self, project_path: str) -> bool:
        """Check for proper project structure."""
        expected_dirs = ["src", "tests", "docs", "scripts"]
        return any(os.path.exists(os.path.join(project_path, d)) for d in expected_dirs)

    async def _follows_naming_conventions(self, project_path: str) -> bool:
        """Check if code follows naming conventions."""
        try:
            import re
            convention_score = 0
            total_files = 0

            for root, dirs, files in os.walk(project_path):
                for file in files:
                    if file.endswith('.py'):
                        total_files += 1
                        file_path = os.path.join(root, file)

                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                content = f.read()

                            # Check snake_case for functions
                            functions = re.findall(r'def\s+([a-zA-Z_][a-zA-Z0-9_]*)', content)
                            snake_case_functions = [f for f in functions if re.match(r'^[a-z_][a-z0-9_]*$', f)]

                            if functions and len(snake_case_functions) / len(functions) > 0.8:
                                convention_score += 1

                        except Exception:
                            continue

            return (convention_score / total_files) > 0.7 if total_files > 0 else False

        except Exception as e:
            self.logger.debug(f"Error checking naming conventions: {e}")
            return False

    async def _analyze_error_handling(self, project_path: str) -> float:
        """Analyze error handling patterns."""
        try:
            import re
            total_functions = 0
            functions_with_error_handling = 0

            for root, dirs, files in os.walk(project_path):
                for file in files:
                    if file.endswith('.py'):
                        file_path = os.path.join(root, file)

                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                content = f.read()

                            # Find functions
                            functions = re.findall(r'def\s+\w+.*?(?=\ndef|\nclass|\n\S|\Z)', content, re.DOTALL)
                            total_functions += len(functions)

                            # Check for error handling
                            for func in functions:
                                if 'try:' in func or 'except' in func or 'raise' in func:
                                    functions_with_error_handling += 1

                        except Exception:
                            continue

            return functions_with_error_handling / total_functions if total_functions > 0 else 0.0

        except Exception as e:
            self.logger.debug(f"Error analyzing error handling: {e}")
            return 0.0

    async def _analyze_code_reusability(self, project_path: str) -> float:
        """Analyze code reusability metrics."""
        try:
            # Look for common patterns indicating good reusability
            reusability_indicators = {
                "utility_modules": 0.0,
                "base_classes": 0.0,
                "shared_functions": 0.0,
                "configuration_management": 0.0
            }

            # Check for utility/common modules
            common_dirs = ["utils", "common", "shared", "lib", "core"]
            if any(os.path.exists(os.path.join(project_path, d)) for d in common_dirs):
                reusability_indicators["utility_modules"] = 1.0

            # Check for base classes and inheritance
            import re
            base_class_count = 0
            total_classes = 0

            for root, dirs, files in os.walk(project_path):
                for file in files:
                    if file.endswith('.py'):
                        file_path = os.path.join(root, file)

                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                content = f.read()

                            classes = re.findall(r'class\s+\w+', content)
                            total_classes += len(classes)

                            # Look for inheritance patterns
                            inherited_classes = re.findall(r'class\s+\w+\([^)]+\)', content)
                            base_class_count += len(inherited_classes)

                        except Exception:
                            continue

            if total_classes > 0:
                reusability_indicators["base_classes"] = base_class_count / total_classes

            # Check for configuration management
            config_files = ["config.py", "settings.py", "config.yaml", "config.json"]
            if any(os.path.exists(os.path.join(project_path, f)) for f in config_files):
                reusability_indicators["configuration_management"] = 1.0

            return sum(reusability_indicators.values()) / len(reusability_indicators)

        except Exception as e:
            self.logger.debug(f"Error analyzing code reusability: {e}")
            return 0.5

    async def _analyze_performance_patterns(self, project_path: str) -> float:
        """Analyze performance consideration patterns."""
        try:
            import re
            performance_score = 0.0
            total_checks = 4

            # Check for caching mechanisms
            caching_patterns = ["@cache", "@lru_cache", "cache", "redis", "memcached"]
            has_caching = False

            # Check for async patterns
            has_async = False

            # Check for database optimization
            has_db_optimization = False

            # Check for profiling/monitoring
            has_monitoring = False

            for root, dirs, files in os.walk(project_path):
                for file in files:
                    if file.endswith('.py'):
                        file_path = os.path.join(root, file)

                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                content = f.read()

                            # Check for caching
                            if any(pattern in content for pattern in caching_patterns):
                                has_caching = True

                            # Check for async
                            if 'async def' in content or 'await' in content:
                                has_async = True

                            # Check for database optimization
                            if 'select_related' in content or 'prefetch_related' in content or 'bulk_' in content:
                                has_db_optimization = True

                            # Check for monitoring
                            if 'logging' in content or 'metrics' in content or 'prometheus' in content:
                                has_monitoring = True

                        except Exception:
                            continue

            performance_score += 0.25 if has_caching else 0
            performance_score += 0.25 if has_async else 0
            performance_score += 0.25 if has_db_optimization else 0
            performance_score += 0.25 if has_monitoring else 0

            return performance_score

        except Exception as e:
            self.logger.debug(f"Error analyzing performance patterns: {e}")
            return 0.0

    def _calculate_composite_maturity(self, context: Dict[str, Any]) -> float:
        """Calculate composite maturity score."""
        try:
            maturity_metrics = context.get("maturity_metrics", {})
            weights = {
                "code_maturity": 0.25,
                "architecture_maturity": 0.20,
                "testing_maturity": 0.20,
                "documentation_maturity": 0.15,
                "process_maturity": 0.15,
                "security_maturity": 0.05
            }

            composite_score = sum(
                maturity_metrics.get(metric, 0.5) * weight
                for metric, weight in weights.items()
            )

            return round(composite_score, 3)

        except Exception as e:
            self.logger.debug(f"Error calculating composite maturity: {e}")
            return 0.5

    def _calculate_risk_score(self, context: Dict[str, Any]) -> float:
        """Calculate overall risk score."""
        try:
            risk_factors = context.get("risk_assessment", {})

            # Higher risk means higher score (0-1 scale)
            risk_weights = {
                "security_risk": 0.3,
                "complexity_risk": 0.2,
                "maintenance_risk": 0.2,
                "performance_risk": 0.15,
                "compliance_risk": 0.15
            }

            risk_score = sum(
                risk_factors.get(factor, 0.5) * weight
                for factor, weight in risk_weights.items()
            )

            return round(risk_score, 3)

        except Exception as e:
            self.logger.debug(f"Error calculating risk score: {e}")
            return 0.5

    def _calculate_velocity_score(self, context: Dict[str, Any]) -> float:
        """Calculate development velocity score."""
        try:
            velocity_metrics = context.get("velocity_metrics", {})

            # Normalize and weight different velocity indicators
            weights = {
                "commit_frequency": 0.3,
                "feature_delivery": 0.25,
                "bug_fix_speed": 0.2,
                "review_speed": 0.15,
                "deployment_frequency": 0.1
            }

            velocity_score = sum(
                velocity_metrics.get(metric, 0.5) * weight
                for metric, weight in weights.items()
            )

            return round(velocity_score, 3)

        except Exception as e:
            self.logger.debug(f"Error calculating velocity score: {e}")
            return 0.5

    def _get_default_context(self) -> Dict[str, Any]:
        """Get default context when analysis fails."""
        return {
            "maturity_metrics": {
                "code_maturity": 0.5,
                "architecture_maturity": 0.5,
                "testing_maturity": 0.5,
                "documentation_maturity": 0.5,
                "process_maturity": 0.5,
                "security_maturity": 0.5
            },
            "velocity_metrics": {
                "commit_frequency": 0.5,
                "feature_delivery": 0.5,
                "bug_fix_speed": 0.5,
                "review_speed": 0.5,
                "deployment_frequency": 0.5
            },
            "quality_trends": {},
            "team_metrics": {},
            "business_context": {},
            "risk_assessment": {
                "security_risk": 0.5,
                "complexity_risk": 0.5,
                "maintenance_risk": 0.5,
                "performance_risk": 0.5,
                "compliance_risk": 0.5
            },
            "compliance_status": {},
            "composite_maturity_score": 0.5,
            "risk_score": 0.5,
            "velocity_score": 0.5
        }


class AIThresholdOptimizer:
    """AI-powered threshold optimization using machine learning."""

    def __init__(self, data_path: str = "automation/data"):
        self.logger = logging.getLogger(__name__)
        self.data_path = data_path
        self.historical_data = {}
        self.models = {}
        self.performance_history = {}
        self._load_data()

    def _load_data(self):
        """Load historical data and models."""
        try:
            # Load historical threshold performance
            history_file = os.path.join(self.data_path, "threshold_performance.json")
            if os.path.exists(history_file):
                with open(history_file, 'r') as f:
                    self.performance_history = json.load(f)

            # Load gate evaluation history
            eval_history_file = os.path.join(self.data_path, "gate_evaluations.json")
            if os.path.exists(eval_history_file):
                with open(eval_history_file, 'r') as f:
                    self.historical_data = json.load(f)

        except Exception as e:
            self.logger.warning(f"Could not load historical data: {e}")

    async def optimize_threshold(
        self,
        gate: EnhancedQualityGate,
        context: Dict[str, Any],
        recent_evaluations: List[Dict[str, Any]]
    ) -> Tuple[Union[int, float], Dict[str, Any]]:
        """Optimize threshold using AI/ML techniques."""
        try:
            optimization_result = {
                "original_threshold": gate.threshold_value,
                "optimization_method": "ai_learning",
                "confidence": 0.0,
                "reasoning": []
            }

            if not gate.ai_optimization:
                return gate.threshold_value, optimization_result

            # Analyze historical performance
            historical_performance = await self._analyze_historical_performance(gate.id)
            optimization_result["historical_analysis"] = historical_performance

            # Context-based adjustment
            context_adjustment = await self._calculate_context_adjustment(gate, context)
            optimization_result["context_adjustment"] = context_adjustment

            # Machine learning prediction
            ml_adjustment = await self._predict_optimal_adjustment(gate, context, recent_evaluations)
            optimization_result["ml_prediction"] = ml_adjustment

            # Combine adjustments with confidence weighting
            final_adjustment = await self._combine_adjustments(
                historical_performance,
                context_adjustment,
                ml_adjustment,
                gate.learning_rate
            )

            # Calculate optimized threshold
            if "max_" in gate.id:
                optimized_threshold = gate.threshold_value * (1 + final_adjustment)
            else:
                optimized_threshold = gate.threshold_value * (1 - final_adjustment)

            # Ensure reasonable bounds
            if isinstance(gate.threshold_value, int):
                optimized_threshold = max(0, int(optimized_threshold))
            else:
                optimized_threshold = max(0.0, round(optimized_threshold, 3))

            optimization_result["final_adjustment"] = final_adjustment
            optimization_result["optimized_threshold"] = optimized_threshold
            optimization_result["confidence"] = min(1.0, abs(final_adjustment) * 2 + 0.5)

            return optimized_threshold, optimization_result

        except Exception as e:
            self.logger.error(f"Error optimizing threshold for {gate.id}: {e}")
            return gate.threshold_value, {"error": str(e)}

    async def _analyze_historical_performance(self, gate_id: str) -> Dict[str, Any]:
        """Analyze historical performance of a gate."""
        try:
            gate_history = self.performance_history.get(gate_id, [])

            if len(gate_history) < 10:  # Need sufficient history
                return {"adjustment": 0.0, "confidence": 0.1, "reason": "insufficient_history"}

            # Calculate recent pass/fail rates
            recent_history = gate_history[-20:]  # Last 20 evaluations
            pass_rate = sum(1 for eval in recent_history if eval.get("passed", False)) / len(recent_history)

            # Analyze threshold effectiveness
            threshold_changes = [eval.get("threshold_used", 0) for eval in recent_history]
            avg_threshold = np.mean(threshold_changes) if threshold_changes else 0

            # Determine adjustment based on performance
            if pass_rate < 0.3:  # Too strict
                adjustment = 0.15
                reason = "threshold_too_strict"
            elif pass_rate > 0.95:  # Too lenient
                adjustment = -0.1
                reason = "threshold_too_lenient"
            elif 0.7 <= pass_rate <= 0.85:  # Optimal range
                adjustment = 0.0
                reason = "threshold_optimal"
            else:
                adjustment = 0.05 * (0.75 - pass_rate)  # Gradual adjustment
                reason = "gradual_optimization"

            return {
                "adjustment": adjustment,
                "confidence": min(1.0, len(recent_history) / 20),
                "reason": reason,
                "pass_rate": pass_rate,
                "evaluation_count": len(recent_history)
            }

        except Exception as e:
            self.logger.debug(f"Error analyzing historical performance: {e}")
            return {"adjustment": 0.0, "confidence": 0.1, "reason": "analysis_error"}

    async def _calculate_context_adjustment(
        self,
        gate: EnhancedQualityGate,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate adjustment based on project context."""
        try:
            adjustments = {
                "maturity_adjustment": 0.0,
                "risk_adjustment": 0.0,
                "velocity_adjustment": 0.0,
                "business_adjustment": 0.0
            }

            # Maturity-based adjustment
            maturity_score = context.get("composite_maturity_score", 0.5)
            if maturity_score > 0.8:
                adjustments["maturity_adjustment"] = -0.05  # Stricter for mature projects
            elif maturity_score < 0.3:
                adjustments["maturity_adjustment"] = 0.1   # More lenient for immature projects

            # Risk-based adjustment
            risk_score = context.get("risk_score", 0.5)
            if risk_score > 0.7:
                adjustments["risk_adjustment"] = -0.1   # Stricter for high-risk projects
            elif risk_score < 0.3:
                adjustments["risk_adjustment"] = 0.05   # More lenient for low-risk projects

            # Velocity-based adjustment
            velocity_score = context.get("velocity_score", 0.5)
            if velocity_score > 0.8:
                adjustments["velocity_adjustment"] = -0.03  # Slightly stricter for high-velocity teams
            elif velocity_score < 0.3:
                adjustments["velocity_adjustment"] = 0.08   # More lenient for slow teams

            # Business context adjustment
            business_context = context.get("business_context", {})
            if business_context.get("critical_release", False):
                adjustments["business_adjustment"] = -0.15  # Much stricter for critical releases
            elif business_context.get("experimental_feature", False):
                adjustments["business_adjustment"] = 0.1   # More lenient for experiments

            total_adjustment = sum(adjustments.values())
            confidence = 0.8  # High confidence in context-based adjustments

            return {
                "total_adjustment": total_adjustment,
                "individual_adjustments": adjustments,
                "confidence": confidence,
                "reasoning": "context_based_optimization"
            }

        except Exception as e:
            self.logger.debug(f"Error calculating context adjustment: {e}")
            return {"total_adjustment": 0.0, "confidence": 0.1, "reasoning": "error"}

    async def _predict_optimal_adjustment(
        self,
        gate: EnhancedQualityGate,
        context: Dict[str, Any],
        recent_evaluations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Use machine learning to predict optimal threshold adjustment."""
        try:
            if len(recent_evaluations) < 5:
                return {"adjustment": 0.0, "confidence": 0.1, "method": "insufficient_data"}

            # Prepare features for ML model
            features = await self._extract_ml_features(context, recent_evaluations)

            # Simple regression-based prediction (can be enhanced with more sophisticated models)
            if len(recent_evaluations) >= 10:
                # Extract target variable (success rate)
                success_rates = [eval.get("success_rate", 0.5) for eval in recent_evaluations[-10:]]
                threshold_values = [eval.get("threshold_used", gate.threshold_value) for eval in recent_evaluations[-10:]]

                if len(set(threshold_values)) > 1:  # Need threshold variation for regression
                    X = np.array(threshold_values).reshape(-1, 1)
                    y = np.array(success_rates)

                    # Fit linear regression
                    model = LinearRegression()
                    model.fit(X, y)

                    # Predict optimal threshold for target success rate (75%)
                    target_success_rate = 0.75
                    try:
                        optimal_threshold = (target_success_rate - model.intercept_) / model.coef_[0]
                        adjustment = (optimal_threshold - gate.threshold_value) / gate.threshold_value
                        adjustment = np.clip(adjustment, -0.3, 0.3)  # Limit adjustment range

                        return {
                            "adjustment": float(adjustment),
                            "confidence": 0.7,
                            "method": "linear_regression",
                            "predicted_threshold": float(optimal_threshold),
                            "model_score": float(model.score(X, y))
                        }
                    except (ZeroDivisionError, TypeError):
                        pass

            # Fallback to pattern-based prediction
            recent_trends = await self._analyze_recent_trends(recent_evaluations)

            if recent_trends["trend"] == "improving":
                adjustment = -0.05  # Can be slightly stricter
            elif recent_trends["trend"] == "declining":
                adjustment = 0.08   # Should be more lenient
            else:
                adjustment = 0.0    # Stable, no change needed

            return {
                "adjustment": adjustment,
                "confidence": 0.5,
                "method": "trend_analysis",
                "trend_analysis": recent_trends
            }

        except Exception as e:
            self.logger.debug(f"Error in ML prediction: {e}")
            return {"adjustment": 0.0, "confidence": 0.1, "method": "error"}

    async def _extract_ml_features(
        self,
        context: Dict[str, Any],
        evaluations: List[Dict[str, Any]]
    ) -> np.ndarray:
        """Extract features for machine learning model."""
        try:
            features = []

            # Context features
            features.extend([
                context.get("composite_maturity_score", 0.5),
                context.get("risk_score", 0.5),
                context.get("velocity_score", 0.5)
            ])

            # Recent evaluation features
            if evaluations:
                recent_success_rate = np.mean([eval.get("success_rate", 0.5) for eval in evaluations[-5:]])
                recent_threshold_avg = np.mean([eval.get("threshold_used", 0.5) for eval in evaluations[-5:]])
                features.extend([recent_success_rate, recent_threshold_avg])
            else:
                features.extend([0.5, 0.5])

            return np.array(features)

        except Exception as e:
            self.logger.debug(f"Error extracting ML features: {e}")
            return np.array([0.5] * 5)

    async def _analyze_recent_trends(self, evaluations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze recent performance trends."""
        try:
            if len(evaluations) < 3:
                return {"trend": "insufficient_data", "confidence": 0.0}

            # Get success rates from recent evaluations
            recent_rates = [eval.get("success_rate", 0.5) for eval in evaluations[-5:]]

            # Calculate trend
            if len(recent_rates) >= 3:
                # Simple linear trend analysis
                X = np.arange(len(recent_rates))
                y = np.array(recent_rates)

                slope = np.polyfit(X, y, 1)[0]

                if slope > 0.05:
                    trend = "improving"
                elif slope < -0.05:
                    trend = "declining"
                else:
                    trend = "stable"

                return {
                    "trend": trend,
                    "slope": float(slope),
                    "confidence": 0.7,
                    "data_points": len(recent_rates)
                }

            return {"trend": "stable", "confidence": 0.3}

        except Exception as e:
            self.logger.debug(f"Error analyzing trends: {e}")
            return {"trend": "unknown", "confidence": 0.0}

    async def _combine_adjustments(
        self,
        historical: Dict[str, Any],
        context: Dict[str, Any],
        ml_prediction: Dict[str, Any],
        learning_rate: float
    ) -> float:
        """Combine different adjustment recommendations."""
        try:
            adjustments = []
            weights = []

            # Historical adjustment
            hist_adj = historical.get("adjustment", 0.0)
            hist_conf = historical.get("confidence", 0.1)
            adjustments.append(hist_adj)
            weights.append(hist_conf * 0.3)

            # Context adjustment
            ctx_adj = context.get("total_adjustment", 0.0)
            ctx_conf = context.get("confidence", 0.1)
            adjustments.append(ctx_adj)
            weights.append(ctx_conf * 0.4)

            # ML prediction
            ml_adj = ml_prediction.get("adjustment", 0.0)
            ml_conf = ml_prediction.get("confidence", 0.1)
            adjustments.append(ml_adj)
            weights.append(ml_conf * 0.3)

            # Weighted average
            if sum(weights) > 0:
                combined_adjustment = sum(adj * weight for adj, weight in zip(adjustments, weights)) / sum(weights)
            else:
                combined_adjustment = 0.0

            # Apply learning rate to moderate changes
            final_adjustment = combined_adjustment * learning_rate

            # Ensure reasonable bounds
            final_adjustment = np.clip(final_adjustment, -0.5, 0.5)

            return float(final_adjustment)

        except Exception as e:
            self.logger.debug(f"Error combining adjustments: {e}")
            return 0.0

    def record_evaluation_result(
        self,
        gate_id: str,
        threshold_used: Union[int, float],
        actual_value: Union[int, float],
        passed: bool,
        context: Dict[str, Any]
    ):
        """Record evaluation result for learning."""
        try:
            if gate_id not in self.performance_history:
                self.performance_history[gate_id] = []

            evaluation_record = {
                "timestamp": datetime.utcnow().isoformat(),
                "threshold_used": threshold_used,
                "actual_value": actual_value,
                "passed": passed,
                "success_rate": 1.0 if passed else 0.0,
                "context_snapshot": {
                    "maturity_score": context.get("composite_maturity_score", 0.5),
                    "risk_score": context.get("risk_score", 0.5),
                    "velocity_score": context.get("velocity_score", 0.5)
                }
            }

            self.performance_history[gate_id].append(evaluation_record)

            # Keep only recent history (last 100 evaluations)
            self.performance_history[gate_id] = self.performance_history[gate_id][-100:]

            # Save to disk periodically
            if len(self.performance_history[gate_id]) % 10 == 0:
                self._save_performance_history()

        except Exception as e:
            self.logger.error(f"Error recording evaluation result: {e}")

    def _save_performance_history(self):
        """Save performance history to disk."""
        try:
            os.makedirs(self.data_path, exist_ok=True)
            history_file = os.path.join(self.data_path, "threshold_performance.json")
            with open(history_file, 'w') as f:
                json.dump(self.performance_history, f, indent=2)
        except Exception as e:
            self.logger.error(f"Error saving performance history: {e}")


class AIEnhancedQualityGateController:
    """AI-Enhanced Quality Gate Controller with advanced intelligence and learning."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the AI-enhanced quality gate controller."""
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        self.gates = self._load_enhanced_gates()
        self.intelligence_analyzer = ProjectIntelligenceAnalyzer()
        self.threshold_optimizer = AIThresholdOptimizer()

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load enhanced configuration."""
        default_config = {
            "default_policy": "adaptive",
            "ai_optimization": {
                "enabled": True,
                "learning_rate": 0.1,
                "confidence_threshold": 0.7,
                "min_history_points": 10
            },
            "enterprise_features": {
                "compliance_tracking": True,
                "executive_reporting": True,
                "audit_trail": True,
                "sla_monitoring": True
            },
            "notification_settings": {
                "slack_webhook": None,
                "email_alerts": [],
                "teams_webhook": None,
                "pagerduty_key": None
            },
            "bypass_conditions": {
                "emergency_fix": True,
                "hotfix_branch": True,
                "security_patch": True,
                "executive_override": True
            }
        }

        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = yaml.safe_load(f)
                default_config.update(user_config)

        return default_config

    def _load_enhanced_gates(self) -> Dict[str, EnhancedQualityGate]:
        """Load enhanced quality gate definitions."""
        default_gates = {
            "max_critical_findings": EnhancedQualityGate(
                id="max_critical_findings",
                name="Maximum Critical Findings",
                description="Maximum number of critical security/quality issues",
                metric_type="count",
                threshold_value=0,
                comparison_operator="<=",
                severity="critical",
                bypass_conditions=["emergency_fix", "executive_override"]
            ),
            "max_high_findings": EnhancedQualityGate(
                id="max_high_findings",
                name="Maximum High Severity Findings",
                description="Maximum number of high severity issues",
                metric_type="count",
                threshold_value=5,
                comparison_operator="<=",
                severity="high"
            ),
            "min_quality_score": EnhancedQualityGate(
                id="min_quality_score",
                name="Minimum Quality Score",
                description="Minimum overall code quality score",
                metric_type="score",
                threshold_value=0.8,
                comparison_operator=">=",
                severity="high"
            ),
            "max_security_risk": EnhancedQualityGate(
                id="max_security_risk",
                name="Maximum Security Risk Score",
                description="Maximum acceptable security risk score",
                metric_type="score",
                threshold_value=0.2,
                comparison_operator="<=",
                severity="critical"
            ),
            "min_test_coverage": EnhancedQualityGate(
                id="min_test_coverage",
                name="Minimum Test Coverage",
                description="Minimum required test coverage percentage",
                metric_type="percentage",
                threshold_value=0.8,
                comparison_operator=">=",
                severity="medium"
            ),
            "max_technical_debt": EnhancedQualityGate(
                id="max_technical_debt",
                name="Maximum Technical Debt Score",
                description="Maximum acceptable technical debt score",
                metric_type="score",
                threshold_value=0.3,
                comparison_operator="<=",
                severity="medium"
            ),
            "min_maintainability": EnhancedQualityGate(
                id="min_maintainability",
                name="Minimum Maintainability Score",
                description="Minimum code maintainability score",
                metric_type="score",
                threshold_value=0.7,
                comparison_operator=">=",
                severity="medium"
            ),
            "max_complexity": EnhancedQualityGate(
                id="max_complexity",
                name="Maximum Code Complexity",
                description="Maximum acceptable code complexity score",
                metric_type="score",
                threshold_value=0.4,
                comparison_operator="<=",
                severity="medium"
            )
        }

        # Load custom gates
        gates_config_path = "automation/quality_gates/ai_gate_policies.yaml"
        if os.path.exists(gates_config_path):
            try:
                with open(gates_config_path, 'r') as f:
                    custom_gates = yaml.safe_load(f)
                    for gate_id, gate_config in custom_gates.get("gates", {}).items():
                        default_gates[gate_id] = EnhancedQualityGate(
                            id=gate_id,
                            **gate_config
                        )
            except Exception as e:
                self.logger.warning(f"Could not load custom gates: {e}")

        return default_gates

    async def evaluate_quality_gates(
        self,
        metrics: Dict[str, Any],
        context: Dict[str, Any],
        policy: Optional[GatePolicy] = None
    ) -> QualityGateReport:
        """Evaluate quality gates with AI enhancement."""
        report_id = f"ai_gate_eval_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        if policy is None:
            policy_str = self.config.get("default_policy", "adaptive")
            policy = GatePolicy(policy_str)

        self.logger.info(f"Evaluating AI-enhanced quality gates with policy: {policy.value}")

        try:
            # Comprehensive project intelligence analysis
            project_context = await self.intelligence_analyzer.analyze_comprehensive_context(
                context.get("project_path", ".")
            )

            # Merge with provided context
            enhanced_context = {**context, **project_context}

            # Evaluate each gate with AI optimization
            gate_evaluations = []
            adaptive_adjustments = {}

            for gate_id, gate in self.gates.items():
                if not gate.enabled:
                    continue

                evaluation = await self._evaluate_enhanced_gate(
                    gate, metrics, enhanced_context, policy
                )
                gate_evaluations.append(evaluation)

                if evaluation.adapted_threshold is not None:
                    adaptive_adjustments[gate_id] = {
                        "original": evaluation.threshold_value,
                        "adapted": evaluation.adapted_threshold,
                        "adjustment_factor": (evaluation.adapted_threshold - evaluation.threshold_value) / evaluation.threshold_value
                    }

                # Record for AI learning
                self.threshold_optimizer.record_evaluation_result(
                    gate_id,
                    evaluation.adapted_threshold or evaluation.threshold_value,
                    evaluation.actual_value,
                    evaluation.status == GateStatus.PASSED,
                    enhanced_context
                )

            # Determine overall status with AI insights
            overall_status = self._determine_enhanced_status(gate_evaluations, policy, enhanced_context)

            # Generate AI-powered recommendations
            ai_recommendations = await self._generate_ai_recommendations(
                gate_evaluations, enhanced_context, policy
            )

            # Generate compliance and executive summaries
            compliance_summary = self._generate_compliance_summary(gate_evaluations, enhanced_context)
            executive_summary = self._generate_executive_summary(
                gate_evaluations, enhanced_context, overall_status
            )

            # Trend analysis
            trend_analysis = await self._perform_trend_analysis(gate_evaluations, enhanced_context)

            # Create comprehensive report
            report = QualityGateReport(
                id=report_id,
                timestamp=datetime.utcnow().isoformat(),
                commit_hash=context.get("commit_hash"),
                branch=context.get("branch", "unknown"),
                policy_used=policy,
                overall_status=overall_status,
                gate_evaluations=gate_evaluations,
                metrics=metrics,
                adaptive_adjustments=adaptive_adjustments,
                ai_recommendations=ai_recommendations,
                compliance_summary=compliance_summary,
                executive_summary=executive_summary,
                trend_analysis=trend_analysis
            )

            self.logger.info(
                f"AI-enhanced quality gate evaluation completed: {overall_status.value} "
                f"({len([e for e in gate_evaluations if e.status == GateStatus.PASSED])}/{len(gate_evaluations)} passed)"
            )

            return report

        except Exception as e:
            self.logger.error(f"AI-enhanced quality gate evaluation failed: {e}")
            raise

    async def _evaluate_enhanced_gate(
        self,
        gate: EnhancedQualityGate,
        metrics: Dict[str, Any],
        context: Dict[str, Any],
        policy: GatePolicy
    ) -> GateEvaluationResult:
        """Evaluate a single gate with AI enhancement."""
        try:
            # Extract actual value
            actual_value = self._extract_metric_value(gate.metric_type, gate.id, metrics)

            # AI-optimized threshold calculation
            adapted_threshold = None
            threshold_value = gate.threshold_value

            if policy in [GatePolicy.ADAPTIVE, GatePolicy.LEARNING] and gate.ai_optimization:
                # Get recent evaluations for this gate
                recent_evaluations = self.threshold_optimizer.performance_history.get(gate.id, [])[-10:]

                adapted_threshold, optimization_details = await self.threshold_optimizer.optimize_threshold(
                    gate, context, recent_evaluations
                )
                threshold_value = adapted_threshold

            # Evaluate gate with confidence scoring
            status, confidence = self._evaluate_gate_with_confidence(
                actual_value, threshold_value, gate.comparison_operator, context
            )

            # Check bypass conditions
            bypass_reason = self._check_enhanced_bypass_conditions(gate, context, policy)
            if bypass_reason:
                status = GateStatus.BYPASSED

            # Generate AI insights
            ai_insights = await self._generate_gate_ai_insights(
                gate, actual_value, threshold_value, status, context
            )

            # Enhanced messaging and recommendations
            message = self._generate_enhanced_message(gate, actual_value, threshold_value, status, ai_insights)
            recommendation = await self._generate_ai_recommendation(
                gate, actual_value, threshold_value, status, ai_insights, context
            )

            # Business impact assessment
            business_impact = self._assess_business_impact(gate, status, context)

            # Remediation effort estimation
            remediation_effort = self._estimate_remediation_effort(gate, actual_value, threshold_value, status)

            return GateEvaluationResult(
                gate_id=gate.id,
                gate_name=gate.name,
                status=status,
                actual_value=actual_value,
                threshold_value=gate.threshold_value,
                adapted_threshold=adapted_threshold,
                message=message,
                confidence=confidence,
                bypass_reason=bypass_reason,
                recommendation=recommendation,
                ai_insights=ai_insights,
                business_impact=business_impact,
                remediation_effort=remediation_effort
            )

        except Exception as e:
            self.logger.error(f"Error evaluating enhanced gate {gate.id}: {e}")
            return GateEvaluationResult(
                gate_id=gate.id,
                gate_name=gate.name,
                status=GateStatus.FAILED,
                actual_value=0,
                threshold_value=gate.threshold_value,
                adapted_threshold=None,
                message=f"Evaluation failed: {e}"
            )

    def _extract_metric_value(self, metric_type: str, gate_id: str, metrics: Dict[str, Any]) -> Union[int, float]:
        """Enhanced metric value extraction."""
        try:
            # Handle complex metric paths
            if "." in gate_id:
                # Support nested metric paths like "security.vulnerability_score"
                keys = gate_id.split(".")
                value = metrics
                for key in keys:
                    value = value.get(key, 0)
                return value

            # Standard extraction patterns
            if "findings_by_severity" in metrics:
                if "critical" in gate_id:
                    return metrics["findings_by_severity"].get("critical", 0)
                elif "high" in gate_id:
                    return metrics["findings_by_severity"].get("high", 0)

            # AI-enhanced metric extraction
            ai_metrics = metrics.get("ai_analysis", {})
            if "security_risk" in gate_id:
                return ai_metrics.get("security_risk_score", metrics.get("security_risk_score", 0.0))

            if "quality_score" in gate_id:
                return metrics.get("quality_score", 0.0)

            if "test_coverage" in gate_id:
                return metrics.get("test_coverage", 0.0)

            if "technical_debt" in gate_id:
                return ai_metrics.get("technical_debt_score", metrics.get("technical_debt_score", 0.0))

            if "maintainability" in gate_id:
                return ai_metrics.get("maintainability_score", metrics.get("maintainability_score", 0.0))

            if "complexity" in gate_id:
                return ai_metrics.get("complexity_score", metrics.get("complexity_score", 0.0))

            # Generic extraction
            gate_key = gate_id.replace("max_", "").replace("min_", "")
            return metrics.get(gate_key, 0)

        except Exception as e:
            self.logger.debug(f"Error extracting metric value for {gate_id}: {e}")
            return 0

    def _evaluate_gate_with_confidence(
        self,
        actual: Union[int, float],
        threshold: Union[int, float],
        operator: str,
        context: Dict[str, Any]
    ) -> Tuple[GateStatus, float]:
        """Evaluate gate with confidence scoring."""
        try:
            # Basic evaluation
            if operator == "<=":
                passed = actual <= threshold
                confidence_factor = abs(actual - threshold) / max(threshold, 1)
            elif operator == ">=":
                passed = actual >= threshold
                confidence_factor = abs(actual - threshold) / max(threshold, 1)
            elif operator == "<":
                passed = actual < threshold
                confidence_factor = abs(actual - threshold) / max(threshold, 1)
            elif operator == ">":
                passed = actual > threshold
                confidence_factor = abs(actual - threshold) / max(threshold, 1)
            elif operator == "==":
                passed = actual == threshold
                confidence_factor = 1.0 if passed else 0.0
            elif operator == "!=":
                passed = actual != threshold
                confidence_factor = 1.0 if passed else 0.0
            else:
                passed = False
                confidence_factor = 0.0

            # Calculate confidence (higher difference = higher confidence)
            confidence = min(1.0, 0.5 + confidence_factor * 0.5)

            # Adjust status based on confidence and context
            if passed:
                if confidence > 0.9:
                    status = GateStatus.PASSED
                elif confidence > 0.7:
                    status = GateStatus.PASSED
                else:
                    status = GateStatus.CONDITIONALLY_PASSED
            else:
                if confidence > 0.8:
                    status = GateStatus.FAILED
                else:
                    status = GateStatus.WARNING

            return status, confidence

        except Exception as e:
            self.logger.debug(f"Error evaluating gate with confidence: {e}")
            return GateStatus.FAILED, 0.0

    def _check_enhanced_bypass_conditions(
        self,
        gate: EnhancedQualityGate,
        context: Dict[str, Any],
        policy: GatePolicy
    ) -> Optional[str]:
        """Enhanced bypass condition checking."""
        # Policy-level bypasses
        if policy == GatePolicy.EMERGENCY:
            return "Emergency policy active"

        # Context-based bypasses
        if context.get("is_hotfix", False) and "hotfix_branch" in gate.bypass_conditions:
            return "Hotfix branch"

        if context.get("is_emergency", False) and "emergency_fix" in gate.bypass_conditions:
            return "Emergency fix"

        if context.get("executive_override", False) and "executive_override" in gate.bypass_conditions:
            return "Executive override"

        # AI-suggested bypasses (based on context analysis)
        composite_maturity = context.get("composite_maturity_score", 0.5)
        if composite_maturity < 0.2 and gate.severity in ["medium", "low"]:
            return "Project too immature for this gate"

        # Time-based bypasses
        if context.get("deadline_pressure", False) and gate.severity == "low":
            return "Deadline pressure - low severity gate bypassed"

        return None

    async def _generate_gate_ai_insights(
        self,
        gate: EnhancedQualityGate,
        actual_value: Union[int, float],
        threshold_value: Union[int, float],
        status: GateStatus,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate AI insights for gate evaluation."""
        try:
            insights = {
                "impact_analysis": {},
                "trend_prediction": {},
                "remediation_suggestions": [],
                "context_relevance": {}
            }

            # Impact analysis
            if status == GateStatus.FAILED:
                impact_severity = "high" if gate.severity == "critical" else "medium"
                insights["impact_analysis"] = {
                    "severity": impact_severity,
                    "affected_areas": self._identify_affected_areas(gate.id),
                    "downstream_effects": self._predict_downstream_effects(gate.id, actual_value)
                }

            # Trend prediction
            historical_data = self.threshold_optimizer.performance_history.get(gate.id, [])
            if len(historical_data) >= 5:
                recent_values = [entry.get("actual_value", 0) for entry in historical_data[-5:]]
                trend = "improving" if len(recent_values) > 1 and recent_values[-1] < recent_values[0] else "stable"
                insights["trend_prediction"] = {
                    "trend": trend,
                    "confidence": 0.7,
                    "predicted_next_value": np.mean(recent_values) if recent_values else actual_value
                }

            # Context relevance
            insights["context_relevance"] = {
                "project_maturity_impact": context.get("composite_maturity_score", 0.5),
                "risk_adjusted_threshold": threshold_value * (1 + context.get("risk_score", 0.5) * 0.2),
                "team_capability_factor": context.get("velocity_score", 0.5)
            }

            return insights

        except Exception as e:
            self.logger.debug(f"Error generating AI insights: {e}")
            return {}

    def _identify_affected_areas(self, gate_id: str) -> List[str]:
        """Identify areas affected by gate failure."""
        area_mapping = {
            "security": ["security", "compliance", "risk_management"],
            "quality": ["maintainability", "reliability", "user_experience"],
            "performance": ["scalability", "user_experience", "operational_costs"],
            "coverage": ["reliability", "regression_risk", "maintenance"],
            "debt": ["maintainability", "development_velocity", "future_costs"]
        }

        for key, areas in area_mapping.items():
            if key in gate_id:
                return areas

        return ["code_quality"]

    def _predict_downstream_effects(self, gate_id: str, actual_value: Union[int, float]) -> List[str]:
        """Predict downstream effects of gate failure."""
        effects = []

        if "security" in gate_id:
            effects.extend([
                "Increased vulnerability to attacks",
                "Potential compliance violations",
                "Risk of data breaches"
            ])

        if "coverage" in gate_id:
            effects.extend([
                "Higher risk of undetected bugs",
                "Increased maintenance costs",
                "Reduced confidence in releases"
            ])

        if "debt" in gate_id:
            effects.extend([
                "Slower feature development",
                "Increased refactoring needs",
                "Higher maintenance burden"
            ])

        return effects

    def _generate_enhanced_message(
        self,
        gate: EnhancedQualityGate,
        actual: Union[int, float],
        threshold: Union[int, float],
        status: GateStatus,
        ai_insights: Dict[str, Any]
    ) -> str:
        """Generate enhanced message with AI insights."""
        base_message = f"{gate.name}: {actual} {gate.comparison_operator} {threshold}"

        status_emoji = {
            GateStatus.PASSED: "✅",
            GateStatus.FAILED: "❌",
            GateStatus.WARNING: "⚠️",
            GateStatus.BLOCKED: "🚫",
            GateStatus.BYPASSED: "🔄",
            GateStatus.CONDITIONALLY_PASSED: "🟡"
        }

        emoji = status_emoji.get(status, "🔍")

        enhanced_message = f"{emoji} {base_message}"

        # Add AI insights to message
        if ai_insights and status in [GateStatus.FAILED, GateStatus.WARNING]:
            impact = ai_insights.get("impact_analysis", {}).get("severity", "")
            if impact:
                enhanced_message += f" (Impact: {impact})"

        return enhanced_message

    async def _generate_ai_recommendation(
        self,
        gate: EnhancedQualityGate,
        actual_value: Union[int, float],
        threshold_value: Union[int, float],
        status: GateStatus,
        ai_insights: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Optional[str]:
        """Generate AI-powered recommendations."""
        if status in [GateStatus.PASSED, GateStatus.BYPASSED]:
            return None

        recommendations = []

        # Gate-specific recommendations
        if "critical_findings" in gate.id:
            recommendations.append("🚨 URGENT: Address all critical security and quality issues immediately")
        elif "security_risk" in gate.id:
            recommendations.append("🔒 Review and mitigate identified security vulnerabilities")
        elif "quality_score" in gate.id:
            recommendations.append("🔧 Focus on high-impact code quality improvements")
        elif "test_coverage" in gate.id:
            recommendations.append("🧪 Prioritize adding tests for uncovered critical paths")
        elif "technical_debt" in gate.id:
            recommendations.append("⚡ Schedule technical debt reduction in next sprint")

        # AI-enhanced recommendations based on context
        maturity_score = context.get("composite_maturity_score", 0.5)
        if maturity_score < 0.3:
            recommendations.append("📚 Consider establishing coding standards and review processes")

        velocity_score = context.get("velocity_score", 0.5)
        if velocity_score < 0.3:
            recommendations.append("🚀 Focus on automation to improve development velocity")

        # Trend-based recommendations
        trend_info = ai_insights.get("trend_prediction", {})
        if trend_info.get("trend") == "declining":
            recommendations.append("📉 Trend analysis shows declining quality - implement preventive measures")

        return " | ".join(recommendations) if recommendations else None

    def _assess_business_impact(
        self,
        gate: EnhancedQualityGate,
        status: GateStatus,
        context: Dict[str, Any]
    ) -> str:
        """Assess business impact of gate status."""
        if status in [GateStatus.PASSED, GateStatus.BYPASSED]:
            return "low"

        impact_mapping = {
            "critical": "high",
            "high": "medium",
            "medium": "low",
            "low": "minimal"
        }

        base_impact = impact_mapping.get(gate.severity, "medium")

        # Adjust based on business context
        business_context = context.get("business_context", {})
        if business_context.get("critical_release", False):
            if base_impact == "medium":
                base_impact = "high"
            elif base_impact == "low":
                base_impact = "medium"

        return base_impact

    def _estimate_remediation_effort(
        self,
        gate: EnhancedQualityGate,
        actual_value: Union[int, float],
        threshold_value: Union[int, float],
        status: GateStatus
    ) -> str:
        """Estimate effort required for remediation."""
        if status in [GateStatus.PASSED, GateStatus.BYPASSED]:
            return "none"

        try:
            # Calculate deviation percentage
            if threshold_value != 0:
                if gate.comparison_operator in ["<=", "<"]:
                    deviation = (actual_value - threshold_value) / threshold_value
                else:
                    deviation = (threshold_value - actual_value) / threshold_value
            else:
                deviation = 1.0 if actual_value > 0 else 0.0

            # Estimate effort based on deviation and gate type
            if deviation < 0.1:
                return "minimal"
            elif deviation < 0.3:
                return "low"
            elif deviation < 0.6:
                return "medium"
            else:
                return "high"

        except Exception:
            return "medium"

    def _determine_enhanced_status(
        self,
        evaluations: List[GateEvaluationResult],
        policy: GatePolicy,
        context: Dict[str, Any]
    ) -> GateStatus:
        """Determine overall status with enhanced logic."""
        failed_gates = [e for e in evaluations if e.status == GateStatus.FAILED]
        blocked_gates = [e for e in evaluations if e.status == GateStatus.BLOCKED]
        warning_gates = [e for e in evaluations if e.status == GateStatus.WARNING]
        critical_failed = [e for e in failed_gates if "critical" in e.gate_id]

        # Blocked status takes precedence
        if blocked_gates:
            return GateStatus.BLOCKED

        # Critical failures
        if critical_failed:
            return GateStatus.FAILED

        # Policy-specific logic
        if policy == GatePolicy.STRICT:
            if failed_gates or warning_gates:
                return GateStatus.FAILED
        elif policy == GatePolicy.EMERGENCY:
            # More lenient in emergency
            if len(failed_gates) > len(evaluations) * 0.7:  # More than 70% failed
                return GateStatus.FAILED
        elif policy in [GatePolicy.ADAPTIVE, GatePolicy.LEARNING]:
            # AI-enhanced decision making
            risk_score = context.get("risk_score", 0.5)
            maturity_score = context.get("composite_maturity_score", 0.5)

            # Adjust thresholds based on context
            failure_threshold = 0.3 if risk_score > 0.7 else 0.5
            if maturity_score > 0.8:
                failure_threshold *= 0.8  # Stricter for mature projects

            failure_rate = len(failed_gates) / len(evaluations) if evaluations else 0
            if failure_rate > failure_threshold:
                return GateStatus.FAILED

        # Warning if any failures but not critical
        if failed_gates or warning_gates:
            return GateStatus.WARNING

        return GateStatus.PASSED

    async def _generate_ai_recommendations(
        self,
        evaluations: List[GateEvaluationResult],
        context: Dict[str, Any],
        policy: GatePolicy
    ) -> List[str]:
        """Generate comprehensive AI-powered recommendations."""
        recommendations = []

        # Status-based recommendations
        failed_gates = [e for e in evaluations if e.status == GateStatus.FAILED]
        critical_failed = [e for e in failed_gates if "critical" in e.gate_id]

        if critical_failed:
            recommendations.append("🚨 CRITICAL: Address all critical findings before proceeding with release")

        if failed_gates:
            recommendations.append(f"📊 Quality Gates: {len(failed_gates)}/{len(evaluations)} gates failed - review and address issues")

        # Context-based recommendations
        maturity_score = context.get("composite_maturity_score", 0.5)
        if maturity_score < 0.4:
            recommendations.append("📈 Project Maturity: Establish stronger development processes and quality standards")

        risk_score = context.get("risk_score", 0.5)
        if risk_score > 0.7:
            recommendations.append("⚠️ Risk Assessment: High risk detected - implement additional quality controls")

        velocity_score = context.get("velocity_score", 0.5)
        if velocity_score < 0.3:
            recommendations.append("🚀 Development Velocity: Consider automation and process improvements")

        # AI-specific recommendations
        if policy == GatePolicy.LEARNING:
            recommendations.append("🤖 AI Learning: Threshold optimization active - monitor for improved accuracy")

        # Trend-based recommendations
        declining_trends = [e for e in evaluations if e.ai_insights and
                          e.ai_insights.get("trend_prediction", {}).get("trend") == "declining"]
        if len(declining_trends) > 2:
            recommendations.append("📉 Trend Alert: Multiple declining quality trends detected - review development practices")

        return recommendations

    def _generate_compliance_summary(
        self,
        evaluations: List[GateEvaluationResult],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate compliance summary for enterprise reporting."""
        try:
            summary = {
                "overall_compliance": "compliant",
                "gate_compliance": {},
                "risk_assessment": {},
                "audit_requirements": {},
                "remediation_timeline": {}
            }

            # Gate compliance analysis
            for evaluation in evaluations:
                gate_compliant = evaluation.status in [GateStatus.PASSED, GateStatus.BYPASSED]
                summary["gate_compliance"][evaluation.gate_id] = {
                    "compliant": gate_compliant,
                    "status": evaluation.status.value,
                    "bypass_reason": evaluation.bypass_reason
                }

            # Overall compliance determination
            critical_violations = [e for e in evaluations if e.status == GateStatus.FAILED and "critical" in e.gate_id]
            if critical_violations:
                summary["overall_compliance"] = "non_compliant"
            elif any(e.status == GateStatus.FAILED for e in evaluations):
                summary["overall_compliance"] = "partially_compliant"

            # Risk assessment
            summary["risk_assessment"] = {
                "security_risk": context.get("risk_score", 0.5),
                "compliance_risk": "high" if critical_violations else "low",
                "operational_risk": "medium" if len([e for e in evaluations if e.status == GateStatus.FAILED]) > 2 else "low"
            }

            return summary

        except Exception as e:
            self.logger.error(f"Error generating compliance summary: {e}")
            return {"overall_compliance": "unknown", "error": str(e)}

    def _generate_executive_summary(
        self,
        evaluations: List[GateEvaluationResult],
        context: Dict[str, Any],
        overall_status: GateStatus
    ) -> Dict[str, Any]:
        """Generate executive summary for leadership reporting."""
        try:
            summary = {
                "quality_score": 0.0,
                "risk_level": "medium",
                "release_readiness": "not_ready",
                "key_issues": [],
                "recommendations": [],
                "business_impact": "low"
            }

            # Calculate quality score
            passed_gates = len([e for e in evaluations if e.status == GateStatus.PASSED])
            total_gates = len(evaluations)
            summary["quality_score"] = round((passed_gates / total_gates) * 100, 1) if total_gates > 0 else 0

            # Determine release readiness
            if overall_status == GateStatus.PASSED:
                summary["release_readiness"] = "ready"
            elif overall_status == GateStatus.WARNING:
                summary["release_readiness"] = "ready_with_risks"
            else:
                summary["release_readiness"] = "not_ready"

            # Risk level assessment
            critical_failures = len([e for e in evaluations if e.status == GateStatus.FAILED and "critical" in e.gate_id])
            if critical_failures > 0:
                summary["risk_level"] = "high"
            elif len([e for e in evaluations if e.status == GateStatus.FAILED]) > total_gates * 0.3:
                summary["risk_level"] = "medium"
            else:
                summary["risk_level"] = "low"

            # Key issues identification
            failed_evaluations = [e for e in evaluations if e.status == GateStatus.FAILED]
            summary["key_issues"] = [
                f"{e.gate_name}: {e.message}" for e in failed_evaluations[:3]  # Top 3 issues
            ]

            # Business impact assessment
            high_impact_failures = [e for e in evaluations if e.business_impact == "high"]
            if high_impact_failures:
                summary["business_impact"] = "high"
            elif len(failed_evaluations) > 2:
                summary["business_impact"] = "medium"

            return summary

        except Exception as e:
            self.logger.error(f"Error generating executive summary: {e}")
            return {"quality_score": 0, "risk_level": "unknown", "error": str(e)}

    async def _perform_trend_analysis(
        self,
        evaluations: List[GateEvaluationResult],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform trend analysis across quality metrics."""
        try:
            trend_analysis = {
                "quality_trend": "stable",
                "risk_trend": "stable",
                "velocity_impact": "neutral",
                "predictions": {},
                "confidence": 0.5
            }

            # Analyze historical data for trends
            for evaluation in evaluations:
                gate_history = self.threshold_optimizer.performance_history.get(evaluation.gate_id, [])

                if len(gate_history) >= 5:
                    recent_values = [entry.get("actual_value", 0) for entry in gate_history[-5:]]

                    if len(recent_values) > 1:
                        # Simple trend calculation
                        trend_slope = (recent_values[-1] - recent_values[0]) / len(recent_values)

                        if "max_" in evaluation.gate_id:
                            # For max gates, negative slope is good
                            improving = trend_slope < 0
                        else:
                            # For min gates, positive slope is good
                            improving = trend_slope > 0

                        if improving:
                            trend_analysis["predictions"][evaluation.gate_id] = "improving"
                        elif abs(trend_slope) < 0.1:
                            trend_analysis["predictions"][evaluation.gate_id] = "stable"
                        else:
                            trend_analysis["predictions"][evaluation.gate_id] = "declining"

            # Overall trend assessment
            improving_count = len([t for t in trend_analysis["predictions"].values() if t == "improving"])
            declining_count = len([t for t in trend_analysis["predictions"].values() if t == "declining"])

            if improving_count > declining_count:
                trend_analysis["quality_trend"] = "improving"
            elif declining_count > improving_count:
                trend_analysis["quality_trend"] = "declining"

            # Confidence based on amount of historical data
            total_history_points = sum(
                len(self.threshold_optimizer.performance_history.get(e.gate_id, []))
                for e in evaluations
            )
            trend_analysis["confidence"] = min(1.0, total_history_points / (len(evaluations) * 20))

            return trend_analysis

        except Exception as e:
            self.logger.error(f"Error performing trend analysis: {e}")
            return {"quality_trend": "unknown", "confidence": 0.0, "error": str(e)}