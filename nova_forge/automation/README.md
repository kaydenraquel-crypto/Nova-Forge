# Nova Forge Automated Code Review System

A comprehensive automated code review system that provides quality assurance through static analysis, pattern detection, and configurable quality gates. This system integrates seamlessly with git workflows and CI/CD pipelines to ensure code quality standards are maintained.

## 🚀 Features

### Core Components

- **Review Engine**: AST-based Python code analysis with comprehensive metrics
- **Quality Analyzer**: Integration with multiple static analysis tools (bandit, flake8, mypy, pylint, safety)
- **Pattern Detector**: Advanced pattern detection for anti-patterns, security issues, and code smells
- **Quality Gates**: Configurable thresholds and policies for automated quality enforcement
- **Threshold Manager**: Adaptive threshold adjustment based on project history and performance
- **Review Reporter**: Multi-format report generation (JSON, HTML, Markdown, CSV)

### Integration Features

- **Git Hooks**: Pre-commit and pre-push hooks for automated quality checks
- **CI/CD Integration**: Support for GitHub Actions, GitLab CI, Jenkins, Azure DevOps
- **Configuration Management**: YAML-based configuration with environment-specific overrides
- **Comprehensive Testing**: Unit tests, integration tests, performance tests, and validation suite

## 📋 Requirements

- Python 3.8+
- Git (for git hooks integration)
- Optional: Static analysis tools (bandit, flake8, mypy, pylint, safety)

## 🛠 Installation

### Quick Setup

```bash
# Clone the repository
git clone <repository-url>
cd nova_forge/automation

# Install dependencies
pip install -r requirements.txt

# Install git hooks (optional)
python git_hooks/install_hooks.py

# Run validation to ensure everything works
python tests/validation_suite.py
```

### Detailed Installation

1. **Install Python Dependencies**:
   ```bash
   pip install pyyaml
   pip install bandit flake8 mypy pylint safety  # Optional static analysis tools
   pip install pytest psutil  # For testing
   ```

2. **Configure the System**:
   - Copy `quality_gates/gate_policies.yaml` to your project root
   - Modify configuration as needed for your project
   - Set up environment-specific overrides if required

3. **Install Git Hooks** (Optional):
   ```bash
   cd your_project_directory
   python /path/to/nova_forge/automation/git_hooks/install_hooks.py
   ```

## 🔧 Configuration

### Basic Configuration

The system uses YAML configuration files for customization. The main configuration file is `quality_gates/gate_policies.yaml`.

#### Example Configuration

```yaml
# Global settings
settings:
  enabled: true
  default_severity: "error"
  adaptive_thresholds: true

# Quality gates
quality_gates:
  - id: "critical_findings"
    name: "No Critical Findings"
    description: "No critical severity findings allowed"
    enabled: true
    threshold_type: "max"
    threshold_value: 0
    metric_path: "metrics.findings_by_severity.critical"
    severity: "error"

  - id: "quality_score"
    name: "Minimum Quality Score"
    description: "Overall quality score must meet threshold"
    enabled: true
    threshold_type: "min"
    threshold_value: 0.8
    metric_path: "quality_score"
    severity: "error"
```

### Environment-Specific Configuration

```yaml
environments:
  development:
    overrides:
      quality_score:
        threshold_value: 0.6

  production:
    overrides:
      critical_findings:
        threshold_value: 0
      quality_score:
        threshold_value: 0.9
```

## 📖 Usage

### Command Line Interface

#### Review a Single File

```bash
python code_review/review_engine.py path/to/file.py --output report.json
```

#### Review an Entire Directory

```bash
python code_review/review_engine.py path/to/project/ --output report.json
```

#### Review Git Changes

```bash
python code_review/review_engine.py path/to/project/ --git-diff HEAD~1..HEAD
```

#### Run with Custom Configuration

```bash
python code_review/review_engine.py path/to/project/ --config custom_config.yaml
```

### Programmatic Usage

