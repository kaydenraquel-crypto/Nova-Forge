"""
Container Security Scanner for Nova Forge

This module provides comprehensive container security scanning capabilities
for Docker images, including vulnerability scanning, configuration analysis,
and compliance checking.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import docker
import tarfile


@dataclass
class ContainerFinding:
    """Represents a container security finding."""
    id: str
    title: str
    description: str
    severity: str
    confidence: float
    package_name: Optional[str] = None
    package_version: Optional[str] = None
    fixed_version: Optional[str] = None
    layer_id: Optional[str] = None
    file_path: Optional[str] = None
    cve_id: Optional[str] = None
    cvss_score: Optional[float] = None
    tool_source: Optional[str] = None
    remediation: Optional[str] = None


class ContainerScanner:
    """
    Container security scanner.

    Provides comprehensive security scanning for container images including
    vulnerability detection, configuration analysis, and compliance checking.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize container scanner."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Tool availability
        self._tool_availability = {}
        self._check_tool_availability()

        # Docker client
        self._docker_client = None
        self._init_docker_client()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default container scanner configuration."""
        return {
            "tools": {
                "trivy": {
                    "enabled": True,
                    "severity_filter": ["CRITICAL", "HIGH", "MEDIUM"],
                    "vuln_type": ["os", "library"],
                    "timeout": 600,
                    "cache_dir": None,
                    "skip_update": False,
                    "format": "json"
                },
                "clair": {
                    "enabled": False,  # Requires Clair server
                    "api_url": "http://localhost:6060",
                    "timeout": 300
                },
                "anchore": {
                    "enabled": False,  # Requires Anchore Engine
                    "api_url": "http://localhost:8228",
                    "username": "admin",
                    "password": "foobar"
                },
                "docker_bench": {
                    "enabled": True,
                    "checks": ["docker_daemon", "docker_daemon_files", "container_images"]
                }
            },
            "image_analysis": {
                "analyze_layers": True,
                "extract_secrets": True,
                "check_base_images": True,
                "scan_history": True,
                "max_layers": 50
            },
            "compliance": {
                "cis_docker_benchmark": True,
                "nist_compliance": False,
                "custom_policies": []
            },
            "output_formats": ["json", "table", "sarif"],
            "cache_enabled": True,
            "parallel_scanning": True
        }

    def _check_tool_availability(self):
        """Check availability of container security tools."""
        tools_to_check = {
            "trivy": ["trivy", "--version"],
            "docker": ["docker", "--version"]
        }

        for tool, cmd in tools_to_check.items():
            try:
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=10
                )
                self._tool_availability[tool] = result.returncode == 0
                if self._tool_availability[tool]:
                    self.logger.debug(f"{tool} is available")
                else:
                    self.logger.warning(f"{tool} is not available")
            except Exception as e:
                self._tool_availability[tool] = False
                self.logger.warning(f"Failed to check {tool} availability: {e}")

    def _init_docker_client(self):
        """Initialize Docker client."""
        if self._tool_availability.get("docker", False):
            try:
                self._docker_client = docker.from_env()
                # Test connection
                self._docker_client.ping()
                self.logger.debug("Docker client initialized successfully")
            except Exception as e:
                self.logger.warning(f"Failed to initialize Docker client: {e}")
                self._docker_client = None

    async def scan(
        self,
        target: Union[str, Path],
        scan_options: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform container security scan.

        Args:
            target: Container image name, path to Dockerfile, or image tar file
            scan_options: Additional scan options

        Returns:
            List of findings from all container security tools
        """
        scan_options = scan_options or {}

        self.logger.info(f"Starting container security scan of {target}")

        # Determine target type
        target_type = self._determine_target_type(target)
        self.logger.info(f"Target type: {target_type}")

        all_findings = []

        # Prepare image for scanning
        image_ref = await self._prepare_image(target, target_type, scan_options)

        if not image_ref:
            raise ValueError(f"Failed to prepare image from target: {target}")

        try:
            # Run vulnerability scans
            if self._should_run_tool("trivy"):
                trivy_findings = await self._run_trivy_scan(image_ref, scan_options)
                all_findings.extend(trivy_findings)

            if self._should_run_tool("clair"):
                clair_findings = await self._run_clair_scan(image_ref, scan_options)
                all_findings.extend(clair_findings)

            # Run configuration analysis
            config_findings = await self._analyze_image_configuration(image_ref, scan_options)
            all_findings.extend(config_findings)

            # Run compliance checks
            compliance_findings = await self._run_compliance_checks(image_ref, scan_options)
            all_findings.extend(compliance_findings)

            # Run custom security checks
            custom_findings = await self._run_custom_checks(image_ref, scan_options)
            all_findings.extend(custom_findings)

        except Exception as e:
            self.logger.error(f"Error during container scan: {e}")
            raise

        self.logger.info(f"Container scan complete: found {len(all_findings)} issues")
        return all_findings

    def _determine_target_type(self, target: Union[str, Path]) -> str:
        """Determine the type of scan target."""
        target_str = str(target)

        if target_str.endswith(('.tar', '.tar.gz', '.tgz')):
            return "image_archive"
        elif Path(target).is_file() and Path(target).name == "Dockerfile":
            return "dockerfile"
        elif Path(target).is_dir() and (Path(target) / "Dockerfile").exists():
            return "build_context"
        else:
            return "image_reference"

    async def _prepare_image(
        self,
        target: Union[str, Path],
        target_type: str,
        scan_options: Dict[str, Any]
    ) -> Optional[str]:
        """Prepare image for scanning based on target type."""
        if target_type == "image_reference":
            # Pull image if not available locally
            if self._docker_client:
                try:
                    image = self._docker_client.images.get(str(target))
                    return str(target)
                except docker.errors.ImageNotFound:
                    self.logger.info(f"Pulling image {target}")
                    self._docker_client.images.pull(str(target))
                    return str(target)
            return str(target)

        elif target_type == "dockerfile":
            # Build image from Dockerfile
            if self._docker_client:
                try:
                    dockerfile_path = Path(target)
                    context_path = dockerfile_path.parent

                    image_tag = f"nova-forge-scan:{int(time.time())}"
                    self.logger.info(f"Building image {image_tag} from {target}")

                    image, _ = self._docker_client.images.build(
                        path=str(context_path),
                        dockerfile=dockerfile_path.name,
                        tag=image_tag,
                        rm=True
                    )
                    return image_tag
                except Exception as e:
                    self.logger.error(f"Failed to build image from Dockerfile: {e}")
            return None

        elif target_type == "build_context":
            # Build image from build context
            if self._docker_client:
                try:
                    image_tag = f"nova-forge-scan:{int(time.time())}"
                    self.logger.info(f"Building image {image_tag} from context {target}")

                    image, _ = self._docker_client.images.build(
                        path=str(target),
                        tag=image_tag,
                        rm=True
                    )
                    return image_tag
                except Exception as e:
                    self.logger.error(f"Failed to build image from context: {e}")
            return None

        elif target_type == "image_archive":
            # Load image from archive
            if self._docker_client:
                try:
                    self.logger.info(f"Loading image from archive {target}")
                    with open(target, 'rb') as f:
                        images = self._docker_client.images.load(f)
                        if images:
                            return images[0].id
                except Exception as e:
                    self.logger.error(f"Failed to load image from archive: {e}")
            return None

        return None

    def _should_run_tool(self, tool_name: str) -> bool:
        """Check if a tool should be run."""
        tool_config = self.config["tools"].get(tool_name, {})

        if not tool_config.get("enabled", False):
            return False

        if not self._tool_availability.get(tool_name, False):
            self.logger.warning(f"Skipping {tool_name}: tool not available")
            return False

        return True

    async def _run_trivy_scan(
        self,
        image_ref: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Trivy vulnerability scanner."""
        findings = []
        trivy_config = self.config["tools"]["trivy"]

        try:
            # Build Trivy command
            cmd = ["trivy", "image", "--format", "json"]

            # Add severity filter
            severity_filter = trivy_config.get("severity_filter", [])
            if severity_filter:
                cmd.extend(["--severity", ",".join(severity_filter)])

            # Add vulnerability types
            vuln_types = trivy_config.get("vuln_type", ["os", "library"])
            cmd.extend(["--vuln-type", ",".join(vuln_types)])

            # Cache directory
            if trivy_config.get("cache_dir"):
                cmd.extend(["--cache-dir", trivy_config["cache_dir"]])

            # Skip update
            if trivy_config.get("skip_update", False):
                cmd.append("--skip-update")

            # Timeout
            timeout = trivy_config.get("timeout", 600)
            cmd.extend(["--timeout", f"{timeout}s"])

            # Image reference
            cmd.append(image_ref)

            # Execute Trivy
            self.logger.debug(f"Running Trivy: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout + 60  # Extra buffer
            )

            # Parse Trivy output
            if result.stdout:
                try:
                    trivy_data = json.loads(result.stdout)

                    for target_result in trivy_data.get("Results", []):
                        target_name = target_result.get("Target", "unknown")
                        vulnerabilities = target_result.get("Vulnerabilities", [])

                        for vuln in vulnerabilities:
                            finding = {
                                "id": f"TRIVY-{vuln.get('VulnerabilityID', 'UNKNOWN')}",
                                "title": f"Vulnerable Package: {vuln.get('PkgName', 'unknown')}",
                                "description": vuln.get("Description", ""),
                                "severity": vuln.get("Severity", "medium").lower(),
                                "confidence": 0.9,  # Trivy has high accuracy
                                "package_name": vuln.get("PkgName"),
                                "package_version": vuln.get("InstalledVersion"),
                                "fixed_version": vuln.get("FixedVersion"),
                                "cve_id": vuln.get("VulnerabilityID"),
                                "cvss_score": self._extract_cvss_score(vuln),
                                "tool_source": "trivy",
                                "remediation": self._generate_trivy_remediation(vuln)
                            }
                            findings.append(finding)

                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Trivy JSON output: {e}")

        except subprocess.TimeoutExpired:
            self.logger.error("Trivy scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Trivy scan: {e}")

        return findings

    async def _run_clair_scan(
        self,
        image_ref: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Clair vulnerability scanner (requires Clair server)."""
        # This would integrate with Clair API if available
        # For now, return empty list as Clair requires separate server setup
        self.logger.info("Clair integration not implemented (requires Clair server)")
        return []

    async def _analyze_image_configuration(
        self,
        image_ref: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Analyze container image configuration for security issues."""
        findings = []

        if not self._docker_client:
            return findings

        try:
            # Get image details
            image = self._docker_client.images.get(image_ref)
            image_attrs = image.attrs

            # Check image configuration
            config = image_attrs.get("Config", {})

            # Check for running as root
            user = config.get("User", "")
            if not user or user == "root" or user == "0":
                finding = {
                    "id": "CONFIG-ROOT_USER",
                    "title": "Container Running as Root",
                    "description": "Container is configured to run as root user, which poses security risks",
                    "severity": "medium",
                    "confidence": 0.9,
                    "tool_source": "config_analysis",
                    "remediation": "Configure container to run as non-root user"
                }
                findings.append(finding)

            # Check for exposed ports
            exposed_ports = config.get("ExposedPorts", {})
            if exposed_ports:
                for port in exposed_ports.keys():
                    if port.startswith(("22/", "23/", "80/", "443/")):
                        finding = {
                            "id": f"CONFIG-EXPOSED_PORT_{port.replace('/', '_')}",
                            "title": f"Potentially Risky Exposed Port: {port}",
                            "description": f"Port {port} is exposed and may pose security risks",
                            "severity": "low",
                            "confidence": 0.6,
                            "tool_source": "config_analysis",
                            "remediation": f"Review necessity of exposing port {port}"
                        }
                        findings.append(finding)

            # Check for secrets in environment variables
            env_vars = config.get("Env", [])
            for env_var in env_vars:
                if self._looks_like_secret(env_var):
                    finding = {
                        "id": "CONFIG-SECRET_IN_ENV",
                        "title": "Potential Secret in Environment Variable",
                        "description": f"Environment variable may contain sensitive data: {env_var.split('=')[0]}",
                        "severity": "high",
                        "confidence": 0.7,
                        "tool_source": "config_analysis",
                        "remediation": "Use secret management instead of environment variables for sensitive data"
                    }
                    findings.append(finding)

            # Analyze image history for security issues
            if self.config["image_analysis"]["scan_history"]:
                history_findings = await self._analyze_image_history(image)
                findings.extend(history_findings)

        except Exception as e:
            self.logger.error(f"Error analyzing image configuration: {e}")

        return findings

    async def _run_compliance_checks(
        self,
        image_ref: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run compliance checks against security benchmarks."""
        findings = []

        # CIS Docker Benchmark checks
        if self.config["compliance"]["cis_docker_benchmark"]:
            cis_findings = await self._run_cis_checks(image_ref)
            findings.extend(cis_findings)

        return findings

    async def _run_custom_checks(
        self,
        image_ref: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run custom security checks."""
        findings = []

        try:
            # Check for known vulnerable base images
            base_image_findings = await self._check_base_image_security(image_ref)
            findings.extend(base_image_findings)

            # Check for common security misconfigurations
            misconfig_findings = await self._check_misconfigurations(image_ref)
            findings.extend(misconfig_findings)

        except Exception as e:
            self.logger.error(f"Error in custom checks: {e}")

        return findings

    async def _analyze_image_history(self, image) -> List[Dict[str, Any]]:
        """Analyze image build history for security issues."""
        findings = []

        try:
            history = image.history()

            for layer in history:
                created_by = layer.get("CreatedBy", "")

                # Check for suspicious commands
                if any(suspicious in created_by.lower() for suspicious in [
                    "curl", "wget", "add", "copy"
                ]):
                    # Check if downloading from HTTP (not HTTPS)
                    if "http://" in created_by:
                        finding = {
                            "id": "HISTORY-INSECURE_DOWNLOAD",
                            "title": "Insecure Download in Image Layer",
                            "description": f"Layer contains insecure HTTP download: {created_by[:100]}...",
                            "severity": "medium",
                            "confidence": 0.8,
                            "layer_id": layer.get("Id", ""),
                            "tool_source": "history_analysis",
                            "remediation": "Use HTTPS for all downloads during image build"
                        }
                        findings.append(finding)

                # Check for package manager commands without cleanup
                if any(cmd in created_by.lower() for cmd in ["apt-get install", "yum install", "apk add"]):
                    if "apt-get clean" not in created_by and "yum clean" not in created_by and "rm -rf" not in created_by:
                        finding = {
                            "id": "HISTORY-NO_CLEANUP",
                            "title": "Package Installation Without Cleanup",
                            "description": "Package installation without proper cleanup increases image size",
                            "severity": "low",
                            "confidence": 0.7,
                            "layer_id": layer.get("Id", ""),
                            "tool_source": "history_analysis",
                            "remediation": "Clean package cache after installation"
                        }
                        findings.append(finding)

        except Exception as e:
            self.logger.error(f"Error analyzing image history: {e}")

        return findings

    async def _run_cis_checks(self, image_ref: str) -> List[Dict[str, Any]]:
        """Run CIS Docker Benchmark checks."""
        findings = []

        # This is a simplified implementation of CIS checks
        # In production, would integrate with docker-bench-security or similar

        try:
            if self._docker_client:
                image = self._docker_client.images.get(image_ref)
                config = image.attrs.get("Config", {})

                # CIS 4.1 - Container should run as non-root user
                user = config.get("User", "")
                if not user or user == "root" or user == "0":
                    finding = {
                        "id": "CIS-4.1",
                        "title": "CIS 4.1: Container running as root",
                        "description": "Container is running as root user which violates CIS benchmark 4.1",
                        "severity": "medium",
                        "confidence": 0.9,
                        "tool_source": "cis_benchmark",
                        "remediation": "Configure container to run as non-root user"
                    }
                    findings.append(finding)

                # CIS 4.6 - Add HEALTHCHECK instruction to container image
                healthcheck = config.get("Healthcheck")
                if not healthcheck:
                    finding = {
                        "id": "CIS-4.6",
                        "title": "CIS 4.6: No HEALTHCHECK instruction",
                        "description": "Container image lacks HEALTHCHECK instruction",
                        "severity": "low",
                        "confidence": 0.8,
                        "tool_source": "cis_benchmark",
                        "remediation": "Add HEALTHCHECK instruction to Dockerfile"
                    }
                    findings.append(finding)

        except Exception as e:
            self.logger.error(f"Error running CIS checks: {e}")

        return findings

    async def _check_base_image_security(self, image_ref: str) -> List[Dict[str, Any]]:
        """Check base image for known security issues."""
        findings = []

        # Known vulnerable or problematic base images
        vulnerable_bases = [
            "ubuntu:12.04", "ubuntu:14.04", "centos:5", "centos:6",
            "debian:6", "debian:7", "alpine:2.0", "alpine:2.1"
        ]

        problematic_patterns = [
            "latest", ":latest"  # Using 'latest' tag is problematic for reproducibility
        ]

        if any(vuln in image_ref.lower() for vuln in vulnerable_bases):
            finding = {
                "id": "BASE-VULNERABLE_VERSION",
                "title": "Vulnerable Base Image Version",
                "description": f"Base image {image_ref} is known to have security vulnerabilities",
                "severity": "high",
                "confidence": 0.9,
                "tool_source": "base_image_check",
                "remediation": "Update to a supported and secure base image version"
            }
            findings.append(finding)

        if any(pattern in image_ref for pattern in problematic_patterns):
            finding = {
                "id": "BASE-UNPINNED_VERSION",
                "title": "Unpinned Base Image Version",
                "description": f"Base image {image_ref} uses unpinned version tag",
                "severity": "medium",
                "confidence": 0.8,
                "tool_source": "base_image_check",
                "remediation": "Use specific version tags for base images"
            }
            findings.append(finding)

        return findings

    async def _check_misconfigurations(self, image_ref: str) -> List[Dict[str, Any]]:
        """Check for common security misconfigurations."""
        findings = []

        if not self._docker_client:
            return findings

        try:
            image = self._docker_client.images.get(image_ref)
            config = image.attrs.get("Config", {})

            # Check for excessive capabilities
            # Note: This would require inspecting the actual container runtime config
            # For image analysis, we check Dockerfile instructions

            # Check working directory
            workdir = config.get("WorkingDir", "")
            if workdir == "/":
                finding = {
                    "id": "MISCONFIG-ROOT_WORKDIR",
                    "title": "Working Directory Set to Root",
                    "description": "WORKDIR is set to root directory, which may pose security risks",
                    "severity": "low",
                    "confidence": 0.7,
                    "tool_source": "misconfig_check",
                    "remediation": "Set WORKDIR to appropriate application directory"
                }
                findings.append(finding)

        except Exception as e:
            self.logger.error(f"Error checking misconfigurations: {e}")

        return findings

    def _looks_like_secret(self, env_var: str) -> bool:
        """Check if environment variable looks like it contains a secret."""
        secret_patterns = [
            "password", "passwd", "pwd", "secret", "key", "token",
            "api_key", "apikey", "auth", "credential", "cred"
        ]

        env_var_lower = env_var.lower()
        var_name = env_var.split('=')[0].lower()

        # Check if variable name contains secret-like patterns
        if any(pattern in var_name for pattern in secret_patterns):
            # Check if value looks like a secret (not empty, not placeholder)
            if '=' in env_var:
                value = env_var.split('=', 1)[1]
                if value and value not in ['', 'changeme', 'password', 'secret', '123456']:
                    return True

        return False

    def _extract_cvss_score(self, vulnerability: Dict[str, Any]) -> Optional[float]:
        """Extract CVSS score from vulnerability data."""
        # Try different possible CVSS fields
        for field in ["CVSS", "CvssScore", "cvss_score"]:
            if field in vulnerability:
                cvss_data = vulnerability[field]
                if isinstance(cvss_data, dict):
                    return cvss_data.get("Score", cvss_data.get("score"))
                elif isinstance(cvss_data, (int, float)):
                    return float(cvss_data)

        return None

    def _generate_trivy_remediation(self, vulnerability: Dict[str, Any]) -> str:
        """Generate remediation guidance for Trivy findings."""
        package_name = vulnerability.get("PkgName", "")
        fixed_version = vulnerability.get("FixedVersion", "")

        if fixed_version:
            return f"Update {package_name} to version {fixed_version} or later"
        else:
            return f"Review and update {package_name} package to address security vulnerability"


# CLI Interface
async def main():
    """Main CLI interface for container scanner."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Container Security Scanner")
    parser.add_argument("target", help="Container image, Dockerfile, or image archive to scan")
    parser.add_argument("--tools", nargs="*",
                       choices=["trivy", "clair", "anchore", "docker_bench"],
                       help="Specific tools to run")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "table", "sarif"],
                       help="Output format")
    parser.add_argument("--output-file", help="Output file path")
    parser.add_argument("--config-file", help="Configuration file path")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Load configuration
    config = None
    if args.config_file:
        with open(args.config_file, 'r') as f:
            config = json.load(f)

    # Initialize scanner
    scanner = ContainerScanner(config)

    # Override enabled tools if specified
    if args.tools:
        for tool in ["trivy", "clair", "anchore", "docker_bench"]:
            if tool in scanner.config["tools"]:
                scanner.config["tools"][tool]["enabled"] = tool in args.tools

    try:
        # Run scan
        findings = await scanner.scan(args.target)

        # Output results
        if args.output_format == "json":
            output = json.dumps(findings, indent=2, default=str)
        elif args.output_format == "table":
            # Simple table format
            output = "ID\tTitle\tSeverity\tPackage\tCVE\n"
            for finding in findings:
                output += f"{finding.get('id', '')}\t{finding.get('title', '')}\t{finding.get('severity', '')}\t{finding.get('package_name', '')}\t{finding.get('cve_id', '')}\n"
        elif args.output_format == "sarif":
            # Convert to SARIF format
            sarif_report = {
                "version": "2.1.0",
                "runs": [{
                    "tool": {"driver": {"name": "Nova Forge Container Scanner"}},
                    "results": [
                        {
                            "ruleId": finding.get("cve_id", finding["id"]),
                            "message": {"text": finding["description"]},
                            "level": "error" if finding["severity"] in ["critical", "high"] else "warning"
                        }
                        for finding in findings
                    ]
                }]
            }
            output = json.dumps(sarif_report, indent=2)

        if args.output_file:
            with open(args.output_file, 'w') as f:
                f.write(output)
            print(f"Results saved to {args.output_file}")
        else:
            print(output)

        # Print summary
        print(f"\nScan Summary:")
        print(f"Total findings: {len(findings)}")

        severity_counts = {}
        for finding in findings:
            severity = finding.get("severity", "unknown")
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        for severity, count in severity_counts.items():
            print(f"{severity.title()}: {count}")

    except Exception as e:
        logging.error(f"Container scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())