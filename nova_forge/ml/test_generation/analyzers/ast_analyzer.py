"""
AST Analyzer for Test Generation

Advanced AST analysis for discovering test opportunities and code patterns.
Part of ML-002-A: AST analysis for test discovery.
"""

import ast
import logging
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class ASTNode:
    """Represents an AST node with test generation metadata."""
    node_type: str
    name: Optional[str]
    line_number: int
    complexity_contribution: int
    test_opportunities: List[str]
    dependencies: List[str] = field(default_factory=list)
    risk_factors: List[str] = field(default_factory=list)


@dataclass
class ControlFlowPath:
    """Represents a control flow path through the code."""
    path_id: str
    conditions: List[str]
    statements: List[str]
    complexity: int
    coverage_priority: float
    test_generation_difficulty: float


@dataclass
class DataFlowInfo:
    """Information about data flow in the code."""
    variable_name: str
    definitions: List[int]  # Line numbers where variable is defined
    uses: List[int]         # Line numbers where variable is used
    type_info: Optional[str]
    test_scenarios: List[str] = field(default_factory=list)


@dataclass
class ASTAnalysisResult:
    """Result of comprehensive AST analysis."""
    file_path: str
    nodes: List[ASTNode]
    control_flow_paths: List[ControlFlowPath]
    data_flow: List[DataFlowInfo]
    complexity_hotspots: List[Dict[str, Any]]
    test_generation_targets: List[Dict[str, Any]]
    coverage_gaps: List[Dict[str, Any]]
    risk_assessment: Dict[str, float]


