# Nova Forge Security Vulnerability Scanning System

A comprehensive security vulnerability scanning system with automated remediation suggestions, advanced threat detection, and multi-layer security analysis.

## Features

- **Multi-Layer Security Scanning**: Code, dependencies, containers, and infrastructure
- **Automated Remediation**: Intelligent fix suggestions with automated application
- **Advanced Threat Detection**: Pattern-based attack chain analysis
- **Comprehensive Reporting**: Multiple output formats with visualizations
- **Security Rule Engine**: Extensible rule system with custom rule support
- **Integration Ready**: Works with popular security tools (Bandit, Safety, Semgrep, etc.)

## Architecture

```
backend/quality_assurance/security/
├── vulnerability_scanner.py      # Main orchestration scanner
├── remediation_engine.py         # Automated fix suggestions
├── security_rules.py            # Security rule engine
├── threat_analyzer.py           # Advanced threat detection
├── security_reporter.py         # Metrics and reporting
└── scanners/
    ├── dependency_scanner.py     # Dependency vulnerability scanning
    ├── code_scanner.py          # Static code analysis
    ├── container_scanner.py     # Container security scanning
    └── infrastructure_scanner.py # Infrastructure as Code scanning
```

## Quick Start

### Basic Usage

```python
import asyncio
from backend.quality_assurance.security import VulnerabilityScanner, ScanConfig

async def main():
    # Initialize scanner
    scanner = VulnerabilityScanner()

    # Configure scan
    config = ScanConfig(
        scan_type=ScanType.FULL,
        severity_threshold=SeverityLevel.MEDIUM,
        auto_remediation=True
    )

    # Run scan
    results = await scanner.scan_project("/path/to/project", config)

    # Display results
    print(f"Found {results.get_total_count()} vulnerabilities")
    print(f"Critical: {results.get_critical_count()}")
    print(f"High: {results.get_high_count()}")

if __name__ == "__main__":
    asyncio.run(main())
```

### Quick Scan

```python
import asyncio
from backend.quality_assurance.security import VulnerabilityScanner

async def quick_scan():
    scanner = VulnerabilityScanner()
    results = await scanner.quick_scan("/path/to/project")

    for finding in results.findings:
        print(f"{finding.severity.upper()}: {finding.title}")
        print(f"  File: {finding.file_path}:{finding.line_number}")
        print(f"  Description: {finding.description}")
        if finding.remediation_suggestions:
            print(f"  Fix: {finding.remediation_suggestions[0]}")
        print()

asyncio.run(quick_scan())
```

## Component Documentation

### 1. Vulnerability Scanner

The main orchestration component that coordinates all security scans.

#### Features
- Multi-scanner coordination
- Configurable scan types (quick, full, targeted, incremental)
- Async/await support for performance
- Comprehensive result aggregation

#### Configuration Options

```python
from backend.quality_assurance.security import ScanConfig, ScanType, SeverityLevel

config = ScanConfig(
    scan_type=ScanType.FULL,                    # FULL, QUICK, TARGETED, INCREMENTAL
    target_paths=["src/", "lib/"],              # Specific paths to scan
    excluded_paths=[".git/", "node_modules/"],  # Paths to exclude
    include_scanners=["dependency", "code"],    # Only run specific scanners
    severity_threshold=SeverityLevel.LOW,       # Minimum severity to report
    max_concurrent_scans=4,                     # Parallel scanner limit
    timeout_seconds=3600,                       # Overall scan timeout
    auto_remediation=True,                      # Enable automated fixes
    generate_report=True                        # Generate HTML/PDF report
)
```

### 2. Dependency Scanner

Scans for vulnerable dependencies across multiple package managers.

#### Supported Package Managers
- **Python**: requirements.txt, Pipfile, setup.py, pyproject.toml
- **JavaScript/Node**: package.json, yarn.lock, package-lock.json
- **Java**: pom.xml, build.gradle
- **Ruby**: Gemfile, Gemfile.lock
- **PHP**: composer.json, composer.lock
- **Go**: go.mod, go.sum
- **C#**: packages.config, *.csproj

#### Integration with Security Tools
- **Safety** (Python): `pip install safety`
- **npm audit** (JavaScript): Built into npm
- **bundler-audit** (Ruby): `gem install bundler-audit`
- **OSV API**: Open Source Vulnerabilities database

#### Example Usage

```python
from backend.quality_assurance.security.scanners import DependencyScanner

scanner = DependencyScanner()
config = {'project_path': '/path/to/project'}
results = await scanner.scan_async(config)

for finding in results['findings']:
    print(f"Vulnerable dependency: {finding['title']}")
    print(f"Severity: {finding['severity']}")
    print(f"Remediation: {finding['remediation_suggestions'][0]}")
```

### 3. Code Scanner

Static code analysis with security tool integration.

#### Integrated Security Tools
- **Bandit** (Python): `pip install bandit`
- **Semgrep**: Multi-language security scanner
- **ESLint** (JavaScript): Security-focused rules
- **Gosec** (Go): `go install github.com/securecodewarrior/gosec/v2/cmd/gosec@latest`
- **Brakeman** (Ruby): `gem install brakeman`
- **PHPCS** (PHP): Security standard
- **Cppcheck** (C/C++): Static analysis

