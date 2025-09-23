"""AI-powered test generation service for Nova Forge."""

from __future__ import annotations

import ast
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger("nova_forge.testing.ai_generator")


@dataclass
class CodeAnalysis:
    """Results of code analysis for test generation."""

    file_path: str
    classes: List[str]
    functions: List[str]
    imports: List[str]
    complexity_score: int
    test_candidates: List[Dict[str, Any]]
    dependencies: List[str]


@dataclass
class TestCase:
    """Generated test case."""

    name: str
    test_type: str  # unit, integration, e2e
    target_function: str
    test_code: str
    setup_code: Optional[str] = None
    teardown_code: Optional[str] = None
    dependencies: List[str] = None
    priority: str = "medium"  # high, medium, low
    confidence: float = 0.5  # AI confidence in test quality


@dataclass
class TestSuite:
    """Generated test suite."""

    name: str
    description: str
    test_cases: List[TestCase]
    setup_code: Optional[str] = None
    teardown_code: Optional[str] = None
    requirements: List[str] = None


class CodeAnalyzer:
    """Analyzes code to identify test generation opportunities."""

    def __init__(self):
        self.test_patterns = {
            'api_endpoints': [
                r'@app\.route\(',
                r'@router\.(get|post|put|delete)',
                r'@api\.',
            ],
            'database_models': [
                r'class\s+\w+\(.*Model\)',
                r'class\s+\w+\(.*SQLModel\)',
                r'__tablename__\s*=',
            ],
            'business_logic': [
                r'def\s+calculate_',
                r'def\s+process_',
                r'def\s+validate_',
                r'def\s+transform_',
            ],
            'utilities': [
                r'def\s+format_',
                r'def\s+parse_',
                r'def\s+convert_',
            ],
        }

    def analyze_file(self, file_path: str, content: str) -> CodeAnalysis:
        """Analyze a Python file for test generation opportunities."""
        try:
            # Parse the AST
            tree = ast.parse(content)

            # Extract components
            classes = self._extract_classes(tree)
            functions = self._extract_functions(tree)
            imports = self._extract_imports(tree)

            # Analyze complexity
            complexity_score = self._calculate_complexity(tree)

            # Identify test candidates
            test_candidates = self._identify_test_candidates(content, classes, functions)

            # Analyze dependencies
            dependencies = self._analyze_dependencies(imports, content)

            return CodeAnalysis(
                file_path=file_path,
                classes=classes,
                functions=functions,
                imports=imports,
                complexity_score=complexity_score,
                test_candidates=test_candidates,
                dependencies=dependencies,
            )

        except Exception as e:
            logger.error(f"Error analyzing file {file_path}: {e}")
            return CodeAnalysis(
                file_path=file_path,
                classes=[],
                functions=[],
                imports=[],
                complexity_score=0,
                test_candidates=[],
                dependencies=[],
            )

    def _extract_classes(self, tree: ast.AST) -> List[str]:
        """Extract class names from AST."""
        classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(node.name)
        return classes

    def _extract_functions(self, tree: ast.AST) -> List[str]:
        """Extract function names from AST."""
        functions = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                functions.append(node.name)
        return functions

    def _extract_imports(self, tree: ast.AST) -> List[str]:
        """Extract import statements."""
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    imports.append(f"{module}.{alias.name}")
        return imports

    def _calculate_complexity(self, tree: ast.AST) -> int:
        """Calculate code complexity score."""
        complexity = 0

        for node in ast.walk(tree):
            # Control flow adds complexity
            if isinstance(node, (ast.If, ast.For, ast.While, ast.Try, ast.With)):
                complexity += 1
            # Functions add base complexity
            elif isinstance(node, ast.FunctionDef):
                complexity += 2
            # Classes add moderate complexity
            elif isinstance(node, ast.ClassDef):
                complexity += 3

        return complexity

    def _identify_test_candidates(
        self, content: str, classes: List[str], functions: List[str]
    ) -> List[Dict[str, Any]]:
        """Identify functions/classes that are good candidates for testing."""
        candidates = []

        # Check functions against patterns
        for function in functions:
            for pattern_type, patterns in self.test_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, content):
                        candidates.append({
                            'name': function,
                            'type': 'function',
                            'category': pattern_type,
                            'priority': self._get_priority_for_category(pattern_type),
                        })
                        break

        # Check classes
        for class_name in classes:
            for pattern_type, patterns in self.test_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, content):
                        candidates.append({
                            'name': class_name,
                            'type': 'class',
                            'category': pattern_type,
                            'priority': self._get_priority_for_category(pattern_type),
                        })
                        break

        return candidates

    def _get_priority_for_category(self, category: str) -> str:
        """Get priority level for test category."""
        priority_map = {
            'api_endpoints': 'high',
            'database_models': 'high',
            'business_logic': 'high',
            'utilities': 'medium',
        }
        return priority_map.get(category, 'low')

    def _analyze_dependencies(self, imports: List[str], content: str) -> List[str]:
        """Analyze code dependencies for test setup."""
        dependencies = []

        # Framework dependencies
        framework_patterns = {
            'fastapi': r'from\s+fastapi',
            'sqlalchemy': r'from\s+sqlalchemy',
            'pytest': r'import\s+pytest',
            'unittest': r'import\s+unittest',
            'mock': r'from\s+unittest\.mock',
        }

        for framework, pattern in framework_patterns.items():
            if re.search(pattern, content):
                dependencies.append(framework)

        return dependencies


