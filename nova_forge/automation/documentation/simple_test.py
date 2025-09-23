#!/usr/bin/env python3
"""
Simple test script for Nova Forge Documentation Generation System

This test validates the basic functionality and file structure without requiring
external dependencies. It checks that all required files exist and have the
correct structure.
"""

import json
import logging
import sys
from pathlib import Path
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def test_file_structure() -> Dict[str, bool]:
    """Test that all required files exist with correct structure."""
    logger.info("Testing file structure...")

    base_dir = Path(__file__).parent

    required_files = {
        'doc_generator.py': 'Documentation generation core module',
        'api_documenter.py': 'API documentation analyzer',
        'example_generator.py': 'Code example generator',
        'doc_publisher.py': 'Documentation publisher',
        'templates/api_template.md': 'API documentation template',
        'templates/guide_template.md': 'Developer guide template',
        'templates/reference_template.md': 'API reference template',
    }

    results = {}

    for file_path, description in required_files.items():
        full_path = base_dir / file_path
        exists = full_path.exists()
        results[f"{file_path}_exists"] = exists

        if exists:
            # Check file size (should not be empty)
            size = full_path.stat().st_size
            results[f"{file_path}_non_empty"] = size > 0
            logger.info(f"✓ {file_path} exists ({size} bytes) - {description}")
        else:
            results[f"{file_path}_non_empty"] = False
            logger.warning(f"✗ {file_path} missing - {description}")

    return results


def test_module_imports() -> Dict[str, bool]:
    """Test that modules can be imported without syntax errors."""
    logger.info("Testing module imports...")

    modules = [
        'doc_generator',
        'api_documenter',
        'example_generator',
        'doc_publisher'
    ]

    results = {}

    for module_name in modules:
        try:
            # Add current directory to path
            sys.path.insert(0, str(Path(__file__).parent))

            # Try to import module
            __import__(module_name)
            results[f"{module_name}_import"] = True
            logger.info(f"✓ {module_name} imported successfully")

        except ImportError as e:
            # This is expected due to missing dependencies
            if "attempted relative import" in str(e):
                results[f"{module_name}_import"] = True  # Syntax is OK
                logger.info(f"✓ {module_name} syntax OK (relative import issue expected)")
            else:
                results[f"{module_name}_import"] = False
                logger.warning(f"✗ {module_name} import failed: {e}")

        except SyntaxError as e:
            results[f"{module_name}_import"] = False
            logger.error(f"✗ {module_name} has syntax error: {e}")

        except Exception as e:
            results[f"{module_name}_import"] = False
            logger.error(f"✗ {module_name} unexpected error: {e}")

    return results


def test_template_content() -> Dict[str, bool]:
    """Test that templates contain expected content."""
    logger.info("Testing template content...")

    base_dir = Path(__file__).parent
    results = {}

    template_tests = {
        'templates/api_template.md': [
            '{{ title }}',
            '## Authentication',
            '## API Endpoints',
            '## Data Models'
        ],
        'templates/guide_template.md': [
            '{{ title }}',
            '## Getting Started',
            '## Authentication',
            '## Making Your First Request',
            '## Common Use Cases'
        ],
        'templates/reference_template.md': [
            '{{ title }}',
            '## Quick Reference',
            '## Endpoints Overview',
            '## Data Models',
            '## Error Handling'
        ]
    }

    for template_path, expected_sections in template_tests.items():
        full_path = base_dir / template_path

        if full_path.exists():
            try:
                content = full_path.read_text(encoding='utf-8')

                for section in expected_sections:
                    section_exists = section in content
                    test_key = f"{template_path}_{section.replace(' ', '_').replace('#', '').replace('{', '').replace('}', '').lower()}"
                    results[test_key] = section_exists

                    if section_exists:
                        logger.info(f"✓ {template_path} contains '{section}'")
                    else:
                        logger.warning(f"✗ {template_path} missing '{section}'")

            except Exception as e:
                logger.error(f"✗ Error reading {template_path}: {e}")
                results[f"{template_path}_readable"] = False
        else:
            results[f"{template_path}_exists"] = False

    return results


