"""
ML Test Generation Demo

Demonstrates the usage of Nova Forge's ML-powered test generation system.
"""

import asyncio
import logging
from pathlib import Path

from test_generation_engine import TestGenerationEngine, GenerationRequest, TestType, TestPriority
from integration.qa_integration import QAIntegration


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def demo_basic_test_generation():
    """Demonstrate basic test generation for a single file."""
    logger.info("=== Demo: Basic Test Generation ===")

    # Initialize test generation engine
    config = {
        "generation": {
            "max_functions_per_batch": 10,
            "default_coverage_target": 0.85,
            "confidence_threshold": 0.6
        }
    }

    engine = TestGenerationEngine(config)

    # Create a generation request
    request = GenerationRequest(
        target_path="sample_code.py",  # Would be a real file path
        test_types=[TestType.UNIT, TestType.PROPERTY_BASED],
        coverage_target=0.90,
        max_tests_per_function=3,
        include_edge_cases=True,
        include_performance_tests=False
    )

    try:
        # Generate tests (this would work with a real file)
        logger.info("Generating tests...")
        # test_suite = await engine.generate_tests(request)

        # For demo purposes, show what would be generated
        logger.info("Test generation would produce:")
        logger.info(f"- Target file: {request.target_path}")
        logger.info(f"- Test types: {[t.value for t in request.test_types]}")
        logger.info(f"- Coverage target: {request.coverage_target:.0%}")
        logger.info(f"- Max tests per function: {request.max_tests_per_function}")

        # Sample output structure
        sample_results = {
            "generated_tests": 15,
            "estimated_coverage": 0.87,
            "quality_score": 0.83,
            "test_types_generated": ["unit_test", "property_based_test", "edge_case_test"]
        }

        logger.info("Sample results:")
        for key, value in sample_results.items():
            logger.info(f"  {key}: {value}")

    except Exception as e:
        logger.error(f"Test generation failed: {e}")


async def demo_project_wide_generation():
    """Demonstrate project-wide test generation."""
    logger.info("\n=== Demo: Project-wide Test Generation ===")

    # Initialize QA integration
    config = {
        "test_generation": {
            "enabled": True,
            "default_coverage_target": 0.85,
            "max_tests_per_function": 3,
            "output_directory": "tests/generated"
        },
        "qa_framework": {
            "test_runner": "pytest",
            "existing_tests_dir": "tests",
            "reports_dir": "reports/test_generation"
        }
    }

    qa_integration = QAIntegration(config)

    try:
        # For demo, simulate project analysis
        logger.info("Analyzing project structure...")

        project_stats = {
            "total_python_files": 45,
            "files_needing_tests": 23,
            "existing_test_coverage": 0.62,
            "target_coverage": 0.85
        }

        logger.info("Project analysis:")
        for key, value in project_stats.items():
            logger.info(f"  {key}: {value}")

        # Simulate test generation results
        generation_results = {
            "status": "success",
            "files_processed": 23,
            "total_test_cases_generated": 187,
            "average_quality_score": 0.81,
            "estimated_coverage_improvement": 0.23,
            "validation": {
                "syntax_valid": 22,
                "syntax_errors": 1,
                "execution_valid": 21,
                "execution_errors": 2
            }
        }

        logger.info("Generation results:")
        for key, value in generation_results.items():
            if isinstance(value, dict):
                logger.info(f"  {key}:")
                for subkey, subvalue in value.items():
                    logger.info(f"    {subkey}: {subvalue}")
            else:
                logger.info(f"  {key}: {value}")

    except Exception as e:
        logger.error(f"Project-wide generation failed: {e}")


async def demo_pattern_recognition():
    """Demonstrate ML pattern recognition capabilities."""
    logger.info("\n=== Demo: ML Pattern Recognition ===")

    from analyzers.code_analyzer import CodeAnalyzer
    from models.test_pattern_recognizer import TestPatternRecognizer

    # Initialize components
    analyzer = CodeAnalyzer()
    pattern_recognizer = TestPatternRecognizer()

    # Sample function information (would come from real code analysis)
    sample_function = {
        "name": "calculate_fibonacci",
        "parameters": [{"name": "n", "annotation": "int"}],
        "return_type": "int",
        "complexity": 5,
        "docstring": "Calculate the nth Fibonacci number using recursion",
        "is_public": True,
        "has_loops": False,
        "has_recursion": True,
        "dependencies": [],
        "decorators": []
    }

    logger.info("Analyzing function:")
    logger.info(f"  Function: {sample_function['name']}")
    logger.info(f"  Complexity: {sample_function['complexity']}")
    logger.info(f"  Description: {sample_function['docstring']}")

    # Simulate pattern recognition
    detected_patterns = [
        {
            "pattern_name": "mathematical_function",
            "confidence": 0.85,
            "suggested_test_types": ["unit_test", "property_based_test"],
            "evidence": ["Mathematical function name", "Recursive implementation", "Integer parameters"]
        },
        {
            "pattern_name": "recursive_candidate",
            "confidence": 0.92,
            "suggested_test_types": ["boundary_test", "performance_test"],
            "evidence": ["Recursive calls detected", "Potential stack overflow risk"]
        }
    ]

    logger.info("Detected patterns:")
    for pattern in detected_patterns:
        logger.info(f"  Pattern: {pattern['pattern_name']}")
        logger.info(f"    Confidence: {pattern['confidence']:.2%}")
        logger.info(f"    Suggested tests: {pattern['suggested_test_types']}")
        logger.info(f"    Evidence: {pattern['evidence']}")