#### Example Usage

```python
from backend.quality_assurance.security.scanners import CodeScanner

scanner = CodeScanner()
# Enable specific tools
scanner.security_tools['bandit']['enabled'] = True
scanner.security_tools['semgrep']['enabled'] = True

results = await scanner.scan_async({'project_path': '/path/to/project'})
```

### 4. Container Scanner

Scans Docker containers, images, and configuration files.

#### Features
- **Dockerfile Analysis**: Security best practices validation
- **Docker Compose Security**: Configuration vulnerability detection
- **Image Vulnerability Scanning**: Integration with Trivy, Grype
- **Container Runtime Security**: Privilege escalation detection

#### Supported Tools
- **Trivy**: `brew install trivy` or download from releases
- **Grype**: `brew install grype`
- **Hadolint**: Dockerfile linter with security focus
- **Docker Bench Security**: CIS Docker benchmark

#### Example Usage

```python
from backend.quality_assurance.security.scanners import ContainerScanner

scanner = ContainerScanner()
results = await scanner.scan_async({'project_path': '/path/to/project'})

# Check for container misconfigurations
for finding in results['findings']:
    if finding['category'] == 'configuration':
        print(f"Configuration issue: {finding['title']}")
        print(f"File: {finding['file_path']}")
```

### 5. Infrastructure Scanner

Infrastructure as Code (IaC) security scanning.

#### Supported IaC Frameworks
- **Terraform**: .tf, .tfvars files
- **CloudFormation**: AWS templates
- **Kubernetes**: YAML manifests
- **Docker Compose**: Service definitions
- **Helm**: Chart templates
- **Ansible**: Playbooks
- **Azure Bicep**: .bicep files

#### Integrated Tools
- **Checkov**: `pip install checkov`
- **TFSec**: Terraform security scanner
- **Terrascan**: `brew install terrascan`
- **KICS**: Keeping Infrastructure as Code Secure
- **CFN-Nag**: CloudFormation security

#### Example Usage

```python
from backend.quality_assurance.security.scanners import InfrastructureScanner

scanner = InfrastructureScanner()
results = await scanner.scan_async({'project_path': '/path/to/terraform'})

for finding in results['findings']:
    if finding['severity'] == 'critical':
        print(f"Critical infrastructure issue: {finding['title']}")
        print(f"Resource: {finding['code_snippet']}")
```

### 6. Remediation Engine

Automated vulnerability remediation with intelligent fix suggestions.

#### Features
- **Pattern-based Fixes**: Common vulnerability patterns
- **Dependency Updates**: Automated version upgrades
- **Configuration Changes**: Security setting corrections
- **Code Replacements**: Secure code alternatives

#### Example Usage

```python
from backend.quality_assurance.security import RemediationEngine

engine = RemediationEngine()

# Generate suggestions for a vulnerability
suggestions = await engine.generate_suggestions(vulnerability_finding, "/path/to/project")

for suggestion in suggestions:
    print(f"Suggestion: {suggestion.title}")
    print(f"Confidence: {suggestion.confidence.value}")
    print(f"Automated: {suggestion.automated}")

    if suggestion.automated:
        # Apply the fix automatically
        result = await engine.apply_suggestion(suggestion, "/path/to/project")
        if result.success:
            print(f"Successfully applied fix: {result.message}")
```

### 7. Threat Analyzer

Advanced threat detection and attack chain analysis.

#### Features
- **Attack Pattern Detection**: Common attack sequences
- **Behavioral Analysis**: Anomalous code patterns
- **Threat Correlation**: Related vulnerability clustering
- **Risk Assessment**: MITRE ATT&CK framework mapping

#### Example Usage

```python
from backend.quality_assurance.security import ThreatAnalyzer

analyzer = ThreatAnalyzer()
threat_indicators = await analyzer.analyze_project("/path/to/project", existing_findings)

for threat in threat_indicators:
    if threat.threat_level == ThreatLevel.CRITICAL:
        print(f"Critical threat: {threat.name}")
        print(f"Attack vectors: {[av.value for av in threat.attack_vectors]}")
        print(f"MITRE techniques: {threat.mitre_techniques}")
```

### 8. Security Reporter

Comprehensive security reporting and metrics.

#### Report Formats
- **HTML**: Interactive web reports with charts
- **PDF**: Professional security assessment reports
- **JSON**: Machine-readable results
- **CSV**: Spreadsheet-compatible findings export
- **Markdown**: Documentation-friendly format

#### Example Usage

```python
from backend.quality_assurance.security import SecurityReporter, ReportFormat

reporter = SecurityReporter()

# Generate HTML report
report_path = await reporter.generate_report(
    scan_results,
    "/path/to/project",
    ReportFormat.HTML,
    "security_report.html"
)

print(f"Report generated: {report_path}")
```

## Security Rules Engine

### Custom Rules

Create custom security rules for organization-specific requirements:

