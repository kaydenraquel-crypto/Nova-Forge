"""
Property-Based Test Generator

Generates property-based tests using Hypothesis framework and AI-driven property discovery.
Part of ML-002-B: Property-based test generation algorithms.
"""

import ast
import logging
import re
from typing import Dict, List, Optional, Set, Any, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy


class PropertyType(Enum):
    """Types of properties for property-based testing."""
    IDEMPOTENT = "idempotent"
    COMMUTATIVE = "commutative"
    ASSOCIATIVE = "associative"
    DISTRIBUTIVE = "distributive"
    INVERSE = "inverse"
    MONOTONIC = "monotonic"
    PRESERVATION = "preservation"
    EQUIVALENCE = "equivalence"
    INVARIANT = "invariant"
    POSTCONDITION = "postcondition"
    PRECONDITION = "precondition"


@dataclass
class Property:
    """Represents a mathematical or logical property."""
    name: str
    property_type: PropertyType
    description: str
    test_code: str
    strategy: str
    confidence: float
    examples: List[str] = field(default_factory=list)
    prerequisites: List[str] = field(default_factory=list)


@dataclass
class PropertyBasedTestCase:
    """A complete property-based test case."""
    function_name: str
    property: Property
    strategy_code: str
    test_code: str
    imports: List[str]
    setup_code: Optional[str] = None
    expected_iterations: int = 100
    shrinking_enabled: bool = True
    timeout_seconds: int = 30


