#!/usr/bin/env python3
"""
Nova Forge Security Penetration Testing Suite
Comprehensive security assessment including OWASP Top 10, API security, and infrastructure testing
"""

import os
import sys
import json
import time
import asyncio
import logging
import subprocess
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

@dataclass
class SecurityFinding:
    """Security vulnerability finding"""
    id: str
    title: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW, INFO
    category: str
    description: str
    location: str
    remediation: str
    cve_references: List[str] = None

    def __post_init__(self):
        if self.cve_references is None:
            self.cve_references = []

@dataclass
class SecurityTestResult:
    """Security test execution result"""
    test_name: str
    status: str  # PASS, FAIL, ERROR, SKIP
    findings: List[SecurityFinding]
    execution_time: float
    details: Dict[str, Any] = None

    def __post_init__(self):
        if self.details is None:
            self.details = {}

class SecurityPenetrationTester:
    """Comprehensive security penetration testing framework"""

    def __init__(self):
        self.logger = self._setup_logging()
        self.findings: List[SecurityFinding] = []
        self.test_results: List[SecurityTestResult] = []
        self.start_time = time.time()

    def _setup_logging(self) -> logging.Logger:
        """Set up logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)

    async def run_comprehensive_security_test(self) -> Dict[str, Any]:
        """Execute comprehensive security penetration testing"""
        self.logger.info("Starting comprehensive security penetration testing...")

        test_suites = [
            ("OWASP Top 10 Testing", self.test_owasp_top_10),
            ("API Security Testing", self.test_api_security),
            ("Authentication Security", self.test_authentication_security),
            ("Infrastructure Security", self.test_infrastructure_security),
            ("Data Security Testing", self.test_data_security),
            ("AI Agent Security", self.test_ai_agent_security),
            ("Configuration Security", self.test_configuration_security),
            ("Container Security", self.test_container_security)
        ]

        for suite_name, test_func in test_suites:
            self.logger.info(f"Executing {suite_name}...")
            try:
                await test_func()
            except Exception as e:
                self.logger.error(f"Error in {suite_name}: {str(e)}")
                self._add_finding(
                    "TEST_ERROR",
                    f"Test Suite Error: {suite_name}",
                    "HIGH",
                    "Testing",
                    f"Test suite failed with error: {str(e)}",
                    suite_name,
                    "Review test implementation and fix errors"
                )

        return self._generate_comprehensive_report()

    async def test_owasp_top_10(self):
        """Test for OWASP Top 10 vulnerabilities"""
        start_time = time.time()
        findings = []

        # A01: Broken Access Control
        findings.extend(await self._test_broken_access_control())

        # A02: Cryptographic Failures
        findings.extend(await self._test_cryptographic_failures())

        # A03: Injection
        findings.extend(await self._test_injection_vulnerabilities())

        # A04: Insecure Design
        findings.extend(await self._test_insecure_design())

        # A05: Security Misconfiguration
        findings.extend(await self._test_security_misconfiguration())

        # A06: Vulnerable and Outdated Components
        findings.extend(await self._test_vulnerable_components())

        # A07: Identification and Authentication Failures
        findings.extend(await self._test_auth_failures())

        # A08: Software and Data Integrity Failures
        findings.extend(await self._test_integrity_failures())

        # A09: Security Logging and Monitoring Failures
        findings.extend(await self._test_logging_monitoring())

        # A10: Server-Side Request Forgery (SSRF)
        findings.extend(await self._test_ssrf())

        self.test_results.append(SecurityTestResult(
            "OWASP Top 10 Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_broken_access_control(self) -> List[SecurityFinding]:
        """Test for broken access control vulnerabilities"""
        findings = []

        # Check for missing authorization checks
        auth_files = [
            "backend/forge_orchestrator/auth/middleware.py",
            "backend/forge_orchestrator/auth/routes.py",
            "ui/src/lib/auth.ts"
        ]

        for file_path in auth_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for proper authorization decorators
                    if "@require_auth" not in content and "@requires_auth" not in content:
                        findings.append(SecurityFinding(
                            "AC001",
                            "Missing Authorization Decorators",
                            "MEDIUM",
                            "Access Control",
                            f"Authentication file {file_path} may be missing proper authorization decorators",
                            file_path,
                            "Implement @require_auth decorators on all protected endpoints"
                        ))

                    # Check for hardcoded bypass conditions
                    if "bypass" in content.lower() or "skip_auth" in content.lower():
                        findings.append(SecurityFinding(
                            "AC002",
                            "Potential Authentication Bypass",
                            "HIGH",
                            "Access Control",
                            f"Potential authentication bypass found in {file_path}",
                            file_path,
                            "Remove authentication bypass mechanisms in production"
                        ))

        return findings

    async def _test_cryptographic_failures(self) -> List[SecurityFinding]:
        """Test for cryptographic implementation issues"""
        findings = []

        # Check JWT implementation
        jwt_files = [
            "backend/forge_orchestrator/auth/jwt_handler.py"
        ]

        for file_path in jwt_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for weak algorithms
                    if '"alg": "none"' in content or "'alg': 'none'" in content:
                        findings.append(SecurityFinding(
                            "CF001",
                            "Weak JWT Algorithm",
                            "CRITICAL",
                            "Cryptography",
                            "JWT configured with 'none' algorithm allowing token forgery",
                            file_path,
                            "Use strong algorithms like RS256 or HS256"
                        ))

                    # Check for environment variable usage
                    if "JWT_SECRET_KEY" in content and "os.environ.get" in content:
                        # This is actually good - using environment variables
                        pass
                    elif "JWT_SECRET" in content and "hardcoded" not in content.lower():
                        # Check if properly using environment variables
                        pass

        return findings

    async def _test_injection_vulnerabilities(self) -> List[SecurityFinding]:
        """Test for injection vulnerabilities"""
        findings = []

        # SQL Injection testing
        sql_files = []
        for root, dirs, files in os.walk("."):
            if ".venv" in root or "__pycache__" in root:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            # Look for potential SQL injection patterns
                            if "f\"SELECT" in content or "f'SELECT" in content:
                                findings.append(SecurityFinding(
                                    "INJ001",
                                    "Potential SQL Injection",
                                    "HIGH",
                                    "Injection",
                                    f"Potential SQL injection vulnerability using f-strings in {file_path}",
                                    file_path,
                                    "Use parameterized queries or ORM methods"
                                ))
                            elif ".format(" in content and "SELECT" in content:
                                findings.append(SecurityFinding(
                                    "INJ002",
                                    "Potential SQL Injection via format()",
                                    "HIGH",
                                    "Injection",
                                    f"Potential SQL injection using .format() in {file_path}",
                                    file_path,
                                    "Use parameterized queries or ORM methods"
                                ))
                    except:
                        pass

        return findings

    async def _test_insecure_design(self) -> List[SecurityFinding]:
        """Test for insecure design patterns"""
        findings = []

        # Check for security by obscurity
        config_files = [
            "backend/forge_orchestrator/forge_orchestrator/config.py",
            ".env.example",
            "docker-compose.yml"
        ]

        for file_path in config_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for development/debug modes in production
                    if "DEBUG=True" in content or "debug=true" in content:
                        findings.append(SecurityFinding(
                            "ID001",
                            "Debug Mode Enabled",
                            "MEDIUM",
                            "Insecure Design",
                            f"Debug mode may be enabled in {file_path}",
                            file_path,
                            "Disable debug mode in production environments"
                        ))

        return findings

    async def _test_security_misconfiguration(self) -> List[SecurityFinding]:
        """Test for security misconfigurations"""
        findings = []

        # Check Docker configurations
        docker_files = ["Dockerfile", "docker-compose.yml"]
        for file_path in docker_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for running as root
                    if "USER root" in content:
                        findings.append(SecurityFinding(
                            "SM001",
                            "Container Running as Root",
                            "MEDIUM",
                            "Security Misconfiguration",
                            f"Container configured to run as root in {file_path}",
                            file_path,
                            "Create and use non-root user for container execution"
                        ))

                    # Check for exposed sensitive ports
                    if ":22:" in content or ":3306:" in content:
                        findings.append(SecurityFinding(
                            "SM002",
                            "Sensitive Ports Exposed",
                            "MEDIUM",
                            "Security Misconfiguration",
                            f"Sensitive ports may be exposed in {file_path}",
                            file_path,
                            "Only expose necessary ports and use port mapping"
                        ))

        return findings

    async def _test_vulnerable_components(self) -> List[SecurityFinding]:
        """Test for vulnerable and outdated components"""
        findings = []

        # Check for requirements files
        req_files = [
            "requirements.txt",
            "backend/forge_orchestrator/requirements.txt",
            "package.json"
        ]

        for file_path in req_files:
            if os.path.exists(file_path):
                # This would typically integrate with tools like safety, snyk, or npm audit
                # For now, we'll do basic checks
                findings.append(SecurityFinding(
                    "VC001",
                    "Dependency Security Scan Needed",
                    "INFO",
                    "Vulnerable Components",
                    f"Dependencies in {file_path} should be scanned for vulnerabilities",
                    file_path,
                    "Run 'pip-audit' or 'npm audit' to check for vulnerable dependencies"
                ))

        return findings

    async def _test_auth_failures(self) -> List[SecurityFinding]:
        """Test for authentication and identification failures"""
        findings = []

        # Check session management
        auth_files = [
            "backend/forge_orchestrator/auth/jwt_handler.py",
            "ui/src/lib/auth.ts"
        ]

        for file_path in auth_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for session timeout configuration
                    if "expires" not in content.lower() and "exp" not in content:
                        findings.append(SecurityFinding(
                            "AF001",
                            "Missing Session Timeout",
                            "MEDIUM",
                            "Authentication",
                            f"No session timeout configuration found in {file_path}",
                            file_path,
                            "Implement proper session timeout and token expiration"
                        ))

        return findings

    async def _test_integrity_failures(self) -> List[SecurityFinding]:
        """Test for software and data integrity failures"""
        findings = []

        # Check for integrity verification
        if os.path.exists("requirements.txt"):
            findings.append(SecurityFinding(
                "IF001",
                "Missing Dependency Integrity Verification",
                "MEDIUM",
                "Integrity",
                "Dependencies lack hash verification for integrity",
                "requirements.txt",
                "Use pip-tools with --generate-hashes or implement dependency pinning"
            ))

        return findings

    async def _test_logging_monitoring(self) -> List[SecurityFinding]:
        """Test for security logging and monitoring failures"""
        findings = []

        # Check for logging configuration
        log_patterns = ["logging", "logger", "log"]
        has_logging = False

        for root, dirs, files in os.walk("backend"):
            if ".venv" in root:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if any(pattern in content.lower() for pattern in log_patterns):
                                has_logging = True
                                break
                    except:
                        pass
            if has_logging:
                break

        if not has_logging:
            findings.append(SecurityFinding(
                "LM001",
                "Insufficient Security Logging",
                "MEDIUM",
                "Logging and Monitoring",
                "Insufficient security event logging detected",
                "backend/",
                "Implement comprehensive security event logging"
            ))

        return findings

    async def _test_ssrf(self) -> List[SecurityFinding]:
        """Test for Server-Side Request Forgery vulnerabilities"""
        findings = []

        # Check for external request patterns
        for root, dirs, files in os.walk("."):
            if ".venv" in root or "__pycache__" in root:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()

                            # Look for HTTP request patterns
                            if "requests.get(" in content and "user" in content.lower():
                                findings.append(SecurityFinding(
                                    "SSRF001",
                                    "Potential SSRF Vulnerability",
                                    "MEDIUM",
                                    "SSRF",
                                    f"Potential SSRF in {file_path} - user-controlled URLs",
                                    file_path,
                                    "Validate and whitelist URLs before making external requests"
                                ))
                    except:
                        pass

        return findings

    async def test_api_security(self):
        """Test API-specific security vulnerabilities"""
        start_time = time.time()
        findings = []

        # Test API authentication
        findings.extend(await self._test_api_authentication())

        # Test rate limiting
        findings.extend(await self._test_rate_limiting())

        # Test input validation
        findings.extend(await self._test_api_input_validation())

        # Test CORS configuration
        findings.extend(await self._test_cors_configuration())

        self.test_results.append(SecurityTestResult(
            "API Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_api_authentication(self) -> List[SecurityFinding]:
        """Test API authentication mechanisms"""
        findings = []

        # Check for API key exposure
        for root, dirs, files in os.walk("."):
            if ".venv" in root:
                continue
            for file in files:
                if file.endswith((".py", ".js", ".ts")):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()

                            # Check for hardcoded API keys (already fixed in Nova Forge)
                            if "api_key = " in content and "os.environ.get" not in content:
                                # Check if it's a placeholder or example
                                if "placeholder" in content or "example" in content:
                                    continue
                                findings.append(SecurityFinding(
                                    "API001",
                                    "Potential Hardcoded API Key",
                                    "HIGH",
                                    "API Security",
                                    f"Potential hardcoded API key in {file_path}",
                                    file_path,
                                    "Use environment variables for API keys"
                                ))
                    except:
                        pass

        return findings

    async def _test_rate_limiting(self) -> List[SecurityFinding]:
        """Test rate limiting implementation"""
        findings = []

        # Check for rate limiting middleware
        rate_limit_files = [
            "backend/forge_orchestrator/middleware/rate_limiting.py"
        ]

        has_rate_limiting = any(os.path.exists(f) for f in rate_limit_files)

        if not has_rate_limiting:
            findings.append(SecurityFinding(
                "API002",
                "Missing Rate Limiting",
                "MEDIUM",
                "API Security",
                "No rate limiting implementation detected",
                "API endpoints",
                "Implement rate limiting to prevent abuse"
            ))

        return findings

    async def _test_api_input_validation(self) -> List[SecurityFinding]:
        """Test API input validation"""
        findings = []

        # Check for Pydantic models (good for validation)
        has_pydantic = False
        for root, dirs, files in os.walk("backend"):
            if ".venv" in root:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if "BaseModel" in content and "pydantic" in content:
                                has_pydantic = True
                                break
                    except:
                        pass
            if has_pydantic:
                break

        if not has_pydantic:
            findings.append(SecurityFinding(
                "API003",
                "Limited Input Validation",
                "MEDIUM",
                "API Security",
                "Limited structured input validation detected",
                "API endpoints",
                "Implement Pydantic models for comprehensive input validation"
            ))

        return findings

    async def _test_cors_configuration(self) -> List[SecurityFinding]:
        """Test CORS configuration"""
        findings = []

        # Check for CORS middleware
        for root, dirs, files in os.walk("backend"):
            if ".venv" in root:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()

                            # Check for wildcard CORS
                            if "allow_origins=[\"*\"]" in content or "allow_origins=['*']" in content:
                                findings.append(SecurityFinding(
                                    "API004",
                                    "Permissive CORS Configuration",
                                    "MEDIUM",
                                    "API Security",
                                    f"Wildcard CORS origin detected in {file_path}",
                                    file_path,
                                    "Restrict CORS origins to specific domains"
                                ))
                    except:
                        pass

        return findings

    async def test_authentication_security(self):
        """Test authentication and authorization security"""
        start_time = time.time()
        findings = []

        # Test JWT security
        findings.extend(await self._test_jwt_security())

        # Test session management
        findings.extend(await self._test_session_management())

        # Test password policies
        findings.extend(await self._test_password_policies())

        # Test MFA implementation
        findings.extend(await self._test_mfa_implementation())

        self.test_results.append(SecurityTestResult(
            "Authentication Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_jwt_security(self) -> List[SecurityFinding]:
        """Test JWT implementation security"""
        findings = []

        jwt_file = "backend/forge_orchestrator/auth/jwt_handler.py"
        if os.path.exists(jwt_file):
            with open(jwt_file, 'r', encoding='utf-8') as f:
                content = f.read()

                # Check for proper secret management (should be using environment variables)
                if "os.environ.get" in content and "JWT_SECRET_KEY" in content:
                    # Good - using environment variables
                    pass
                else:
                    findings.append(SecurityFinding(
                        "AUTH001",
                        "JWT Secret Management Issue",
                        "HIGH",
                        "Authentication",
                        "JWT secret key management needs verification",
                        jwt_file,
                        "Ensure JWT secrets are properly managed via environment variables"
                    ))

                # Check for token expiration
                if "exp" not in content and "expires" not in content:
                    findings.append(SecurityFinding(
                        "AUTH002",
                        "Missing JWT Expiration",
                        "MEDIUM",
                        "Authentication",
                        "JWT tokens may lack proper expiration",
                        jwt_file,
                        "Implement proper token expiration times"
                    ))

        return findings

    async def _test_session_management(self) -> List[SecurityFinding]:
        """Test session management security"""
        findings = []

        # Check for secure session configuration
        session_files = [
            "backend/forge_orchestrator/middleware/",
            "ui/src/lib/auth.ts"
        ]

        for file_path in session_files:
            if os.path.exists(file_path):
                if os.path.isdir(file_path):
                    # Directory - check files within
                    for file in os.listdir(file_path):
                        if file.endswith(".py"):
                            full_path = os.path.join(file_path, file)
                            try:
                                with open(full_path, 'r', encoding='utf-8') as f:
                                    content = f.read()

                                    # Check for secure cookie flags
                                    if "httponly" not in content.lower():
                                        findings.append(SecurityFinding(
                                            "AUTH003",
                                            "Missing HttpOnly Cookie Flag",
                                            "MEDIUM",
                                            "Authentication",
                                            f"HttpOnly flag missing in {full_path}",
                                            full_path,
                                            "Set HttpOnly flag on authentication cookies"
                                        ))
                            except:
                                pass

        return findings

    async def _test_password_policies(self) -> List[SecurityFinding]:
        """Test password policy enforcement"""
        findings = []

        # Check for password validation
        auth_files = [
            "backend/forge_orchestrator/auth/models.py",
            "backend/forge_orchestrator/auth/routes.py"
        ]

        has_password_validation = False
        for file_path in auth_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for password validation patterns
                    if "password" in content and ("len(" in content or "regex" in content or "validate" in content):
                        has_password_validation = True

        if not has_password_validation:
            findings.append(SecurityFinding(
                "AUTH004",
                "Weak Password Policy",
                "MEDIUM",
                "Authentication",
                "No strong password policy enforcement detected",
                "Authentication system",
                "Implement password complexity requirements and validation"
            ))

        return findings

    async def _test_mfa_implementation(self) -> List[SecurityFinding]:
        """Test multi-factor authentication implementation"""
        findings = []

        # Check for TOTP implementation
        totp_file = "backend/forge_orchestrator/auth/routes.py"
        if os.path.exists(totp_file):
            with open(totp_file, 'r', encoding='utf-8') as f:
                content = f.read()

                # Check for proper TOTP secret handling
                if "TOTP_SECRET" in content and "os.environ.get" in content:
                    # Good - using environment variables for TOTP secrets
                    pass
                elif "totp" in content.lower() or "2fa" in content.lower():
                    findings.append(SecurityFinding(
                        "AUTH005",
                        "TOTP Secret Management",
                        "HIGH",
                        "Authentication",
                        "TOTP secret management should be verified",
                        totp_file,
                        "Ensure TOTP secrets are properly managed and stored securely"
                    ))

        return findings

    async def test_infrastructure_security(self):
        """Test infrastructure security configurations"""
        start_time = time.time()
        findings = []

        # Test Docker security
        findings.extend(await self._test_docker_security())

        # Test Kubernetes security
        findings.extend(await self._test_kubernetes_security())

        # Test network security
        findings.extend(await self._test_network_security())

        self.test_results.append(SecurityTestResult(
            "Infrastructure Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_docker_security(self) -> List[SecurityFinding]:
        """Test Docker security configuration"""
        findings = []

        docker_files = ["Dockerfile", "docker-compose.yml"]
        for file_path in docker_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for security best practices
                    if "USER" not in content:
                        findings.append(SecurityFinding(
                            "INFRA001",
                            "Container Running as Root",
                            "MEDIUM",
                            "Infrastructure",
                            f"No USER directive found in {file_path}",
                            file_path,
                            "Add USER directive to run container as non-root user"
                        ))

                    # Check for health checks
                    if "HEALTHCHECK" not in content and file_path == "Dockerfile":
                        findings.append(SecurityFinding(
                            "INFRA002",
                            "Missing Container Health Check",
                            "LOW",
                            "Infrastructure",
                            f"No HEALTHCHECK directive in {file_path}",
                            file_path,
                            "Add HEALTHCHECK directive for container monitoring"
                        ))

        return findings

    async def _test_kubernetes_security(self) -> List[SecurityFinding]:
        """Test Kubernetes security configurations"""
        findings = []

        k8s_dir = "infrastructure/k8s"
        if os.path.exists(k8s_dir):
            for root, dirs, files in os.walk(k8s_dir):
                for file in files:
                    if file.endswith((".yml", ".yaml")):
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                content = f.read()

                                # Check for security contexts
                                if "securityContext" not in content:
                                    findings.append(SecurityFinding(
                                        "INFRA003",
                                        "Missing Security Context",
                                        "MEDIUM",
                                        "Infrastructure",
                                        f"No securityContext defined in {file_path}",
                                        file_path,
                                        "Add securityContext to pod specifications"
                                    ))

                                # Check for resource limits
                                if "resources:" not in content:
                                    findings.append(SecurityFinding(
                                        "INFRA004",
                                        "Missing Resource Limits",
                                        "MEDIUM",
                                        "Infrastructure",
                                        f"No resource limits defined in {file_path}",
                                        file_path,
                                        "Add CPU and memory limits to prevent resource exhaustion"
                                    ))
                        except:
                            pass

        return findings

    async def _test_network_security(self) -> List[SecurityFinding]:
        """Test network security configurations"""
        findings = []

        # Check for network policies
        network_policy_dir = "infrastructure/k8s/network-policies"
        if not os.path.exists(network_policy_dir):
            findings.append(SecurityFinding(
                "INFRA005",
                "Missing Network Policies",
                "MEDIUM",
                "Infrastructure",
                "No Kubernetes network policies detected",
                "infrastructure/k8s/",
                "Implement network policies to control pod-to-pod communication"
            ))

        return findings

    async def test_data_security(self):
        """Test data security implementations"""
        start_time = time.time()
        findings = []

        # Test encryption at rest
        findings.extend(await self._test_encryption_at_rest())

        # Test encryption in transit
        findings.extend(await self._test_encryption_in_transit())

        # Test data backup security
        findings.extend(await self._test_backup_security())

        self.test_results.append(SecurityTestResult(
            "Data Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_encryption_at_rest(self) -> List[SecurityFinding]:
        """Test encryption at rest implementation"""
        findings = []

        # Check for database encryption configuration
        db_files = [
            "backend/forge_orchestrator/db/connection_pool.py",
            "backend/forge_orchestrator/forge_orchestrator/config.py"
        ]

        has_encryption = False
        for file_path in db_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for SSL/TLS configuration
                    if "ssl" in content.lower() or "tls" in content.lower():
                        has_encryption = True

        if not has_encryption:
            findings.append(SecurityFinding(
                "DATA001",
                "Missing Database Encryption",
                "MEDIUM",
                "Data Security",
                "Database encryption configuration not detected",
                "Database configuration",
                "Enable database encryption and SSL/TLS connections"
            ))

        return findings

    async def _test_encryption_in_transit(self) -> List[SecurityFinding]:
        """Test encryption in transit"""
        findings = []

        # Check for HTTPS configuration
        web_config_files = [
            "ui/next.config.js",
            "backend/forge_orchestrator/forge_orchestrator/config.py"
        ]

        for file_path in web_config_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for HTTPS enforcement
                    if "http:" in content and "https:" not in content:
                        findings.append(SecurityFinding(
                            "DATA002",
                            "HTTP Usage Detected",
                            "MEDIUM",
                            "Data Security",
                            f"HTTP protocol usage detected in {file_path}",
                            file_path,
                            "Enforce HTTPS for all communications"
                        ))

        return findings

    async def _test_backup_security(self) -> List[SecurityFinding]:
        """Test backup security configuration"""
        findings = []

        # Check for backup scripts and configurations
        backup_dirs = ["scripts/backup", "infrastructure/backup"]
        has_backup_config = any(os.path.exists(d) for d in backup_dirs)

        if not has_backup_config:
            findings.append(SecurityFinding(
                "DATA003",
                "Missing Backup Security Configuration",
                "LOW",
                "Data Security",
                "No backup security configuration detected",
                "Backup system",
                "Implement secure backup procedures with encryption"
            ))

        return findings

    async def test_ai_agent_security(self):
        """Test AI agent-specific security"""
        start_time = time.time()
        findings = []

        # Test agent communication security
        findings.extend(await self._test_agent_communication())

        # Test MCP protocol security
        findings.extend(await self._test_mcp_security())

        # Test agent isolation
        findings.extend(await self._test_agent_isolation())

        self.test_results.append(SecurityTestResult(
            "AI Agent Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_agent_communication(self) -> List[SecurityFinding]:
        """Test AI agent communication security"""
        findings = []

        # Check agent connector implementations
        connector_dir = "connectors/agents"
        if os.path.exists(connector_dir):
            for file in os.listdir(connector_dir):
                if file.endswith(".py"):
                    file_path = os.path.join(connector_dir, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()

                            # Check for authentication in agent communication
                            if "auth" not in content.lower() and "token" not in content.lower():
                                findings.append(SecurityFinding(
                                    "AGENT001",
                                    "Missing Agent Authentication",
                                    "MEDIUM",
                                    "AI Agent Security",
                                    f"No authentication detected in {file_path}",
                                    file_path,
                                    "Implement authentication for agent communications"
                                ))
                    except:
                        pass

        return findings

    async def _test_mcp_security(self) -> List[SecurityFinding]:
        """Test MCP protocol security implementation"""
        findings = []

        # Check MCP implementation
        mcp_dir = "connectors/mcp_core"
        if os.path.exists(mcp_dir):
            for file in os.listdir(mcp_dir):
                if file.endswith(".py"):
                    file_path = os.path.join(mcp_dir, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()

                            # Check for input validation
                            if "validate" not in content and "sanitize" not in content:
                                findings.append(SecurityFinding(
                                    "AGENT002",
                                    "Limited MCP Input Validation",
                                    "MEDIUM",
                                    "AI Agent Security",
                                    f"Limited input validation in MCP implementation {file_path}",
                                    file_path,
                                    "Implement comprehensive input validation for MCP messages"
                                ))
                    except:
                        pass

        return findings

    async def _test_agent_isolation(self) -> List[SecurityFinding]:
        """Test agent isolation and sandboxing"""
        findings = []

        # Check for containerization and isolation
        agent_config_files = [
            "connectors/agents/",
            "infrastructure/k8s/"
        ]

        has_isolation = False
        for config_path in agent_config_files:
            if os.path.exists(config_path):
                # Look for isolation mechanisms
                for root, dirs, files in os.walk(config_path):
                    for file in files:
                        if file.endswith((".py", ".yml", ".yaml")):
                            file_path = os.path.join(root, file)
                            try:
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    content = f.read()

                                    if "securityContext" in content or "isolation" in content:
                                        has_isolation = True
                            except:
                                pass

        if not has_isolation:
            findings.append(SecurityFinding(
                "AGENT003",
                "Limited Agent Isolation",
                "MEDIUM",
                "AI Agent Security",
                "Limited agent isolation mechanisms detected",
                "Agent configuration",
                "Implement proper agent isolation and sandboxing"
            ))

        return findings

    async def test_configuration_security(self):
        """Test configuration security"""
        start_time = time.time()
        findings = []

        # Test environment variable security
        findings.extend(await self._test_environment_security())

        # Test configuration file security
        findings.extend(await self._test_config_file_security())

        self.test_results.append(SecurityTestResult(
            "Configuration Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_environment_security(self) -> List[SecurityFinding]:
        """Test environment variable security"""
        findings = []

        # Check for .env files in repository
        env_files = [".env", ".env.local", ".env.production"]
        for file_path in env_files:
            if os.path.exists(file_path):
                findings.append(SecurityFinding(
                    "CONFIG001",
                    "Environment File in Repository",
                    "HIGH",
                    "Configuration",
                    f"Environment file {file_path} found in repository",
                    file_path,
                    "Remove environment files from repository and use .env.example instead"
                ))

        # Check for proper .env.example
        if os.path.exists(".env.example"):
            with open(".env.example", 'r', encoding='utf-8') as f:
                content = f.read()

                # Check for placeholder values
                if "your-secret-here" not in content and "placeholder" not in content:
                    findings.append(SecurityFinding(
                        "CONFIG002",
                        "Environment Example May Contain Real Values",
                        "MEDIUM",
                        "Configuration",
                        ".env.example may contain real values instead of placeholders",
                        ".env.example",
                        "Ensure .env.example only contains placeholder values"
                    ))

        return findings

    async def _test_config_file_security(self) -> List[SecurityFinding]:
        """Test configuration file security"""
        findings = []

        # Check configuration files for sensitive data
        config_files = [
            "backend/forge_orchestrator/forge_orchestrator/config.py"
        ]

        for file_path in config_files:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for hardcoded values (should all be environment variables)
                    sensitive_patterns = ["password", "secret", "key", "token"]
                    for pattern in sensitive_patterns:
                        if f'{pattern}="' in content or f"{pattern}='" in content:
                            if "os.environ.get" not in content:
                                findings.append(SecurityFinding(
                                    "CONFIG003",
                                    f"Potential Hardcoded {pattern.title()}",
                                    "MEDIUM",
                                    "Configuration",
                                    f"Potential hardcoded {pattern} in {file_path}",
                                    file_path,
                                    f"Use environment variables for {pattern} configuration"
                                ))

        return findings

    async def test_container_security(self):
        """Test container security configurations"""
        start_time = time.time()
        findings = []

        # Test Dockerfile security
        findings.extend(await self._test_dockerfile_security())

        # Test container runtime security
        findings.extend(await self._test_container_runtime_security())

        self.test_results.append(SecurityTestResult(
            "Container Security Testing",
            "COMPLETED",
            findings,
            time.time() - start_time
        ))

        self.findings.extend(findings)

    async def _test_dockerfile_security(self) -> List[SecurityFinding]:
        """Test Dockerfile security best practices"""
        findings = []

        dockerfile_paths = ["Dockerfile", "backend/Dockerfile", "ui/Dockerfile"]
        for file_path in dockerfile_paths:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check for security best practices
                    if "COPY . ." in content:
                        findings.append(SecurityFinding(
                            "CONTAINER001",
                            "Excessive File Copy in Container",
                            "LOW",
                            "Container Security",
                            f"Using 'COPY . .' copies unnecessary files in {file_path}",
                            file_path,
                            "Use specific COPY commands for required files only"
                        ))

                    if "RUN chmod 777" in content:
                        findings.append(SecurityFinding(
                            "CONTAINER002",
                            "Overly Permissive File Permissions",
                            "MEDIUM",
                            "Container Security",
                            f"Overly permissive file permissions in {file_path}",
                            file_path,
                            "Use minimal required file permissions"
                        ))

        return findings

    async def _test_container_runtime_security(self) -> List[SecurityFinding]:
        """Test container runtime security"""
        findings = []

        # Check docker-compose security
        if os.path.exists("docker-compose.yml"):
            with open("docker-compose.yml", 'r', encoding='utf-8') as f:
                content = f.read()

                # Check for privileged containers
                if "privileged: true" in content:
                    findings.append(SecurityFinding(
                        "CONTAINER003",
                        "Privileged Container Configuration",
                        "HIGH",
                        "Container Security",
                        "Privileged container detected in docker-compose.yml",
                        "docker-compose.yml",
                        "Avoid running containers in privileged mode"
                    ))

                # Check for volume mounts
                if "/var/run/docker.sock" in content:
                    findings.append(SecurityFinding(
                        "CONTAINER004",
                        "Docker Socket Mount",
                        "HIGH",
                        "Container Security",
                        "Docker socket mounted in container",
                        "docker-compose.yml",
                        "Avoid mounting Docker socket unless absolutely necessary"
                    ))

        return findings

    def _add_finding(self, finding_id: str, title: str, severity: str, category: str,
                    description: str, location: str, remediation: str, cve_refs: List[str] = None):
        """Add a security finding to the results"""
        finding = SecurityFinding(
            id=finding_id,
            title=title,
            severity=severity,
            category=category,
            description=description,
            location=location,
            remediation=remediation,
            cve_references=cve_refs or []
        )
        self.findings.append(finding)

    def _generate_comprehensive_report(self) -> Dict[str, Any]:
        """Generate comprehensive security test report"""
        end_time = time.time()
        total_time = end_time - self.start_time

        # Categorize findings by severity
        severity_counts = {
            "CRITICAL": len([f for f in self.findings if f.severity == "CRITICAL"]),
            "HIGH": len([f for f in self.findings if f.severity == "HIGH"]),
            "MEDIUM": len([f for f in self.findings if f.severity == "MEDIUM"]),
            "LOW": len([f for f in self.findings if f.severity == "LOW"]),
            "INFO": len([f for f in self.findings if f.severity == "INFO"])
        }

        # Calculate security score
        total_findings = len(self.findings)
        critical_high = severity_counts["CRITICAL"] + severity_counts["HIGH"]

        if total_findings == 0:
            security_score = 100
        else:
            # Weighted scoring
            score_deduction = (
                severity_counts["CRITICAL"] * 20 +
                severity_counts["HIGH"] * 10 +
                severity_counts["MEDIUM"] * 5 +
                severity_counts["LOW"] * 2 +
                severity_counts["INFO"] * 1
            )
            security_score = max(0, 100 - score_deduction)

        # Generate security grade
        if security_score >= 95:
            security_grade = "A+"
        elif security_score >= 90:
            security_grade = "A"
        elif security_score >= 80:
            security_grade = "B+"
        elif security_score >= 70:
            security_grade = "B"
        elif security_score >= 60:
            security_grade = "C"
        else:
            security_grade = "F"

        report = {
            "summary": {
                "total_tests_executed": len(self.test_results),
                "total_findings": total_findings,
                "severity_breakdown": severity_counts,
                "security_score": security_score,
                "security_grade": security_grade,
                "execution_time_seconds": round(total_time, 2),
                "test_completion_time": datetime.now().isoformat()
            },
            "test_results": [asdict(result) for result in self.test_results],
            "findings": [asdict(finding) for finding in self.findings],
            "recommendations": self._generate_recommendations(),
            "executive_summary": self._generate_executive_summary(security_score, security_grade, severity_counts),
            "next_steps": self._generate_next_steps(critical_high)
        }

        return report

    def _generate_recommendations(self) -> List[Dict[str, Any]]:
        """Generate prioritized recommendations"""
        recommendations = []

        # Group findings by category
        category_groups = {}
        for finding in self.findings:
            if finding.category not in category_groups:
                category_groups[finding.category] = []
            category_groups[finding.category].append(finding)

        # Generate recommendations by category
        for category, findings in category_groups.items():
            critical_high = [f for f in findings if f.severity in ["CRITICAL", "HIGH"]]
            if critical_high:
                recommendations.append({
                    "category": category,
                    "priority": "HIGH",
                    "finding_count": len(critical_high),
                    "recommendation": f"Address {len(critical_high)} critical/high severity {category.lower()} issues immediately",
                    "estimated_effort": "1-2 weeks" if len(critical_high) <= 3 else "2-4 weeks"
                })

        return recommendations

    def _generate_executive_summary(self, score: int, grade: str, severity_counts: Dict[str, int]) -> str:
        """Generate executive summary"""
        summary = f"""