```python
from backend.quality_assurance.security import SecurityRule, RuleCategory, RuleSeverity, RuleType

custom_rule = SecurityRule(
    id="custom_001",
    name="Proprietary API Key Detection",
    description="Detects hardcoded proprietary API keys",
    category=RuleCategory.AUTHENTICATION,
    severity=RuleSeverity.CRITICAL,
    rule_type=RuleType.PATTERN_MATCH,
    patterns=[r"PROP_API_KEY\s*=\s*['\"][^'\"]{32,}['\"]"],
    file_extensions={".py", ".js", ".java"},
    remediation_guidance="Use environment variables for API keys"
)

# Add to rule engine
rule_engine.add_rule(custom_rule)
```

### Loading Custom Rules from File

```yaml
# custom_rules.yaml
rules:
  - id: "org_secret_001"
    name: "Organization Secret Pattern"
    description: "Detects organization-specific secret patterns"
    category: "authentication"
    severity: "high"
    rule_type: "pattern_match"
    patterns:
      - "ORG_SECRET_[A-Z0-9]{16,}"
      - "company_api_key_[a-f0-9]{32}"
    file_extensions: [".py", ".js", ".ts"]
    remediation_guidance: "Use secure secret management"
```

```python
# Load custom rules
await rule_engine.load_custom_rules("custom_rules.yaml")
```

## Installation and Setup

### Prerequisites

```bash
# Python dependencies
pip install aiofiles aiohttp matplotlib seaborn pandas jinja2 pyyaml packaging

# Optional: Security tools for enhanced scanning
pip install bandit safety checkov
npm install -g @semgrep/cli
brew install trivy grype hadolint terrascan
gem install brakeman bundler-audit
```

### Environment Setup

```bash
# Clone the repository
git clone <repository-url>
cd nova_forge

# Install Python dependencies
pip install -r requirements.txt

# Set up environment variables (optional)
export NOVA_SECURITY_CONFIG=/path/to/config.yaml
export NOVA_SECURITY_RULES=/path/to/custom_rules.yaml
```

## CLI Usage

Each scanner component includes CLI support for standalone usage:

```bash
# Run full vulnerability scan
python -m backend.quality_assurance.security.vulnerability_scanner /path/to/project

# Run specific scanners
python -m backend.quality_assurance.security.scanners.dependency_scanner /path/to/project
python -m backend.quality_assurance.security.scanners.code_scanner /path/to/project --tools bandit semgrep
python -m backend.quality_assurance.security.scanners.container_scanner /path/to/project
python -m backend.quality_assurance.security.scanners.infrastructure_scanner /path/to/project

# Generate security report
python -m backend.quality_assurance.security.security_reporter --scan-results results.json --project /path/to/project --format html
```

## API Integration

### REST API Endpoints

The security module can be integrated into web applications via REST API:

```python
from fastapi import FastAPI
from backend.quality_assurance.security import VulnerabilityScanner

app = FastAPI()
scanner = VulnerabilityScanner()

@app.post("/api/security/scan")
async def scan_project(request: ScanRequest):
    results = await scanner.scan_project(request.project_path, request.config)
    return results.to_dict()

@app.get("/api/security/report/{scan_id}")
async def get_report(scan_id: str):
    # Return generated report
    pass
```

## Performance Considerations

### Optimization Tips

1. **Concurrent Scanning**: Adjust `max_concurrent_scans` based on system resources
2. **File Filtering**: Use `excluded_paths` to skip irrelevant directories
3. **Incremental Scans**: Use `ScanType.INCREMENTAL` for changed files only
4. **Tool Selection**: Enable only necessary security tools for faster scans
5. **Caching**: Results are cached to avoid duplicate scans

### Resource Usage

- **Memory**: ~100-500MB depending on project size
- **CPU**: Scales with concurrent scan configuration
- **Disk**: Reports and cache stored in `.nova_security/` directory
- **Network**: Required for vulnerability database queries

## Troubleshooting

### Common Issues

1. **Tool Not Found**: Install security tools or disable in configuration
2. **Permission Errors**: Ensure read access to all project files
3. **Large Project Timeouts**: Increase `timeout_seconds` in configuration
4. **Memory Issues**: Reduce `max_concurrent_scans` or scan smaller directories

### Debug Mode

```python
import logging

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)

# Run scanner with verbose output
scanner = VulnerabilityScanner(logger=logging.getLogger("SecurityScanner"))
```

## Contributing

### Adding New Scanners

1. Create scanner class inheriting from base scanner interface
2. Implement `scan_async()` method
3. Add to scanners registry in `vulnerability_scanner.py`
4. Update documentation and tests

### Adding Security Rules

1. Define rule patterns in `security_rules.py`
2. Add rule metadata (severity, category, remediation)
3. Test against sample vulnerable code
4. Update rule documentation

## License

MIT License - see LICENSE file for details.

## Security Considerations

This security scanning system is designed to identify vulnerabilities but should be used as part of a comprehensive security program including:

- Regular security training
- Penetration testing
- Security code reviews
- Incident response planning
- Continuous monitoring

**Note**: Automated scanning cannot detect all security issues. Manual security review is still essential for critical applications.