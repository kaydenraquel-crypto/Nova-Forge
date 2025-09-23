"""
Test suite for Nova Forge Review Engine
"""

import pytest
import asyncio
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from code_review.review_engine import ReviewEngine, ReviewFinding, ReviewSeverity, ReviewCategory


class TestReviewEngine:
    """Test cases for ReviewEngine class."""

    @pytest.fixture
    def review_engine(self):
        """Create a review engine instance for testing."""
        return ReviewEngine()

    @pytest.fixture
    def sample_python_file(self):
        """Create a temporary Python file for testing."""
        content = '''
"""Sample Python file for testing."""

import os
import sys

def test_function(param1, param2):
    """Test function with proper docstring."""
    if param1 > param2:
        return param1 + param2
    else:
        return param1 - param2

class TestClass:
    """Test class with proper docstring."""

    def __init__(self):
        self.value = 0

    def method_without_docstring(self):
        return self.value * 2

def function_without_docstring():
    # This should trigger a documentation finding
    pass

def complex_function(a, b, c, d, e, f, g, h):
    """Function with too many parameters."""
    if a > b:
        if c > d:
            if e > f:
                if g > h:
                    return a + b + c + d + e + f + g + h
    return 0

# Security issue - hardcoded password
PASSWORD = "hardcoded_secret_123"

# Potential SQL injection
def unsafe_query(user_input):
    query = f"SELECT * FROM users WHERE name = '{user_input}'"
    return query
'''

        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(content)
            return f.name

    @pytest.mark.asyncio
    async def test_review_single_file(self, review_engine, sample_python_file):
        """Test reviewing a single Python file."""
        try:
            report = review_engine.review_file(sample_python_file)

            assert report is not None
            assert report.file_path == sample_python_file
            assert len(report.issues) > 0
            assert report.overall_score >= 0.0
            assert report.overall_score <= 100.0

            # Check that we found expected issues
            issue_types = [issue.rule_id for issue in report.issues]
            assert any('MISSING_DOCSTRING' in rule_id for rule_id in issue_types)
            assert any('PARAM_COUNT' in rule_id for rule_id in issue_types)

        finally:
            # Clean up
            os.unlink(sample_python_file)

    @pytest.mark.asyncio
    async def test_review_changes_with_files(self, review_engine, sample_python_file):
        """Test review_changes method with specific files."""
        try:
            workspace_path = Path(sample_python_file).parent
            changed_files = [sample_python_file]

            report = await review_engine.review_changes(
                str(workspace_path),
                changed_files=changed_files
            )

            assert report is not None
            assert len(report.files_analyzed) == 1
            assert sample_python_file in report.files_analyzed
            assert len(report.findings) > 0

        finally:
            os.unlink(sample_python_file)

    @pytest.mark.asyncio
    async def test_review_directory(self, review_engine):
        """Test reviewing a directory of files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create multiple Python files
            file1_content = '''
def simple_function():
    """Simple function."""
    return "hello"
'''
            file2_content = '''
def another_function():
    pass  # Missing docstring
'''

            file1_path = Path(temp_dir) / "file1.py"
            file2_path = Path(temp_dir) / "file2.py"

            with open(file1_path, 'w') as f:
                f.write(file1_content)

            with open(file2_path, 'w') as f:
                f.write(file2_content)

            results = review_engine.review_directory(temp_dir)

            assert len(results) == 2
            assert str(file1_path) in results
            assert str(file2_path) in results

            # file2 should have more issues (missing docstring)
            file2_issues = len(results[str(file2_path)].issues)
            assert file2_issues > 0

    def test_syntax_error_handling(self, review_engine):
        """Test handling of files with syntax errors."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("def invalid_syntax(\n  # Missing closing parenthesis")
            syntax_error_file = f.name

        try:
            report = review_engine.review_file(syntax_error_file)

            assert report is not None
            assert len(report.issues) >= 1
            assert any('SYNTAX_ERROR' in issue.rule_id for issue in report.issues)
            assert report.overall_score == 0.0

        finally:
            os.unlink(syntax_error_file)

    def test_security_pattern_detection(self, review_engine):
        """Test detection of security patterns."""
        security_content = '''
# Various security issues - fixed
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")
api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")

def unsafe_eval(user_input):
    return eval(user_input)

def sql_injection(name):
    query = "SELECT * FROM users WHERE name = '%s'" % name
    return query

import subprocess
def command_injection(cmd):
    subprocess.run(f"ls {cmd}", shell=True)
'''

        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(security_content)
            security_file = f.name

        try:
            report = review_engine.review_file(security_file)

            security_issues = [
                issue for issue in report.issues
                if issue.category == 'security'
            ]

            assert len(security_issues) > 0
            assert report.security_score < 100.0

        finally:
            os.unlink(security_file)

    def test_complexity_analysis(self, review_engine):
        """Test complexity analysis features."""
        complex_content = '''
def highly_complex_function(a, b, c, d, e, f, g, h, i, j):
    """Function with high complexity."""
    if a > 0:
        if b > 0:
            if c > 0:
                if d > 0:
                    if e > 0:
                        if f > 0:
                            if g > 0:
                                if h > 0:
                                    if i > 0:
                                        if j > 0:
                                            return a + b + c + d + e + f + g + h + i + j
                                        else:
                                            return 0
                                    else:
                                        return 1
                                else:
                                    return 2
                            else:
                                return 3
                        else:
                            return 4
                    else:
                        return 5
                else:
                    return 6
            else:
                return 7
        else:
            return 8
    else:
        return 9

class LargeClass:
    """Class with many methods."""

    def method1(self): pass
    def method2(self): pass
    def method3(self): pass
    def method4(self): pass
    def method5(self): pass
    def method6(self): pass
    def method7(self): pass
    def method8(self): pass
    def method9(self): pass
    def method10(self): pass
    def method11(self): pass
    def method12(self): pass
    def method13(self): pass
    def method14(self): pass
    def method15(self): pass
    def method16(self): pass
    def method17(self): pass
    def method18(self): pass
    def method19(self): pass
    def method20(self): pass
    def method21(self): pass
'''

        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(complex_content)
            complex_file = f.name

        try:
            report = review_engine.review_file(complex_file)

            complexity_issues = [
                issue for issue in report.issues
                if issue.category == 'complexity'
            ]

            assert len(complexity_issues) > 0
            assert report.complexity_score < 100.0

            # Should detect parameter count and class size issues
            param_issues = [issue for issue in report.issues if 'PARAM_COUNT' in issue.rule_id]
            class_issues = [issue for issue in report.issues if 'CLASS_SIZE' in issue.rule_id]

            assert len(param_issues) > 0
            assert len(class_issues) > 0

        finally:
            os.unlink(complex_file)

    def test_export_results(self, review_engine, sample_python_file):
        """Test exporting review results."""
        try:
            report = review_engine.review_file(sample_python_file)
            review_engine.results[sample_python_file] = report

            # Test JSON export
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                json_file = f.name

            try:
                review_engine.export_results(json_file, 'json')
                assert os.path.exists(json_file)
                assert os.path.getsize(json_file) > 0
            finally:
                os.unlink(json_file)

            # Test CSV export
            with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
                csv_file = f.name

            try:
                review_engine.export_results(csv_file, 'csv')
                assert os.path.exists(csv_file)
                assert os.path.getsize(csv_file) > 0
            finally:
                os.unlink(csv_file)

        finally:
            os.unlink(sample_python_file)

    def test_get_summary_report(self, review_engine, sample_python_file):
        """Test generating summary reports."""
        try:
            report = review_engine.review_file(sample_python_file)
            review_engine.results[sample_python_file] = report

            summary = review_engine.get_summary_report()

            assert summary is not None
            assert 'files_reviewed' in summary
            assert 'total_issues' in summary
            assert 'severity_breakdown' in summary
            assert 'category_breakdown' in summary
            assert 'average_scores' in summary
            assert 'files_by_score' in summary

            assert summary['files_reviewed'] == 1
            assert summary['total_issues'] > 0

        finally:
            os.unlink(sample_python_file)

    def test_custom_config(self):
        """Test review engine with custom configuration."""
        custom_config = {
            'max_function_length': 20,
            'max_class_methods': 10,
            'max_parameters': 3,
            'max_nesting_depth': 2,
            'severity_weights': {
                'error': 5.0,
                'warning': 3.0,
                'info': 1.0
            }
        }

        engine = ReviewEngine(custom_config)

        assert engine.config['max_function_length'] == 20
        assert engine.config['max_class_methods'] == 10
        assert engine.config['severity_weights']['error'] == 5.0

    def test_should_skip_file(self, review_engine):
        """Test file skipping logic."""
        test_cases = [
            ('/path/to/__pycache__/file.py', True),
            ('/path/to/.git/file.py', True),
            ('/path/to/venv/file.py', True),
            ('/path/to/.venv/file.py', True),
            ('/path/to/normal/file.py', False),
            ('/path/to/src/main.py', False)
        ]

        for file_path, should_skip in test_cases:
            result = review_engine._should_skip_file(file_path)
            assert result == should_skip, f"File {file_path} skip result should be {should_skip}"

    def test_score_calculation(self, review_engine):
        """Test quality score calculation."""
        # Create mock issues with different severities
        from code_review.review_engine import CodeIssue

        issues = [
            CodeIssue('test.py', 1, 1, 'error', 'security', 'Critical security issue', 'SEC_001'),
            CodeIssue('test.py', 2, 1, 'warning', 'style', 'Style issue', 'STYLE_001'),
            CodeIssue('test.py', 3, 1, 'info', 'documentation', 'Missing docstring', 'DOC_001')
        ]

        metrics = {'complexity': 5, 'max_nesting': 3}
        scores = review_engine._calculate_scores(issues, metrics)

        assert 'complexity' in scores
        assert 'maintainability' in scores
        assert 'security' in scores
        assert 'overall' in scores

        assert all(0 <= score <= 100 for score in scores.values())


if __name__ == '__main__':
    pytest.main([__file__, '-v'])