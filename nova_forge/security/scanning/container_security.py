"""
Container Security Scanning for Nova Forge

This module provides comprehensive container security scanning using Trivy,
Docker security best practices validation, and runtime security monitoring.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import yaml
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
import docker
import re


@dataclass
class ContainerSecurityConfig:
    """Container security scanning configuration."""
    trivy_path: Optional[str] = None
    docker_socket: str = "/var/run/docker.sock"
    registry_credentials: Optional[Dict[str, str]] = None
    scan_timeout: int = 1800  # 30 minutes
    severity_threshold: str = "LOW"  # LOW, MEDIUM, HIGH, CRITICAL
    include_dev_dependencies: bool = False
    output_format: str = "json"  # json, table, sarif
    cache_dir: Optional[str] = None
    db_repository: str = "ghcr.io/aquasecurity/trivy-db"


@dataclass
class ContainerVulnerability:
    """Represents a container vulnerability."""
    vulnerability_id: str
    pkg_name: str
    installed_version: str
    fixed_version: str
    severity: str
    title: str
    description: str
    references: List[str]
    cvss: Optional[Dict[str, Any]] = None
    cwe_ids: List[str] = None
    published_date: Optional[str] = None
    last_modified_date: Optional[str] = None

    def __post_init__(self):
        if self.references is None:
            self.references = []
        if self.cwe_ids is None:
            self.cwe_ids = []


@dataclass
class DockerfileIssue:
    """Represents a Dockerfile security issue."""
    rule_id: str
    title: str
    description: str
    severity: str
    line_number: int
    instruction: str
    remediation: str
    compliance_frameworks: List[str] = None

    def __post_init__(self):
        if self.compliance_frameworks is None:
            self.compliance_frameworks = []


@dataclass
class ContainerScanResult:
    """Container security scan result."""
    target: str
    scan_type: str  # image, dockerfile, filesystem
    scan_timestamp: datetime
    vulnerabilities: List[ContainerVulnerability]
    dockerfile_issues: List[DockerfileIssue]
    secrets: List[Dict[str, Any]]
    misconfigurations: List[Dict[str, Any]]
    metadata: Dict[str, Any]


class ContainerSecurityScanner:
    """
    Comprehensive container security scanner using Trivy and custom checks.

    Provides vulnerability scanning, Dockerfile analysis, secret detection,
    and runtime security monitoring for containerized applications.
    """

    def __init__(self, config: ContainerSecurityConfig):
        """Initialize container security scanner."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.docker_client = None

        # Initialize Docker client
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            self.logger.warning(f"Failed to initialize Docker client: {e}")

        # Dockerfile security rules
        self.dockerfile_rules = self._get_dockerfile_security_rules()

        # Container runtime security policies
        self.runtime_policies = self._get_runtime_security_policies()

    def _get_dockerfile_security_rules(self) -> List[Dict[str, Any]]:
        """Get Dockerfile security rules."""
        return [
            {
                "id": "DF001",
                "title": "Running as root user",
                "description": "Container is running as root, which poses security risks",
                "severity": "HIGH",
                "pattern": r"^USER\s+root\s*$|^USER\s+0\s*$",
                "remediation": "Use a non-root user: USER 1001 or USER appuser",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            },
            {
                "id": "DF002",
                "title": "No USER instruction",
                "description": "Dockerfile doesn't specify a user, defaulting to root",
                "severity": "MEDIUM",
                "pattern": None,  # Special rule - checked by absence
                "remediation": "Add USER instruction to run as non-root",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            },
            {
                "id": "DF003",
                "title": "Using latest tag",
                "description": "Using 'latest' tag for base image, which is not deterministic",
                "severity": "MEDIUM",
                "pattern": r"FROM\s+[^:\s]+:latest|FROM\s+[^:\s]+\s*$",
                "remediation": "Use specific version tags: FROM ubuntu:20.04",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF004",
                "title": "Privileged ports exposed",
                "description": "Exposing privileged ports (< 1024)",
                "severity": "MEDIUM",
                "pattern": r"EXPOSE\s+([1-9]|[1-9][0-9]|[1-9][0-9][0-9]|10[0-1][0-9]|102[0-3])\b",
                "remediation": "Use non-privileged ports (>= 1024)",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF005",
                "title": "Package manager cache not cleaned",
                "description": "Package manager cache is not cleaned, increasing image size",
                "severity": "LOW",
                "pattern": r"(apt-get|yum|apk)\s+install.*(?!.*&&.*rm\s+-rf)",
                "remediation": "Clean package cache: && rm -rf /var/lib/apt/lists/*",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF006",
                "title": "Secrets in environment variables",
                "description": "Potential secrets in ENV instructions",
                "severity": "HIGH",
                "pattern": r"ENV\s+.*(?i)(password|secret|key|token|credential).*=",
                "remediation": "Use Docker secrets or external secret management",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            },
            {
                "id": "DF007",
                "title": "Using ADD instead of COPY",
                "description": "ADD instruction has additional features that may be exploited",
                "severity": "LOW",
                "pattern": r"ADD\s+(?!.*\.tar|.*\.zip)",
                "remediation": "Use COPY instead of ADD for simple file copying",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF008",
                "title": "No HEALTHCHECK instruction",
                "description": "Missing health check instruction",
                "severity": "LOW",
                "pattern": None,  # Special rule - checked by absence
                "remediation": "Add HEALTHCHECK instruction for container monitoring",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF009",
                "title": "Curl in container",
                "description": "Curl installed in production container",
                "severity": "MEDIUM",
                "pattern": r"(apt-get|yum|apk).*install.*curl",
                "remediation": "Remove curl from production images or use multi-stage builds",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "DF010",
                "title": "SSH service in container",
                "description": "SSH service detected in container",
                "severity": "HIGH",
                "pattern": r"(ssh|openssh-server|sshd)",
                "remediation": "Use docker exec instead of SSH for debugging",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            }
        ]

    def _get_runtime_security_policies(self) -> List[Dict[str, Any]]:
        """Get container runtime security policies."""
        return [
            {
                "id": "RT001",
                "title": "Privileged container",
                "description": "Container running in privileged mode",
                "severity": "CRITICAL",
                "check": "privileged",
                "remediation": "Remove --privileged flag",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            },
            {
                "id": "RT002",
                "title": "Host network mode",
                "description": "Container using host network mode",
                "severity": "HIGH",
                "check": "host_network",
                "remediation": "Use bridge network instead of host network",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "RT003",
                "title": "Host PID namespace",
                "description": "Container sharing host PID namespace",
                "severity": "HIGH",
                "check": "host_pid",
                "remediation": "Remove --pid=host",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "RT004",
                "title": "Host IPC namespace",
                "description": "Container sharing host IPC namespace",
                "severity": "MEDIUM",
                "check": "host_ipc",
                "remediation": "Remove --ipc=host",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "RT005",
                "title": "Insecure capabilities",
                "description": "Container has dangerous capabilities",
                "severity": "HIGH",
                "check": "capabilities",
                "remediation": "Drop dangerous capabilities",
                "compliance": ["CIS_DOCKER", "NIST_SP_800_190"]
            },
            {
                "id": "RT006",
                "title": "Writable root filesystem",
                "description": "Container has writable root filesystem",
                "severity": "MEDIUM",
                "check": "read_only_fs",
                "remediation": "Use --read-only flag",
                "compliance": ["CIS_DOCKER"]
            },
            {
                "id": "RT007",
                "title": "No resource limits",
                "description": "Container has no CPU/memory limits",
                "severity": "MEDIUM",
                "check": "resource_limits",
                "remediation": "Set --memory and --cpus limits",
                "compliance": ["CIS_DOCKER"]
            }
        ]

    async def scan_image(
        self,
        image_name: str,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> ContainerScanResult:
        """
        Scan container image for vulnerabilities and misconfigurations.

        Args:
            image_name: Name/tag of the container image
            scan_options: Additional scanning options

        Returns:
            ContainerScanResult with findings
        """
        self.logger.info(f"Starting container image scan: {image_name}")
        scan_options = scan_options or {}

        try:
            # Run Trivy vulnerability scan
            vulnerabilities = await self._scan_image_vulnerabilities(image_name, scan_options)

            # Scan for secrets
            secrets = await self._scan_image_secrets(image_name, scan_options)

            # Scan for misconfigurations
            misconfigurations = await self._scan_image_misconfigurations(image_name, scan_options)

            # Get image metadata
            metadata = await self._get_image_metadata(image_name)

            return ContainerScanResult(
                target=image_name,
                scan_type="image",
                scan_timestamp=datetime.now(timezone.utc),
                vulnerabilities=vulnerabilities,
                dockerfile_issues=[],  # Not applicable for image scan
                secrets=secrets,
                misconfigurations=misconfigurations,
                metadata=metadata
            )

        except Exception as e:
            self.logger.error(f"Image scan failed: {e}")
            raise

    async def scan_dockerfile(
        self,
        dockerfile_path: Union[str, Path],
        scan_options: Optional[Dict[str, Any]] = None
    ) -> ContainerScanResult:
        """
        Scan Dockerfile for security issues and best practices.

        Args:
            dockerfile_path: Path to Dockerfile
            scan_options: Additional scanning options

        Returns:
            ContainerScanResult with findings
        """
        dockerfile_path = Path(dockerfile_path)
        self.logger.info(f"Starting Dockerfile scan: {dockerfile_path}")
        scan_options = scan_options or {}

        try:
            # Analyze Dockerfile
            dockerfile_issues = await self._analyze_dockerfile(dockerfile_path)

            # Scan for secrets in Dockerfile
            secrets = await self._scan_dockerfile_secrets(dockerfile_path)

            return ContainerScanResult(
                target=str(dockerfile_path),
                scan_type="dockerfile",
                scan_timestamp=datetime.now(timezone.utc),
                vulnerabilities=[],  # Not applicable for Dockerfile scan
                dockerfile_issues=dockerfile_issues,
                secrets=secrets,
                misconfigurations=[],
                metadata={"file_size": dockerfile_path.stat().st_size}
            )

        except Exception as e:
            self.logger.error(f"Dockerfile scan failed: {e}")
            raise

    async def scan_running_container(
        self,
        container_id: str,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> ContainerScanResult:
        """
        Scan running container for runtime security issues.

        Args:
            container_id: Container ID or name
            scan_options: Additional scanning options

        Returns:
            ContainerScanResult with findings
        """
        self.logger.info(f"Starting running container scan: {container_id}")
        scan_options = scan_options or {}

        try:
            if not self.docker_client:
                raise Exception("Docker client not available")

            # Get container object
            container = self.docker_client.containers.get(container_id)

            # Scan container filesystem
            vulnerabilities = await self._scan_container_filesystem(container)

            # Check runtime security configuration
            misconfigurations = await self._check_runtime_security(container)

            # Scan for runtime secrets
            secrets = await self._scan_container_secrets(container)

            # Get container metadata
            metadata = self._get_container_metadata(container)

            return ContainerScanResult(
                target=container_id,
                scan_type="runtime",
                scan_timestamp=datetime.now(timezone.utc),
                vulnerabilities=vulnerabilities,
                dockerfile_issues=[],
                secrets=secrets,
                misconfigurations=misconfigurations,
                metadata=metadata
            )

        except Exception as e:
            self.logger.error(f"Container scan failed: {e}")
            raise

    async def _scan_image_vulnerabilities(
        self,
        image_name: str,
        scan_options: Dict[str, Any]
    ) -> List[ContainerVulnerability]:
        """Scan image for vulnerabilities using Trivy."""
        vulnerabilities = []

        try:
            # Find Trivy executable
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                self.logger.warning("Trivy not found, skipping vulnerability scan")
                return vulnerabilities

            # Build Trivy command
            cmd = [
                str(trivy_path),
                "image",
                "--format", "json",
                "--severity", f"{self.config.severity_threshold},HIGH,CRITICAL",
                "--timeout", str(self.config.scan_timeout)
            ]

            # Add cache directory if specified
            if self.config.cache_dir:
                cmd.extend(["--cache-dir", self.config.cache_dir])

            # Add registry credentials if needed
            if self.config.registry_credentials:
                username = self.config.registry_credentials.get("username")
                password = self.config.registry_credentials.get("password")
                if username and password:
                    cmd.extend(["--username", username, "--password", password])

            # Skip dev dependencies if configured
            if not self.config.include_dev_dependencies:
                cmd.append("--skip-db-update")

            cmd.append(image_name)

            # Execute Trivy scan
            self.logger.debug(f"Running Trivy: {' '.join(cmd)}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.scan_timeout
            )

            if process.returncode == 0:
                # Parse Trivy output
                trivy_data = json.loads(stdout.decode('utf-8'))
                vulnerabilities = self._parse_trivy_vulnerabilities(trivy_data)
            else:
                self.logger.error(f"Trivy scan failed: {stderr.decode('utf-8')}")

        except Exception as e:
            self.logger.error(f"Vulnerability scan failed: {e}")

        return vulnerabilities

    async def _scan_image_secrets(
        self,
        image_name: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Scan image for secrets using Trivy."""
        secrets = []

        try:
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                return secrets

            cmd = [
                str(trivy_path),
                "image",
                "--scanners", "secret",
                "--format", "json",
                image_name
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                trivy_data = json.loads(stdout.decode('utf-8'))
                secrets = self._parse_trivy_secrets(trivy_data)

        except Exception as e:
            self.logger.error(f"Secret scan failed: {e}")

        return secrets

    async def _scan_image_misconfigurations(
        self,
        image_name: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Scan image for misconfigurations using Trivy."""
        misconfigurations = []

        try:
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                return misconfigurations

            cmd = [
                str(trivy_path),
                "image",
                "--scanners", "config",
                "--format", "json",
                image_name
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                trivy_data = json.loads(stdout.decode('utf-8'))
                misconfigurations = self._parse_trivy_misconfigurations(trivy_data)

        except Exception as e:
            self.logger.error(f"Misconfiguration scan failed: {e}")

        return misconfigurations

    async def _analyze_dockerfile(self, dockerfile_path: Path) -> List[DockerfileIssue]:
        """Analyze Dockerfile for security issues."""
        issues = []

        try:
            with open(dockerfile_path, 'r') as f:
                content = f.read()

            lines = content.split('\n')
            has_user_instruction = False
            has_healthcheck = False

            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                # Check each rule
                for rule in self.dockerfile_rules:
                    if rule["pattern"]:
                        if re.search(rule["pattern"], line, re.IGNORECASE):
                            issue = DockerfileIssue(
                                rule_id=rule["id"],
                                title=rule["title"],
                                description=rule["description"],
                                severity=rule["severity"],
                                line_number=line_num,
                                instruction=line,
                                remediation=rule["remediation"],
                                compliance_frameworks=rule["compliance"]
                            )
                            issues.append(issue)

                # Track special instructions
                if line.upper().startswith('USER '):
                    has_user_instruction = True
                if line.upper().startswith('HEALTHCHECK '):
                    has_healthcheck = True

            # Check for missing instructions
            if not has_user_instruction:
                issues.append(DockerfileIssue(
                    rule_id="DF002",
                    title="No USER instruction",
                    description="Dockerfile doesn't specify a user, defaulting to root",
                    severity="MEDIUM",
                    line_number=0,
                    instruction="<missing>",
                    remediation="Add USER instruction to run as non-root",
                    compliance_frameworks=["CIS_DOCKER", "NIST_SP_800_190"]
                ))

            if not has_healthcheck:
                issues.append(DockerfileIssue(
                    rule_id="DF008",
                    title="No HEALTHCHECK instruction",
                    description="Missing health check instruction",
                    severity="LOW",
                    line_number=0,
                    instruction="<missing>",
                    remediation="Add HEALTHCHECK instruction for container monitoring",
                    compliance_frameworks=["CIS_DOCKER"]
                ))

        except Exception as e:
            self.logger.error(f"Dockerfile analysis failed: {e}")

        return issues

    async def _scan_dockerfile_secrets(self, dockerfile_path: Path) -> List[Dict[str, Any]]:
        """Scan Dockerfile for secrets."""
        secrets = []

        try:
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                return secrets

            cmd = [
                str(trivy_path),
                "config",
                "--scanners", "secret",
                "--format", "json",
                str(dockerfile_path)
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                trivy_data = json.loads(stdout.decode('utf-8'))
                secrets = self._parse_trivy_secrets(trivy_data)

        except Exception as e:
            self.logger.error(f"Dockerfile secret scan failed: {e}")

        return secrets

    async def _scan_container_filesystem(self, container) -> List[ContainerVulnerability]:
        """Scan running container filesystem for vulnerabilities."""
        vulnerabilities = []

        try:
            trivy_path = await self._find_trivy_executable()
            if not trivy_path:
                return vulnerabilities

            # Export container filesystem
            with tempfile.TemporaryDirectory() as temp_dir:
                export_path = Path(temp_dir) / "container.tar"

                # Export container
                with open(export_path, 'wb') as f:
                    for chunk in container.export():
                        f.write(chunk)

                # Scan exported filesystem
                cmd = [
                    str(trivy_path),
                    "fs",
                    "--format", "json",
                    str(export_path)
                ]

                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )

                stdout, stderr = await process.communicate()

                if process.returncode == 0:
                    trivy_data = json.loads(stdout.decode('utf-8'))
                    vulnerabilities = self._parse_trivy_vulnerabilities(trivy_data)

        except Exception as e:
            self.logger.error(f"Container filesystem scan failed: {e}")

        return vulnerabilities

    async def _check_runtime_security(self, container) -> List[Dict[str, Any]]:
        """Check runtime security configuration."""
        misconfigurations = []

        try:
            # Get container configuration
            config = container.attrs.get('Config', {})
            host_config = container.attrs.get('HostConfig', {})

            # Check each runtime policy
            for policy in self.runtime_policies:
                check_type = policy["check"]
                violation = False

                if check_type == "privileged":
                    violation = host_config.get('Privileged', False)

                elif check_type == "host_network":
                    violation = host_config.get('NetworkMode') == 'host'

                elif check_type == "host_pid":
                    violation = host_config.get('PidMode') == 'host'

                elif check_type == "host_ipc":
                    violation = host_config.get('IpcMode') == 'host'

                elif check_type == "capabilities":
                    cap_add = host_config.get('CapAdd', []) or []
                    dangerous_caps = ['SYS_ADMIN', 'NET_ADMIN', 'SYS_MODULE']
                    violation = any(cap in cap_add for cap in dangerous_caps)

                elif check_type == "read_only_fs":
                    violation = not host_config.get('ReadonlyRootfs', False)

                elif check_type == "resource_limits":
                    memory = host_config.get('Memory', 0)
                    cpu_quota = host_config.get('CpuQuota', 0)
                    violation = memory == 0 and cpu_quota == 0

                if violation:
                    misconfigurations.append({
                        "id": policy["id"],
                        "title": policy["title"],
                        "description": policy["description"],
                        "severity": policy["severity"],
                        "remediation": policy["remediation"],
                        "compliance": policy["compliance"]
                    })

        except Exception as e:
            self.logger.error(f"Runtime security check failed: {e}")

        return misconfigurations

    async def _scan_container_secrets(self, container) -> List[Dict[str, Any]]:
        """Scan running container for secrets."""
        secrets = []

        try:
            # Check environment variables for secrets
            config = container.attrs.get('Config', {})
            env_vars = config.get('Env', [])

            secret_patterns = [
                (r'(?i)(password|pwd)', 'password'),
                (r'(?i)(secret|key)', 'secret_key'),
                (r'(?i)(token|auth)', 'auth_token'),
                (r'(?i)(credential|cred)', 'credential'),
                (r'(?i)(api[_-]?key)', 'api_key'),
            ]

            for env_var in env_vars:
                if '=' in env_var:
                    key, value = env_var.split('=', 1)
                    for pattern, secret_type in secret_patterns:
                        if re.search(pattern, key) and len(value) > 5:
                            secrets.append({
                                "type": secret_type,
                                "location": f"env:{key}",
                                "value": value[:10] + "..." if len(value) > 10 else value,
                                "severity": "HIGH"
                            })

        except Exception as e:
            self.logger.error(f"Container secret scan failed: {e}")

        return secrets

    async def _get_image_metadata(self, image_name: str) -> Dict[str, Any]:
        """Get container image metadata."""
        metadata = {}

        try:
            if self.docker_client:
                image = self.docker_client.images.get(image_name)
                metadata = {
                    "id": image.id,
                    "tags": image.tags,
                    "size": image.attrs.get('Size', 0),
                    "created": image.attrs.get('Created'),
                    "architecture": image.attrs.get('Architecture'),
                    "os": image.attrs.get('Os'),
                    "config": image.attrs.get('Config', {}),
                    "layers": len(image.history())
                }

        except Exception as e:
            self.logger.debug(f"Failed to get image metadata: {e}")

        return metadata

    def _get_container_metadata(self, container) -> Dict[str, Any]:
        """Get running container metadata."""
        try:
            attrs = container.attrs
            return {
                "id": attrs.get('Id'),
                "name": attrs.get('Name'),
                "status": attrs.get('State', {}).get('Status'),
                "created": attrs.get('Created'),
                "image": attrs.get('Config', {}).get('Image'),
                "command": attrs.get('Config', {}).get('Cmd'),
                "ports": attrs.get('NetworkSettings', {}).get('Ports', {}),
                "mounts": attrs.get('Mounts', [])
            }
        except Exception as e:
            self.logger.debug(f"Failed to get container metadata: {e}")
            return {}

    async def _find_trivy_executable(self) -> Optional[Path]:
        """Find Trivy executable path."""
        if self.config.trivy_path and Path(self.config.trivy_path).exists():
            return Path(self.config.trivy_path)

        # Try common locations
        possible_paths = [
            "trivy",
            "/usr/local/bin/trivy",
            "/usr/bin/trivy",
            "/opt/trivy/trivy",
            "C:\\Program Files\\trivy\\trivy.exe"
        ]

        for path in possible_paths:
            try:
                result = await asyncio.create_subprocess_exec(
                    path, "--version",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL
                )
                await result.wait()
                if result.returncode == 0:
                    return Path(path)
            except:
                continue

        return None

    def _parse_trivy_vulnerabilities(self, trivy_data: Dict[str, Any]) -> List[ContainerVulnerability]:
        """Parse Trivy vulnerability output."""
        vulnerabilities = []

        try:
            results = trivy_data.get('Results', [])
            for result in results:
                vulns = result.get('Vulnerabilities', [])
                for vuln in vulns:
                    vulnerability = ContainerVulnerability(
                        vulnerability_id=vuln.get('VulnerabilityID', ''),
                        pkg_name=vuln.get('PkgName', ''),
                        installed_version=vuln.get('InstalledVersion', ''),
                        fixed_version=vuln.get('FixedVersion', ''),
                        severity=vuln.get('Severity', ''),
                        title=vuln.get('Title', ''),
                        description=vuln.get('Description', ''),
                        references=vuln.get('References', []),
                        cvss=vuln.get('CVSS'),
                        cwe_ids=vuln.get('CweIDs', []),
                        published_date=vuln.get('PublishedDate'),
                        last_modified_date=vuln.get('LastModifiedDate')
                    )
                    vulnerabilities.append(vulnerability)

        except Exception as e:
            self.logger.error(f"Failed to parse Trivy vulnerabilities: {e}")

        return vulnerabilities

    def _parse_trivy_secrets(self, trivy_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse Trivy secret output."""
        secrets = []

        try:
            results = trivy_data.get('Results', [])
            for result in results:
                found_secrets = result.get('Secrets', [])
                for secret in found_secrets:
                    secrets.append({
                        "rule_id": secret.get('RuleID', ''),
                        "category": secret.get('Category', ''),
                        "severity": secret.get('Severity', ''),
                        "title": secret.get('Title', ''),
                        "start_line": secret.get('StartLine', 0),
                        "end_line": secret.get('EndLine', 0),
                        "code": secret.get('Code', {}).get('Lines', []),
                        "match": secret.get('Match', '')
                    })

        except Exception as e:
            self.logger.error(f"Failed to parse Trivy secrets: {e}")

        return secrets

    def _parse_trivy_misconfigurations(self, trivy_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse Trivy misconfiguration output."""
        misconfigurations = []

        try:
            results = trivy_data.get('Results', [])
            for result in results:
                misconfigs = result.get('Misconfigurations', [])
                for misconfig in misconfigs:
                    misconfigurations.append({
                        "id": misconfig.get('ID', ''),
                        "title": misconfig.get('Title', ''),
                        "description": misconfig.get('Description', ''),
                        "message": misconfig.get('Message', ''),
                        "severity": misconfig.get('Severity', ''),
                        "resolution": misconfig.get('Resolution', ''),
                        "references": misconfig.get('References', []),
                        "status": misconfig.get('Status', ''),
                        "layer": misconfig.get('Layer', {})
                    })

        except Exception as e:
            self.logger.error(f"Failed to parse Trivy misconfigurations: {e}")

        return misconfigurations

    def generate_report(self, scan_result: ContainerScanResult) -> Dict[str, Any]:
        """Generate comprehensive container security report."""
        try:
            # Calculate severity counts
            vuln_severity_counts = {}
            for vuln in scan_result.vulnerabilities:
                severity = vuln.severity.upper()
                vuln_severity_counts[severity] = vuln_severity_counts.get(severity, 0) + 1

            dockerfile_severity_counts = {}
            for issue in scan_result.dockerfile_issues:
                severity = issue.severity.upper()
                dockerfile_severity_counts[severity] = dockerfile_severity_counts.get(severity, 0) + 1

            # Calculate compliance scores
            compliance_issues = {}
            for issue in scan_result.dockerfile_issues:
                for framework in issue.compliance_frameworks:
                    if framework not in compliance_issues:
                        compliance_issues[framework] = []
                    compliance_issues[framework].append(issue)

            for misconfig in scan_result.misconfigurations:
                compliance = misconfig.get('compliance', [])
                for framework in compliance:
                    if framework not in compliance_issues:
                        compliance_issues[framework] = []
                    compliance_issues[framework].append(misconfig)

            return {
                "target": scan_result.target,
                "scan_type": scan_result.scan_type,
                "scan_timestamp": scan_result.scan_timestamp.isoformat(),
                "summary": {
                    "total_vulnerabilities": len(scan_result.vulnerabilities),
                    "total_dockerfile_issues": len(scan_result.dockerfile_issues),
                    "total_secrets": len(scan_result.secrets),
                    "total_misconfigurations": len(scan_result.misconfigurations),
                    "vulnerability_severity": vuln_severity_counts,
                    "dockerfile_severity": dockerfile_severity_counts
                },
                "compliance": {
                    framework: len(issues) for framework, issues in compliance_issues.items()
                },
                "findings": {
                    "vulnerabilities": [asdict(v) for v in scan_result.vulnerabilities],
                    "dockerfile_issues": [asdict(i) for i in scan_result.dockerfile_issues],
                    "secrets": scan_result.secrets,
                    "misconfigurations": scan_result.misconfigurations
                },
                "metadata": scan_result.metadata
            }

        except Exception as e:
            self.logger.error(f"Failed to generate report: {e}")
            return {}


# CLI Interface
async def main():
    """Main CLI interface for container security scanner."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Container Security Scanner")
    parser.add_argument("target", help="Target to scan (image name, dockerfile path, or container ID)")
    parser.add_argument("--scan-type", choices=["image", "dockerfile", "container"],
                       required=True, help="Type of scan to perform")
    parser.add_argument("--trivy-path", help="Path to Trivy executable")
    parser.add_argument("--severity", default="LOW",
                       choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
                       help="Minimum severity threshold")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", default="json", choices=["json", "yaml"],
                       help="Output format")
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
    config = ContainerSecurityConfig(
        trivy_path=args.trivy_path,
        severity_threshold=args.severity
    )

    # Initialize scanner
    scanner = ContainerSecurityScanner(config)

    try:
        # Perform scan based on type
        if args.scan_type == "image":
            result = await scanner.scan_image(args.target)
        elif args.scan_type == "dockerfile":
            result = await scanner.scan_dockerfile(args.target)
        elif args.scan_type == "container":
            result = await scanner.scan_running_container(args.target)
        else:
            raise ValueError(f"Unknown scan type: {args.scan_type}")

        # Generate report
        report = scanner.generate_report(result)

        # Output results
        if args.format == "yaml":
            output = yaml.dump(report, default_flow_style=False)
        else:
            output = json.dumps(report, indent=2, default=str)

        if args.output:
            with open(args.output, 'w') as f:
                f.write(output)
            print(f"Results saved to {args.output}")
        else:
            print(output)

        # Print summary
        summary = report.get("summary", {})
        print(f"\nScan Summary:")
        print(f"Total vulnerabilities: {summary.get('total_vulnerabilities', 0)}")
        print(f"Total Dockerfile issues: {summary.get('total_dockerfile_issues', 0)}")
        print(f"Total secrets found: {summary.get('total_secrets', 0)}")
        print(f"Total misconfigurations: {summary.get('total_misconfigurations', 0)}")

    except Exception as e:
        logging.error(f"Container scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())