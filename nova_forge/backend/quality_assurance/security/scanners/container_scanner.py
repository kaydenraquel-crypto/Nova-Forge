"""
Container Scanner for Nova Forge Security System
Scans Docker containers and images for security vulnerabilities
"""

import asyncio
import json
import logging
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import yaml


@dataclass
class ContainerVulnerability:
    """Represents a container security vulnerability"""
    vulnerability_id: str
    package_name: str
    installed_version: str
    fixed_version: Optional[str]
    severity: str
    description: str
    layer_id: Optional[str] = None
    cve_id: Optional[str] = None
    cvss_score: Optional[float] = None
    source_tool: str = "container_scanner"
    image_name: Optional[str] = None
    image_tag: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            "id": f"container_{self.vulnerability_id}_{self.package_name}",
            "title": f"Container vulnerability: {self.package_name}",
            "description": self.description,
            "severity": self.severity.lower(),
            "category": "container",
            "file_path": f"{self.image_name}:{self.image_tag}" if self.image_name else None,
            "line_number": None,
            "code_snippet": f"{self.package_name}=={self.installed_version}",
            "cwe_id": "CWE-1104",  # Use of Unmaintained Third Party Components
            "cvss_score": self.cvss_score,
            "scanner_name": self.source_tool,
            "remediation_suggestions": [
                f"Update {self.package_name} to version {self.fixed_version}" if self.fixed_version
                else f"Review and update {self.package_name} to a secure version"
            ],
            "references": [f"https://cve.mitre.org/cgi-bin/cvename.cgi?name={self.cve_id}"] if self.cve_id else [],
            "tags": ["container", "docker", self.package_name],
            "confidence": 0.9
        }


@dataclass
class ContainerMisconfiguration:
    """Represents a container configuration issue"""
    rule_id: str
    title: str
    description: str
    severity: str
    file_path: str
    line_number: Optional[int] = None
    remediation: str = ""
    category: str = "configuration"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            "id": f"config_{self.rule_id}_{hash(self.file_path)}",
            "title": self.title,
            "description": self.description,
            "severity": self.severity.lower(),
            "category": self.category,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "code_snippet": "",
            "scanner_name": "container_scanner",
            "remediation_suggestions": [self.remediation] if self.remediation else [],
            "tags": ["container", "configuration", "docker"],
            "confidence": 0.8
        }


