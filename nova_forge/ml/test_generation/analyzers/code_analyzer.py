"""
Code Analyzer for Test Generation

Analyzes code structure, patterns, and complexity to inform intelligent test generation.
Part of ML-002-A: Create code analysis models for test generation.
"""

import ast
import os
import re
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

import numpy as np


class FunctionType(Enum):
    """Types of functions identified in code analysis."""
    REGULAR = "regular"
    PROPERTY = "property"
    CLASS_METHOD = "class_method"
    STATIC_METHOD = "static_method"
    ASYNC = "async"
    GENERATOR = "generator"
    DECORATOR = "decorator"


class ComplexityLevel(Enum):
    """Complexity levels for functions and classes."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


@dataclass
class FunctionInfo:
    """Information about a function for test generation."""
    name: str
    file_path: str
    line_start: int
    line_end: int
    function_type: FunctionType
    parameters: List[Dict[str, Any]]
    return_type: Optional[str]
    docstring: Optional[str]
    complexity: int
    complexity_level: ComplexityLevel
    is_public: bool
    is_testable: bool
    dependencies: List[str]
    calls_made: List[str]
    error_handling: List[str]
    side_effects: List[str]
    properties: List[str] = field(default_factory=list)
    decorators: List[str] = field(default_factory=list)
    async_features: List[str] = field(default_factory=list)
    test_patterns: List[str] = field(default_factory=list)


@dataclass
class ClassInfo:
    """Information about a class for test generation."""
    name: str
    file_path: str
    line_start: int
    line_end: int
    methods: List[FunctionInfo]
    properties: List[str]
    inheritance: List[str]
    is_abstract: bool
    is_dataclass: bool
    complexity: int
    test_patterns: List[str] = field(default_factory=list)


@dataclass
class CodeStructure:
    """Overall code structure analysis."""
    file_path: str
    functions: List[FunctionInfo]
    classes: List[ClassInfo]
    imports: List[str]
    global_variables: List[str]
    complexity_metrics: Dict[str, Any]
    test_opportunities: List[Dict[str, Any]]
    quality_metrics: Dict[str, float]


class CodeAnalyzer:
    """
    Analyzes Python code to extract information for intelligent test generation.

    Uses AST analysis, pattern recognition, and complexity metrics to identify
    testable components and suggest appropriate testing strategies.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the code analyzer."""
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Pattern definitions for test generation
        self.test_patterns = {
            "data_processor": [
                r"def.*process.*data",
                r"def.*transform",
                r"def.*convert",
                r"def.*parse"
            ],
            "validator": [
                r"def.*validate",
                r"def.*check",
                r"def.*verify",
                r"def.*is_valid"
            ],
            "calculator": [
                r"def.*calculate",
                r"def.*compute",
                r"def.*sum",
                r"def.*count"
            ],
            "factory": [
                r"def.*create",
                r"def.*build",
                r"def.*make",
                r"class.*Factory"
            ],
            "handler": [
                r"def.*handle",
                r"def.*process",
                r"class.*Handler"
            ],
            "property_based": [
                r"@property",
                r"def.*get_",
                r"def.*set_"
            ]
        }

    async def analyze_structure(self, target_path: str) -> CodeStructure:
        """
        Analyze code structure for test generation opportunities.

        Args:
            target_path: Path to Python file or module to analyze

        Returns:
            CodeStructure: Comprehensive analysis of the code
        """
        self.logger.info(f"Analyzing code structure: {target_path}")

        try:
            if os.path.isfile(target_path):
                return await self._analyze_file(target_path)
            elif os.path.isdir(target_path):
                return await self._analyze_module(target_path)
            else:
                raise ValueError(f"Invalid target path: {target_path}")

        except Exception as e:
            self.logger.error(f"Code analysis failed for {target_path}: {e}")
            raise

    async def _analyze_file(self, file_path: str) -> CodeStructure:
        """Analyze a single Python file."""
        self.logger.debug(f"Analyzing file: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            source_code = f.read()

        # Parse AST
        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError as e:
            self.logger.error(f"Syntax error in {file_path}: {e}")
            raise

        # Extract components
        functions = await self._extract_functions(tree, file_path, source_code)
        classes = await self._extract_classes(tree, file_path, source_code)
        imports = self._extract_imports(tree)
        global_vars = self._extract_global_variables(tree)

        # Calculate metrics
        complexity_metrics = self._calculate_file_complexity(tree, source_code)
        quality_metrics = self._calculate_quality_metrics(
            functions, classes, source_code
        )

        # Identify test opportunities
        test_opportunities = await self._identify_test_opportunities(
            functions, classes, source_code
        )

        return CodeStructure(
            file_path=file_path,
            functions=functions,
            classes=classes,
            imports=imports,
            global_variables=global_vars,
            complexity_metrics=complexity_metrics,
            test_opportunities=test_opportunities,
            quality_metrics=quality_metrics
        )

    async def _analyze_module(self, module_path: str) -> CodeStructure:
        """Analyze a Python module (directory with __init__.py)."""
        self.logger.debug(f"Analyzing module: {module_path}")

        all_functions = []
        all_classes = []
        all_imports = []
        all_globals = []
        combined_complexity = {}
        combined_quality = {}
        all_opportunities = []

        # Find all Python files in the module
        python_files = list(Path(module_path).rglob("*.py"))

        for file_path in python_files:
            if file_path.name.startswith('.'):
                continue

            try:
                file_structure = await self._analyze_file(str(file_path))

                all_functions.extend(file_structure.functions)
                all_classes.extend(file_structure.classes)
                all_imports.extend(file_structure.imports)
                all_globals.extend(file_structure.global_variables)
                all_opportunities.extend(file_structure.test_opportunities)

                # Combine metrics
                for key, value in file_structure.complexity_metrics.items():
                    if isinstance(value, (int, float)):
                        combined_complexity[key] = combined_complexity.get(key, 0) + value
                    else:
                        combined_complexity[key] = value

                combined_quality.update(file_structure.quality_metrics)

            except Exception as e:
                self.logger.warning(f"Failed to analyze {file_path}: {e}")
                continue

        # Calculate module-level metrics
        if python_files:
            for key in combined_complexity:
                if isinstance(combined_complexity[key], (int, float)):
                    combined_complexity[key] /= len(python_files)

        return CodeStructure(
            file_path=module_path,
            functions=all_functions,
            classes=all_classes,
            imports=list(set(all_imports)),
            global_variables=list(set(all_globals)),
            complexity_metrics=combined_complexity,
            test_opportunities=all_opportunities,
            quality_metrics=combined_quality
        )

    async def _extract_functions(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str
    ) -> List[FunctionInfo]:
        """Extract function information from AST."""
        functions = []
        source_lines = source_code.split('\n')

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                func_info = await self._analyze_function(node, file_path, source_lines)
                functions.append(func_info)

        return functions

    async def _analyze_function(
        self,
        node: ast.FunctionDef,
        file_path: str,
        source_lines: List[str]
    ) -> FunctionInfo:
        """Analyze a single function node."""

        # Determine function type
        func_type = self._determine_function_type(node)

        # Extract parameters
        parameters = self._extract_parameters(node)

        # Extract return type
        return_type = self._extract_return_type(node)

        # Extract docstring
        docstring = ast.get_docstring(node)

        # Calculate complexity
        complexity = self._calculate_cyclomatic_complexity(node)
        complexity_level = self._determine_complexity_level(complexity)

        # Determine if public/testable
        is_public = not node.name.startswith('_')
        is_testable = self._is_function_testable(node, parameters)

        # Extract dependencies and calls
        dependencies = self._extract_dependencies(node)
        calls_made = self._extract_function_calls(node)

        # Extract error handling
        error_handling = self._extract_error_handling(node)

        # Detect side effects
        side_effects = self._detect_side_effects(node)

        # Extract decorators
        decorators = [self._get_decorator_name(dec) for dec in node.decorator_list]

        # Identify test patterns
        test_patterns = self._identify_function_test_patterns(
            node, source_lines[node.lineno-1:node.end_lineno] if node.end_lineno else []
        )

        # Extract properties for property-based testing
        properties = self._extract_function_properties(node, docstring)

        # Extract async features
        async_features = self._extract_async_features(node)

        return FunctionInfo(
            name=node.name,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            function_type=func_type,
            parameters=parameters,
            return_type=return_type,
            docstring=docstring,
            complexity=complexity,
            complexity_level=complexity_level,
            is_public=is_public,
            is_testable=is_testable,
            dependencies=dependencies,
            calls_made=calls_made,
            error_handling=error_handling,
            side_effects=side_effects,
            properties=properties,
            decorators=decorators,
            async_features=async_features,
            test_patterns=test_patterns
        )

    def _determine_function_type(self, node: ast.FunctionDef) -> FunctionType:
        """Determine the type of function."""
        if isinstance(node, ast.AsyncFunctionDef):
            return FunctionType.ASYNC

        # Check decorators
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name):
                if decorator.id == 'property':
                    return FunctionType.PROPERTY
                elif decorator.id == 'staticmethod':
                    return FunctionType.STATIC_METHOD
                elif decorator.id == 'classmethod':
                    return FunctionType.CLASS_METHOD

        # Check for generator
        for node_item in ast.walk(node):
            if isinstance(node_item, ast.Yield) or isinstance(node_item, ast.YieldFrom):
                return FunctionType.GENERATOR

        return FunctionType.REGULAR

    def _extract_parameters(self, node: ast.FunctionDef) -> List[Dict[str, Any]]:
        """Extract parameter information."""
        parameters = []

        for arg in node.args.args:
            param_info = {
                "name": arg.arg,
                "annotation": ast.unparse(arg.annotation) if arg.annotation else None,
                "default": None,
                "kind": "positional"
            }
            parameters.append(param_info)

        # Handle defaults
        num_defaults = len(node.args.defaults)
        if num_defaults > 0:
            start_idx = len(parameters) - num_defaults
            for i, default in enumerate(node.args.defaults):
                parameters[start_idx + i]["default"] = ast.unparse(default)

        # Handle keyword-only arguments
        for kw_arg in node.args.kwonlyargs:
            param_info = {
                "name": kw_arg.arg,
                "annotation": ast.unparse(kw_arg.annotation) if kw_arg.annotation else None,
                "default": None,
                "kind": "keyword_only"
            }
            parameters.append(param_info)

        return parameters

    def _extract_return_type(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract return type annotation."""
        if node.returns:
            return ast.unparse(node.returns)
        return None

    def _calculate_cyclomatic_complexity(self, node: ast.FunctionDef) -> int:
        """Calculate cyclomatic complexity of a function."""
        complexity = 1  # Base complexity

        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(child, ast.ExceptHandler):
                complexity += 1
            elif isinstance(child, ast.With):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1

        return complexity

    def _determine_complexity_level(self, complexity: int) -> ComplexityLevel:
        """Determine complexity level based on cyclomatic complexity."""
        if complexity <= 3:
            return ComplexityLevel.LOW
        elif complexity <= 7:
            return ComplexityLevel.MEDIUM
        elif complexity <= 15:
            return ComplexityLevel.HIGH
        else:
            return ComplexityLevel.VERY_HIGH

    def _is_function_testable(self, node: ast.FunctionDef, parameters: List[Dict[str, Any]]) -> bool:
        """Determine if a function is suitable for testing."""
        # Skip very simple functions
        if len(node.body) <= 1:
            return False

        # Skip functions with complex side effects
        if self._has_complex_side_effects(node):
            return False

        # Skip functions with too many parameters (hard to test)
        if len(parameters) > 10:
            return False

        return True

    def _has_complex_side_effects(self, node: ast.FunctionDef) -> bool:
        """Check if function has complex side effects."""
        for child in ast.walk(node):
            # File operations
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    if child.func.id in ['open', 'print', 'exit']:
                        return True
                elif isinstance(child.func, ast.Attribute):
                    if child.func.attr in ['write', 'delete', 'remove']:
                        return True

        return False

    def _extract_dependencies(self, node: ast.FunctionDef) -> List[str]:
        """Extract dependencies (imported modules used)."""
        dependencies = set()

        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Attribute):
                    if isinstance(child.func.value, ast.Name):
                        dependencies.add(child.func.value.id)

        return list(dependencies)

    def _extract_function_calls(self, node: ast.FunctionDef) -> List[str]:
        """Extract function calls made within the function."""
        calls = []

        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    calls.append(child.func.id)
                elif isinstance(child.func, ast.Attribute):
                    calls.append(child.func.attr)

        return calls

    def _extract_error_handling(self, node: ast.FunctionDef) -> List[str]:
        """Extract error handling patterns."""
        error_handling = []

        for child in ast.walk(node):
            if isinstance(child, ast.Try):
                error_handling.append("try_except")
            elif isinstance(child, ast.Raise):
                error_handling.append("raises_exception")
            elif isinstance(child, ast.Assert):
                error_handling.append("assertion")

        return error_handling

    def _detect_side_effects(self, node: ast.FunctionDef) -> List[str]:
        """Detect potential side effects."""
        side_effects = []

        for child in ast.walk(node):
            if isinstance(child, ast.Global):
                side_effects.append("modifies_global")
            elif isinstance(child, ast.Nonlocal):
                side_effects.append("modifies_nonlocal")
            elif isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    if child.func.id in ['print', 'open']:
                        side_effects.append("io_operation")

        return side_effects

    def _get_decorator_name(self, decorator: ast.expr) -> str:
        """Get decorator name."""
        if isinstance(decorator, ast.Name):
            return decorator.id
        elif isinstance(decorator, ast.Call):
            if isinstance(decorator.func, ast.Name):
                return decorator.func.id
        return "unknown"

    def _identify_function_test_patterns(
        self,
        node: ast.FunctionDef,
        source_lines: List[str]
    ) -> List[str]:
        """Identify applicable test patterns for a function."""
        patterns = []
        function_source = '\n'.join(source_lines)

        for pattern_name, pattern_regexes in self.test_patterns.items():
            for regex in pattern_regexes:
                if re.search(regex, function_source, re.IGNORECASE):
                    patterns.append(pattern_name)
                    break

        # Additional pattern detection based on AST
        if self._has_loops(node):
            patterns.append("loop_testing")

        if self._has_conditionals(node):
            patterns.append("conditional_testing")

        if self._has_recursion(node):
            patterns.append("recursive_testing")

        return list(set(patterns))

    def _extract_function_properties(
        self,
        node: ast.FunctionDef,
        docstring: Optional[str]
    ) -> List[str]:
        """Extract properties for property-based testing."""
        properties = []

        # Check docstring for property descriptions
        if docstring:
            if "invariant" in docstring.lower():
                properties.append("invariant")
            if "postcondition" in docstring.lower():
                properties.append("postcondition")
            if "precondition" in docstring.lower():
                properties.append("precondition")

        # Check for mathematical properties
        if self._is_mathematical_function(node):
            properties.extend(["commutative", "associative", "idempotent"])

        return properties

    def _extract_async_features(self, node: ast.FunctionDef) -> List[str]:
        """Extract async-related features."""
        features = []

        if isinstance(node, ast.AsyncFunctionDef):
            features.append("async_function")

        for child in ast.walk(node):
            if isinstance(child, ast.Await):
                features.append("awaits_coroutine")
            elif isinstance(child, ast.AsyncWith):
                features.append("async_context_manager")
            elif isinstance(child, ast.AsyncFor):
                features.append("async_iteration")

        return features

    async def _extract_classes(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str
    ) -> List[ClassInfo]:
        """Extract class information from AST."""
        classes = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_info = await self._analyze_class(node, file_path, source_code)
                classes.append(class_info)

        return classes

    async def _analyze_class(
        self,
        node: ast.ClassDef,
        file_path: str,
        source_code: str
    ) -> ClassInfo:
        """Analyze a single class node."""
        source_lines = source_code.split('\n')

        # Extract methods
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_info = await self._analyze_function(item, file_path, source_lines)
                methods.append(method_info)

        # Extract properties
        properties = self._extract_class_properties(node)

        # Extract inheritance
        inheritance = [ast.unparse(base) for base in node.bases]

        # Check if abstract
        is_abstract = self._is_abstract_class(node)

        # Check if dataclass
        is_dataclass = self._is_dataclass(node)

        # Calculate class complexity
        complexity = sum(method.complexity for method in methods)

        # Identify test patterns
        test_patterns = self._identify_class_test_patterns(node, methods)

        return ClassInfo(
            name=node.name,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            methods=methods,
            properties=properties,
            inheritance=inheritance,
            is_abstract=is_abstract,
            is_dataclass=is_dataclass,
            complexity=complexity,
            test_patterns=test_patterns
        )

    def _extract_imports(self, tree: ast.AST) -> List[str]:
        """Extract import statements."""
        imports = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    for alias in node.names:
                        imports.append(f"{node.module}.{alias.name}")

        return imports

    def _extract_global_variables(self, tree: ast.AST) -> List[str]:
        """Extract global variable definitions."""
        globals_vars = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        globals_vars.append(target.id)

        return globals_vars

    def _calculate_file_complexity(self, tree: ast.AST, source_code: str) -> Dict[str, Any]:
        """Calculate various complexity metrics for the file."""
        lines = source_code.split('\n')

        return {
            "total_lines": len(lines),
            "code_lines": len([line for line in lines if line.strip() and not line.strip().startswith('#')]),
            "comment_lines": len([line for line in lines if line.strip().startswith('#')]),
            "function_count": len([node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]),
            "class_count": len([node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]),
            "max_nesting_depth": self._calculate_max_nesting_depth(tree),
            "total_complexity": self._calculate_total_complexity(tree)
        }

    def _calculate_quality_metrics(
        self,
        functions: List[FunctionInfo],
        classes: List[ClassInfo],
        source_code: str
    ) -> Dict[str, float]:
        """Calculate code quality metrics."""

        # Testability score
        testable_functions = len([f for f in functions if f.is_testable])
        testability = testable_functions / max(1, len(functions))

        # Documentation score
        documented_functions = len([f for f in functions if f.docstring])
        documentation = documented_functions / max(1, len(functions))

        # Complexity score (lower is better)
        avg_complexity = np.mean([f.complexity for f in functions]) if functions else 1
        complexity_score = max(0, 1 - (avg_complexity - 1) / 10)

        return {
            "testability_score": testability,
            "documentation_score": documentation,
            "complexity_score": complexity_score,
            "maintainability_score": (testability + documentation + complexity_score) / 3
        }

    async def _identify_test_opportunities(
        self,
        functions: List[FunctionInfo],
        classes: List[ClassInfo],
        source_code: str
    ) -> List[Dict[str, Any]]:
        """Identify specific opportunities for test generation."""
        opportunities = []

        # Function-level opportunities
        for func in functions:
            if func.is_testable:
                opportunity = {
                    "type": "function",
                    "target": func.name,
                    "file_path": func.file_path,
                    "complexity": func.complexity,
                    "test_patterns": func.test_patterns,
                    "priority": self._calculate_test_priority(func),
                    "suggested_strategies": self._suggest_test_strategies(func)
                }
                opportunities.append(opportunity)

        # Class-level opportunities
        for cls in classes:
            opportunity = {
                "type": "class",
                "target": cls.name,
                "file_path": cls.file_path,
                "complexity": cls.complexity,
                "test_patterns": cls.test_patterns,
                "priority": self._calculate_class_test_priority(cls),
                "suggested_strategies": self._suggest_class_test_strategies(cls)
            }
            opportunities.append(opportunity)

        return opportunities

    # Helper methods
    def _has_loops(self, node: ast.FunctionDef) -> bool:
        """Check if function contains loops."""
        for child in ast.walk(node):
            if isinstance(child, (ast.For, ast.While, ast.AsyncFor)):
                return True
        return False

    def _has_conditionals(self, node: ast.FunctionDef) -> bool:
        """Check if function contains conditional statements."""
        for child in ast.walk(node):
            if isinstance(child, ast.If):
                return True
        return False

    def _has_recursion(self, node: ast.FunctionDef) -> bool:
        """Check if function is recursive."""
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name) and child.func.id == node.name:
                    return True
        return False

    def _is_mathematical_function(self, node: ast.FunctionDef) -> bool:
        """Check if function appears to be mathematical."""
        math_indicators = ['calculate', 'compute', 'sum', 'average', 'mean', 'max', 'min']
        return any(indicator in node.name.lower() for indicator in math_indicators)

    def _extract_class_properties(self, node: ast.ClassDef) -> List[str]:
        """Extract property methods from class."""
        properties = []
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                for decorator in item.decorator_list:
                    if isinstance(decorator, ast.Name) and decorator.id == 'property':
                        properties.append(item.name)
        return properties

    def _is_abstract_class(self, node: ast.ClassDef) -> bool:
        """Check if class is abstract."""
        # Check for ABC inheritance
        for base in node.bases:
            if isinstance(base, ast.Name) and 'ABC' in base.id:
                return True
        return False

    def _is_dataclass(self, node: ast.ClassDef) -> bool:
        """Check if class is a dataclass."""
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name) and decorator.id == 'dataclass':
                return True
            elif isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name) and decorator.func.id == 'dataclass':
                    return True
        return False

    def _calculate_max_nesting_depth(self, tree: ast.AST) -> int:
        """Calculate maximum nesting depth."""
        def get_depth(node, current_depth=0):
            max_depth = current_depth
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.If, ast.For, ast.While, ast.With, ast.Try)):
                    child_depth = get_depth(child, current_depth + 1)
                    max_depth = max(max_depth, child_depth)
                else:
                    child_depth = get_depth(child, current_depth)
                    max_depth = max(max_depth, child_depth)
            return max_depth

        return get_depth(tree)

    def _calculate_total_complexity(self, tree: ast.AST) -> int:
        """Calculate total cyclomatic complexity."""
        total = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                total += self._calculate_cyclomatic_complexity(node)
        return total

    def _calculate_test_priority(self, func: FunctionInfo) -> float:
        """Calculate test priority for a function."""
        priority = 0.0

        # Complexity factor
        if func.complexity_level == ComplexityLevel.HIGH:
            priority += 0.4
        elif func.complexity_level == ComplexityLevel.MEDIUM:
            priority += 0.2

        # Public API factor
        if func.is_public:
            priority += 0.3

        # Error handling factor
        if func.error_handling:
            priority += 0.2

        # Pattern factor
        priority += len(func.test_patterns) * 0.1

        return min(1.0, priority)

    def _suggest_test_strategies(self, func: FunctionInfo) -> List[str]:
        """Suggest test strategies for a function."""
        strategies = ["unit_test"]

        if "property_based" in func.test_patterns:
            strategies.append("property_based_test")

        if func.complexity_level in [ComplexityLevel.HIGH, ComplexityLevel.VERY_HIGH]:
            strategies.append("mutation_test")

        if func.function_type == FunctionType.ASYNC:
            strategies.append("async_test")

        if func.error_handling:
            strategies.append("error_handling_test")

        return strategies

    def _calculate_class_test_priority(self, cls: ClassInfo) -> float:
        """Calculate test priority for a class."""
        # Average method priority
        if cls.methods:
            return np.mean([self._calculate_test_priority(method) for method in cls.methods])
        return 0.5

    def _suggest_class_test_strategies(self, cls: ClassInfo) -> List[str]:
        """Suggest test strategies for a class."""
        strategies = ["unit_test"]

        if cls.is_dataclass:
            strategies.append("dataclass_test")

        if cls.inheritance:
            strategies.append("inheritance_test")

        if cls.properties:
            strategies.append("property_test")

        return strategies

    def _identify_class_test_patterns(
        self,
        node: ast.ClassDef,
        methods: List[FunctionInfo]
    ) -> List[str]:
        """Identify test patterns applicable to a class."""
        patterns = []

        # Aggregate method patterns
        method_patterns = set()
        for method in methods:
            method_patterns.update(method.test_patterns)

        patterns.extend(list(method_patterns))

        # Class-specific patterns
        if any(method.name in ['__init__', '__new__'] for method in methods):
            patterns.append("constructor_test")

        if any(method.name.startswith('__') and method.name.endswith('__') for method in methods):
            patterns.append("magic_method_test")

        return patterns