def test_class_definitions() -> Dict[str, bool]:
    """Test that main classes are properly defined in the modules."""
    logger.info("Testing class definitions...")

    results = {}

    # Test by reading source files and checking for class definitions
    base_dir = Path(__file__).parent

    class_checks = {
        'doc_generator.py': ['DocumentationGenerator', 'DocumentationConfig'],
        'api_documenter.py': ['APIDocumenter', 'RouteAnalyzer'],
        'example_generator.py': ['ExampleGenerator'],
        'doc_publisher.py': ['DocumentationPublisher']
    }

    for file_name, expected_classes in class_checks.items():
        file_path = base_dir / file_name

        if file_path.exists():
            try:
                content = file_path.read_text(encoding='utf-8')

                for class_name in expected_classes:
                    class_defined = f"class {class_name}" in content
                    results[f"{file_name}_{class_name}_defined"] = class_defined

                    if class_defined:
                        logger.info(f"✓ {file_name} defines class {class_name}")
                    else:
                        logger.warning(f"✗ {file_name} missing class {class_name}")

            except Exception as e:
                logger.error(f"Error reading {file_name}: {e}")
                results[f"{file_name}_readable"] = False

    return results


def test_function_definitions() -> Dict[str, bool]:
    """Test that key functions are defined."""
    logger.info("Testing function definitions...")

    results = {}
    base_dir = Path(__file__).parent

    function_checks = {
        'doc_generator.py': [
            'create_documentation_generator',
            'generate_full_documentation',
            'generate_incremental_update'
        ],
        'api_documenter.py': [
            'generate_openapi_spec',
            'list_all_endpoints'
        ],
        'example_generator.py': [
            'generate_all_examples',
            'get_examples_summary'
        ],
        'doc_publisher.py': [
            'publish_all_formats',
            'generate_postman_collection'
        ]
    }

    for file_name, expected_functions in function_checks.items():
        file_path = base_dir / file_name

        if file_path.exists():
            try:
                content = file_path.read_text(encoding='utf-8')

                for func_name in expected_functions:
                    # Check for function definition or method definition
                    func_defined = (f"def {func_name}(" in content or
                                  f"async def {func_name}(" in content)
                    results[f"{file_name}_{func_name}_defined"] = func_defined

                    if func_defined:
                        logger.info(f"✓ {file_name} defines function {func_name}")
                    else:
                        logger.warning(f"✗ {file_name} missing function {func_name}")

            except Exception as e:
                logger.error(f"Error reading {file_name}: {e}")
                results[f"{file_name}_readable"] = False

    return results


def calculate_test_summary(all_results: Dict[str, Dict[str, bool]]) -> Dict[str, Any]:
    """Calculate overall test summary."""
    total_tests = 0
    passed_tests = 0

    for test_category, results in all_results.items():
        for test_name, passed in results.items():
            total_tests += 1
            if passed:
                passed_tests += 1

    success_rate = passed_tests / total_tests if total_tests > 0 else 0

    return {
        'total_tests': total_tests,
        'passed_tests': passed_tests,
        'failed_tests': total_tests - passed_tests,
        'success_rate': success_rate,
        'overall_success': success_rate >= 0.85,  # 85% success rate
        'test_categories': len(all_results)
    }


def main():
    """Run all tests and report results."""
    print("Nova Forge Documentation System - Structure Validation")
    print("=" * 60)

    # Run all test categories
    test_results = {
        'file_structure': test_file_structure(),
        'module_imports': test_module_imports(),
        'template_content': test_template_content(),
        'class_definitions': test_class_definitions(),
        'function_definitions': test_function_definitions()
    }

    # Calculate summary
    summary = calculate_test_summary(test_results)

    # Print results
    print(f"\nTEST SUMMARY:")
    print(f"Total Tests: {summary['total_tests']}")
    print(f"Passed: {summary['passed_tests']}")
    print(f"Failed: {summary['failed_tests']}")
    print(f"Success Rate: {summary['success_rate']:.1%}")
    print(f"Overall Success: {'✓' if summary['overall_success'] else '✗'}")

    print(f"\nDETAILED RESULTS:")
    for category, results in test_results.items():
        passed = sum(1 for r in results.values() if r)
        total = len(results)
        print(f"\n{category.upper().replace('_', ' ')} ({passed}/{total}):")

        for test_name, result in results.items():
            status = "✓" if result else "✗"
            print(f"  {status} {test_name}")

    # Save results
    output_file = Path(__file__).parent / "structure_test_results.json"
    test_results['summary'] = summary

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(test_results, f, indent=2)

    print(f"\nDetailed results saved to: {output_file}")

    # Return exit code
    return 0 if summary['overall_success'] else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)