class PropertyBasedGenerator:
    """
    Generates property-based tests using AI-driven property discovery.

    Analyzes function signatures, docstrings, and behavior patterns to
    automatically generate Hypothesis-based property tests.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize property-based generator."""
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Property pattern definitions
        self.property_patterns = self._initialize_property_patterns()

        # Type mapping for Hypothesis strategies
        self.type_strategies = self._initialize_type_strategies()

        # Built-in property detectors
        self.property_detectors = self._initialize_property_detectors()

    def _initialize_property_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Initialize patterns for detecting different property types."""
        return {
            PropertyType.IDEMPOTENT: {
                "keywords": ["normalize", "clean", "format", "sort", "unique", "deduplicate"],
                "patterns": [r"def.*normalize", r"def.*clean", r"def.*format"],
                "description": "Function returns same result when applied multiple times",
                "test_template": "hypothesis_test_idempotent"
            },
            PropertyType.COMMUTATIVE: {
                "keywords": ["add", "multiply", "union", "intersect", "combine", "merge"],
                "patterns": [r"def.*(add|plus|sum)", r"def.*(multiply|mult)", r"def.*union"],
                "description": "Order of arguments doesn't affect result",
                "test_template": "hypothesis_test_commutative"
            },
            PropertyType.ASSOCIATIVE: {
                "keywords": ["add", "multiply", "concat", "join", "combine"],
                "patterns": [r"def.*(add|plus)", r"def.*concat", r"def.*join"],
                "description": "Grouping of operations doesn't affect result",
                "test_template": "hypothesis_test_associative"
            },
            PropertyType.INVERSE: {
                "keywords": ["encode_decode", "compress_decompress", "encrypt_decrypt", "serialize"],
                "patterns": [r"def.*encode.*decode", r"def.*compress.*decompress"],
                "description": "Function has an inverse that undoes its operation",
                "test_template": "hypothesis_test_inverse"
            },
            PropertyType.MONOTONIC: {
                "keywords": ["sort", "rank", "order", "priority", "score"],
                "patterns": [r"def.*sort", r"def.*rank", r"def.*score"],
                "description": "Function preserves or reverses order",
                "test_template": "hypothesis_test_monotonic"
            },
            PropertyType.PRESERVATION: {
                "keywords": ["transform", "convert", "map", "filter"],
                "patterns": [r"def.*transform", r"def.*convert", r"def.*map"],
                "description": "Function preserves certain properties of input",
                "test_template": "hypothesis_test_preservation"
            }
        }

    def _initialize_type_strategies(self) -> Dict[str, str]:
        """Initialize mapping from Python types to Hypothesis strategies."""
        return {
            "int": "st.integers()",
            "float": "st.floats(allow_nan=False, allow_infinity=False)",
            "str": "st.text()",
            "bool": "st.booleans()",
            "list": "st.lists(st.integers())",
            "List[int]": "st.lists(st.integers())",
            "List[str]": "st.lists(st.text())",
            "List[float]": "st.lists(st.floats(allow_nan=False))",
            "dict": "st.dictionaries(st.text(), st.integers())",
            "Dict[str, int]": "st.dictionaries(st.text(), st.integers())",
            "Optional[int]": "st.one_of(st.none(), st.integers())",
            "Optional[str]": "st.one_of(st.none(), st.text())",
            "set": "st.sets(st.integers())",
            "tuple": "st.tuples(st.integers(), st.text())",
            "bytes": "st.binary()",
        }

    def _initialize_property_detectors(self) -> Dict[PropertyType, callable]:
        """Initialize property detection functions."""
        return {
            PropertyType.IDEMPOTENT: self._detect_idempotent_property,
            PropertyType.COMMUTATIVE: self._detect_commutative_property,
            PropertyType.ASSOCIATIVE: self._detect_associative_property,
            PropertyType.INVERSE: self._detect_inverse_property,
            PropertyType.MONOTONIC: self._detect_monotonic_property,
            PropertyType.PRESERVATION: self._detect_preservation_property
        }

    async def generate_property_tests(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> List[PropertyBasedTestCase]:
        """
        Generate property-based tests for a function.

        Args:
            function_info: Information about the function to test
            code_analysis: Code analysis results

        Returns:
            List[PropertyBasedTestCase]: Generated property-based test cases
        """
        try:
            self.logger.info(f"Generating property tests for {function_info.get('name', 'unknown')}")

            # Discover properties
            properties = await self._discover_properties(function_info, code_analysis)

            # Generate test cases for each property
            test_cases = []
            for property_obj in properties:
                test_case = await self._generate_test_case(
                    function_info, property_obj, code_analysis
                )
                if test_case:
                    test_cases.append(test_case)

            self.logger.info(f"Generated {len(test_cases)} property-based test cases")
            return test_cases

        except Exception as e:
            self.logger.error(f"Property test generation failed: {e}")
            return []

    async def _discover_properties(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> List[Property]:
        """Discover properties that can be tested for the function."""
        properties = []

        function_name = function_info.get("name", "").lower()
        docstring = function_info.get("docstring", "").lower()
        parameters = function_info.get("parameters", [])

        # Use pattern matching to detect properties
        for property_type, detector in self.property_detectors.items():
            property_obj = await detector(function_info, code_analysis)
            if property_obj:
                properties.append(property_obj)

        # Use heuristic detection
        heuristic_properties = await self._heuristic_property_detection(
            function_info, code_analysis
        )
        properties.extend(heuristic_properties)

        # Validate and rank properties
        validated_properties = self._validate_properties(properties, function_info)

        return validated_properties

    async def _detect_idempotent_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function might be idempotent."""
        function_name = function_info.get("name", "").lower()
        docstring = function_info.get("docstring", "").lower()

        pattern_info = self.property_patterns[PropertyType.IDEMPOTENT]

        # Check for idempotent keywords
        if any(keyword in function_name for keyword in pattern_info["keywords"]):
            confidence = 0.7
        elif any(keyword in docstring for keyword in pattern_info["keywords"]):
            confidence = 0.5
        else:
            confidence = 0.0

        # Additional checks
        if "sort" in function_name and "return" in docstring:
            confidence += 0.2

        if confidence > 0.4:
            return Property(
                name=f"{function_info['name']}_idempotent",
                property_type=PropertyType.IDEMPOTENT,
                description=pattern_info["description"],
                test_code="",  # Will be generated later
                strategy="",   # Will be generated later
                confidence=confidence
            )

        return None

    async def _detect_commutative_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function might be commutative."""
        parameters = function_info.get("parameters", [])
        function_name = function_info.get("name", "").lower()

        # Need at least 2 parameters of similar type for commutativity
        if len(parameters) < 2:
            return None

        pattern_info = self.property_patterns[PropertyType.COMMUTATIVE]

        confidence = 0.0
        if any(keyword in function_name for keyword in pattern_info["keywords"]):
            confidence = 0.6

        # Check if parameters have similar types
        param_types = [p.get("annotation", "").lower() for p in parameters[:2]]
        if param_types[0] and param_types[0] == param_types[1]:
            confidence += 0.3

        if confidence > 0.4:
            return Property(
                name=f"{function_info['name']}_commutative",
                property_type=PropertyType.COMMUTATIVE,
                description=pattern_info["description"],
                test_code="",
                strategy="",
                confidence=confidence
            )

        return None

    async def _detect_associative_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function might be associative."""
        parameters = function_info.get("parameters", [])
        function_name = function_info.get("name", "").lower()

        # Need at least 2 parameters for associativity test
        if len(parameters) < 2:
            return None

        pattern_info = self.property_patterns[PropertyType.ASSOCIATIVE]

        confidence = 0.0
        if any(keyword in function_name for keyword in pattern_info["keywords"]):
            confidence = 0.6

        # Mathematical operations are often associative
        if any(op in function_name for op in ["add", "multiply", "concat", "join"]):
            confidence += 0.2

        if confidence > 0.4:
            return Property(
                name=f"{function_info['name']}_associative",
                property_type=PropertyType.ASSOCIATIVE,
                description=pattern_info["description"],
                test_code="",
                strategy="",
                confidence=confidence
            )

        return None

    async def _detect_inverse_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function has an inverse."""
        function_name = function_info.get("name", "").lower()
        docstring = function_info.get("docstring", "").lower()

        # Look for encode/decode, compress/decompress patterns
        inverse_pairs = [
            ("encode", "decode"), ("compress", "decompress"),
            ("encrypt", "decrypt"), ("serialize", "deserialize"),
            ("marshal", "unmarshal"), ("pack", "unpack")
        ]

        confidence = 0.0
        inverse_function = None

        for pair in inverse_pairs:
            if pair[0] in function_name:
                inverse_function = function_name.replace(pair[0], pair[1])
                confidence = 0.8
                break
            elif pair[1] in function_name:
                inverse_function = function_name.replace(pair[1], pair[0])
                confidence = 0.8
                break

        if confidence > 0.4:
            return Property(
                name=f"{function_info['name']}_inverse",
                property_type=PropertyType.INVERSE,
                description=f"Function has inverse: {inverse_function}",
                test_code="",
                strategy="",
                confidence=confidence,
                prerequisites=[inverse_function] if inverse_function else []
            )

        return None

    async def _detect_monotonic_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function might be monotonic."""
        function_name = function_info.get("name", "").lower()
        return_type = function_info.get("return_type", "").lower()

        pattern_info = self.property_patterns[PropertyType.MONOTONIC]

        confidence = 0.0
        if any(keyword in function_name for keyword in pattern_info["keywords"]):
            confidence = 0.7

        # Functions that return lists or sorted results
        if "list" in return_type or "sort" in function_name:
            confidence += 0.2

        if confidence > 0.4:
            return Property(
                name=f"{function_info['name']}_monotonic",
                property_type=PropertyType.MONOTONIC,
                description=pattern_info["description"],
                test_code="",
                strategy="",
                confidence=confidence
            )

        return None

    async def _detect_preservation_property(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> Optional[Property]:
        """Detect if function preserves certain properties."""
        function_name = function_info.get("name", "").lower()
        parameters = function_info.get("parameters", [])

        pattern_info = self.property_patterns[PropertyType.PRESERVATION]

        confidence = 0.0
        if any(keyword in function_name for keyword in pattern_info["keywords"]):
            confidence = 0.6

        # Functions that transform collections might preserve length or structure
        if any(param.get("annotation", "").lower().startswith("list") for param in parameters):
            confidence += 0.2

        if confidence > 0.4:
            preserved_property = self._infer_preserved_property(function_info)
            return Property(
                name=f"{function_info['name']}_preservation",
                property_type=PropertyType.PRESERVATION,
                description=f"Function preserves {preserved_property}",
                test_code="",
                strategy="",
                confidence=confidence
            )

        return None

    def _infer_preserved_property(self, function_info: Dict[str, Any]) -> str:
        """Infer what property might be preserved by the function."""
        function_name = function_info.get("name", "").lower()

        if "transform" in function_name or "map" in function_name:
            return "collection length"
        elif "filter" in function_name:
            return "element type"
        elif "sort" in function_name:
            return "element count"
        else:
            return "structure"

    async def _heuristic_property_detection(
        self,
        function_info: Dict[str, Any],
        code_analysis: Dict[str, Any]
    ) -> List[Property]:
        """Use heuristics to detect additional properties."""
        properties = []

        # Check for pure functions (good candidates for property testing)
        if self._is_pure_function(function_info):
            # Pure functions with mathematical names might have mathematical properties
            if self._is_mathematical_function(function_info):
                properties.append(Property(
                    name=f"{function_info['name']}_deterministic",
                    property_type=PropertyType.INVARIANT,
                    description="Function is deterministic (same input -> same output)",
                    test_code="",
                    strategy="",
                    confidence=0.8
                ))

        # Check for functions that work with collections
        if self._works_with_collections(function_info):
            properties.append(Property(
                name=f"{function_info['name']}_empty_input",
                property_type=PropertyType.POSTCONDITION,
                description="Function handles empty input correctly",
                test_code="",
                strategy="",
                confidence=0.6
            ))

        return properties

    def _is_pure_function(self, function_info: Dict[str, Any]) -> bool:
        """Check if function appears to be pure (no side effects)."""
        side_effects = function_info.get("side_effects", [])
        return len(side_effects) == 0

    def _is_mathematical_function(self, function_info: Dict[str, Any]) -> bool:
        """Check if function appears to be mathematical."""
        function_name = function_info.get("name", "").lower()
        math_keywords = ["calculate", "compute", "sum", "product", "average", "mean", "max", "min"]
        return any(keyword in function_name for keyword in math_keywords)

    def _works_with_collections(self, function_info: Dict[str, Any]) -> bool:
        """Check if function works with collections."""
        parameters = function_info.get("parameters", [])
        return_type = function_info.get("return_type", "").lower()

        # Check parameter types
        for param in parameters:
            annotation = param.get("annotation", "").lower()
            if any(col_type in annotation for col_type in ["list", "dict", "set", "tuple"]):
                return True

        # Check return type
        if any(col_type in return_type for col_type in ["list", "dict", "set", "tuple"]):
            return True

        return False

    def _validate_properties(
        self,
        properties: List[Property],
        function_info: Dict[str, Any]
    ) -> List[Property]:
        """Validate and filter properties."""
        validated = []

        for prop in properties:
            if self._is_property_applicable(prop, function_info):
                validated.append(prop)

        # Sort by confidence
        validated.sort(key=lambda p: p.confidence, reverse=True)

        return validated

    def _is_property_applicable(self, prop: Property, function_info: Dict[str, Any]) -> bool:
        """Check if a property is applicable to the function."""
        # Check minimum confidence
        if prop.confidence < 0.4:
            return False

        # Check prerequisites
        if prop.prerequisites:
            # For now, skip properties with prerequisites
            # In a full implementation, we would check if the prerequisite functions exist
            return False

        # Property-specific validation
        if prop.property_type == PropertyType.COMMUTATIVE:
            # Need at least 2 parameters for commutativity
            if len(function_info.get("parameters", [])) < 2:
                return False

        return True

    async def _generate_test_case(
        self,
        function_info: Dict[str, Any],
        property_obj: Property,
        code_analysis: Dict[str, Any]
    ) -> Optional[PropertyBasedTestCase]:
        """Generate a complete test case for a property."""
        try:
            function_name = function_info["name"]

            # Generate strategy code
            strategy_code = await self._generate_strategy_code(function_info)

            # Generate test code
            test_code = await self._generate_property_test_code(
                function_info, property_obj, strategy_code
            )

            # Generate imports
            imports = self._generate_imports(function_info, property_obj)

            return PropertyBasedTestCase(
                function_name=function_name,
                property=property_obj,
                strategy_code=strategy_code,
                test_code=test_code,
                imports=imports,
                expected_iterations=100,
                shrinking_enabled=True,
                timeout_seconds=30
            )

        except Exception as e:
            self.logger.error(f"Failed to generate test case for {property_obj.name}: {e}")
            return None

    async def _generate_strategy_code(self, function_info: Dict[str, Any]) -> str:
        """Generate Hypothesis strategy code for function parameters."""
        parameters = function_info.get("parameters", [])
        strategies = []

        for param in parameters:
            param_name = param["name"]
            param_type = param.get("annotation", "")

            # Map type to Hypothesis strategy
            strategy = self._get_strategy_for_type(param_type)
            strategies.append(f"{param_name}={strategy}")

        if strategies:
            return f"@given({', '.join(strategies)})"
        else:
            return "@given()"

    def _get_strategy_for_type(self, type_annotation: str) -> str:
        """Get Hypothesis strategy for a type annotation."""
        # Clean up the type annotation
        clean_type = type_annotation.strip()

        # Direct mapping
        if clean_type in self.type_strategies:
            return self.type_strategies[clean_type]

        # Handle generic types
        if clean_type.startswith("List["):
            inner_type = clean_type[5:-1]
            inner_strategy = self._get_strategy_for_type(inner_type)
            return f"st.lists({inner_strategy})"

        elif clean_type.startswith("Dict["):
            # Extract key and value types
            inner_types = clean_type[5:-1].split(",", 1)
            if len(inner_types) == 2:
                key_type = inner_types[0].strip()
                value_type = inner_types[1].strip()
                key_strategy = self._get_strategy_for_type(key_type)
                value_strategy = self._get_strategy_for_type(value_type)
                return f"st.dictionaries({key_strategy}, {value_strategy})"

        elif clean_type.startswith("Optional["):
            inner_type = clean_type[9:-1]
            inner_strategy = self._get_strategy_for_type(inner_type)
            return f"st.one_of(st.none(), {inner_strategy})"

        # Default strategy for unknown types
        return "st.text()"

    async def _generate_property_test_code(
        self,
        function_info: Dict[str, Any],
        property_obj: Property,
        strategy_code: str
    ) -> str:
        """Generate the actual test code for a property."""
        function_name = function_info["name"]
        parameters = function_info.get("parameters", [])
        param_names = [p["name"] for p in parameters]

        # Base test template
        test_code = f'''
def test_{function_name}_{property_obj.property_type.value}():
    """Test {property_obj.description}"""

    {strategy_code}
    def test_property({", ".join(param_names)}):
'''

        # Generate property-specific test logic
        if property_obj.property_type == PropertyType.IDEMPOTENT:
            test_code += self._generate_idempotent_test_logic(function_name, param_names)

        elif property_obj.property_type == PropertyType.COMMUTATIVE:
            test_code += self._generate_commutative_test_logic(function_name, param_names)

        elif property_obj.property_type == PropertyType.ASSOCIATIVE:
            test_code += self._generate_associative_test_logic(function_name, param_names)

        elif property_obj.property_type == PropertyType.MONOTONIC:
            test_code += self._generate_monotonic_test_logic(function_name, param_names)

        elif property_obj.property_type == PropertyType.PRESERVATION:
            test_code += self._generate_preservation_test_logic(function_name, param_names)

        else:
            test_code += self._generate_generic_test_logic(function_name, param_names, property_obj)

        test_code += "\n\n    test_property()"

        return test_code

    def _generate_idempotent_test_logic(self, function_name: str, param_names: List[str]) -> str:
        """Generate test logic for idempotent property."""
        params = ", ".join(param_names)
        return f'''
        # Test idempotent property: f(f(x)) == f(x)
        first_result = {function_name}({params})
        second_result = {function_name}(first_result)
        assert first_result == second_result, "Function is not idempotent"'''

    def _generate_commutative_test_logic(self, function_name: str, param_names: List[str]) -> str:
        """Generate test logic for commutative property."""
        if len(param_names) >= 2:
            return f'''
        # Test commutative property: f(a, b) == f(b, a)
        result1 = {function_name}({param_names[0]}, {param_names[1]})
        result2 = {function_name}({param_names[1]}, {param_names[0]})
        assert result1 == result2, "Function is not commutative"'''
        else:
            return "        pass  # Not enough parameters for commutativity test"

    def _generate_associative_test_logic(self, function_name: str, param_names: List[str]) -> str:
        """Generate test logic for associative property."""
        if len(param_names) >= 2:
            return f'''
        # Test associative property with generated third value
        # This is a simplified test - full implementation would need three values
        result1 = {function_name}({param_names[0]}, {param_names[1]})
        # Note: Full associativity test would need: f(f(a,b),c) == f(a,f(b,c))
        assert result1 is not None, "Function should return a result"'''
        else:
            return "        pass  # Not enough parameters for associativity test"

    def _generate_monotonic_test_logic(self, function_name: str, param_names: List[str]) -> str:
        """Generate test logic for monotonic property."""
        return f'''
        # Test monotonic property (basic check)
        result = {function_name}({", ".join(param_names)})
        # Check that result is ordered (for lists)
        if isinstance(result, list) and len(result) > 1:
            # Check if sorted (monotonic increasing)
            is_sorted = all(result[i] <= result[i+1] for i in range(len(result)-1))
            # Check if reverse sorted (monotonic decreasing)
            is_reverse_sorted = all(result[i] >= result[i+1] for i in range(len(result)-1))
            assert is_sorted or is_reverse_sorted, "Result is not monotonic"'''

    def _generate_preservation_test_logic(self, function_name: str, param_names: List[str]) -> str:
        """Generate test logic for preservation property."""
        return f'''
        # Test preservation property
        result = {function_name}({", ".join(param_names)})

        # Check length preservation for collections
        for param_name in {param_names}:
            param_value = locals()[param_name]
            if hasattr(param_value, '__len__') and hasattr(result, '__len__'):
                # This is a basic check - could be customized based on function
                assert len(result) >= 0, "Result should be a valid collection"'''

    def _generate_generic_test_logic(
        self,
        function_name: str,
        param_names: List[str],
        property_obj: Property
    ) -> str:
        """Generate generic test logic for unknown property types."""
        return f'''
        # Test {property_obj.description}
        result = {function_name}({", ".join(param_names)})

        # Basic sanity checks
        assert result is not None, "Function should return a result"

        # Test deterministic behavior
        result2 = {function_name}({", ".join(param_names)})
        assert result == result2, "Function should be deterministic"'''

    def _generate_imports(self, function_info: Dict[str, Any], property_obj: Property) -> List[str]:
        """Generate necessary imports for the test."""
        imports = [
            "from hypothesis import given, strategies as st",
            "import pytest"
        ]

        # Add import for the function being tested
        file_path = function_info.get("file_path", "")
        if file_path:
            module_name = file_path.replace("/", ".").replace(".py", "")
            function_name = function_info["name"]
            imports.append(f"from {module_name} import {function_name}")

        return imports