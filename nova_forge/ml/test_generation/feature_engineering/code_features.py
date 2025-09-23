"""
Code Feature Extractor

Extracts features from code for ML-based test generation.
Part of ML-002: Feature engineering pipeline for test data.
"""

import ast
import re
import logging
import hashlib
from typing import Dict, List, Optional, Set, Any, Tuple, Union
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from collections import Counter


@dataclass
class CodeFeatures:
    """Extracted features from code for ML analysis."""
    # Basic metrics
    line_count: int
    char_count: int
    token_count: int

    # Structural features
    function_count: int
    class_count: int
    import_count: int

    # Complexity features
    cyclomatic_complexity: float
    cognitive_complexity: float
    nesting_depth: int

    # Linguistic features
    name_metrics: Dict[str, float]
    docstring_metrics: Dict[str, float]
    comment_metrics: Dict[str, float]

    # AST features
    ast_node_distribution: Dict[str, int]
    ast_patterns: List[str]

    # Dependency features
    internal_dependencies: List[str]
    external_dependencies: List[str]
    stdlib_dependencies: List[str]

    # Quality indicators
    test_indicators: Dict[str, float]
    maintainability_indicators: Dict[str, float]

    # ML-specific features
    feature_vector: np.ndarray = field(default_factory=lambda: np.array([]))
    feature_names: List[str] = field(default_factory=list)