class TestGenerator:
    """Generates test code using AI-assisted patterns."""

    def __init__(self):
        self.test_templates = self._load_test_templates()

    def _load_test_templates(self) -> Dict[str, str]:
        """Load test code templates."""
        return {
            'unit_function': '''
def test_{function_name}():
    """Test {function_name} function."""
    # Arrange
    {setup_code}

    # Act
    result = {function_call}

    # Assert
    {assertions}
''',
            'unit_class': '''
class Test{class_name}:
    """Test suite for {class_name}."""

    def setup_method(self):
        """Set up test fixtures."""
        {setup_code}

    def test_{method_name}(self):
        """Test {method_name} method."""
        # Arrange
        {arrange_code}

        # Act
        result = {method_call}

        # Assert
        {assertions}
''',
            'api_endpoint': '''
def test_{endpoint_name}(client):
    """Test {endpoint_name} API endpoint."""
    # Arrange
    {setup_data}

    # Act
    response = client.{http_method}("{endpoint_path}", {request_data})

    # Assert
    assert response.status_code == {expected_status}
    {additional_assertions}
''',
            'database_model': '''
def test_{model_name}_crud(db_session):
    """Test CRUD operations for {model_name}."""
    # Create
    instance = {model_name}({creation_data})
    db_session.add(instance)
    db_session.commit()

    # Read
    retrieved = db_session.query({model_name}).filter({filter_condition}).first()
    assert retrieved is not None

    # Update
    {update_code}
    db_session.commit()

    # Delete
    db_session.delete(retrieved)
    db_session.commit()

    deleted = db_session.query({model_name}).filter({filter_condition}).first()
    assert deleted is None
''',
        }

    def generate_test_case(
        self, analysis: CodeAnalysis, candidate: Dict[str, Any]
    ) -> TestCase:
        """Generate a test case for a specific candidate."""
        try:
            if candidate['category'] == 'api_endpoints':
                return self._generate_api_test(analysis, candidate)
            elif candidate['category'] == 'database_models':
                return self._generate_model_test(analysis, candidate)
            elif candidate['category'] == 'business_logic':
                return self._generate_unit_test(analysis, candidate)
            else:
                return self._generate_generic_test(analysis, candidate)

        except Exception as e:
            logger.error(f"Error generating test case: {e}")
            return self._generate_fallback_test(candidate)

    def _generate_api_test(self, analysis: CodeAnalysis, candidate: Dict[str, Any]) -> TestCase:
        """Generate API endpoint test."""
        function_name = candidate['name']

        # Extract endpoint details from code (simplified)
        endpoint_path = f"/api/v1/{function_name.lower()}"
        http_method = "get"  # Would be extracted from actual code

        test_code = self.test_templates['api_endpoint'].format(
            endpoint_name=function_name,
            http_method=http_method,
            endpoint_path=endpoint_path,
            request_data="json=test_data" if http_method in ['post', 'put'] else "",
            expected_status=200,
            additional_assertions="assert 'data' in response.json()",
            setup_data="test_data = {'key': 'value'}"
        )

        return TestCase(
            name=f"test_{function_name}_endpoint",
            test_type="integration",
            target_function=function_name,
            test_code=test_code,
            dependencies=["fastapi", "httpx"],
            priority="high",
            confidence=0.8,
        )

    def _generate_model_test(self, analysis: CodeAnalysis, candidate: Dict[str, Any]) -> TestCase:
        """Generate database model test."""
        class_name = candidate['name']

        test_code = self.test_templates['database_model'].format(
            model_name=class_name,
            creation_data="name='test', status='active'",
            filter_condition=f"{class_name}.name == 'test'",
            update_code=f"retrieved.status = 'updated'",
        )

        return TestCase(
            name=f"test_{class_name.lower()}_crud",
            test_type="integration",
            target_function=class_name,
            test_code=test_code,
            dependencies=["sqlalchemy", "pytest"],
            priority="high",
            confidence=0.7,
        )

    def _generate_unit_test(self, analysis: CodeAnalysis, candidate: Dict[str, Any]) -> TestCase:
        """Generate unit test for business logic."""
        function_name = candidate['name']

        test_code = self.test_templates['unit_function'].format(
            function_name=function_name,
            setup_code="input_data = {'test': 'data'}",
            function_call=f"{function_name}(input_data)",
            assertions="assert result is not None\n    assert isinstance(result, dict)",
        )

        return TestCase(
            name=f"test_{function_name}",
            test_type="unit",
            target_function=function_name,
            test_code=test_code,
            dependencies=["pytest"],
            priority=candidate.get('priority', 'medium'),
            confidence=0.6,
        )

    def _generate_generic_test(self, analysis: CodeAnalysis, candidate: Dict[str, Any]) -> TestCase:
        """Generate generic test case."""
        name = candidate['name']

        if candidate['type'] == 'class':
            test_code = self.test_templates['unit_class'].format(
                class_name=name,
                method_name="example_method",
                setup_code=f"self.instance = {name}()",
                arrange_code="# Set up test data",
                method_call="self.instance.example_method()",
                assertions="assert result is not None",
            )
        else:
            test_code = self.test_templates['unit_function'].format(
                function_name=name,
                setup_code="# Set up test data",
                function_call=f"{name}()",
                assertions="assert result is not None",
            )

        return TestCase(
            name=f"test_{name.lower()}",
            test_type="unit",
            target_function=name,
            test_code=test_code,
            dependencies=["pytest"],
            priority="medium",
            confidence=0.4,
        )

    def _generate_fallback_test(self, candidate: Dict[str, Any]) -> TestCase:
        """Generate a fallback test case when generation fails."""
        name = candidate['name']

        test_code = f'''
def test_{name.lower()}():
    """Test {name} - generated automatically."""
    # TODO: Implement test logic
    assert True  # Placeholder assertion
'''

        return TestCase(
            name=f"test_{name.lower()}",
            test_type="unit",
            target_function=name,
            test_code=test_code,
            dependencies=["pytest"],
            priority="low",
            confidence=0.1,
        )

    def generate_test_suite(self, analysis: CodeAnalysis) -> TestSuite:
        """Generate a complete test suite for analyzed code."""
        test_cases = []

        for candidate in analysis.test_candidates:
            test_case = self.generate_test_case(analysis, candidate)
            test_cases.append(test_case)

        # Generate suite setup/teardown
        setup_code = self._generate_suite_setup(analysis)
        teardown_code = self._generate_suite_teardown(analysis)
        requirements = self._generate_requirements(analysis, test_cases)

        return TestSuite(
            name=f"test_{analysis.file_path.replace('/', '_').replace('.py', '')}",
            description=f"Generated test suite for {analysis.file_path}",
            test_cases=test_cases,
            setup_code=setup_code,
            teardown_code=teardown_code,
            requirements=requirements,
        )

    def _generate_suite_setup(self, analysis: CodeAnalysis) -> str:
        """Generate test suite setup code."""
        setup_lines = [
            "import pytest",
            "from unittest.mock import Mock, patch",
        ]

        # Add imports based on dependencies
        if 'fastapi' in analysis.dependencies:
            setup_lines.append("from fastapi.testclient import TestClient")

        if 'sqlalchemy' in analysis.dependencies:
            setup_lines.extend([
                "from sqlalchemy import create_engine",
                "from sqlalchemy.orm import sessionmaker",
            ])

        setup_lines.extend([
            "",
            "@pytest.fixture",
            "def setup_test_environment():",
            "    \"\"\"Set up test environment.\"\"\"",
            "    # Add setup logic here",
            "    yield",
            "    # Add cleanup logic here",
        ])

        return "\n".join(setup_lines)

    def _generate_suite_teardown(self, analysis: CodeAnalysis) -> str:
        """Generate test suite teardown code."""
        return """
def teardown_module():
    \"\"\"Clean up after all tests.\"\"\"
    # Add cleanup logic here
    pass
"""

    def _generate_requirements(self, analysis: CodeAnalysis, test_cases: List[TestCase]) -> List[str]:
        """Generate test requirements list."""
        requirements = set(["pytest"])

        # Add requirements from analysis
        for dep in analysis.dependencies:
            requirements.add(dep)

        # Add requirements from test cases
        for test_case in test_cases:
            if test_case.dependencies:
                requirements.update(test_case.dependencies)

        return sorted(list(requirements))