class ContainerScanner:
    """
    Container Security Scanner
    Scans Docker containers, images, and configuration files for security issues
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.security_tools = self._initialize_security_tools()
        self.dockerfile_rules = self._load_dockerfile_rules()

        self.logger.info("ContainerScanner initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("ContainerScanner")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _initialize_security_tools(self) -> Dict[str, Dict[str, Any]]:
        """Initialize container security tools"""
        return {
            'trivy': {
                'command': ['trivy', 'image', '--format', 'json'],
                'enabled': True,
                'parser': self._parse_trivy_output
            },
            'grype': {
                'command': ['grype', '-o', 'json'],
                'enabled': True,
                'parser': self._parse_grype_output
            },
            'clair': {
                'command': ['clair-scanner', '--report', 'json'],
                'enabled': False,  # Requires Clair server
                'parser': self._parse_clair_output
            },
            'docker_bench': {
                'command': ['docker-bench-security'],
                'enabled': True,
                'parser': self._parse_docker_bench_output
            },
            'hadolint': {
                'command': ['hadolint', '--format', 'json'],
                'enabled': True,
                'parser': self._parse_hadolint_output
            },
            'dive': {
                'command': ['dive', '--json'],
                'enabled': False,  # Requires interactive mode
                'parser': self._parse_dive_output
            }
        }

    def _load_dockerfile_rules(self) -> Dict[str, Dict[str, Any]]:
        """Load Dockerfile security rules"""
        return {
            'root_user': {
                'pattern': r'^USER\s+(root|0)$',
                'severity': 'high',
                'description': 'Container running as root user',
                'remediation': 'Create and use a non-root user',
                'category': 'privilege_escalation'
            },
            'no_user_specified': {
                'pattern': r'^FROM\s+',
                'check_for_user': True,
                'severity': 'medium',
                'description': 'No USER instruction specified',
                'remediation': 'Add USER instruction to run as non-root',
                'category': 'configuration'
            },
            'latest_tag': {
                'pattern': r'^FROM\s+[^:]+(?::latest)?$',
                'severity': 'medium',
                'description': 'Using latest tag or no tag specified',
                'remediation': 'Use specific version tags instead of latest',
                'category': 'configuration'
            },
            'privileged_ports': {
                'pattern': r'^EXPOSE\s+(?:80|443|22|21|23|25|53|110|143|993|995)(?:\s|$)',
                'severity': 'low',
                'description': 'Exposing privileged ports',
                'remediation': 'Consider using non-privileged ports',
                'category': 'network_security'
            },
            'add_instead_of_copy': {
                'pattern': r'^ADD\s+',
                'severity': 'low',
                'description': 'Using ADD instead of COPY',
                'remediation': 'Use COPY instead of ADD when not extracting archives',
                'category': 'configuration'
            },
            'hardcoded_secrets': {
                'pattern': r'^(ENV|ARG)\s+\w*(?:password|secret|key|token)\w*\s*=\s*["\'][^"\']+["\']',
                'severity': 'critical',
                'description': 'Hardcoded secrets in Dockerfile',
                'remediation': 'Use build arguments or runtime environment variables',
                'category': 'authentication'
            },
            'sudo_usage': {
                'pattern': r'sudo\s+',
                'severity': 'medium',
                'description': 'Using sudo in Dockerfile',
                'remediation': 'Run commands directly as root or use proper USER instruction',
                'category': 'privilege_escalation'
            },
            'curl_bash_pipe': {
                'pattern': r'curl\s+.*\|\s*(?:bash|sh)',
                'severity': 'high',
                'description': 'Piping curl output to shell',
                'remediation': 'Download and verify files before execution',
                'category': 'injection'
            },
            'package_manager_cache': {
                'pattern': r'(?:apt-get|yum|dnf)\s+(?:install|update)(?!.*(?:--no-cache|clean))',
                'severity': 'low',
                'description': 'Package manager cache not cleaned',
                'remediation': 'Clean package manager cache after installation',
                'category': 'configuration'
            }
        }

    async def scan_async(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform asynchronous container scanning

        Args:
            config: Scanner configuration

        Returns:
            Dictionary with scan results
        """
        try:
            project_path = config.get('project_path', '.')
            self.logger.info(f"Starting container scan for: {project_path}")

            # Find container-related files
            container_files = await self._discover_container_files(project_path)

            if not container_files:
                self.logger.info("No container files found")
                return {
                    'findings': [],
                    'scanned_files': 0,
                    'errors': [],
                    'summary': 'No container files found'
                }

            all_vulnerabilities = []
            scanned_files = 0
            errors = []

            # Scan Dockerfile configurations
            dockerfile_issues = await self._scan_dockerfile_configurations(container_files)
            all_vulnerabilities.extend(dockerfile_issues)

            # Scan Docker Compose configurations
            compose_issues = await self._scan_compose_configurations(container_files)
            all_vulnerabilities.extend(compose_issues)

            # Scan container images if available
            image_vulnerabilities = await self._scan_container_images(project_path)
            all_vulnerabilities.extend(image_vulnerabilities)

            # Run container security tools
            tool_vulnerabilities = await self._run_container_security_tools(project_path, container_files)
            all_vulnerabilities.extend(tool_vulnerabilities)

            scanned_files = len(container_files)

            # Convert to findings format
            findings = []
            for vuln in all_vulnerabilities:
                if hasattr(vuln, 'to_dict'):
                    findings.append(vuln.to_dict())
                else:
                    findings.append(vuln)

            result = {
                'findings': findings,
                'scanned_files': scanned_files,
                'container_files': [str(f) for f in container_files],
                'tools_used': [name for name, config in self.security_tools.items()
                              if config['enabled']],
                'errors': errors,
                'summary': f"Scanned {scanned_files} container files, found {len(all_vulnerabilities)} issues"
            }

            self.logger.info(f"Container scan completed. Found {len(all_vulnerabilities)} issues")
            return result

        except Exception as e:
            error_msg = f"Container scan failed: {str(e)}"
            self.logger.error(error_msg)
            return {
                'findings': [],
                'scanned_files': 0,
                'errors': [error_msg],
                'summary': 'Scan failed'
            }

    def scan(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Synchronous wrapper for container scanning"""
        return asyncio.run(self.scan_async(config))

    async def _discover_container_files(self, project_path: str) -> List[Path]:
        """Discover container-related files in the project"""
        container_files = []

        container_patterns = [
            'Dockerfile*',
            'docker-compose*.yml',
            'docker-compose*.yaml',
            '.dockerignore',
            'Containerfile*',
            '*.dockerfile'
        ]

        for root, dirs, files in os.walk(project_path):
            # Skip hidden directories
            dirs[:] = [d for d in dirs if not d.startswith('.')]

            for file in files:
                file_path = Path(root) / file

                # Check against patterns
                for pattern in container_patterns:
                    if file_path.match(pattern) or file.lower() in ['dockerfile', 'containerfile']:
                        container_files.append(file_path)
                        break

        return container_files

    async def _scan_dockerfile_configurations(self, container_files: List[Path]) -> List[ContainerMisconfiguration]:
        """Scan Dockerfile configurations for security issues"""
        misconfigurations = []

        for file_path in container_files:
            if not self._is_dockerfile(file_path):
                continue

            try:
                async with aiofiles.open(file_path, 'r') as f:
                    content = await f.read()

                file_issues = await self._analyze_dockerfile_content(content, str(file_path))
                misconfigurations.extend(file_issues)

            except Exception as e:
                self.logger.error(f"Failed to scan Dockerfile {file_path}: {str(e)}")

        return misconfigurations

    def _is_dockerfile(self, file_path: Path) -> bool:
        """Check if file is a Dockerfile"""
        name = file_path.name.lower()
        return (name == 'dockerfile' or
                name.startswith('dockerfile') or
                name == 'containerfile' or
                name.endswith('.dockerfile'))

    async def _analyze_dockerfile_content(self, content: str, file_path: str) -> List[ContainerMisconfiguration]:
        """Analyze Dockerfile content for security issues"""
        issues = []
        lines = content.split('\n')

        has_user_instruction = False
        from_line_found = False

        for line_num, line in enumerate(lines, 1):
            line = line.strip()

            if not line or line.startswith('#'):
                continue

            # Check for USER instruction
            if line.upper().startswith('USER'):
                has_user_instruction = True

            # Check for FROM instruction
            if line.upper().startswith('FROM'):
                from_line_found = True

            # Apply security rules
            for rule_name, rule_config in self.dockerfile_rules.items():
                if rule_name == 'no_user_specified':
                    continue  # Handle this separately

                pattern = rule_config['pattern']
                if re.search(pattern, line, re.IGNORECASE):
                    issue = ContainerMisconfiguration(
                        rule_id=rule_name,
                        title=f"Dockerfile: {rule_name.replace('_', ' ').title()}",
                        description=rule_config['description'],
                        severity=rule_config['severity'],
                        file_path=file_path,
                        line_number=line_num,
                        remediation=rule_config['remediation'],
                        category=rule_config['category']
                    )
                    issues.append(issue)

        # Check for missing USER instruction
        if from_line_found and not has_user_instruction:
            rule_config = self.dockerfile_rules['no_user_specified']
            issue = ContainerMisconfiguration(
                rule_id='no_user_specified',
                title="Dockerfile: No User Specified",
                description=rule_config['description'],
                severity=rule_config['severity'],
                file_path=file_path,
                remediation=rule_config['remediation'],
                category=rule_config['category']
            )
            issues.append(issue)

        return issues

    async def _scan_compose_configurations(self, container_files: List[Path]) -> List[ContainerMisconfiguration]:
        """Scan Docker Compose configurations for security issues"""
        misconfigurations = []

        for file_path in container_files:
            if not self._is_compose_file(file_path):
                continue

            try:
                async with aiofiles.open(file_path, 'r') as f:
                    content = await f.read()

                file_issues = await self._analyze_compose_content(content, str(file_path))
                misconfigurations.extend(file_issues)

            except Exception as e:
                self.logger.error(f"Failed to scan compose file {file_path}: {str(e)}")

        return misconfigurations

    def _is_compose_file(self, file_path: Path) -> bool:
        """Check if file is a Docker Compose file"""
        name = file_path.name.lower()
        return 'docker-compose' in name and (name.endswith('.yml') or name.endswith('.yaml'))

    async def _analyze_compose_content(self, content: str, file_path: str) -> List[ContainerMisconfiguration]:
        """Analyze Docker Compose content for security issues"""
        issues = []

        try:
            compose_data = yaml.safe_load(content)

            if not isinstance(compose_data, dict):
                return issues

            services = compose_data.get('services', {})

            for service_name, service_config in services.items():
                if not isinstance(service_config, dict):
                    continue

                # Check for privileged mode
                if service_config.get('privileged', False):
                    issue = ContainerMisconfiguration(
                        rule_id='privileged_mode',
                        title=f"Privileged mode enabled for service: {service_name}",
                        description="Service running in privileged mode has elevated security risks",
                        severity='high',
                        file_path=file_path,
                        remediation="Remove privileged: true unless absolutely necessary",
                        category='privilege_escalation'
                    )
                    issues.append(issue)

                # Check for host network mode
                if service_config.get('network_mode') == 'host':
                    issue = ContainerMisconfiguration(
                        rule_id='host_network',
                        title=f"Host network mode for service: {service_name}",
                        description="Service using host network mode bypasses Docker network isolation",
                        severity='medium',
                        file_path=file_path,
                        remediation="Use bridge network mode instead of host",
                        category='network_security'
                    )
                    issues.append(issue)

                # Check for exposed sensitive ports
                ports = service_config.get('ports', [])
                for port in ports:
                    if isinstance(port, str) and ':' in port:
                        external_port = port.split(':')[0]
                        if external_port in ['22', '3389', '5432', '3306', '1433', '27017']:
                            issue = ContainerMisconfiguration(
                                rule_id='exposed_sensitive_port',
                                title=f"Sensitive port exposed: {external_port}",
                                description=f"Service {service_name} exposes sensitive port {external_port}",
                                severity='high',
                                file_path=file_path,
                                remediation="Avoid exposing sensitive database/SSH ports publicly",
                                category='network_security'
                            )
                            issues.append(issue)

                # Check for host volume mounts
                volumes = service_config.get('volumes', [])
                for volume in volumes:
                    if isinstance(volume, str) and volume.startswith('/'):
                        if ':/etc' in volume or ':/var' in volume or ':/root' in volume:
                            issue = ContainerMisconfiguration(
                                rule_id='sensitive_host_mount',
                                title=f"Sensitive host directory mounted: {volume}",
                                description=f"Service {service_name} mounts sensitive host directory",
                                severity='high',
                                file_path=file_path,
                                remediation="Avoid mounting sensitive host directories",
                                category='file_security'
                            )
                            issues.append(issue)

                # Check for environment variables with secrets
                environment = service_config.get('environment', [])
                if isinstance(environment, list):
                    for env_var in environment:
                        if isinstance(env_var, str) and '=' in env_var:
                            var_name, var_value = env_var.split('=', 1)
                            if any(secret in var_name.lower() for secret in ['password', 'secret', 'key', 'token']):
                                if var_value and not var_value.startswith('$'):
                                    issue = ContainerMisconfiguration(
                                        rule_id='hardcoded_secret',
                                        title=f"Hardcoded secret in environment: {var_name}",
                                        description=f"Service {service_name} has hardcoded secret in environment",
                                        severity='critical',
                                        file_path=file_path,
                                        remediation="Use environment variable references or secrets management",
                                        category='authentication'
                                    )
                                    issues.append(issue)

        except yaml.YAMLError as e:
            self.logger.error(f"Failed to parse YAML in {file_path}: {str(e)}")
        except Exception as e:
            self.logger.error(f"Failed to analyze compose content: {str(e)}")

        return issues

    async def _scan_container_images(self, project_path: str) -> List[ContainerVulnerability]:
        """Scan container images for vulnerabilities"""
        vulnerabilities = []

        try:
            # Check if Docker is available
            if not await self._is_docker_available():
                self.logger.info("Docker not available, skipping image scanning")
                return vulnerabilities

            # Get list of local images
            images = await self._get_local_images()

            for image in images:
                try:
                    self.logger.info(f"Scanning image: {image}")
                    image_vulns = await self._scan_single_image(image)
                    vulnerabilities.extend(image_vulns)

                except Exception as e:
                    self.logger.error(f"Failed to scan image {image}: {str(e)}")

        except Exception as e:
            self.logger.error(f"Image scanning failed: {str(e)}")

        return vulnerabilities

    async def _is_docker_available(self) -> bool:
        """Check if Docker is available"""
        try:
            process = await asyncio.create_subprocess_exec(
                'docker', '--version',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            return process.returncode == 0
        except:
            return False

    async def _get_local_images(self) -> List[str]:
        """Get list of local Docker images"""
        images = []

        try:
            process = await asyncio.create_subprocess_exec(
                'docker', 'images', '--format', '{{.Repository}}:{{.Tag}}',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                for line in stdout.decode().strip().split('\n'):
                    if line and not line.endswith('<none>:<none>'):
                        images.append(line)

        except Exception as e:
            self.logger.error(f"Failed to get Docker images: {str(e)}")

        return images[:5]  # Limit to 5 images to avoid long scan times

    async def _scan_single_image(self, image: str) -> List[ContainerVulnerability]:
        """Scan a single container image"""
        vulnerabilities = []

        # Try different security tools
        for tool_name, tool_config in self.security_tools.items():
            if not tool_config['enabled']:
                continue

            if tool_name in ['trivy', 'grype']:
                try:
                    tool_vulns = await self._run_image_scanner(tool_name, tool_config, image)
                    vulnerabilities.extend(tool_vulns)
                    break  # Use first available tool

                except Exception as e:
                    self.logger.debug(f"Tool {tool_name} failed for image {image}: {str(e)}")

        return vulnerabilities

    async def _run_image_scanner(self, tool_name: str, tool_config: Dict[str, Any],
                                image: str) -> List[ContainerVulnerability]:
        """Run image scanner tool"""
        vulnerabilities = []

        try:
            # Check if tool is available
            if not await self._is_tool_available(tool_config['command'][0]):
                return vulnerabilities

            # Prepare command
            command = tool_config['command'].copy()
            command.append(image)

            self.logger.debug(f"Running: {' '.join(command)}")

            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=300  # 5 minute timeout
            )

            if process.returncode == 0 or stdout:
                parser = tool_config['parser']
                vulnerabilities = await parser(stdout.decode(), stderr.decode(), image)

        except asyncio.TimeoutError:
            self.logger.error(f"Tool {tool_name} timed out for image {image}")
        except FileNotFoundError:
            self.logger.debug(f"Tool {tool_name} not found")
        except Exception as e:
            self.logger.error(f"Tool {tool_name} execution failed: {str(e)}")

        return vulnerabilities

    async def _is_tool_available(self, tool_command: str) -> bool:
        """Check if a tool is available"""
        try:
            process = await asyncio.create_subprocess_exec(
                'which', tool_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            return process.returncode == 0
        except:
            # Try alternative check for Windows
            try:
                process = await asyncio.create_subprocess_exec(
                    tool_command, '--version',
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                await process.communicate()
                return process.returncode == 0
            except:
                return False

    async def _run_container_security_tools(self, project_path: str,
                                          container_files: List[Path]) -> List[Any]:
        """Run container security tools"""
        all_issues = []

        for tool_name, tool_config in self.security_tools.items():
            if not tool_config['enabled']:
                continue

            if tool_name == 'hadolint':
                # Run Hadolint on Dockerfiles
                for file_path in container_files:
                    if self._is_dockerfile(file_path):
                        try:
                            issues = await self._run_hadolint(str(file_path))
                            all_issues.extend(issues)
                        except Exception as e:
                            self.logger.error(f"Hadolint failed for {file_path}: {str(e)}")

        return all_issues

    async def _run_hadolint(self, dockerfile_path: str) -> List[ContainerMisconfiguration]:
        """Run Hadolint on Dockerfile"""
        issues = []

        try:
            if not await self._is_tool_available('hadolint'):
                return issues

            process = await asyncio.create_subprocess_exec(
                'hadolint', '--format', 'json', dockerfile_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if stdout:
                issues = await self._parse_hadolint_output(stdout.decode(), stderr.decode(), dockerfile_path)

        except Exception as e:
            self.logger.error(f"Hadolint execution failed: {str(e)}")

        return issues

    async def _parse_trivy_output(self, stdout: str, stderr: str, image: str) -> List[ContainerVulnerability]:
        """Parse Trivy JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            # Trivy output structure varies, handle different formats
            results = data.get('Results', [])
            if not results and 'vulnerabilities' in data:
                results = [data]  # Single result format

            for result in results:
                vulnerabilities_list = result.get('Vulnerabilities', [])

                for vuln in vulnerabilities_list:
                    severity_map = {
                        'CRITICAL': 'critical',
                        'HIGH': 'high',
                        'MEDIUM': 'medium',
                        'LOW': 'low'
                    }

                    container_vuln = ContainerVulnerability(
                        vulnerability_id=vuln.get('VulnerabilityID', 'unknown'),
                        package_name=vuln.get('PkgName', ''),
                        installed_version=vuln.get('InstalledVersion', ''),
                        fixed_version=vuln.get('FixedVersion'),
                        severity=severity_map.get(vuln.get('Severity', 'MEDIUM'), 'medium'),
                        description=vuln.get('Description', ''),
                        cve_id=vuln.get('VulnerabilityID') if vuln.get('VulnerabilityID', '').startswith('CVE-') else None,
                        cvss_score=self._extract_cvss_score(vuln),
                        source_tool='trivy',
                        image_name=image.split(':')[0] if ':' in image else image,
                        image_tag=image.split(':')[1] if ':' in image else 'latest'
                    )
                    vulnerabilities.append(container_vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Trivy output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Trivy output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_grype_output(self, stdout: str, stderr: str, image: str) -> List[ContainerVulnerability]:
        """Parse Grype JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            matches = data.get('matches', [])

            for match in matches:
                vulnerability = match.get('vulnerability', {})
                artifact = match.get('artifact', {})

                severity_map = {
                    'Critical': 'critical',
                    'High': 'high',
                    'Medium': 'medium',
                    'Low': 'low'
                }

                container_vuln = ContainerVulnerability(
                    vulnerability_id=vulnerability.get('id', 'unknown'),
                    package_name=artifact.get('name', ''),
                    installed_version=artifact.get('version', ''),
                    fixed_version=self._extract_grype_fixed_version(match),
                    severity=severity_map.get(vulnerability.get('severity', 'Medium'), 'medium'),
                    description=vulnerability.get('description', ''),
                    cve_id=vulnerability.get('id') if vulnerability.get('id', '').startswith('CVE-') else None,
                    source_tool='grype',
                    image_name=image.split(':')[0] if ':' in image else image,
                    image_tag=image.split(':')[1] if ':' in image else 'latest'
                )
                vulnerabilities.append(container_vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Grype output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Grype output parsing failed: {str(e)}")

        return vulnerabilities

    def _extract_grype_fixed_version(self, match: Dict[str, Any]) -> Optional[str]:
        """Extract fixed version from Grype match"""
        related_vulnerabilities = match.get('relatedVulnerabilities', [])
        for rel_vuln in related_vulnerabilities:
            if 'fixedInVersion' in rel_vuln:
                return rel_vuln['fixedInVersion']

        return None

    def _extract_cvss_score(self, vuln: Dict[str, Any]) -> Optional[float]:
        """Extract CVSS score from vulnerability data"""
        cvss = vuln.get('CVSS', {})

        # Try different CVSS version formats
        for version in ['nvd', 'redhat', 'v3', 'v2']:
            if version in cvss:
                score = cvss[version].get('Score') or cvss[version].get('score')
                if score:
                    return float(score)

        return None

    async def _parse_hadolint_output(self, stdout: str, stderr: str, dockerfile_path: str) -> List[ContainerMisconfiguration]:
        """Parse Hadolint JSON output"""
        issues = []

        try:
            if not stdout.strip():
                return issues

            data = json.loads(stdout)

            for finding in data:
                severity_map = {
                    'error': 'high',
                    'warning': 'medium',
                    'info': 'low',
                    'style': 'low'
                }

                issue = ContainerMisconfiguration(
                    rule_id=finding.get('code', 'unknown'),
                    title=f"Hadolint: {finding.get('code', 'Unknown')}",
                    description=finding.get('message', ''),
                    severity=severity_map.get(finding.get('level', 'warning'), 'medium'),
                    file_path=dockerfile_path,
                    line_number=finding.get('line'),
                    category='dockerfile'
                )
                issues.append(issue)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Hadolint output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Hadolint output parsing failed: {str(e)}")

        return issues

    async def _parse_clair_output(self, stdout: str, stderr: str, image: str) -> List[ContainerVulnerability]:
        """Parse Clair scanner output (placeholder)"""
        # Clair integration would require a running Clair server
        return []

    async def _parse_docker_bench_output(self, stdout: str, stderr: str, context: str) -> List[Any]:
        """Parse Docker Bench Security output (placeholder)"""
        # Docker Bench Security integration would require parsing custom output format
        return []

    async def _parse_dive_output(self, stdout: str, stderr: str, image: str) -> List[Any]:
        """Parse Dive output (placeholder)"""
        # Dive integration would require handling interactive mode
        return []


# CLI interface for standalone usage
async def main():
    """CLI entry point for container scanner"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Container Scanner")
    parser.add_argument("project_path", help="Path to project directory")
    parser.add_argument("--tools", nargs="+", help="Specific tools to run")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", choices=["json", "text"], default="json", help="Output format")

    args = parser.parse_args()

    # Run scanner
    scanner = ContainerScanner()

    # Enable only specified tools if provided
    if args.tools:
        for tool_name in scanner.security_tools:
            scanner.security_tools[tool_name]['enabled'] = tool_name in args.tools

    config = {'project_path': args.project_path}
    results = await scanner.scan_async(config)

    # Output results
    if args.output:
        async with aiofiles.open(args.output, 'w') as f:
            if args.format == "json":
                await f.write(json.dumps(results, indent=2))
            else:
                await f.write(f"Container Scan Results\n")
                await f.write(f"=" * 50 + "\n")
                await f.write(f"Summary: {results['summary']}\n\n")

                for finding in results['findings']:
                    await f.write(f"Issue: {finding['title']}\n")
                    await f.write(f"Severity: {finding['severity']}\n")
                    await f.write(f"File: {finding.get('file_path', 'N/A')}\n")
                    await f.write(f"Description: {finding['description']}\n")
                    await f.write("-" * 30 + "\n")
    else:
        if args.format == "json":
            print(json.dumps(results, indent=2))
        else:
            print("Container Scan Results")
            print("=" * 50)
            print(f"Summary: {results['summary']}")
            print()

            for finding in results['findings']:
                print(f"Issue: {finding['title']}")
                print(f"Severity: {finding['severity']}")
                print(f"File: {finding.get('file_path', 'N/A')}")
                print(f"Description: {finding['description']}")
                print("-" * 30)


if __name__ == "__main__":
    asyncio.run(main())