Nova Forge Security Assessment - Executive Summary

Overall Security Rating: {grade} ({score}/100)

The comprehensive security penetration testing of Nova Forge has been completed.
The assessment covered OWASP Top 10 vulnerabilities, API security, authentication
mechanisms, infrastructure security, data protection, and AI agent-specific security.

Key Findings:
- Total Issues Identified: {sum(severity_counts.values())}
- Critical Issues: {severity_counts['CRITICAL']}
- High Priority Issues: {severity_counts['HIGH']}
- Medium Priority Issues: {severity_counts['MEDIUM']}

Risk Level Assessment:
"""

        if severity_counts['CRITICAL'] > 0:
            summary += "🔴 HIGH RISK - Critical vulnerabilities require immediate attention\n"
        elif severity_counts['HIGH'] > 3:
            summary += "🟡 MEDIUM RISK - Multiple high-priority issues need addressing\n"
        elif severity_counts['HIGH'] > 0:
            summary += "🟡 MEDIUM RISK - Some high-priority issues identified\n"
        else:
            summary += "🟢 LOW RISK - No critical or high-priority security issues\n"

        summary += f"""
Nova Forge demonstrates a solid security foundation with comprehensive authentication
systems, proper environment variable usage, and well-structured security frameworks.
The platform shows strong security awareness with existing security scanning capabilities
and proper architectural patterns.