class AITestGenerator:
    """Main AI test generation service."""

    def __init__(self):
        self.analyzer = CodeAnalyzer()
        self.generator = TestGenerator()

    async def analyze_codebase(self, file_paths: List[str]) -> List[CodeAnalysis]:
        """Analyze multiple files in codebase."""
        analyses = []

        for file_path in file_paths:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                analysis = self.analyzer.analyze_file(file_path, content)
                analyses.append(analysis)

            except Exception as e:
                logger.error(f"Error analyzing {file_path}: {e}")

        return analyses

    async def generate_tests_for_file(self, file_path: str, content: str) -> TestSuite:
        """Generate tests for a single file."""
        analysis = self.analyzer.analyze_file(file_path, content)
        return self.generator.generate_test_suite(analysis)

    async def generate_tests_for_codebase(
        self, file_paths: List[str]
    ) -> List[TestSuite]:
        """Generate tests for entire codebase."""
        test_suites = []

        for file_path in file_paths:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                test_suite = await self.generate_tests_for_file(file_path, content)
                test_suites.append(test_suite)

            except Exception as e:
                logger.error(f"Error generating tests for {file_path}: {e}")

        return test_suites

    async def get_generation_recommendations(
        self, file_path: str, content: str
    ) -> Dict[str, Any]:
        """Get test generation recommendations for a file."""
        analysis = self.analyzer.analyze_file(file_path, content)

        return {
            "file_path": file_path,
            "complexity_score": analysis.complexity_score,
            "test_candidates": len(analysis.test_candidates),
            "high_priority_candidates": len([
                c for c in analysis.test_candidates if c.get('priority') == 'high'
            ]),
            "recommended_test_types": self._recommend_test_types(analysis),
            "estimated_coverage": self._estimate_coverage(analysis),
            "dependencies": analysis.dependencies,
        }

    def _recommend_test_types(self, analysis: CodeAnalysis) -> List[str]:
        """Recommend test types based on code analysis."""
        test_types = []

        # Check for different patterns
        has_api = any(c['category'] == 'api_endpoints' for c in analysis.test_candidates)
        has_models = any(c['category'] == 'database_models' for c in analysis.test_candidates)
        has_business_logic = any(c['category'] == 'business_logic' for c in analysis.test_candidates)

        if has_api:
            test_types.extend(["integration", "e2e"])
        if has_models:
            test_types.append("integration")
        if has_business_logic:
            test_types.append("unit")

        if not test_types:
            test_types.append("unit")

        return list(set(test_types))

    def _estimate_coverage(self, analysis: CodeAnalysis) -> float:
        """Estimate potential test coverage."""
        total_items = len(analysis.functions) + len(analysis.classes)
        testable_items = len(analysis.test_candidates)

        if total_items == 0:
            return 0.0

        return min(testable_items / total_items, 1.0)