class CodeFeatureExtractor:
    """
    Extracts comprehensive features from code for ML models.

    Provides feature engineering capabilities for test generation models,
    focusing on extracting patterns that indicate testability and complexity.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize feature extractor."""
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Feature extraction configuration
        self.max_features = self.config.get("max_features", 500)
        self.include_text_features = self.config.get("include_text_features", True)
        self.include_ast_features = self.config.get("include_ast_features", True)

        # Python standard library modules for dependency classification
        self.stdlib_modules = self._get_stdlib_modules()

        # Common test patterns
        self.test_patterns = [
            r"test_", r"_test", r"assert", r"mock", r"pytest", r"unittest",
            r"should_", r"given_", r"when_", r"then_", r"expect"
        ]

    def _get_stdlib_modules(self) -> Set[str]:
        """Get set of Python standard library modules."""
        return {
            'os', 'sys', 're', 'json', 'datetime', 'collections', 'itertools',
            'functools', 'operator', 'pathlib', 'typing', 'asyncio', 'logging',
            'unittest', 'sqlite3', 'urllib', 'http', 'email', 'html', 'xml',
            'math', 'random', 'statistics', 'decimal', 'fractions', 'time',
            'calendar', 'hashlib', 'hmac', 'secrets', 'uuid', 'enum',
            'dataclasses', 'copy', 'pickle', 'csv', 'configparser',
            'argparse', 'shlex', 'glob', 'fnmatch', 'tempfile', 'shutil',
            'gzip', 'bz2', 'lzma', 'zipfile', 'tarfile'
        }

    async def extract_features(
        self,
        code_analysis: Dict[str, Any],
        file_path: str
    ) -> CodeFeatures:
        """
        Extract comprehensive features from code analysis.

        Args:
            code_analysis: Results from code analysis
            file_path: Path to the file being analyzed

        Returns:
            CodeFeatures: Extracted features
        """
        try:
            self.logger.debug(f"Extracting features from {file_path}")

            # Read source code
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                source_code = f.read()

            # Extract different types of features
            basic_metrics = self._extract_basic_metrics(source_code)
            structural_features = self._extract_structural_features(code_analysis)
            complexity_features = self._extract_complexity_features(code_analysis, source_code)
            linguistic_features = self._extract_linguistic_features(code_analysis, source_code)
            ast_features = self._extract_ast_features(code_analysis, source_code)
            dependency_features = self._extract_dependency_features(code_analysis)
            quality_indicators = self._extract_quality_indicators(code_analysis, source_code)
            test_indicators = self._extract_test_indicators(code_analysis, source_code)
            maintainability_indicators = self._extract_maintainability_indicators(code_analysis)

            # Create feature object
            features = CodeFeatures(
                line_count=basic_metrics["line_count"],
                char_count=basic_metrics["char_count"],
                token_count=basic_metrics["token_count"],
                function_count=structural_features["function_count"],
                class_count=structural_features["class_count"],
                import_count=structural_features["import_count"],
                cyclomatic_complexity=complexity_features["cyclomatic_complexity"],
                cognitive_complexity=complexity_features["cognitive_complexity"],
                nesting_depth=complexity_features["nesting_depth"],
                name_metrics=linguistic_features["name_metrics"],
                docstring_metrics=linguistic_features["docstring_metrics"],
                comment_metrics=linguistic_features["comment_metrics"],
                ast_node_distribution=ast_features["node_distribution"],
                ast_patterns=ast_features["patterns"],
                internal_dependencies=dependency_features["internal"],
                external_dependencies=dependency_features["external"],
                stdlib_dependencies=dependency_features["stdlib"],
                test_indicators=test_indicators,
                maintainability_indicators=maintainability_indicators
            )

            # Generate ML feature vector
            features.feature_vector, features.feature_names = self._create_feature_vector(features)

            return features

        except Exception as e:
            self.logger.error(f"Feature extraction failed for {file_path}: {e}")
            raise

    def _extract_basic_metrics(self, source_code: str) -> Dict[str, Any]:
        """Extract basic code metrics."""
        lines = source_code.split('\n')

        return {
            "line_count": len(lines),
            "char_count": len(source_code),
            "token_count": len(re.findall(r'\b\w+\b', source_code)),
            "blank_lines": len([line for line in lines if not line.strip()]),
            "comment_lines": len([line for line in lines if line.strip().startswith('#')]),
            "code_lines": len([line for line in lines if line.strip() and not line.strip().startswith('#')])
        }

    def _extract_structural_features(self, code_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Extract structural code features."""
        code_structure = code_analysis.get("code_structure", {})

        return {
            "function_count": len(code_structure.get("functions", [])),
            "class_count": len(code_structure.get("classes", [])),
            "import_count": len(code_structure.get("imports", [])),
            "global_variable_count": len(code_structure.get("global_variables", [])),
            "method_count": sum(len(cls.get("methods", [])) for cls in code_structure.get("classes", [])),
            "public_function_count": len([f for f in code_structure.get("functions", []) if f.get("is_public", False)]),
            "private_function_count": len([f for f in code_structure.get("functions", []) if not f.get("is_public", True)])
        }

    def _extract_complexity_features(
        self,
        code_analysis: Dict[str, Any],
        source_code: str
    ) -> Dict[str, Any]:
        """Extract complexity-related features."""
        complexity_metrics = code_analysis.get("complexity_metrics", {})
        functions = code_analysis.get("code_structure", {}).get("functions", [])

        # Calculate average complexities
        function_complexities = [f.get("complexity", 1) for f in functions]
        avg_complexity = np.mean(function_complexities) if function_complexities else 1.0
        max_complexity = max(function_complexities) if function_complexities else 1

        # Calculate cognitive complexity (simplified)
        cognitive_complexity = self._calculate_cognitive_complexity(source_code)

        # Calculate nesting depth
        nesting_depth = self._calculate_max_nesting_depth(source_code)

        return {
            "cyclomatic_complexity": avg_complexity,
            "max_cyclomatic_complexity": max_complexity,
            "cognitive_complexity": cognitive_complexity,
            "nesting_depth": nesting_depth,
            "complexity_variance": np.var(function_complexities) if function_complexities else 0.0,
            "high_complexity_functions": len([c for c in function_complexities if c > 10])
        }

    def _calculate_cognitive_complexity(self, source_code: str) -> float:
        """Calculate simplified cognitive complexity."""
        # Simplified cognitive complexity based on nested structures
        complexity = 0
        nesting_level = 0

        lines = source_code.split('\n')
        for line in lines:
            stripped = line.strip()

            # Count indentation level
            indent_level = (len(line) - len(line.lstrip())) // 4

            # Increment for control structures
            if any(keyword in stripped for keyword in ['if ', 'elif ', 'else:', 'for ', 'while ', 'try:', 'except:', 'with ']):
                complexity += 1 + nesting_level

            # Update nesting level
            if stripped.endswith(':') and any(keyword in stripped for keyword in ['if', 'for', 'while', 'def', 'class', 'try', 'with']):
                nesting_level = max(nesting_level, indent_level + 1)

        return complexity

    def _calculate_max_nesting_depth(self, source_code: str) -> int:
        """Calculate maximum nesting depth."""
        max_depth = 0
        current_depth = 0

        for line in source_code.split('\n'):
            if line.strip():
                indent_level = (len(line) - len(line.lstrip())) // 4
                max_depth = max(max_depth, indent_level)

        return max_depth

    def _extract_linguistic_features(
        self,
        code_analysis: Dict[str, Any],
        source_code: str
    ) -> Dict[str, Any]:
        """Extract linguistic features from code."""
        functions = code_analysis.get("code_structure", {}).get("functions", [])
        classes = code_analysis.get("code_structure", {}).get("classes", [])

        # Name metrics
        name_metrics = self._analyze_naming_patterns(functions, classes)

        # Docstring metrics
        docstring_metrics = self._analyze_docstrings(functions, classes)

        # Comment metrics
        comment_metrics = self._analyze_comments(source_code)

        return {
            "name_metrics": name_metrics,
            "docstring_metrics": docstring_metrics,
            "comment_metrics": comment_metrics
        }

    def _analyze_naming_patterns(
        self,
        functions: List[Dict[str, Any]],
        classes: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """Analyze naming patterns in code."""
        all_names = []

        # Collect function names
        for func in functions:
            all_names.append(func.get("name", ""))

        # Collect class names
        for cls in classes:
            all_names.append(cls.get("name", ""))

        if not all_names:
            return {"avg_name_length": 0, "snake_case_ratio": 0, "camel_case_ratio": 0}

        # Calculate metrics
        avg_length = np.mean([len(name) for name in all_names])
        snake_case_count = len([name for name in all_names if '_' in name and name.islower()])
        camel_case_count = len([name for name in all_names if re.match(r'^[a-z][a-zA-Z]*$', name) and any(c.isupper() for c in name)])

        return {
            "avg_name_length": avg_length,
            "snake_case_ratio": snake_case_count / len(all_names),
            "camel_case_ratio": camel_case_count / len(all_names),
            "descriptive_names_ratio": len([name for name in all_names if len(name) > 5]) / len(all_names)
        }

    def _analyze_docstrings(
        self,
        functions: List[Dict[str, Any]],
        classes: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """Analyze docstring patterns."""
        total_items = len(functions) + len(classes)
        if total_items == 0:
            return {"documentation_ratio": 0, "avg_docstring_length": 0}

        documented_count = 0
        docstring_lengths = []

        # Check functions
        for func in functions:
            docstring = func.get("docstring")
            if docstring:
                documented_count += 1
                docstring_lengths.append(len(docstring))

        # Check classes
        for cls in classes:
            docstring = cls.get("docstring")
            if docstring:
                documented_count += 1
                docstring_lengths.append(len(docstring))

        avg_length = np.mean(docstring_lengths) if docstring_lengths else 0

        return {
            "documentation_ratio": documented_count / total_items,
            "avg_docstring_length": avg_length,
            "detailed_docs_ratio": len([l for l in docstring_lengths if l > 100]) / max(1, len(docstring_lengths))
        }

    def _analyze_comments(self, source_code: str) -> Dict[str, float]:
        """Analyze comment patterns."""
        lines = source_code.split('\n')
        total_lines = len([line for line in lines if line.strip()])
        comment_lines = len([line for line in lines if line.strip().startswith('#')])

        # Analyze comment content
        comments = [line.strip()[1:].strip() for line in lines if line.strip().startswith('#')]

        if not comments:
            return {"comment_ratio": 0, "avg_comment_length": 0, "todo_count": 0}

        avg_comment_length = np.mean([len(comment) for comment in comments])
        todo_count = len([comment for comment in comments if 'todo' in comment.lower() or 'fixme' in comment.lower()])

        return {
            "comment_ratio": comment_lines / max(1, total_lines),
            "avg_comment_length": avg_comment_length,
            "todo_count": todo_count,
            "explanatory_comments": len([c for c in comments if len(c) > 20]) / max(1, len(comments))
        }

    def _extract_ast_features(
        self,
        code_analysis: Dict[str, Any],
        source_code: str
    ) -> Dict[str, Any]:
        """Extract AST-based features."""
        try:
            tree = ast.parse(source_code)

            # Count different node types
            node_counts = Counter()
            patterns = []

            for node in ast.walk(tree):
                node_type = type(node).__name__
                node_counts[node_type] += 1

                # Identify specific patterns
                if isinstance(node, ast.ListComp):
                    patterns.append("list_comprehension")
                elif isinstance(node, ast.Lambda):
                    patterns.append("lambda_function")
                elif isinstance(node, ast.Try):
                    patterns.append("exception_handling")
                elif isinstance(node, ast.With):
                    patterns.append("context_manager")
                elif isinstance(node, ast.Assert):
                    patterns.append("assertion")

            return {
                "node_distribution": dict(node_counts),
                "patterns": list(set(patterns)),
                "total_nodes": sum(node_counts.values())
            }

        except SyntaxError:
            return {
                "node_distribution": {},
                "patterns": [],
                "total_nodes": 0
            }

    def _extract_dependency_features(self, code_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Extract dependency-related features."""
        imports = code_analysis.get("code_structure", {}).get("imports", [])

        internal_deps = []
        external_deps = []
        stdlib_deps = []

        for import_name in imports:
            # Clean import name (get base module)
            base_module = import_name.split('.')[0]

            if base_module in self.stdlib_modules:
                stdlib_deps.append(import_name)
            elif '.' in import_name or import_name.startswith('.'):
                internal_deps.append(import_name)
            else:
                external_deps.append(import_name)

        return {
            "internal": internal_deps,
            "external": external_deps,
            "stdlib": stdlib_deps,
            "total_dependencies": len(imports)
        }

    def _extract_test_indicators(
        self,
        code_analysis: Dict[str, Any],
        source_code: str
    ) -> Dict[str, float]:
        """Extract indicators of test-related code."""
        functions = code_analysis.get("code_structure", {}).get("functions", [])

        # Count test-related patterns
        test_function_count = 0
        assertion_count = 0
        mock_usage_count = 0

        for func in functions:
            func_name = func.get("name", "").lower()

            # Check if function name suggests it's a test
            if any(pattern in func_name for pattern in ["test_", "_test", "should_"]):
                test_function_count += 1

        # Count assertions and mocks in source code
        assertion_count = len(re.findall(r'\bassert\b', source_code))
        mock_usage_count = len(re.findall(r'\bmock\b|\bMock\b|\bpatch\b', source_code))

        total_functions = max(1, len(functions))

        return {
            "test_function_ratio": test_function_count / total_functions,
            "assertion_density": assertion_count / max(1, len(source_code.split('\n'))),
            "mock_usage": mock_usage_count,
            "has_test_framework": 1 if any(fw in source_code for fw in ['pytest', 'unittest', 'nose']) else 0
        }

    def _extract_maintainability_indicators(self, code_analysis: Dict[str, Any]) -> Dict[str, float]:
        """Extract maintainability indicators."""
        functions = code_analysis.get("code_structure", {}).get("functions", [])
        complexity_metrics = code_analysis.get("complexity_metrics", {})

        if not functions:
            return {"maintainability_score": 0.5}

        # Calculate various maintainability factors
        avg_function_length = np.mean([f.get("line_end", 0) - f.get("line_start", 0) for f in functions])
        avg_complexity = np.mean([f.get("complexity", 1) for f in functions])
        documented_functions = len([f for f in functions if f.get("docstring")])

        # Calculate maintainability score (0-1 scale)
        length_score = max(0, 1 - (avg_function_length - 20) / 50)  # Penalize long functions
        complexity_score = max(0, 1 - (avg_complexity - 5) / 15)   # Penalize complex functions
        documentation_score = documented_functions / len(functions)

        maintainability_score = (length_score + complexity_score + documentation_score) / 3

        return {
            "maintainability_score": maintainability_score,
            "avg_function_length": avg_function_length,
            "complexity_score": complexity_score,
            "documentation_score": documentation_score
        }

    def _extract_quality_indicators(
        self,
        code_analysis: Dict[str, Any],
        source_code: str
    ) -> Dict[str, float]:
        """Extract code quality indicators."""
        # This is included in maintainability_indicators for now
        # Could be expanded with additional quality metrics
        return self._extract_maintainability_indicators(code_analysis)

    def _create_feature_vector(self, features: CodeFeatures) -> Tuple[np.ndarray, List[str]]:
        """Create a numerical feature vector for ML models."""
        feature_vector = []
        feature_names = []

        # Basic metrics
        feature_vector.extend([
            features.line_count,
            features.char_count,
            features.token_count,
            features.function_count,
            features.class_count,
            features.import_count
        ])
        feature_names.extend([
            "line_count", "char_count", "token_count",
            "function_count", "class_count", "import_count"
        ])

        # Complexity features
        feature_vector.extend([
            features.cyclomatic_complexity,
            features.cognitive_complexity,
            features.nesting_depth
        ])
        feature_names.extend([
            "cyclomatic_complexity", "cognitive_complexity", "nesting_depth"
        ])

        # Linguistic features
        name_metrics = features.name_metrics
        feature_vector.extend([
            name_metrics.get("avg_name_length", 0),
            name_metrics.get("snake_case_ratio", 0),
            name_metrics.get("camel_case_ratio", 0),
            name_metrics.get("descriptive_names_ratio", 0)
        ])
        feature_names.extend([
            "avg_name_length", "snake_case_ratio",
            "camel_case_ratio", "descriptive_names_ratio"
        ])

        docstring_metrics = features.docstring_metrics
        feature_vector.extend([
            docstring_metrics.get("documentation_ratio", 0),
            docstring_metrics.get("avg_docstring_length", 0),
            docstring_metrics.get("detailed_docs_ratio", 0)
        ])
        feature_names.extend([
            "documentation_ratio", "avg_docstring_length", "detailed_docs_ratio"
        ])

        comment_metrics = features.comment_metrics
        feature_vector.extend([
            comment_metrics.get("comment_ratio", 0),
            comment_metrics.get("avg_comment_length", 0),
            comment_metrics.get("todo_count", 0),
            comment_metrics.get("explanatory_comments", 0)
        ])
        feature_names.extend([
            "comment_ratio", "avg_comment_length",
            "todo_count", "explanatory_comments"
        ])

        # Dependency features
        feature_vector.extend([
            len(features.internal_dependencies),
            len(features.external_dependencies),
            len(features.stdlib_dependencies)
        ])
        feature_names.extend([
            "internal_deps", "external_deps", "stdlib_deps"
        ])

        # AST features (top node types)
        common_nodes = ["FunctionDef", "ClassDef", "If", "For", "While", "Try", "With", "Call", "Return"]
        for node_type in common_nodes:
            count = features.ast_node_distribution.get(node_type, 0)
            feature_vector.append(count)
            feature_names.append(f"ast_{node_type.lower()}")

        # Test indicators
        test_indicators = features.test_indicators
        feature_vector.extend([
            test_indicators.get("test_function_ratio", 0),
            test_indicators.get("assertion_density", 0),
            test_indicators.get("mock_usage", 0),
            test_indicators.get("has_test_framework", 0)
        ])
        feature_names.extend([
            "test_function_ratio", "assertion_density",
            "mock_usage", "has_test_framework"
        ])

        # Maintainability indicators
        maint_indicators = features.maintainability_indicators
        feature_vector.extend([
            maint_indicators.get("maintainability_score", 0.5),
            maint_indicators.get("avg_function_length", 0),
            maint_indicators.get("complexity_score", 0.5),
            maint_indicators.get("documentation_score", 0)
        ])
        feature_names.extend([
            "maintainability_score", "avg_function_length",
            "complexity_score", "documentation_score"
        ])

        return np.array(feature_vector, dtype=np.float32), feature_names

    def get_feature_importance(
        self,
        features: CodeFeatures,
        target_property: str = "testability"
    ) -> Dict[str, float]:
        """
        Calculate feature importance for a specific target property.

        Args:
            features: Extracted features
            target_property: Property to analyze importance for

        Returns:
            Dict mapping feature names to importance scores
        """
        importance = {}

        # Testability-specific importance weights
        if target_property == "testability":
            importance_weights = {
                "function_count": 0.8,
                "cyclomatic_complexity": -0.6,  # Negative: high complexity reduces testability
                "documentation_ratio": 0.7,
                "test_function_ratio": 0.9,
                "assertion_density": 0.8,
                "maintainability_score": 0.7,
                "external_deps": -0.3,  # Dependencies can make testing harder
                "nesting_depth": -0.5
            }

        elif target_property == "complexity":
            importance_weights = {
                "cyclomatic_complexity": 0.9,
                "cognitive_complexity": 0.8,
                "nesting_depth": 0.7,
                "function_count": 0.5,
                "avg_function_length": 0.6,
                "ast_if": 0.7,
                "ast_for": 0.6,
                "ast_while": 0.6
            }

        else:
            # Default weights
            importance_weights = {name: 0.5 for name in features.feature_names}

        # Calculate weighted importance
        for i, feature_name in enumerate(features.feature_names):
            weight = importance_weights.get(feature_name, 0.1)
            feature_value = features.feature_vector[i] if i < len(features.feature_vector) else 0

            # Normalize feature value (simple min-max scaling)
            normalized_value = min(1.0, feature_value / 100.0)

            importance[feature_name] = abs(weight * normalized_value)

        return importance