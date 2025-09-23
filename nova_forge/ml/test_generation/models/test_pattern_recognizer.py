"""
Test Pattern Recognizer

ML model for recognizing patterns in code that indicate specific testing strategies.
Part of ML-002-A: Test pattern recognition using machine learning.
"""

import logging
import pickle
import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


@dataclass
class CodePattern:
    """Represents a code pattern for test generation."""
    pattern_name: str
    confidence: float
    evidence: List[str]
    suggested_test_types: List[str]
    complexity_indicators: Dict[str, float]
    test_priority: float


@dataclass
class PatternRecognitionResult:
    """Result of pattern recognition analysis."""
    file_path: str
    function_name: str
    identified_patterns: List[CodePattern]
    overall_testability_score: float
    recommended_strategy: str
    feature_importance: Dict[str, float]


class TestPatternRecognizer:
    """
    ML-powered test pattern recognizer.

    Uses machine learning to identify code patterns that suggest specific
    testing strategies, enabling intelligent test generation decisions.
    """

    def __init__(self, model_path: Optional[str] = None):
        """Initialize the pattern recognizer."""
        self.logger = logging.getLogger(__name__)
        self.model_path = model_path or "ml/models/test_patterns"

        # ML models for different pattern types
        self.models = {}
        self.vectorizers = {}
        self.scalers = {}

        # Pattern definitions
        self.pattern_definitions = self._load_pattern_definitions()

        # Training data storage
        self.training_data = []
        self.pattern_features = {}

        # Initialize models
        self._initialize_models()

    def _load_pattern_definitions(self) -> Dict[str, Dict[str, Any]]:
        """Load pattern definitions for different test types."""
        return {
            "unit_testable": {
                "keywords": ["calculate", "compute", "transform", "convert", "validate", "check"],
                "ast_patterns": ["FunctionDef", "Return", "If", "For"],
                "complexity_range": (1, 10),
                "test_types": ["unit_test", "property_based_test"]
            },
            "integration_candidate": {
                "keywords": ["connect", "api", "database", "service", "client", "request"],
                "ast_patterns": ["Call", "Import", "With", "Try"],
                "complexity_range": (5, 20),
                "test_types": ["integration_test", "mock_test"]
            },
            "property_based_candidate": {
                "keywords": ["sort", "filter", "map", "reduce", "sum", "max", "min", "reverse"],
                "ast_patterns": ["ListComp", "Lambda", "FunctionDef"],
                "complexity_range": (2, 8),
                "test_types": ["property_based_test", "fuzzing_test"]
            },
            "mutation_test_candidate": {
                "keywords": ["critical", "important", "security", "auth", "payment", "transaction"],
                "ast_patterns": ["If", "BoolOp", "Compare", "Assert"],
                "complexity_range": (8, 30),
                "test_types": ["mutation_test", "security_test"]
            },
            "performance_test_candidate": {
                "keywords": ["loop", "iterate", "process", "large", "bulk", "batch", "optimize"],
                "ast_patterns": ["For", "While", "ListComp", "Call"],
                "complexity_range": (10, 50),
                "test_types": ["performance_test", "load_test"]
            },
            "error_handling_candidate": {
                "keywords": ["error", "exception", "fail", "invalid", "validate", "check"],
                "ast_patterns": ["Try", "Except", "Raise", "Assert"],
                "complexity_range": (3, 15),
                "test_types": ["error_test", "negative_test"]
            }
        }

    def _initialize_models(self):
        """Initialize ML models for pattern recognition."""
        # Pattern classification model
        self.models["pattern_classifier"] = RandomForestClassifier(
            n_estimators=100,
            max_depth=15,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42
        )

        # Testability scoring model
        self.models["testability_scorer"] = RandomForestClassifier(
            n_estimators=50,
            max_depth=10,
            random_state=42
        )

        # Priority prediction model
        self.models["priority_predictor"] = RandomForestClassifier(
            n_estimators=75,
            max_depth=12,
            random_state=42
        )

        # Text vectorizers for code analysis
        self.vectorizers["code_vectorizer"] = TfidfVectorizer(
            max_features=1000,
            ngram_range=(1, 3),
            stop_words=None,
            analyzer='word'
        )

        self.vectorizers["comment_vectorizer"] = TfidfVectorizer(
            max_features=500,
            ngram_range=(1, 2),
            stop_words='english'
        )

        # Feature scalers
        self.scalers["numeric_scaler"] = StandardScaler()

        self.logger.info("Pattern recognition models initialized")

    async def identify_patterns(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> List[CodePattern]:
        """
        Identify test patterns in a function.

        Args:
            function_info: Information about the function
            code_analysis: Code analysis results

        Returns:
            List[CodePattern]: Identified patterns with confidence scores
        """
        try:
            # Extract features for pattern recognition
            features = await self._extract_pattern_features(function_info, code_analysis)

            # Run pattern recognition
            patterns = await self._recognize_patterns(features, function_info)

            # Validate and rank patterns
            validated_patterns = self._validate_patterns(patterns, features)

            return validated_patterns

        except Exception as e:
            self.logger.error(f"Pattern identification failed: {e}")
            return []

    async def _extract_pattern_features(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Extract features for pattern recognition."""
        features = {
            "function_name": function_info.get("name", ""),
            "complexity": function_info.get("complexity", 1),
            "parameter_count": len(function_info.get("parameters", [])),
            "return_type": function_info.get("return_type", ""),
            "docstring": function_info.get("docstring", ""),
            "is_public": function_info.get("is_public", False),
            "has_error_handling": len(function_info.get("error_handling", [])) > 0,
            "side_effects": function_info.get("side_effects", []),
            "decorators": function_info.get("decorators", []),
            "ast_patterns": [],
            "code_metrics": {},
            "linguistic_features": {}
        }

        # Extract AST patterns
        features["ast_patterns"] = self._extract_ast_patterns(function_info)

        # Extract code metrics
        features["code_metrics"] = self._extract_code_metrics(function_info, code_analysis)

        # Extract linguistic features
        features["linguistic_features"] = self._extract_linguistic_features(function_info)

        return features

    def _extract_ast_patterns(self, function_info: Dict[str, Any]) -> List[str]:
        """Extract AST patterns from function information."""
        patterns = []

        # Check for specific AST node types based on function characteristics
        if function_info.get("has_loops", False):
            patterns.extend(["For", "While"])

        if function_info.get("has_conditionals", False):
            patterns.append("If")

        if function_info.get("has_try_except", False):
            patterns.extend(["Try", "Except"])

        if function_info.get("has_assertions", False):
            patterns.append("Assert")

        if function_info.get("has_calls", False):
            patterns.append("Call")

        if function_info.get("return_type"):
            patterns.append("Return")

        # Add patterns based on decorators
        for decorator in function_info.get("decorators", []):
            if decorator in ["property", "staticmethod", "classmethod"]:
                patterns.append(f"Decorator_{decorator}")

        return patterns

    def _extract_code_metrics(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Dict[str, float]:
        """Extract code metrics for pattern recognition."""
        metrics = {
            "cyclomatic_complexity": function_info.get("complexity", 1),
            "nesting_depth": 0,
            "lines_of_code": 0,
            "parameter_complexity": 0,
            "dependency_count": len(function_info.get("dependencies", [])),
            "call_count": len(function_info.get("calls_made", [])),
            "error_handling_ratio": 0
        }

        # Calculate parameter complexity
        params = function_info.get("parameters", [])
        metrics["parameter_complexity"] = len(params) + len([p for p in params if p.get("default") is None])

        # Calculate error handling ratio
        error_handling = function_info.get("error_handling", [])
        total_statements = max(1, function_info.get("complexity", 1))
        metrics["error_handling_ratio"] = len(error_handling) / total_statements

        return metrics

    def _extract_linguistic_features(self, function_info: Dict[str, Any]) -> Dict[str, float]:
        """Extract linguistic features from function names and docstrings."""
        features = {
            "name_length": len(function_info.get("name", "")),
            "has_verb_name": 0,
            "has_noun_name": 0,
            "docstring_length": len(function_info.get("docstring", "")),
            "has_examples_in_doc": 0,
            "has_parameters_doc": 0,
            "has_return_doc": 0
        }

        function_name = function_info.get("name", "").lower()

        # Check for common verbs in function names
        verbs = ["get", "set", "create", "delete", "update", "process", "calculate", "validate", "check"]
        features["has_verb_name"] = 1 if any(verb in function_name for verb in verbs) else 0

        # Check for common nouns
        nouns = ["data", "user", "item", "list", "dict", "result", "value", "config"]
        features["has_noun_name"] = 1 if any(noun in function_name for noun in nouns) else 0

        # Analyze docstring
        docstring = function_info.get("docstring", "")
        if docstring:
            features["has_examples_in_doc"] = 1 if "example" in docstring.lower() else 0
            features["has_parameters_doc"] = 1 if any(word in docstring.lower() for word in ["args:", "param", "parameter"]) else 0
            features["has_return_doc"] = 1 if any(word in docstring.lower() for word in ["return", "returns"]) else 0

        return features

    async def _recognize_patterns(
        self,
        features: Dict[str, Any],
        function_info: Dict[str, Any]
    ) -> List[CodePattern]:
        """Recognize patterns using ML models and heuristics."""
        patterns = []

        # Use rule-based recognition first
        rule_based_patterns = self._rule_based_pattern_recognition(features, function_info)
        patterns.extend(rule_based_patterns)

        # Use ML-based recognition if models are trained
        if self._models_trained():
            ml_patterns = await self._ml_pattern_recognition(features)
            patterns.extend(ml_patterns)

        return patterns

    def _rule_based_pattern_recognition(
        self,
        features: Dict[str, Any],
        function_info: Dict[str, Any]
    ) -> List[CodePattern]:
        """Use rule-based approach for pattern recognition."""
        patterns = []

        function_name = features["function_name"].lower()
        docstring = features["docstring"].lower()
        complexity = features["complexity"]
        ast_patterns = features["ast_patterns"]

        # Check each pattern definition
        for pattern_name, pattern_def in self.pattern_definitions.items():
            confidence = self._calculate_pattern_confidence(
                pattern_name, pattern_def, features, function_info
            )

            if confidence > 0.3:  # Minimum confidence threshold
                evidence = self._collect_pattern_evidence(
                    pattern_name, pattern_def, features
                )

                pattern = CodePattern(
                    pattern_name=pattern_name,
                    confidence=confidence,
                    evidence=evidence,
                    suggested_test_types=pattern_def["test_types"],
                    complexity_indicators=self._extract_complexity_indicators(features),
                    test_priority=self._calculate_test_priority(confidence, complexity)
                )
                patterns.append(pattern)

        return patterns

    def _calculate_pattern_confidence(
        self,
        pattern_name: str,
        pattern_def: Dict[str, Any],
        features: Dict[str, Any],
        function_info: Dict[str, Any]
    ) -> float:
        """Calculate confidence score for a pattern match."""
        confidence = 0.0

        # Keyword matching
        keywords = pattern_def.get("keywords", [])
        function_text = f"{features['function_name']} {features['docstring']}".lower()

        keyword_matches = sum(1 for keyword in keywords if keyword in function_text)
        keyword_score = min(1.0, keyword_matches / max(1, len(keywords)))
        confidence += keyword_score * 0.4

        # AST pattern matching
        ast_patterns = pattern_def.get("ast_patterns", [])
        function_ast = features.get("ast_patterns", [])

        ast_matches = sum(1 for pattern in ast_patterns if pattern in function_ast)
        ast_score = min(1.0, ast_matches / max(1, len(ast_patterns)))
        confidence += ast_score * 0.3

        # Complexity range matching
        complexity_range = pattern_def.get("complexity_range", (1, 100))
        complexity = features["complexity"]

        if complexity_range[0] <= complexity <= complexity_range[1]:
            complexity_score = 1.0
        else:
            # Calculate distance from range
            if complexity < complexity_range[0]:
                distance = complexity_range[0] - complexity
            else:
                distance = complexity - complexity_range[1]
            complexity_score = max(0.0, 1.0 - (distance / 10.0))

        confidence += complexity_score * 0.2

        # Additional heuristics
        additional_score = self._calculate_additional_heuristics(
            pattern_name, features, function_info
        )
        confidence += additional_score * 0.1

        return min(1.0, confidence)

    def _calculate_additional_heuristics(
        self,
        pattern_name: str,
        features: Dict[str, Any],
        function_info: Dict[str, Any]
    ) -> float:
        """Calculate additional heuristic scores for pattern matching."""
        score = 0.0

        if pattern_name == "unit_testable":
            # Pure functions are more unit testable
            if not features.get("side_effects", []):
                score += 0.5
            # Functions with clear return types
            if features.get("return_type"):
                score += 0.3

        elif pattern_name == "integration_candidate":
            # Functions with external dependencies
            if features.get("dependency_count", 0) > 2:
                score += 0.4
            # Functions with network/database operations
            if any(keyword in features["function_name"].lower()
                   for keyword in ["api", "db", "database", "client", "service"]):
                score += 0.6

        elif pattern_name == "property_based_candidate":
            # Mathematical functions
            if any(keyword in features["function_name"].lower()
                   for keyword in ["sort", "filter", "map", "reduce", "sum"]):
                score += 0.8
            # Functions that transform collections
            if "list" in features.get("return_type", "").lower():
                score += 0.3

        elif pattern_name == "mutation_test_candidate":
            # Critical functions indicated by name
            if any(keyword in features["function_name"].lower()
                   for keyword in ["auth", "security", "validate", "critical"]):
                score += 0.7
            # Functions with many conditionals
            if "If" in features.get("ast_patterns", []):
                score += 0.4

        return min(1.0, score)

    def _collect_pattern_evidence(
        self,
        pattern_name: str,
        pattern_def: Dict[str, Any],
        features: Dict[str, Any]
    ) -> List[str]:
        """Collect evidence for why a pattern was identified."""
        evidence = []

        # Keyword evidence
        keywords = pattern_def.get("keywords", [])
        function_text = f"{features['function_name']} {features['docstring']}".lower()

        for keyword in keywords:
            if keyword in function_text:
                evidence.append(f"Contains keyword: '{keyword}'")

        # AST pattern evidence
        ast_patterns = pattern_def.get("ast_patterns", [])
        function_ast = features.get("ast_patterns", [])

        for pattern in ast_patterns:
            if pattern in function_ast:
                evidence.append(f"Contains AST pattern: {pattern}")

        # Complexity evidence
        complexity_range = pattern_def.get("complexity_range", (1, 100))
        complexity = features["complexity"]

        if complexity_range[0] <= complexity <= complexity_range[1]:
            evidence.append(f"Complexity ({complexity}) fits pattern range {complexity_range}")

        return evidence

    def _extract_complexity_indicators(self, features: Dict[str, Any]) -> Dict[str, float]:
        """Extract complexity indicators for pattern analysis."""
        return {
            "cyclomatic_complexity": features["complexity"],
            "parameter_complexity": features.get("parameter_count", 0),
            "dependency_complexity": features.get("code_metrics", {}).get("dependency_count", 0),
            "linguistic_complexity": features.get("linguistic_features", {}).get("name_length", 0) / 10.0
        }

    def _calculate_test_priority(self, confidence: float, complexity: int) -> float:
        """Calculate test priority based on confidence and complexity."""
        # Higher confidence and complexity = higher priority
        priority = (confidence * 0.6) + (min(1.0, complexity / 20.0) * 0.4)
        return round(priority, 3)

    async def _ml_pattern_recognition(self, features: Dict[str, Any]) -> List[CodePattern]:
        """Use ML models for pattern recognition (when trained)."""
        patterns = []

        try:
            # Prepare features for ML model
            feature_vector = self._prepare_feature_vector(features)

            # Get predictions from pattern classifier
            if "pattern_classifier" in self.models:
                predictions = self.models["pattern_classifier"].predict_proba([feature_vector])

                # Convert predictions to patterns
                for i, confidence in enumerate(predictions[0]):
                    if confidence > 0.5:  # Confidence threshold
                        pattern_name = list(self.pattern_definitions.keys())[i]
                        pattern = CodePattern(
                            pattern_name=pattern_name,
                            confidence=confidence,
                            evidence=[f"ML model confidence: {confidence:.3f}"],
                            suggested_test_types=self.pattern_definitions[pattern_name]["test_types"],
                            complexity_indicators=self._extract_complexity_indicators(features),
                            test_priority=confidence
                        )
                        patterns.append(pattern)

        except Exception as e:
            self.logger.warning(f"ML pattern recognition failed: {e}")

        return patterns

    def _prepare_feature_vector(self, features: Dict[str, Any]) -> np.ndarray:
        """Prepare feature vector for ML models."""
        # Extract numeric features
        numeric_features = [
            features["complexity"],
            features["parameter_count"],
            len(features.get("ast_patterns", [])),
            features.get("code_metrics", {}).get("dependency_count", 0),
            features.get("linguistic_features", {}).get("name_length", 0),
            int(features["is_public"]),
            int(features["has_error_handling"])
        ]

        return np.array(numeric_features)

    def _validate_patterns(
        self,
        patterns: List[CodePattern],
        features: Dict[str, Any]
    ) -> List[CodePattern]:
        """Validate and rank identified patterns."""
        # Remove duplicate patterns
        unique_patterns = {}
        for pattern in patterns:
            if pattern.pattern_name not in unique_patterns:
                unique_patterns[pattern.pattern_name] = pattern
            else:
                # Keep the one with higher confidence
                if pattern.confidence > unique_patterns[pattern.pattern_name].confidence:
                    unique_patterns[pattern.pattern_name] = pattern

        # Sort by priority
        validated_patterns = list(unique_patterns.values())
        validated_patterns.sort(key=lambda p: p.test_priority, reverse=True)

        # Apply final validation rules
        final_patterns = []
        for pattern in validated_patterns:
            if self._is_pattern_valid(pattern, features):
                final_patterns.append(pattern)

        return final_patterns

    def _is_pattern_valid(self, pattern: CodePattern, features: Dict[str, Any]) -> bool:
        """Apply final validation rules to patterns."""
        # Minimum confidence threshold
        if pattern.confidence < 0.3:
            return False

        # Pattern-specific validation
        if pattern.pattern_name == "unit_testable":
            # Unit testable functions should not have too many dependencies
            if features.get("code_metrics", {}).get("dependency_count", 0) > 10:
                return False

        elif pattern.pattern_name == "property_based_candidate":
            # Property-based testing requires deterministic functions
            if "random" in features["function_name"].lower():
                return False

        return True

    def _models_trained(self) -> bool:
        """Check if ML models have been trained."""
        # Check if models have training data
        try:
            # Try to access model attributes that would exist after training
            for model in self.models.values():
                if hasattr(model, 'n_features_'):
                    return True
            return False
        except:
            return False

    async def train_models(self, training_data: List[Dict[str, Any]]):
        """Train ML models with provided training data."""
        if not training_data:
            self.logger.warning("No training data provided")
            return

        try:
            # Prepare training data
            X, y = self._prepare_training_data(training_data)

            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            # Train pattern classifier
            self.models["pattern_classifier"].fit(X_train, y_train)

            # Evaluate model
            y_pred = self.models["pattern_classifier"].predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)

            self.logger.info(f"Pattern classifier trained with accuracy: {accuracy:.3f}")

            # Save models
            await self.save_models()

        except Exception as e:
            self.logger.error(f"Model training failed: {e}")
            raise

    def _prepare_training_data(self, training_data: List[Dict[str, Any]]) -> Tuple[np.ndarray, np.ndarray]:
        """Prepare training data for ML models."""
        X = []
        y = []

        for example in training_data:
            features = example.get("features", {})
            label = example.get("pattern", "unknown")

            feature_vector = self._prepare_feature_vector(features)
            X.append(feature_vector)
            y.append(label)

        return np.array(X), np.array(y)

    async def save_models(self):
        """Save trained models to disk."""
        model_dir = Path(self.model_path)
        model_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Save ML models
            for name, model in self.models.items():
                model_file = model_dir / f"{name}.pkl"
                with open(model_file, 'wb') as f:
                    pickle.dump(model, f)

            # Save vectorizers
            for name, vectorizer in self.vectorizers.items():
                vectorizer_file = model_dir / f"{name}.pkl"
                with open(vectorizer_file, 'wb') as f:
                    pickle.dump(vectorizer, f)

            # Save pattern definitions
            definitions_file = model_dir / "pattern_definitions.json"
            with open(definitions_file, 'w') as f:
                json.dump(self.pattern_definitions, f, indent=2)

            self.logger.info(f"Models saved to {model_dir}")

        except Exception as e:
            self.logger.error(f"Failed to save models: {e}")
            raise

    async def load_models(self):
        """Load trained models from disk."""
        model_dir = Path(self.model_path)

        if not model_dir.exists():
            self.logger.warning(f"Model directory {model_dir} does not exist")
            return

        try:
            # Load ML models
            for name in self.models.keys():
                model_file = model_dir / f"{name}.pkl"
                if model_file.exists():
                    with open(model_file, 'rb') as f:
                        self.models[name] = pickle.load(f)

            # Load vectorizers
            for name in self.vectorizers.keys():
                vectorizer_file = model_dir / f"{name}.pkl"
                if vectorizer_file.exists():
                    with open(vectorizer_file, 'rb') as f:
                        self.vectorizers[name] = pickle.load(f)

            # Load pattern definitions if available
            definitions_file = model_dir / "pattern_definitions.json"
            if definitions_file.exists():
                with open(definitions_file, 'r') as f:
                    loaded_definitions = json.load(f)
                    self.pattern_definitions.update(loaded_definitions)

            self.logger.info(f"Models loaded from {model_dir}")

        except Exception as e:
            self.logger.error(f"Failed to load models: {e}")
            raise