```python
import asyncio
from code_review.review_engine import ReviewEngine
from quality_gates.gate_controller import QualityGateController

async def review_code():
    # Initialize review engine
    engine = ReviewEngine("path/to/config.yaml")

    # Review changes
    report = await engine.review_changes("path/to/project")

    # Apply quality gates
    gate_controller = QualityGateController("path/to/config.yaml")
    gate_results, passed = gate_controller.evaluate_gates(report)

    # Generate report
    engine.export_report(report, "review_report.json", "json")

    return passed

# Run the review
passed = asyncio.run(review_code())
print(f"Quality gates passed: {passed}")
```

### Git Hooks Usage

Once installed, git hooks run automatically:

```bash
# Pre-commit hook runs on commit
git commit -m "Your commit message"

# Pre-push hook runs on push
git push origin main

# Skip hooks if needed
git commit --no-verify -m "Skip pre-commit check"
git push --no-verify origin main
```

### CI/CD Integration

#### GitHub Actions

```yaml
name: Code Review
on: [push, pull_request]

jobs:
  code-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v3
        with:
          python-version: '3.9'

      - name: Install dependencies
        run: |
          pip install -r nova_forge/automation/requirements.txt

      - name: Run code review
        run: |
          python nova_forge/automation/git_hooks/ci_integration.py \
            --workspace . \
            --output-dir ./reports \
            --changed-only

      - name: Upload reports
        uses: actions/upload-artifact@v3
        with:
          name: code-review-reports
          path: ./reports/
```

#### GitLab CI

```yaml
code_review:
  stage: test
  image: python:3.9
  script:
    - pip install -r nova_forge/automation/requirements.txt
    - python nova_forge/automation/git_hooks/ci_integration.py --workspace . --output-dir ./reports
  artifacts:
    reports:
      junit: reports/code_review_junit.xml
    paths:
      - reports/
```

## 🧪 Testing

### Run All Tests

```bash
# Run comprehensive test suite
python tests/run_tests.py

# Run with verbose output
python tests/run_tests.py --verbose

# Run specific test category
python tests/run_tests.py --category unit
python tests/run_tests.py --category integration
python tests/run_tests.py --category performance
```

### Run Validation Suite

```bash
# Run system validation
python tests/validation_suite.py

# Run with detailed output
python tests/validation_suite.py --verbose --output validation_results.json
```

### Run Unit Tests Only

```bash
# Using pytest directly
pytest tests/test_*.py -v

# Run specific test file
pytest tests/test_review_engine.py -v
```

## 📊 Reports and Metrics

### Report Formats

The system supports multiple report formats:

- **JSON**: Machine-readable format for integration
- **HTML**: Human-readable format with visualizations
- **Markdown**: Documentation-friendly format
- **CSV**: Spreadsheet-compatible format
- **JUnit XML**: CI/CD integration format

### Key Metrics

- **Quality Score**: Overall code quality (0-1 scale)
- **Findings by Severity**: Critical, High, Medium, Low, Info
- **Findings by Category**: Security, Performance, Maintainability, Style, etc.
- **Coverage Metrics**: Test coverage, documentation coverage
- **Complexity Metrics**: Cyclomatic complexity, nesting depth
- **Maintainability Metrics**: Function length, parameter count, class size

### Example Report Structure

```json
{
  "id": "review_20240101_120000",
  "timestamp": "2024-01-01T12:00:00Z",
  "quality_score": 0.85,
  "files_analyzed": ["src/main.py", "src/utils.py"],
  "findings": [
    {
      "id": "finding_001",
      "file_path": "src/main.py",
      "line_number": 42,
      "severity": "high",
      "category": "security",
      "message": "Potential SQL injection vulnerability",
      "suggestion": "Use parameterized queries"
    }
  ],
  "metrics": {
    "total_findings": 5,
    "findings_by_severity": {
      "critical": 0,
      "high": 1,
      "medium": 2,
      "low": 2
    },
    "findings_by_category": {
      "security": 1,
      "style": 3,
      "maintainability": 1
    }
  },
  "gate_results": [
    {
      "gate_name": "No Critical Findings",
      "status": "passed",
      "message": "✅ PASSED: No Critical Findings - 0 <= 0"
    }
  ]
}
```

