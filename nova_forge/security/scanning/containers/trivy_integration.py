"""
Enhanced Trivy Integration for Nova Forge Container Security
Comprehensive container vulnerability scanning, compliance checking, and runtime monitoring
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import yaml
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Set
from dataclasses import dataclass, asdict, field
import docker
import aiofiles
import hashlib


@dataclass
class EnhancedTrivyConfig:
    """Enhanced Trivy configuration for enterprise security."""
    # Basic Trivy settings
    trivy_path: Optional[str] = None
    cache_dir: Optional[str] = None
    db_repository: str = "ghcr.io/aquasecurity/trivy-db"
    java_db_repository: str = "ghcr.io/aquasecurity/trivy-java-db"

    # Scanning configuration
    scan_timeout: int = 3600  # 1 hour
    severity_levels: List[str] = field(default_factory=lambda: ["CRITICAL", "HIGH", "MEDIUM", "LOW"])
    security_checks: List[str] = field(default_factory=lambda: ["vuln", "secret", "config"])
    scanners: List[str] = field(default_factory=lambda: ["vuln", "secret", "misconfig"])

    # Enterprise features
    enable_compliance_checks: bool = True
    enable_secret_scanning: bool = True
    enable_license_scanning: bool = True
    enable_runtime_monitoring: bool = True

    # Registry configuration
    registry_credentials: Dict[str, Dict[str, str]] = field(default_factory=dict)
    insecure_registries: List[str] = field(default_factory=list)

    # Compliance frameworks
    compliance_frameworks: List[str] = field(default_factory=lambda: [
        "docker-cis", "k8s-cis", "k8s-pss-baseline", "k8s-pss-restricted"
    ])

    # Output configuration
    output_formats: List[str] = field(default_factory=lambda: ["json", "sarif", "table"])
    custom_policies: List[str] = field(default_factory=list)

    # Performance tuning
    parallel_scans: int = 3
    skip_db_update: bool = False
    offline_scan: bool = False


@dataclass
class ContainerImage:
    """Container image metadata."""
    name: str
    tag: str
    digest: Optional[str] = None
    size: Optional[int] = None
    created: Optional[datetime] = None
    os: Optional[str] = None
    architecture: Optional[str] = None
    layers: List[str] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class VulnerabilityResult:
    """Enhanced vulnerability result with compliance mapping."""
    vulnerability_id: str
    pkg_name: str
    pkg_type: str
    installed_version: str
    fixed_version: Optional[str]
    severity: str
    title: str
    description: str

    # CVSS information
    cvss_v2_score: Optional[float] = None
    cvss_v3_score: Optional[float] = None
    cvss_v2_vector: Optional[str] = None
    cvss_v3_vector: Optional[str] = None

    # Classification
    cwe_ids: List[str] = field(default_factory=list)
    cve_references: List[str] = field(default_factory=list)
    vendor_advisories: List[str] = field(default_factory=list)

    # Compliance and regulatory impact
    compliance_violations: List[str] = field(default_factory=list)
    regulatory_frameworks: Dict[str, str] = field(default_factory=dict)

    # Exploitation information
    exploit_available: bool = False
    exploitability_score: Optional[float] = None
    exploit_references: List[str] = field(default_factory=list)

    # Fix information
    fix_available: bool = False
    fix_urgency: str = "MEDIUM"
    estimated_fix_time: Optional[int] = None  # hours

    # Metadata
    published_date: Optional[datetime] = None
    last_modified_date: Optional[datetime] = None
    data_source: str = "trivy"


@dataclass
class SecretResult:
    """Secret scanning result."""
    secret_id: str
    title: str
    severity: str
    category: str
    match: str
    file_path: str
    line_number: int

    # Secret classification
    secret_type: str  # api_key, password, token, certificate, etc.
    confidence: str  # HIGH, MEDIUM, LOW

    # Context information
    code_snippet: str
    entropy_score: Optional[float] = None

    # Compliance impact
    compliance_violations: List[str] = field(default_factory=list)
    data_classification: str = "UNKNOWN"  # PUBLIC, INTERNAL, CONFIDENTIAL, SECRET

    # Remediation
    remediation_guidance: str = ""
    revocation_required: bool = False


@dataclass
class MisconfigurationResult:
    """Container misconfiguration result."""
    check_id: str
    title: str
    description: str
    severity: str
    message: str

    # Location information
    file_path: str
    line_number: Optional[int] = None
    resource: Optional[str] = None

    # Compliance mapping
    compliance_frameworks: List[str] = field(default_factory=list)
    cis_controls: List[str] = field(default_factory=list)

    # Fix information
    resolution: str = ""
    references: List[str] = field(default_factory=list)


@dataclass
class ComprehensiveScanResult:
    """Comprehensive container scan result."""
    # Scan metadata
    scan_id: str
    target: str
    scan_type: str  # image, dockerfile, filesystem, k8s
    scan_timestamp: datetime
    scan_duration: float
    trivy_version: str

    # Image information
    image_info: Optional[ContainerImage] = None

    # Security findings
    vulnerabilities: List[VulnerabilityResult] = field(default_factory=list)
    secrets: List[SecretResult] = field(default_factory=list)
    misconfigurations: List[MisconfigurationResult] = field(default_factory=list)

    # License information
    licenses: List[Dict[str, Any]] = field(default_factory=list)

    # Risk assessment
    risk_score: float = 0.0
    risk_level: str = "LOW"  # LOW, MEDIUM, HIGH, CRITICAL

    # Compliance status
    compliance_status: Dict[str, Any] = field(default_factory=dict)

    # Remediation summary
    remediation_summary: Dict[str, Any] = field(default_factory=dict)

    # Metadata
    success: bool = True
    error_message: Optional[str] = None


class EnhancedTrivyIntegration:
    """
    Enhanced Trivy integration for comprehensive container security.

    Features:
    - Multi-scanner vulnerability detection
    - Secret and misconfiguration scanning
    - Compliance framework validation
    - Runtime security monitoring
    - Advanced reporting and metrics
    """

    def __init__(self, config: EnhancedTrivyConfig):
        """Initialize enhanced Trivy integration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.docker_client = None

        # Compliance check mappings
        self.compliance_mappings = self._load_compliance_mappings()

        # Custom vulnerability databases
        self.custom_db_sources = []

        # Active scans tracking
        self.active_scans: Dict[str, Dict[str, Any]] = {}

        # Runtime monitoring
        self.runtime_monitors: Dict[str, Any] = {}

    def _load_compliance_mappings(self) -> Dict[str, Dict[str, Any]]:
        """Load compliance framework mappings."""
        return {
            "docker-cis": {
                "framework": "Docker CIS Benchmark",
                "version": "1.6.0",
                "checks": {
                    "DOCKER-001": "Ensure user for the container has been created",
                    "DOCKER-002": "Ensure Dockerfile instructions are not cached",
                    "DOCKER-003": "Ensure 'COPY' is used instead of 'ADD'",
                    "DOCKER-004": "Ensure no secrets are stored in Dockerfiles",
                    "DOCKER-005": "Ensure apt is not used in Dockerfiles",
                    "DOCKER-006": "Ensure HEALTHCHECK instruction is used",
                    "DOCKER-007": "Ensure base images use specific tags",
                    "DOCKER-008": "Ensure images are scanned for vulnerabilities"
                }
            },
            "k8s-cis": {
                "framework": "Kubernetes CIS Benchmark",
                "version": "1.23",
                "checks": {
                    "K8S-001": "Ensure security context is set",
                    "K8S-002": "Ensure privilege escalation is disabled",
                    "K8S-003": "Ensure containers run as non-root",
                    "K8S-004": "Ensure read-only filesystem",
                    "K8S-005": "Ensure capabilities are dropped",
                    "K8S-006": "Ensure resource limits are set",
                    "K8S-007": "Ensure network policies are configured"
                }
            },
            "pci-dss": {
                "framework": "PCI DSS",
                "version": "4.0",
                "requirements": {
                    "REQ-2": "Change vendor defaults and remove unnecessary services",
                    "REQ-6": "Develop secure systems and applications",
                    "REQ-11": "Test security systems and processes regularly"
                }
            },
            "hipaa": {
                "framework": "HIPAA Security Rule",
                "safeguards": {
                    "ADMIN-001": "Administrative safeguards",
                    "PHYS-001": "Physical safeguards",
                    "TECH-001": "Technical safeguards"
                }
            }
        }

    async def initialize(self) -> bool:
        """Initialize Trivy and Docker clients."""
        try:
            # Check Trivy installation
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                self.logger.error("Trivy executable not found")
                return False

            self.config.trivy_path = trivy_path

            # Initialize Docker client
            try:
                self.docker_client = docker.from_env()
                self.docker_client.ping()
                self.logger.info("Docker client initialized successfully")
            except Exception as e:
                self.logger.warning(f"Docker client initialization failed: {e}")
                self.docker_client = None

            # Update Trivy database if needed
            if not self.config.skip_db_update:
                await self._update_trivy_db()

            # Load custom policies
            await self._load_custom_policies()

            self.logger.info("Enhanced Trivy integration initialized successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to initialize Trivy integration: {e}")
            return False

    async def _find_trivy_executable(self) -> Optional[str]:
        """Find Trivy executable."""
        if self.config.trivy_path and Path(self.config.trivy_path).exists():
            return self.config.trivy_path

        # Try common locations
        possible_paths = [
            "/usr/local/bin/trivy",
            "/usr/bin/trivy",
            "/opt/trivy/trivy",
            "trivy",
            "trivy.exe"
        ]

        for path in possible_paths:
            try:
                result = await asyncio.create_subprocess_exec(
                    path, "--version",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                await result.wait()
                if result.returncode == 0:
                    return path
            except:
                continue

        return None

    async def _update_trivy_db(self):
        """Update Trivy vulnerability database."""
        try:
            self.logger.info("Updating Trivy database...")

            cmd = [self.config.trivy_path, "image", "--download-db-only"]

            if self.config.cache_dir:
                cmd.extend(["--cache-dir", self.config.cache_dir])

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                self.logger.info("Trivy database updated successfully")
            else:
                self.logger.warning(f"Database update warning: {stderr.decode()}")

        except Exception as e:
            self.logger.error(f"Failed to update Trivy database: {e}")

    async def _load_custom_policies(self):
        """Load custom security policies."""
        for policy_path in self.config.custom_policies:
            try:
                if Path(policy_path).exists():
                    with open(policy_path, 'r') as f:
                        policy = yaml.safe_load(f)
                    self.logger.info(f"Loaded custom policy: {policy_path}")
            except Exception as e:
                self.logger.warning(f"Failed to load policy {policy_path}: {e}")

    async def scan_image(
        self,
        image_name: str,
        tag: str = "latest",
        registry_auth: Optional[Dict[str, str]] = None
    ) -> ComprehensiveScanResult:
        """
        Perform comprehensive security scan of a container image.

        Args:
            image_name: Container image name
            tag: Image tag
            registry_auth: Registry authentication credentials

        Returns:
            Comprehensive scan results
        """
        full_image = f"{image_name}:{tag}"
        scan_id = f"image_{hashlib.md5(full_image.encode()).hexdigest()}_{int(datetime.now().timestamp())}"

        self.logger.info(f"Starting comprehensive scan of image: {full_image}")
        scan_start_time = datetime.now(timezone.utc)

        try:
            # Track active scan
            self.active_scans[scan_id] = {
                "target": full_image,
                "type": "image",
                "start_time": scan_start_time,
                "status": "running"
            }

            # Get image information
            image_info = await self._get_image_info(full_image)

            # Perform vulnerability scanning
            vuln_results = await self._scan_vulnerabilities(full_image, scan_id)

            # Perform secret scanning
            secret_results = await self._scan_secrets(full_image, scan_id)

            # Perform misconfiguration scanning
            misconfig_results = await self._scan_misconfigurations(full_image, scan_id)

            # Perform license scanning
            license_results = await self._scan_licenses(full_image, scan_id)

            # Calculate risk assessment
            risk_score, risk_level = await self._calculate_risk_assessment(
                vuln_results, secret_results, misconfig_results
            )

            # Perform compliance checks
            compliance_status = await self._check_compliance(
                vuln_results, secret_results, misconfig_results, image_info
            )

            # Generate remediation summary
            remediation_summary = await self._generate_remediation_summary(
                vuln_results, secret_results, misconfig_results
            )

            scan_duration = (datetime.now(timezone.utc) - scan_start_time).total_seconds()

            # Get Trivy version
            trivy_version = await self._get_trivy_version()

            result = ComprehensiveScanResult(
                scan_id=scan_id,
                target=full_image,
                scan_type="image",
                scan_timestamp=scan_start_time,
                scan_duration=scan_duration,
                trivy_version=trivy_version,
                image_info=image_info,
                vulnerabilities=vuln_results,
                secrets=secret_results,
                misconfigurations=misconfig_results,
                licenses=license_results,
                risk_score=risk_score,
                risk_level=risk_level,
                compliance_status=compliance_status,
                remediation_summary=remediation_summary,
                success=True
            )

            # Update scan status
            self.active_scans[scan_id]["status"] = "completed"
            self.active_scans[scan_id]["duration"] = scan_duration

            self.logger.info(f"Image scan completed: {scan_id} ({scan_duration:.2f}s)")
            return result

        except Exception as e:
            self.logger.error(f"Image scan failed: {e}")

            # Update scan status
            self.active_scans[scan_id]["status"] = "failed"
            self.active_scans[scan_id]["error"] = str(e)

            return ComprehensiveScanResult(
                scan_id=scan_id,
                target=full_image,
                scan_type="image",
                scan_timestamp=scan_start_time,
                scan_duration=(datetime.now(timezone.utc) - scan_start_time).total_seconds(),
                trivy_version=await self._get_trivy_version(),
                success=False,
                error_message=str(e)
            )

    async def scan_dockerfile(self, dockerfile_path: Union[str, Path]) -> ComprehensiveScanResult:
        """Scan Dockerfile for security issues and compliance violations."""
        dockerfile_path = Path(dockerfile_path)
        scan_id = f"dockerfile_{hashlib.md5(str(dockerfile_path).encode()).hexdigest()}_{int(datetime.now().timestamp())}"

        self.logger.info(f"Scanning Dockerfile: {dockerfile_path}")
        scan_start_time = datetime.now(timezone.utc)

        try:
            # Track active scan
            self.active_scans[scan_id] = {
                "target": str(dockerfile_path),
                "type": "dockerfile",
                "start_time": scan_start_time,
                "status": "running"
            }

            # Scan with Trivy
            trivy_results = await self._run_trivy_scan("config", str(dockerfile_path))

            # Process results
            misconfig_results = await self._process_trivy_misconfigurations(trivy_results)

            # Perform custom Dockerfile analysis
            custom_issues = await self._analyze_dockerfile_custom(dockerfile_path)
            misconfig_results.extend(custom_issues)

            # Calculate risk assessment
            risk_score, risk_level = await self._calculate_risk_assessment([], [], misconfig_results)

            # Check compliance
            compliance_status = await self._check_dockerfile_compliance(dockerfile_path, misconfig_results)

            scan_duration = (datetime.now(timezone.utc) - scan_start_time).total_seconds()

            result = ComprehensiveScanResult(
                scan_id=scan_id,
                target=str(dockerfile_path),
                scan_type="dockerfile",
                scan_timestamp=scan_start_time,
                scan_duration=scan_duration,
                trivy_version=await self._get_trivy_version(),
                misconfigurations=misconfig_results,
                risk_score=risk_score,
                risk_level=risk_level,
                compliance_status=compliance_status,
                success=True
            )

            # Update scan status
            self.active_scans[scan_id]["status"] = "completed"
            self.active_scans[scan_id]["duration"] = scan_duration

            self.logger.info(f"Dockerfile scan completed: {scan_id}")
            return result

        except Exception as e:
            self.logger.error(f"Dockerfile scan failed: {e}")

            return ComprehensiveScanResult(
                scan_id=scan_id,
                target=str(dockerfile_path),
                scan_type="dockerfile",
                scan_timestamp=scan_start_time,
                scan_duration=(datetime.now(timezone.utc) - scan_start_time).total_seconds(),
                trivy_version=await self._get_trivy_version(),
                success=False,
                error_message=str(e)
            )

    async def _get_image_info(self, image_name: str) -> Optional[ContainerImage]:
        """Get detailed image information."""
        try:
            if not self.docker_client:
                return None

            image = self.docker_client.images.get(image_name)

            return ContainerImage(
                name=image_name.split(':')[0],
                tag=image_name.split(':')[1] if ':' in image_name else 'latest',
                digest=image.id,
                size=image.attrs.get('Size'),
                created=datetime.fromisoformat(image.attrs['Created'].replace('Z', '+00:00')),
                os=image.attrs.get('Os'),
                architecture=image.attrs.get('Architecture'),
                layers=[layer['digest'] for layer in image.attrs.get('RootFS', {}).get('Layers', [])],
                labels=image.attrs.get('Config', {}).get('Labels') or {}
            )

        except Exception as e:
            self.logger.warning(f"Failed to get image info: {e}")
            return None

    async def _scan_vulnerabilities(self, target: str, scan_id: str) -> List[VulnerabilityResult]:
        """Scan for vulnerabilities using Trivy."""
        try:
            results = await self._run_trivy_scan("image", target, security_checks=["vuln"])
            return await self._process_trivy_vulnerabilities(results)
        except Exception as e:
            self.logger.error(f"Vulnerability scan failed: {e}")
            return []

    async def _scan_secrets(self, target: str, scan_id: str) -> List[SecretResult]:
        """Scan for secrets using Trivy."""
        try:
            results = await self._run_trivy_scan("image", target, security_checks=["secret"])
            return await self._process_trivy_secrets(results)
        except Exception as e:
            self.logger.error(f"Secret scan failed: {e}")
            return []

    async def _scan_misconfigurations(self, target: str, scan_id: str) -> List[MisconfigurationResult]:
        """Scan for misconfigurations using Trivy."""
        try:
            results = await self._run_trivy_scan("image", target, security_checks=["config"])
            return await self._process_trivy_misconfigurations(results)
        except Exception as e:
            self.logger.error(f"Misconfiguration scan failed: {e}")
            return []

    async def _scan_licenses(self, target: str, scan_id: str) -> List[Dict[str, Any]]:
        """Scan for licenses using Trivy."""
        try:
            results = await self._run_trivy_scan("image", target, security_checks=["license"])
            return results.get("Results", [{}])[0].get("Licenses", [])
        except Exception as e:
            self.logger.error(f"License scan failed: {e}")
            return []

    async def _run_trivy_scan(
        self,
        scan_type: str,
        target: str,
        security_checks: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Run Trivy scan with specified configuration."""
        security_checks = security_checks or self.config.security_checks

        # Build command
        cmd = [
            self.config.trivy_path,
            scan_type,
            "--format", "json",
            "--security-checks", ",".join(security_checks),
            "--severity", ",".join(self.config.severity_levels)
        ]

        # Add cache directory
        if self.config.cache_dir:
            cmd.extend(["--cache-dir", self.config.cache_dir])

        # Add timeout
        cmd.extend(["--timeout", f"{self.config.scan_timeout}s"])

        # Add compliance checks
        if self.config.enable_compliance_checks and scan_type == "config":
            for framework in self.config.compliance_frameworks:
                if framework in ["docker-cis", "k8s-cis"]:
                    cmd.extend(["--policy", framework])

        # Add target
        cmd.append(target)

        self.logger.debug(f"Running Trivy command: {' '.join(cmd)}")

        # Execute scan
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=self.config.scan_timeout
        )

        if process.returncode != 0:
            error_msg = stderr.decode('utf-8')
            self.logger.error(f"Trivy scan failed: {error_msg}")
            raise Exception(f"Trivy scan failed: {error_msg}")

        # Parse JSON output
        try:
            return json.loads(stdout.decode('utf-8'))
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Trivy output: {e}")
            raise Exception(f"Failed to parse Trivy output: {e}")

    async def _process_trivy_vulnerabilities(self, trivy_results: Dict[str, Any]) -> List[VulnerabilityResult]:
        """Process Trivy vulnerability results."""
        vulnerabilities = []

        for result in trivy_results.get("Results", []):
            for vuln in result.get("Vulnerabilities", []):
                # Extract CVSS information
                cvss_v2_score = None
                cvss_v3_score = None
                cvss_v2_vector = None
                cvss_v3_vector = None

                if "CVSS" in vuln:
                    cvss_data = vuln["CVSS"]
                    if isinstance(cvss_data, dict):
                        for vendor, data in cvss_data.items():
                            if "V2Score" in data:
                                cvss_v2_score = data["V2Score"]
                            if "V3Score" in data:
                                cvss_v3_score = data["V3Score"]
                            if "V2Vector" in data:
                                cvss_v2_vector = data["V2Vector"]
                            if "V3Vector" in data:
                                cvss_v3_vector = data["V3Vector"]

                # Map to compliance violations
                compliance_violations = await self._map_vulnerability_to_compliance(vuln)

                # Determine fix urgency
                fix_urgency = self._determine_fix_urgency(vuln.get("Severity", "UNKNOWN"))

                vulnerability = VulnerabilityResult(
                    vulnerability_id=vuln.get("VulnerabilityID", ""),
                    pkg_name=vuln.get("PkgName", ""),
                    pkg_type=vuln.get("PkgType", ""),
                    installed_version=vuln.get("InstalledVersion", ""),
                    fixed_version=vuln.get("FixedVersion"),
                    severity=vuln.get("Severity", "UNKNOWN"),
                    title=vuln.get("Title", ""),
                    description=vuln.get("Description", ""),
                    cvss_v2_score=cvss_v2_score,
                    cvss_v3_score=cvss_v3_score,
                    cvss_v2_vector=cvss_v2_vector,
                    cvss_v3_vector=cvss_v3_vector,
                    cwe_ids=vuln.get("CweIDs", []),
                    cve_references=vuln.get("References", []),
                    compliance_violations=compliance_violations,
                    fix_available=vuln.get("FixedVersion") is not None,
                    fix_urgency=fix_urgency,
                    estimated_fix_time=self._estimate_fix_time(vuln),
                    published_date=self._parse_date(vuln.get("PublishedDate")),
                    last_modified_date=self._parse_date(vuln.get("LastModifiedDate"))
                )

                vulnerabilities.append(vulnerability)

        return vulnerabilities

    async def _process_trivy_secrets(self, trivy_results: Dict[str, Any]) -> List[SecretResult]:
        """Process Trivy secret scanning results."""
        secrets = []

        for result in trivy_results.get("Results", []):
            for secret in result.get("Secrets", []):
                # Classify secret type
                secret_type = self._classify_secret_type(secret.get("Title", ""))

                # Determine compliance violations
                compliance_violations = await self._map_secret_to_compliance(secret, secret_type)

                secret_result = SecretResult(
                    secret_id=f"secret_{len(secrets)}",
                    title=secret.get("Title", ""),
                    severity=secret.get("Severity", "MEDIUM"),
                    category=secret.get("Category", ""),
                    match=secret.get("Match", ""),
                    file_path=result.get("Target", ""),
                    line_number=secret.get("StartLine", 0),
                    secret_type=secret_type,
                    confidence=self._determine_secret_confidence(secret),
                    code_snippet=secret.get("Code", {}).get("Lines", [{}])[0].get("Content", ""),
                    compliance_violations=compliance_violations,
                    data_classification=self._classify_secret_data(secret_type),
                    remediation_guidance=self._get_secret_remediation(secret_type),
                    revocation_required=self._requires_revocation(secret_type)
                )

                secrets.append(secret_result)

        return secrets

    async def _process_trivy_misconfigurations(self, trivy_results: Dict[str, Any]) -> List[MisconfigurationResult]:
        """Process Trivy misconfiguration results."""
        misconfigurations = []

        for result in trivy_results.get("Results", []):
            for misconfig in result.get("Misconfigurations", []):
                # Map to compliance frameworks
                compliance_frameworks = await self._map_misconfig_to_compliance(misconfig)

                misconfig_result = MisconfigurationResult(
                    check_id=misconfig.get("ID", ""),
                    title=misconfig.get("Title", ""),
                    description=misconfig.get("Description", ""),
                    severity=misconfig.get("Severity", "MEDIUM"),
                    message=misconfig.get("Message", ""),
                    file_path=result.get("Target", ""),
                    line_number=misconfig.get("CauseMetadata", {}).get("StartLine"),
                    compliance_frameworks=compliance_frameworks,
                    resolution=misconfig.get("Resolution", ""),
                    references=misconfig.get("References", [])
                )

                misconfigurations.append(misconfig_result)

        return misconfigurations

    async def _calculate_risk_assessment(
        self,
        vulnerabilities: List[VulnerabilityResult],
        secrets: List[SecretResult],
        misconfigurations: List[MisconfigurationResult]
    ) -> tuple[float, str]:
        """Calculate comprehensive risk assessment."""
        # Vulnerability risk scoring
        vuln_scores = {
            "CRITICAL": 10,
            "HIGH": 7,
            "MEDIUM": 4,
            "LOW": 2,
            "UNKNOWN": 1
        }

        vuln_risk = sum(vuln_scores.get(vuln.severity, 1) for vuln in vulnerabilities)

        # Secret risk scoring
        secret_scores = {
            "CRITICAL": 9,
            "HIGH": 6,
            "MEDIUM": 3,
            "LOW": 1
        }

        secret_risk = sum(secret_scores.get(secret.severity, 1) for secret in secrets)

        # Misconfiguration risk scoring
        misconfig_scores = {
            "CRITICAL": 8,
            "HIGH": 5,
            "MEDIUM": 3,
            "LOW": 1
        }

        misconfig_risk = sum(misconfig_scores.get(misconfig.severity, 1) for misconfig in misconfigurations)

        # Calculate weighted total
        total_risk = (vuln_risk * 0.5) + (secret_risk * 0.3) + (misconfig_risk * 0.2)

        # Normalize to 0-100 scale
        max_items = max(len(vulnerabilities), len(secrets), len(misconfigurations), 1)
        normalized_risk = min((total_risk / (max_items * 10)) * 100, 100)

        # Determine risk level
        if normalized_risk >= 80:
            risk_level = "CRITICAL"
        elif normalized_risk >= 60:
            risk_level = "HIGH"
        elif normalized_risk >= 30:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        return round(normalized_risk, 2), risk_level

    async def _check_compliance(
        self,
        vulnerabilities: List[VulnerabilityResult],
        secrets: List[SecretResult],
        misconfigurations: List[MisconfigurationResult],
        image_info: Optional[ContainerImage]
    ) -> Dict[str, Any]:
        """Check compliance with various frameworks."""
        compliance_status = {}

        for framework in self.config.compliance_frameworks:
            status = await self._check_framework_compliance(
                framework, vulnerabilities, secrets, misconfigurations, image_info
            )
            compliance_status[framework] = status

        return compliance_status

    async def _check_framework_compliance(
        self,
        framework: str,
        vulnerabilities: List[VulnerabilityResult],
        secrets: List[SecretResult],
        misconfigurations: List[MisconfigurationResult],
        image_info: Optional[ContainerImage]
    ) -> Dict[str, Any]:
        """Check compliance with a specific framework."""
        violations = []
        score = 100.0

        # Framework-specific compliance logic
        if framework == "docker-cis":
            violations.extend(await self._check_docker_cis_compliance(
                vulnerabilities, secrets, misconfigurations, image_info
            ))
        elif framework == "k8s-cis":
            violations.extend(await self._check_k8s_cis_compliance(
                misconfigurations
            ))
        elif framework in ["k8s-pss-baseline", "k8s-pss-restricted"]:
            violations.extend(await self._check_k8s_pss_compliance(
                framework, misconfigurations
            ))

        # Calculate compliance score
        if violations:
            score = max(0, 100 - (len(violations) * 10))

        return {
            "score": score,
            "violations": violations,
            "compliant": len(violations) == 0,
            "framework_version": self.compliance_mappings.get(framework, {}).get("version", "unknown")
        }

    async def generate_comprehensive_report(
        self,
        scan_result: ComprehensiveScanResult,
        output_formats: Optional[List[str]] = None
    ) -> Dict[str, str]:
        """Generate comprehensive security reports."""
        output_formats = output_formats or self.config.output_formats
        reports = {}

        for format_type in output_formats:
            if format_type == "json":
                reports["json"] = json.dumps(asdict(scan_result), indent=2, default=str)
            elif format_type == "sarif":
                reports["sarif"] = await self._generate_sarif_report(scan_result)
            elif format_type == "table":
                reports["table"] = await self._generate_table_report(scan_result)
            elif format_type == "html":
                reports["html"] = await self._generate_html_report(scan_result)

        return reports

    # Additional helper methods would be implemented here for:
    # - _get_trivy_version
    # - _map_vulnerability_to_compliance
    # - _determine_fix_urgency
    # - _estimate_fix_time
    # - _parse_date
    # - _classify_secret_type
    # - _map_secret_to_compliance
    # - _determine_secret_confidence
    # - _classify_secret_data
    # - _get_secret_remediation
    # - _requires_revocation
    # - _map_misconfig_to_compliance
    # - _analyze_dockerfile_custom
    # - _check_dockerfile_compliance
    # - _check_docker_cis_compliance
    # - _check_k8s_cis_compliance
    # - _check_k8s_pss_compliance
    # - _generate_remediation_summary
    # - _generate_sarif_report
    # - _generate_table_report
    # - _generate_html_report


async def main():
    """Main CLI interface for enhanced Trivy integration."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Enhanced Trivy Integration")
    parser.add_argument("target", help="Target to scan (image name, dockerfile path, etc.)")
    parser.add_argument("--scan-type", choices=["image", "dockerfile", "filesystem"],
                       default="image", help="Type of scan to perform")
    parser.add_argument("--trivy-path", help="Path to Trivy executable")
    parser.add_argument("--cache-dir", help="Trivy cache directory")
    parser.add_argument("--severity", nargs="+",
                       choices=["CRITICAL", "HIGH", "MEDIUM", "LOW"],
                       default=["CRITICAL", "HIGH", "MEDIUM", "LOW"],
                       help="Severity levels to include")
    parser.add_argument("--security-checks", nargs="+",
                       choices=["vuln", "secret", "config", "license"],
                       default=["vuln", "secret", "config"],
                       help="Security checks to perform")
    parser.add_argument("--compliance", nargs="+",
                       choices=["docker-cis", "k8s-cis", "k8s-pss-baseline", "k8s-pss-restricted"],
                       help="Compliance frameworks to check")
    parser.add_argument("--output", help="Output directory for reports")
    parser.add_argument("--formats", nargs="+",
                       choices=["json", "sarif", "table", "html"],
                       default=["json"],
                       help="Report output formats")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Create configuration
    config = EnhancedTrivyConfig(
        trivy_path=args.trivy_path,
        cache_dir=args.cache_dir,
        severity_levels=args.severity,
        security_checks=args.security_checks,
        compliance_frameworks=args.compliance or [],
        output_formats=args.formats
    )

    # Initialize scanner
    scanner = EnhancedTrivyIntegration(config)

    if not await scanner.initialize():
        print("Failed to initialize Trivy scanner")
        exit(1)

    try:
        # Perform scan based on type
        if args.scan_type == "image":
            result = await scanner.scan_image(args.target)
        elif args.scan_type == "dockerfile":
            result = await scanner.scan_dockerfile(args.target)
        else:
            print(f"Scan type {args.scan_type} not yet implemented")
            exit(1)

        # Generate reports
        reports = await scanner.generate_comprehensive_report(result, args.formats)

        # Save reports
        if args.output:
            output_dir = Path(args.output)
            output_dir.mkdir(exist_ok=True)

            for format_type, content in reports.items():
                output_file = output_dir / f"trivy_report.{format_type}"
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(content)
                print(f"Report saved: {output_file}")
        else:
            print(reports.get("json", json.dumps(asdict(result), indent=2, default=str)))

        # Print summary
        if result.success:
            print(f"\nScan Summary:")
            print(f"Vulnerabilities: {len(result.vulnerabilities)}")
            print(f"Secrets: {len(result.secrets)}")
            print(f"Misconfigurations: {len(result.misconfigurations)}")
            print(f"Risk Level: {result.risk_level} ({result.risk_score:.1f}/100)")

            # Compliance summary
            if result.compliance_status:
                print(f"\nCompliance Status:")
                for framework, status in result.compliance_status.items():
                    compliance_status = "✓ PASS" if status["compliant"] else "✗ FAIL"
                    print(f"  {framework}: {compliance_status} ({status['score']:.1f}%)")
        else:
            print(f"Scan failed: {result.error_message}")
            exit(1)

    except Exception as e:
        print(f"Scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())