class ASTAnalyzer:
    """
    Advanced AST analyzer for intelligent test generation.

    Performs deep code analysis to identify test opportunities,
    control flow paths, data flow patterns, and complexity hotspots.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize AST analyzer."""
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Analysis state
        self.current_file = None
        self.current_source = None
        self.symbol_table = {}
        self.control_flow_graph = {}

    async def analyze_ast(self, target_path: str) -> ASTAnalysisResult:
        """
        Perform comprehensive AST analysis.

        Args:
            target_path: Path to Python file to analyze

        Returns:
            ASTAnalysisResult: Comprehensive analysis results
        """
        self.logger.info(f"Starting AST analysis: {target_path}")

        try:
            # Read and parse source code
            with open(target_path, 'r', encoding='utf-8') as f:
                source_code = f.read()

            self.current_file = target_path
            self.current_source = source_code

            tree = ast.parse(source_code, filename=target_path)

            # Perform multi-pass analysis
            nodes = await self._analyze_nodes(tree)
            control_flow_paths = await self._analyze_control_flow(tree)
            data_flow = await self._analyze_data_flow(tree)
            complexity_hotspots = await self._identify_complexity_hotspots(tree)
            test_targets = await self._identify_test_generation_targets(tree, nodes)
            coverage_gaps = await self._identify_coverage_gaps(tree, control_flow_paths)
            risk_assessment = await self._assess_risks(tree, nodes)

            return ASTAnalysisResult(
                file_path=target_path,
                nodes=nodes,
                control_flow_paths=control_flow_paths,
                data_flow=data_flow,
                complexity_hotspots=complexity_hotspots,
                test_generation_targets=test_targets,
                coverage_gaps=coverage_gaps,
                risk_assessment=risk_assessment
            )

        except Exception as e:
            self.logger.error(f"AST analysis failed for {target_path}: {e}")
            raise

    async def _analyze_nodes(self, tree: ast.AST) -> List[ASTNode]:
        """Analyze all nodes for test generation opportunities."""
        nodes = []

        for node in ast.walk(tree):
            ast_node = await self._analyze_single_node(node)
            if ast_node:
                nodes.append(ast_node)

        return nodes

    async def _analyze_single_node(self, node: ast.AST) -> Optional[ASTNode]:
        """Analyze a single AST node."""
        node_type = type(node).__name__
        name = getattr(node, 'name', None)
        line_number = getattr(node, 'lineno', 0)

        # Calculate complexity contribution
        complexity = self._calculate_node_complexity(node)

        # Identify test opportunities
        opportunities = self._identify_node_test_opportunities(node)

        # Identify dependencies
        dependencies = self._extract_node_dependencies(node)

        # Identify risk factors
        risks = self._identify_node_risks(node)

        if complexity > 0 or opportunities or risks:
            return ASTNode(
                node_type=node_type,
                name=name,
                line_number=line_number,
                complexity_contribution=complexity,
                test_opportunities=opportunities,
                dependencies=dependencies,
                risk_factors=risks
            )

        return None

    def _calculate_node_complexity(self, node: ast.AST) -> int:
        """Calculate complexity contribution of a node."""
        complexity_map = {
            'If': 1,
            'While': 1,
            'For': 1,
            'AsyncFor': 1,
            'Try': 1,
            'ExceptHandler': 1,
            'With': 1,
            'AsyncWith': 1,
            'BoolOp': 1,
            'Compare': 1,
            'ListComp': 1,
            'DictComp': 1,
            'SetComp': 1,
            'GeneratorExp': 1,
            'Lambda': 1
        }

        return complexity_map.get(type(node).__name__, 0)

    def _identify_node_test_opportunities(self, node: ast.AST) -> List[str]:
        """Identify test opportunities for a specific node."""
        opportunities = []
        node_type = type(node).__name__

        if node_type == 'If':
            opportunities.extend(['branch_testing', 'condition_testing'])
        elif node_type in ['While', 'For']:
            opportunities.extend(['loop_testing', 'boundary_testing'])
        elif node_type == 'Try':
            opportunities.extend(['exception_testing', 'error_path_testing'])
        elif node_type == 'FunctionDef':
            opportunities.extend(['unit_testing', 'parameter_testing'])
        elif node_type == 'ClassDef':
            opportunities.extend(['class_testing', 'inheritance_testing'])
        elif node_type == 'Assert':
            opportunities.append('assertion_testing')
        elif node_type == 'Raise':
            opportunities.append('exception_flow_testing')
        elif node_type in ['ListComp', 'DictComp', 'SetComp']:
            opportunities.append('comprehension_testing')
        elif node_type == 'Call':
            opportunities.extend(['function_call_testing', 'mock_testing'])

        return opportunities

    def _extract_node_dependencies(self, node: ast.AST) -> List[str]:
        """Extract dependencies from a node."""
        dependencies = []

        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                dependencies.append(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                dependencies.append(self._get_full_name(node.func))

        elif isinstance(node, ast.Name):
            dependencies.append(node.id)

        elif isinstance(node, ast.Attribute):
            dependencies.append(self._get_full_name(node))

        return dependencies

    def _identify_node_risks(self, node: ast.AST) -> List[str]:
        """Identify risk factors associated with a node."""
        risks = []

        if isinstance(node, ast.Call):
            # Check for risky function calls
            func_name = self._get_call_name(node)
            if func_name in ['eval', 'exec', 'open', 'subprocess']:
                risks.append('unsafe_operation')

        elif isinstance(node, ast.Try):
            # Broad exception handling
            if any(isinstance(handler.type, ast.Name) and
                  handler.type.id == 'Exception'
                  for handler in node.handlers if handler.type):
                risks.append('broad_exception_handling')

        elif isinstance(node, ast.Global):
            risks.append('global_state_modification')

        elif isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
            # Dynamic imports
            risks.append('dynamic_dependency')

        return risks

    async def _analyze_control_flow(self, tree: ast.AST) -> List[ControlFlowPath]:
        """Analyze control flow paths for test coverage."""
        paths = []

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                function_paths = await self._extract_function_paths(node)
                paths.extend(function_paths)

        return paths

    async def _extract_function_paths(self, func_node: ast.FunctionDef) -> List[ControlFlowPath]:
        """Extract control flow paths from a function."""
        paths = []
        path_id = f"{func_node.name}_path"

        # Simple path extraction - can be enhanced with CFG analysis
        basic_path = ControlFlowPath(
            path_id=f"{path_id}_0",
            conditions=[],
            statements=[stmt.__class__.__name__ for stmt in func_node.body],
            complexity=self._calculate_path_complexity(func_node.body),
            coverage_priority=0.5,
            test_generation_difficulty=0.3
        )
        paths.append(basic_path)

        # Extract conditional paths
        conditional_paths = self._extract_conditional_paths(func_node, path_id)
        paths.extend(conditional_paths)

        return paths

    def _extract_conditional_paths(self, func_node: ast.FunctionDef, base_id: str) -> List[ControlFlowPath]:
        """Extract paths through conditional statements."""
        paths = []
        path_counter = 1

        for node in ast.walk(func_node):
            if isinstance(node, ast.If):
                # True path
                true_path = ControlFlowPath(
                    path_id=f"{base_id}_{path_counter}_true",
                    conditions=[ast.unparse(node.test)],
                    statements=[stmt.__class__.__name__ for stmt in node.body],
                    complexity=self._calculate_path_complexity(node.body),
                    coverage_priority=0.7,
                    test_generation_difficulty=0.4
                )
                paths.append(true_path)

                # False path (else)
                if node.orelse:
                    false_path = ControlFlowPath(
                        path_id=f"{base_id}_{path_counter}_false",
                        conditions=[f"not ({ast.unparse(node.test)})"],
                        statements=[stmt.__class__.__name__ for stmt in node.orelse],
                        complexity=self._calculate_path_complexity(node.orelse),
                        coverage_priority=0.6,
                        test_generation_difficulty=0.4
                    )
                    paths.append(false_path)

                path_counter += 1

        return paths

    def _calculate_path_complexity(self, statements: List[ast.stmt]) -> int:
        """Calculate complexity of a path through statements."""
        complexity = 0
        for stmt in statements:
            complexity += self._calculate_node_complexity(stmt)
        return complexity

    async def _analyze_data_flow(self, tree: ast.AST) -> List[DataFlowInfo]:
        """Analyze data flow for test data generation."""
        data_flow = []
        variables = {}

        # Track variable definitions and uses
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        var_name = target.id
                        if var_name not in variables:
                            variables[var_name] = DataFlowInfo(
                                variable_name=var_name,
                                definitions=[],
                                uses=[],
                                type_info=None
                            )
                        variables[var_name].definitions.append(node.lineno)

            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                var_name = node.id
                if var_name not in variables:
                    variables[var_name] = DataFlowInfo(
                        variable_name=var_name,
                        definitions=[],
                        uses=[],
                        type_info=None
                    )
                variables[var_name].uses.append(node.lineno)

        # Generate test scenarios for each variable
        for var_info in variables.values():
            var_info.test_scenarios = self._generate_variable_test_scenarios(var_info)
            data_flow.append(var_info)

        return data_flow

    def _generate_variable_test_scenarios(self, var_info: DataFlowInfo) -> List[str]:
        """Generate test scenarios for a variable."""
        scenarios = []

        if var_info.definitions and var_info.uses:
            scenarios.append('definition_use_testing')

        if len(var_info.definitions) > 1:
            scenarios.append('multiple_definition_testing')

        if not var_info.definitions and var_info.uses:
            scenarios.append('undefined_variable_testing')

        return scenarios

    async def _identify_complexity_hotspots(self, tree: ast.AST) -> List[Dict[str, Any]]:
        """Identify areas of high complexity that need focused testing."""
        hotspots = []

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                complexity = self._calculate_function_complexity(node)
                if complexity > 10:  # High complexity threshold
                    hotspot = {
                        'type': 'function',
                        'name': node.name,
                        'line': node.lineno,
                        'complexity': complexity,
                        'test_priority': 'high',
                        'suggested_strategies': ['mutation_testing', 'property_based_testing']
                    }
                    hotspots.append(hotspot)

            elif isinstance(node, ast.ClassDef):
                methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
                total_complexity = sum(self._calculate_function_complexity(m) for m in methods)
                if total_complexity > 20:  # Class complexity threshold
                    hotspot = {
                        'type': 'class',
                        'name': node.name,
                        'line': node.lineno,
                        'complexity': total_complexity,
                        'test_priority': 'high',
                        'suggested_strategies': ['integration_testing', 'mock_testing']
                    }
                    hotspots.append(hotspot)

        return hotspots

    def _calculate_function_complexity(self, func_node: ast.FunctionDef) -> int:
        """Calculate cyclomatic complexity of a function."""
        complexity = 1  # Base complexity

        for node in ast.walk(func_node):
            complexity += self._calculate_node_complexity(node)

        return complexity

    async def _identify_test_generation_targets(
        self,
        tree: ast.AST,
        nodes: List[ASTNode]
    ) -> List[Dict[str, Any]]:
        """Identify specific targets for test generation."""
        targets = []

        # Function targets
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                target = await self._analyze_function_target(node, nodes)
                if target:
                    targets.append(target)

        # Class targets
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                target = await self._analyze_class_target(node, nodes)
                if target:
                    targets.append(target)

        return targets

    async def _analyze_function_target(
        self,
        func_node: ast.FunctionDef,
        nodes: List[ASTNode]
    ) -> Optional[Dict[str, Any]]:
        """Analyze a function as a test generation target."""

        # Skip private functions for now
        if func_node.name.startswith('_'):
            return None

        # Get relevant nodes for this function
        func_nodes = [n for n in nodes if n.line_number >= func_node.lineno and
                     (n.line_number <= func_node.end_lineno if func_node.end_lineno else True)]

        # Calculate test generation metrics
        complexity = sum(n.complexity_contribution for n in func_nodes)
        opportunities = set()
        for n in func_nodes:
            opportunities.update(n.test_opportunities)

        risk_score = len(set(risk for n in func_nodes for risk in n.risk_factors)) / 5.0

        return {
            'type': 'function',
            'name': func_node.name,
            'line': func_node.lineno,
            'complexity': complexity,
            'test_opportunities': list(opportunities),
            'risk_score': min(1.0, risk_score),
            'generation_priority': self._calculate_generation_priority(complexity, len(opportunities), risk_score),
            'recommended_test_types': self._recommend_test_types(func_node, opportunities)
        }

    async def _analyze_class_target(
        self,
        class_node: ast.ClassDef,
        nodes: List[ASTNode]
    ) -> Optional[Dict[str, Any]]:
        """Analyze a class as a test generation target."""

        # Get methods in the class
        methods = [n for n in class_node.body if isinstance(n, ast.FunctionDef)]

        if not methods:
            return None

        # Calculate aggregate metrics
        total_complexity = sum(self._calculate_function_complexity(m) for m in methods)

        class_nodes = [n for n in nodes if n.line_number >= class_node.lineno and
                      (n.line_number <= class_node.end_lineno if class_node.end_lineno else True)]

        opportunities = set()
        for n in class_nodes:
            opportunities.update(n.test_opportunities)

        return {
            'type': 'class',
            'name': class_node.name,
            'line': class_node.lineno,
            'complexity': total_complexity,
            'method_count': len(methods),
            'test_opportunities': list(opportunities),
            'generation_priority': self._calculate_generation_priority(total_complexity, len(opportunities), 0.5),
            'recommended_test_types': ['unit_testing', 'integration_testing', 'mock_testing']
        }

    def _calculate_generation_priority(
        self,
        complexity: int,
        opportunity_count: int,
        risk_score: float
    ) -> float:
        """Calculate priority for test generation."""
        # Normalize factors
        complexity_factor = min(1.0, complexity / 20.0)
        opportunity_factor = min(1.0, opportunity_count / 10.0)

        # Weighted priority calculation
        priority = (
            complexity_factor * 0.4 +
            opportunity_factor * 0.3 +
            risk_score * 0.3
        )

        return round(priority, 3)

    def _recommend_test_types(
        self,
        func_node: ast.FunctionDef,
        opportunities: Set[str]
    ) -> List[str]:
        """Recommend test types based on function analysis."""
        recommendations = ['unit_testing']  # Always recommend unit tests

        if 'branch_testing' in opportunities:
            recommendations.append('branch_testing')

        if 'loop_testing' in opportunities:
            recommendations.append('boundary_testing')

        if 'exception_testing' in opportunities:
            recommendations.append('error_handling_testing')

        # Check for mathematical functions (good for property-based testing)
        if self._is_mathematical_function(func_node):
            recommendations.append('property_based_testing')

        # Check for async functions
        if isinstance(func_node, ast.AsyncFunctionDef):
            recommendations.append('async_testing')

        return recommendations

    async def _identify_coverage_gaps(
        self,
        tree: ast.AST,
        control_flow_paths: List[ControlFlowPath]
    ) -> List[Dict[str, Any]]:
        """Identify potential coverage gaps that need attention."""
        gaps = []

        # Identify unreachable code patterns
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                # Check for always-true/always-false conditions
                if self._is_constant_condition(node.test):
                    gap = {
                        'type': 'unreachable_branch',
                        'line': node.lineno,
                        'description': 'Potentially unreachable branch due to constant condition',
                        'test_strategy': 'condition_mutation_testing'
                    }
                    gaps.append(gap)

        # Identify exception paths that might be hard to reach
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise):
                gap = {
                    'type': 'exception_path',
                    'line': node.lineno,
                    'description': 'Exception path that needs explicit testing',
                    'test_strategy': 'exception_injection_testing'
                }
                gaps.append(gap)

        return gaps

    def _is_constant_condition(self, condition: ast.expr) -> bool:
        """Check if a condition is constant (always true/false)."""
        if isinstance(condition, ast.Constant):
            return True
        elif isinstance(condition, ast.NameConstant):  # For older Python versions
            return True
        return False

    async def _assess_risks(self, tree: ast.AST, nodes: List[ASTNode]) -> Dict[str, float]:
        """Assess various risk factors for the code."""
        risks = {
            'complexity_risk': 0.0,
            'dependency_risk': 0.0,
            'error_handling_risk': 0.0,
            'maintainability_risk': 0.0
        }

        # Complexity risk
        total_complexity = sum(n.complexity_contribution for n in nodes)
        risks['complexity_risk'] = min(1.0, total_complexity / 50.0)

        # Dependency risk
        all_dependencies = set()
        for n in nodes:
            all_dependencies.update(n.dependencies)
        risks['dependency_risk'] = min(1.0, len(all_dependencies) / 20.0)

        # Error handling risk
        try_blocks = len([n for n in nodes if n.node_type == 'Try'])
        total_functions = len([n for n in nodes if n.node_type == 'FunctionDef'])
        if total_functions > 0:
            risks['error_handling_risk'] = max(0.0, 1.0 - (try_blocks / total_functions))

        # Maintainability risk (based on complexity and documentation)
        functions_with_docstrings = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and ast.get_docstring(node):
                functions_with_docstrings += 1

        if total_functions > 0:
            doc_ratio = functions_with_docstrings / total_functions
            risks['maintainability_risk'] = (1.0 - doc_ratio) * 0.5 + risks['complexity_risk'] * 0.5

        return risks

    # Helper methods
    def _get_full_name(self, node: ast.Attribute) -> str:
        """Get full dotted name from attribute node."""
        if isinstance(node.value, ast.Name):
            return f"{node.value.id}.{node.attr}"
        elif isinstance(node.value, ast.Attribute):
            return f"{self._get_full_name(node.value)}.{node.attr}"
        else:
            return node.attr

    def _get_call_name(self, call_node: ast.Call) -> str:
        """Get function name from call node."""
        if isinstance(call_node.func, ast.Name):
            return call_node.func.id
        elif isinstance(call_node.func, ast.Attribute):
            return call_node.func.attr
        else:
            return "unknown"

    def _is_mathematical_function(self, func_node: ast.FunctionDef) -> bool:
        """Check if function appears to perform mathematical operations."""
        math_keywords = ['calculate', 'compute', 'sum', 'average', 'mean', 'max', 'min', 'sqrt', 'pow']

        # Check function name
        if any(keyword in func_node.name.lower() for keyword in math_keywords):
            return True

        # Check for mathematical operations in body
        for node in ast.walk(func_node):
            if isinstance(node, ast.BinOp):
                if isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
                    return True

        return False