async def demo_property_based_testing():
    """Demonstrate property-based test generation."""
    logger.info("\n=== Demo: Property-based Test Generation ===")

    from generators.property_based_generator import PropertyBasedGenerator

    generator = PropertyBasedGenerator()

    # Sample function for property-based testing
    sample_function = {
        "name": "sort_list",
        "parameters": [{"name": "items", "annotation": "List[int]"}],
        "return_type": "List[int]",
        "docstring": "Sort a list of integers in ascending order",
        "complexity": 3
    }

    logger.info("Generating property-based tests for:")
    logger.info(f"  Function: {sample_function['name']}")
    logger.info(f"  Input: {sample_function['parameters'][0]['annotation']}")
    logger.info(f"  Output: {sample_function['return_type']}")

    # Sample generated property tests
    property_tests = [
        {
            "property": "idempotent",
            "description": "Sorting twice gives same result as sorting once",
            "test_code": """
@given(st.lists(st.integers()))
def test_sort_list_idempotent(items):
    result1 = sort_list(items)
    result2 = sort_list(result1)
    assert result1 == result2
"""
        },
        {
            "property": "length_preservation",
            "description": "Sorting preserves list length",
            "test_code": """
@given(st.lists(st.integers()))
def test_sort_list_length_preservation(items):
    result = sort_list(items)
    assert len(result) == len(items)
"""
        },
        {
            "property": "monotonic",
            "description": "Result is monotonically increasing",
            "test_code": """
@given(st.lists(st.integers()))
def test_sort_list_monotonic(items):
    result = sort_list(items)
    if len(result) > 1:
        assert all(result[i] <= result[i+1] for i in range(len(result)-1))
"""
        }
    ]

    logger.info("Generated property-based tests:")
    for test in property_tests:
        logger.info(f"  Property: {test['property']}")
        logger.info(f"    Description: {test['description']}")
        logger.info(f"    Test code preview: {test['test_code'][:100]}...")


async def demo_feature_engineering():
    """Demonstrate feature engineering for ML models."""
    logger.info("\n=== Demo: Feature Engineering ===")

    from feature_engineering.code_features import CodeFeatureExtractor

    extractor = CodeFeatureExtractor()

    # Sample code analysis results
    sample_analysis = {
        "code_structure": {
            "functions": [
                {"name": "process_data", "complexity": 8, "is_public": True},
                {"name": "_helper_function", "complexity": 3, "is_public": False}
            ],
            "classes": [
                {"name": "DataProcessor", "methods": ["process", "validate"]}
            ],
            "imports": ["pandas", "numpy", "typing"]
        },
        "complexity_metrics": {
            "total_complexity": 15,
            "max_nesting_depth": 4,
            "function_count": 2
        }
    }

    logger.info("Sample code analysis:")
    logger.info(f"  Functions: {len(sample_analysis['code_structure']['functions'])}")
    logger.info(f"  Classes: {len(sample_analysis['code_structure']['classes'])}")
    logger.info(f"  Imports: {len(sample_analysis['code_structure']['imports'])}")
    logger.info(f"  Total complexity: {sample_analysis['complexity_metrics']['total_complexity']}")

    # Sample extracted features
    sample_features = {
        "structural_features": {
            "function_count": 2,
            "class_count": 1,
            "complexity_score": 0.65,
            "testability_score": 0.72
        },
        "linguistic_features": {
            "avg_name_length": 12.5,
            "documentation_ratio": 0.8,
            "descriptive_names_ratio": 0.9
        },
        "ml_features": {
            "feature_vector_size": 45,
            "top_importance_features": [
                "function_count", "complexity_score", "documentation_ratio"
            ]
        }
    }

    logger.info("Extracted features:")
    for category, features in sample_features.items():
        logger.info(f"  {category}:")
        for feature, value in features.items():
            logger.info(f"    {feature}: {value}")


async def main():
    """Run all demo functions."""
    logger.info("🤖 Nova Forge ML Test Generation Demo")
    logger.info("=" * 50)

    demos = [
        demo_basic_test_generation,
        demo_project_wide_generation,
        demo_pattern_recognition,
        demo_property_based_testing,
        demo_feature_engineering
    ]

    for demo in demos:
        try:
            await demo()
        except Exception as e:
            logger.error(f"Demo {demo.__name__} failed: {e}")

    logger.info("\n" + "=" * 50)
    logger.info("🎉 Demo completed!")
    logger.info("\nTo use the ML test generation system:")
    logger.info("1. Install requirements: pip install -r ml/requirements.txt")
    logger.info("2. Import the test generation engine")
    logger.info("3. Create a GenerationRequest with your target files")
    logger.info("4. Run the generation and integrate with your QA framework")


if __name__ == "__main__":
    asyncio.run(main())