## ⚙️ Advanced Configuration

### Custom Quality Gates

Create custom quality gates for specific project needs:

```yaml
quality_gates:
  - id: "custom_security_gate"
    name: "Custom Security Requirements"
    description: "Project-specific security requirements"
    enabled: true
    threshold_type: "max"
    threshold_value: 0
    metric_path: "metrics.custom_security_score"
    severity: "error"
    category: "security"
```

### Adaptive Thresholds

Enable adaptive threshold management:

```yaml
adaptive_settings:
  enabled: true
  target_pass_rate: 0.8
  adjustment_frequency_days: 7
  min_data_points: 10
  max_adjustment_percentage: 0.2
```

### File Pattern Exclusions

Configure file patterns to ignore:

```yaml
ignore_patterns:
  - "*/migrations/*"
  - "*/venv/*"
  - "*/.venv/*"
  - "*/node_modules/*"
  - "*/__pycache__/*"
  - "*.pyc"
  - "*/generated/*"
```

### Branch-Specific Policies

Set different rules for different branches:

```yaml
branch_policies:
  main:
    enforce_all: true
    required_gates:
      - "critical_findings"
      - "security_critical"
      - "overall_quality_score"

  develop:
    enforce_all: false
    required_gates:
      - "critical_findings"
      - "security_critical"

  feature/*:
    enforce_all: false
    required_gates:
      - "critical_findings"
```

## 🔍 Troubleshooting

### Common Issues

#### Git Hooks Not Running

1. Ensure hooks are executable:
   ```bash
   chmod +x .git/hooks/pre-commit
   chmod +x .git/hooks/pre-push
   ```

2. Check Python path in hooks:
   ```bash
   which python3
   # Update shebang in hook files if needed
   ```

#### Missing Dependencies

1. Install required packages:
   ```bash
   pip install bandit flake8 mypy pylint safety
   ```

2. Check tool availability:
   ```bash
   python -m bandit --version
   python -m flake8 --version
   python -m mypy --version
   ```

#### Performance Issues

1. Exclude large directories:
   ```yaml
   ignore_patterns:
     - "*/large_data/*"
     - "*/node_modules/*"
     - "*/build/*"
   ```

2. Limit file analysis:
   ```python
   # In CI integration
   MAX_FILES_TO_REVIEW = 50
   ```

#### Configuration Not Loading

1. Check YAML syntax:
   ```bash
   python -c "import yaml; yaml.safe_load(open('config.yaml'))"
   ```

2. Verify file paths:
   ```python
   import os
   print(os.path.exists('path/to/config.yaml'))
   ```

### Debug Mode

Enable debug logging for troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Or via command line
python code_review/review_engine.py --verbose path/to/project/
```

### Getting Help

1. Run the validation suite to check system health:
   ```bash
   python tests/validation_suite.py --verbose
   ```

2. Check the logs for detailed error information:
   ```bash
   # Git hook logs
   tail -f .git/hooks/pre-commit.log

   # CI integration logs
   tail -f ci_integration.log
   ```

3. Test individual components:
   ```bash
   # Test review engine only
   python tests/test_review_engine.py

   # Test quality gates only
   python tests/test_quality_gates.py
   ```

## 🤝 Contributing

### Development Setup

1. Clone the repository
2. Install development dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```
3. Run tests to ensure everything works:
   ```bash
   python tests/run_tests.py
   ```

### Adding New Features

1. Create feature branch
2. Implement feature with tests
3. Update documentation
4. Run full test suite
5. Submit pull request

### Code Quality Standards

This project follows its own quality standards:
- Minimum quality score: 0.8
- No critical or high severity findings
- 80%+ test coverage
- Comprehensive documentation

## 📄 License

This project is part of the Nova Forge suite and follows the project's licensing terms.

## 🆘 Support

For support and questions:

1. Check the troubleshooting section above
2. Run the validation suite for system health check
3. Review the comprehensive test results
4. Check project documentation and examples