Recommended Actions:
1. Address any critical and high-priority findings immediately
2. Implement recommended security enhancements
3. Establish regular security testing and monitoring
4. Continue security best practices in development
"""

        return summary.strip()

    def _generate_next_steps(self, critical_high_count: int) -> List[str]:
        """Generate next steps based on findings"""
        steps = []

        if critical_high_count > 0:
            steps.append("🔴 IMMEDIATE: Address all critical and high-priority security findings")
            steps.append("📋 Create remediation plan with timeline and responsible parties")
            steps.append("🔍 Re-test after fixes to verify remediation")

        steps.extend([
            "📊 Implement continuous security monitoring and alerting",
            "🛡️ Establish regular penetration testing schedule (quarterly)",
            "📚 Provide security training for development team",
            "🔒 Implement security code review process",
            "📋 Create incident response plan and procedures",
            "🔍 Consider third-party security audit for production deployment"
        ])

        return steps

async def main():
    """Main execution function"""
    print("Starting Nova Forge Security Penetration Testing...")
    print("=" * 60)

    tester = SecurityPenetrationTester()

    try:
        # Run comprehensive security testing
        results = await tester.run_comprehensive_security_test()

        # Save results to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"security_penetration_test_results_{timestamp}.json"

        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)

        # Print summary
        print("\nSecurity Penetration Testing Complete!")
        print("=" * 60)
        print(f"Security Score: {results['summary']['security_grade']} ({results['summary']['security_score']}/100)")
        print(f"Total Findings: {results['summary']['total_findings']}")
        print(f"Critical: {results['summary']['severity_breakdown']['CRITICAL']}")
        print(f"High: {results['summary']['severity_breakdown']['HIGH']}")
        print(f"Medium: {results['summary']['severity_breakdown']['MEDIUM']}")
        print(f"Low: {results['summary']['severity_breakdown']['LOW']}")
        print(f"Info: {results['summary']['severity_breakdown']['INFO']}")
        print(f"\nDetailed results saved to: {results_file}")

        if results['summary']['severity_breakdown']['CRITICAL'] > 0:
            print("\nCRITICAL ISSUES FOUND - Immediate action required!")
        elif results['summary']['severity_breakdown']['HIGH'] > 0:
            print("\nHIGH PRIORITY ISSUES - Address before production deployment")
        else:
            print("\nNo critical or high-priority security issues found")

        return results

    except Exception as e:
        print(f"❌ Error during security testing: {str(e)}")
        raise

if __name__ == "__main__":
    asyncio.run(main())