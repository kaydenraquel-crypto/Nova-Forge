"""
Infrastructure Scanner for Nova Forge Security System
Scans infrastructure as code (IaC) files for security misconfigurations
"""

import asyncio
import json
import logging
import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import yaml


@dataclass
class InfrastructureVulnerability:
    """Represents an infrastructure security vulnerability"""
    rule_id: str
    title: str
    description: str
    severity: str
    resource_type: str
    resource_name: str
    file_path: str
    line_number: Optional[int] = None
    remediation: str = ""
    category: str = "infrastructure"
    compliance_framework: Optional[str] = None
    source_tool: str = "infrastructure_scanner"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            "id": f"infra_{self.rule_id}_{hash(self.file_path + str(self.line_number or 0))}",
            "title": self.title,
            "description": self.description,
            "severity": self.severity.lower(),
            "category": self.category,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "code_snippet": f"{self.resource_type}.{self.resource_name}",
            "scanner_name": self.source_tool,
            "remediation_suggestions": [self.remediation] if self.remediation else [],
            "tags": ["infrastructure", "iac", self.resource_type],
            "confidence": 0.8
        }


class InfrastructureScanner:
    """
    Infrastructure Security Scanner
    Scans Infrastructure as Code (IaC) files for security misconfigurations
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.security_tools = self._initialize_security_tools()
        self.iac_patterns = self._load_iac_patterns()
        self.security_rules = self._load_security_rules()

        self.logger.info("InfrastructureScanner initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("InfrastructureScanner")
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
        """Initialize infrastructure security tools"""
        return {
            'checkov': {
                'command': ['checkov', '--framework', 'all', '--output', 'json'],
                'enabled': True,
                'parser': self._parse_checkov_output
            },
            'tfsec': {
                'command': ['tfsec', '--format', 'json'],
                'enabled': True,
                'parser': self._parse_tfsec_output
            },
            'terrascan': {
                'command': ['terrascan', 'scan', '--output', 'json'],
                'enabled': True,
                'parser': self._parse_terrascan_output
            },
            'kics': {
                'command': ['kics', 'scan', '--output-format', 'json'],
                'enabled': True,
                'parser': self._parse_kics_output
            },
            'cfn_nag': {
                'command': ['cfn_nag_scan', '--output-format', 'json'],
                'enabled': True,
                'parser': self._parse_cfn_nag_output
            },
            'prowler': {
                'command': ['prowler', '-M', 'json'],
                'enabled': False,  # Requires AWS credentials
                'parser': self._parse_prowler_output
            }
        }

    def _load_iac_patterns(self) -> Dict[str, Set[str]]:
        """Load Infrastructure as Code file patterns"""
        return {
            'terraform': {'.tf', '.tfvars', '.tf.json'},
            'cloudformation': {'.yaml', '.yml', '.json', '.template'},
            'kubernetes': {'.yaml', '.yml'},
            'ansible': {'.yaml', '.yml'},
            'helm': {'.yaml', '.yml'},
            'docker_compose': {'docker-compose.yml', 'docker-compose.yaml'},
            'azure_arm': {'.json', '.template'},
            'bicep': {'.bicep'},
            'pulumi': {'.py', '.ts', '.js', '.go', '.cs', '.yaml', '.yml'}
        }

    def _load_security_rules(self) -> Dict[str, Dict[str, Any]]:
        """Load infrastructure security rules"""
        return {
            # AWS Security Rules
            'aws_s3_public_bucket': {
                'pattern': r'aws_s3_bucket.*public.*true',
                'severity': 'high',
                'description': 'S3 bucket configured for public access',
                'remediation': 'Set bucket ACL to private',
                'category': 'data_exposure',
                'frameworks': ['terraform', 'cloudformation']
            },
            'aws_ec2_public_ip': {
                'pattern': r'associate_public_ip_address.*=.*true',
                'severity': 'medium',
                'description': 'EC2 instance with public IP address',
                'remediation': 'Use private IP addresses and NAT gateway for internet access',
                'category': 'network_security',
                'frameworks': ['terraform']
            },
            'aws_rds_public_access': {
                'pattern': r'publicly_accessible.*=.*true',
                'severity': 'high',
                'description': 'RDS instance accessible from the internet',
                'remediation': 'Set publicly_accessible to false',
                'category': 'data_exposure',
                'frameworks': ['terraform']
            },
            'aws_security_group_wide_open': {
                'pattern': r'cidr_blocks.*=.*\["0\.0\.0\.0/0"\]',
                'severity': 'high',
                'description': 'Security group allows access from anywhere',
                'remediation': 'Restrict CIDR blocks to specific IP ranges',
                'category': 'network_security',
                'frameworks': ['terraform']
            },

            # Kubernetes Security Rules
            'k8s_privileged_container': {
                'pattern': r'privileged:\s*true',
                'severity': 'critical',
                'description': 'Container running in privileged mode',
                'remediation': 'Remove privileged: true unless absolutely necessary',
                'category': 'privilege_escalation',
                'frameworks': ['kubernetes']
            },
            'k8s_root_user': {
                'pattern': r'runAsUser:\s*0',
                'severity': 'high',
                'description': 'Container running as root user',
                'remediation': 'Set runAsUser to non-zero value',
                'category': 'privilege_escalation',
                'frameworks': ['kubernetes']
            },
            'k8s_host_network': {
                'pattern': r'hostNetwork:\s*true',
                'severity': 'high',
                'description': 'Pod using host network',
                'remediation': 'Remove hostNetwork: true unless necessary',
                'category': 'network_security',
                'frameworks': ['kubernetes']
            },
            'k8s_host_path_mount': {
                'pattern': r'hostPath:',
                'severity': 'medium',
                'description': 'Pod mounting host filesystem',
                'remediation': 'Use persistent volumes instead of hostPath',
                'category': 'file_security',
                'frameworks': ['kubernetes']
            },

            # Docker Security Rules
            'docker_privileged_mode': {
                'pattern': r'privileged:\s*true',
                'severity': 'critical',
                'description': 'Docker container in privileged mode',
                'remediation': 'Remove privileged mode unless absolutely necessary',
                'category': 'privilege_escalation',
                'frameworks': ['docker_compose']
            },
            'docker_host_network': {
                'pattern': r'network_mode:\s*host',
                'severity': 'medium',
                'description': 'Container using host network',
                'remediation': 'Use bridge network mode',
                'category': 'network_security',
                'frameworks': ['docker_compose']
            },

            # General Infrastructure Rules
            'hardcoded_secrets': {
                'pattern': r'(password|secret|key|token)\s*[:=]\s*["\'][^"\']+["\']',
                'severity': 'critical',
                'description': 'Hardcoded secrets in infrastructure code',
                'remediation': 'Use secret management services or environment variables',
                'category': 'authentication',
                'frameworks': ['terraform', 'cloudformation', 'kubernetes', 'ansible']
            },
            'http_protocol': {
                'pattern': r'protocol.*["\']http["\']',
                'severity': 'medium',
                'description': 'Using HTTP instead of HTTPS',
                'remediation': 'Use HTTPS protocol for secure communication',
                'category': 'network_security',
                'frameworks': ['terraform', 'cloudformation', 'kubernetes']
            },
            'weak_encryption': {
                'pattern': r'(encryption|cipher).*["\']?(AES128|DES|3DES|RC4)["\']?',
                'severity': 'high',
                'description': 'Weak encryption algorithm configured',
                'remediation': 'Use strong encryption algorithms like AES-256',
                'category': 'cryptography',
                'frameworks': ['terraform', 'cloudformation']
            }
        }

    async def scan_async(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform asynchronous infrastructure scanning

        Args:
            config: Scanner configuration

        Returns:
            Dictionary with scan results
        """
        try:
            project_path = config.get('project_path', '.')
            self.logger.info(f"Starting infrastructure scan for: {project_path}")

            # Discover infrastructure files
            iac_files = await self._discover_iac_files(project_path)

            if not iac_files:
                self.logger.info("No infrastructure files found")
                return {
                    'findings': [],
                    'scanned_files': 0,
                    'errors': [],
                    'summary': 'No infrastructure files found'
                }

            all_vulnerabilities = []
            scanned_files = 0
            errors = []

            # Scan files with pattern-based rules
            pattern_vulnerabilities = await self._scan_with_patterns(iac_files)
            all_vulnerabilities.extend(pattern_vulnerabilities)

            # Run security tools
            for tool_name, tool_config in self.security_tools.items():
                if not tool_config['enabled']:
                    continue

                try:
                    self.logger.info(f"Running {tool_name}")
                    tool_vulns = await self._run_security_tool(
                        tool_name, tool_config, project_path, iac_files
                    )
                    all_vulnerabilities.extend(tool_vulns)

                except Exception as e:
                    error_msg = f"{tool_name} failed: {str(e)}"
                    self.logger.error(error_msg)
                    errors.append(error_msg)

            # Perform framework-specific analysis
            framework_vulnerabilities = await self._analyze_by_framework(iac_files)
            all_vulnerabilities.extend(framework_vulnerabilities)

            scanned_files = len(iac_files)

            # Convert to findings format
            findings = [vuln.to_dict() for vuln in all_vulnerabilities]

            result = {
                'findings': findings,
                'scanned_files': scanned_files,
                'iac_files': [str(f) for f in iac_files],
                'frameworks_detected': list(self._detect_frameworks(iac_files)),
                'tools_used': [name for name, config in self.security_tools.items()
                              if config['enabled']],
                'errors': errors,
                'summary': f"Scanned {scanned_files} infrastructure files, found {len(all_vulnerabilities)} issues"
            }

            self.logger.info(f"Infrastructure scan completed. Found {len(all_vulnerabilities)} issues")
            return result

        except Exception as e:
            error_msg = f"Infrastructure scan failed: {str(e)}"
            self.logger.error(error_msg)
            return {
                'findings': [],
                'scanned_files': 0,
                'errors': [error_msg],
                'summary': 'Scan failed'
            }

    def scan(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Synchronous wrapper for infrastructure scanning"""
        return asyncio.run(self.scan_async(config))

    async def _discover_iac_files(self, project_path: str) -> List[Path]:
        """Discover Infrastructure as Code files"""
        iac_files = []

        # Common IaC file patterns and names
        iac_file_patterns = {
            '*.tf', '*.tfvars', '*.tf.json',  # Terraform
            '*.template', '*.cfn',  # CloudFormation
            'kubernetes/*.yaml', 'kubernetes/*.yml', 'k8s/*.yaml', 'k8s/*.yml',  # Kubernetes
            'helm/**/*.yaml', 'helm/**/*.yml',  # Helm
            'ansible/*.yaml', 'ansible/*.yml', 'playbook*.yml',  # Ansible
            'docker-compose*.yml', 'docker-compose*.yaml',  # Docker Compose
            '*.bicep',  # Azure Bicep
            'Pulumi*.yaml', 'Pulumi*.yml'  # Pulumi
        }

        for root, dirs, files in os.walk(project_path):
            # Skip hidden directories and common ignore patterns
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__']]

            for file in files:
                file_path = Path(root) / file

                # Check if file matches IaC patterns
                if self._is_iac_file(file_path):
                    iac_files.append(file_path)

        return iac_files

    def _is_iac_file(self, file_path: Path) -> bool:
        """Check if file is an Infrastructure as Code file"""
        file_name = file_path.name.lower()
        file_ext = file_path.suffix.lower()
        parent_dir = file_path.parent.name.lower()

        # Terraform files
        if file_ext in {'.tf', '.tfvars'} or file_name.endswith('.tf.json'):
            return True

        # CloudFormation files
        if 'template' in file_name or file_name.endswith('.cfn'):
            return True

        # Kubernetes files
        if (file_ext in {'.yaml', '.yml'} and
            ('kubernetes' in str(file_path).lower() or
             'k8s' in str(file_path).lower() or
             any(keyword in file_name for keyword in ['deployment', 'service', 'ingress', 'configmap', 'secret']))):
            return True

        # Docker Compose files
        if 'docker-compose' in file_name:
            return True

        # Helm files
        if 'helm' in str(file_path).lower() and file_ext in {'.yaml', '.yml'}:
            return True

        # Ansible files
        if (file_ext in {'.yaml', '.yml'} and
            ('ansible' in str(file_path).lower() or
             'playbook' in file_name or
             'inventory' in file_name)):
            return True

        # Azure Bicep files
        if file_ext == '.bicep':
            return True

        # Pulumi files
        if 'pulumi' in file_name.lower():
            return True

        return False

    def _detect_frameworks(self, iac_files: List[Path]) -> Set[str]:
        """Detect Infrastructure as Code frameworks in use"""
        frameworks = set()

        for file_path in iac_files:
            file_ext = file_path.suffix.lower()
            file_name = file_path.name.lower()

            if file_ext in {'.tf', '.tfvars'} or file_name.endswith('.tf.json'):
                frameworks.add('terraform')
            elif 'template' in file_name or file_name.endswith('.cfn'):
                frameworks.add('cloudformation')
            elif 'docker-compose' in file_name:
                frameworks.add('docker_compose')
            elif file_ext == '.bicep':
                frameworks.add('bicep')
            elif 'kubernetes' in str(file_path).lower() or 'k8s' in str(file_path).lower():
                frameworks.add('kubernetes')
            elif 'helm' in str(file_path).lower():
                frameworks.add('helm')
            elif 'ansible' in str(file_path).lower() or 'playbook' in file_name:
                frameworks.add('ansible')
            elif 'pulumi' in file_name.lower():
                frameworks.add('pulumi')

        return frameworks

    async def _scan_with_patterns(self, iac_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Scan files using pattern-based security rules"""
        vulnerabilities = []

        for file_path in iac_files:
            try:
                async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = await f.read()

                file_vulns = await self._analyze_file_content(content, str(file_path))
                vulnerabilities.extend(file_vulns)

            except Exception as e:
                self.logger.error(f"Failed to scan file {file_path}: {str(e)}")

        return vulnerabilities

    async def _analyze_file_content(self, content: str, file_path: str) -> List[InfrastructureVulnerability]:
        """Analyze file content for security issues"""
        vulnerabilities = []
        lines = content.split('\n')

        # Determine framework based on file path/extension
        framework = self._determine_framework(file_path)

        for rule_name, rule_config in self.security_rules.items():
            # Skip rules that don't apply to this framework
            if framework and framework not in rule_config.get('frameworks', []):
                continue

            pattern = rule_config['pattern']

            for line_num, line in enumerate(lines, 1):
                if re.search(pattern, line, re.IGNORECASE):
                    # Extract resource information
                    resource_type, resource_name = self._extract_resource_info(line, framework)

                    vuln = InfrastructureVulnerability(
                        rule_id=rule_name,
                        title=f"Infrastructure: {rule_name.replace('_', ' ').title()}",
                        description=rule_config['description'],
                        severity=rule_config['severity'],
                        resource_type=resource_type,
                        resource_name=resource_name,
                        file_path=file_path,
                        line_number=line_num,
                        remediation=rule_config['remediation'],
                        category=rule_config['category']
                    )
                    vulnerabilities.append(vuln)

        return vulnerabilities

    def _determine_framework(self, file_path: str) -> Optional[str]:
        """Determine the IaC framework based on file path"""
        file_path_lower = file_path.lower()
        file_name = Path(file_path).name.lower()
        file_ext = Path(file_path).suffix.lower()

        if file_ext in {'.tf', '.tfvars'} or file_name.endswith('.tf.json'):
            return 'terraform'
        elif 'docker-compose' in file_name:
            return 'docker_compose'
        elif 'kubernetes' in file_path_lower or 'k8s' in file_path_lower:
            return 'kubernetes'
        elif 'helm' in file_path_lower:
            return 'helm'
        elif 'ansible' in file_path_lower or 'playbook' in file_name:
            return 'ansible'
        elif 'template' in file_name or file_name.endswith('.cfn'):
            return 'cloudformation'
        elif file_ext == '.bicep':
            return 'bicep'

        return None

    def _extract_resource_info(self, line: str, framework: Optional[str]) -> Tuple[str, str]:
        """Extract resource type and name from line"""
        if framework == 'terraform':
            # Try to extract Terraform resource
            tf_match = re.search(r'resource\s+"([^"]+)"\s+"([^"]+)"', line)
            if tf_match:
                return tf_match.group(1), tf_match.group(2)

        elif framework == 'kubernetes':
            # Try to extract Kubernetes resource
            k8s_match = re.search(r'kind:\s*(\w+)', line)
            if k8s_match:
                return k8s_match.group(1), 'unknown'

        # Generic extraction
        if ':' in line:
            parts = line.split(':')
            if len(parts) >= 2:
                return parts[0].strip(), parts[1].strip()

        return 'unknown', 'unknown'

    async def _run_security_tool(self, tool_name: str, tool_config: Dict[str, Any],
                                project_path: str, iac_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Run a specific security tool"""
        vulnerabilities = []

        try:
            # Check if tool is available
            if not await self._is_tool_available(tool_config['command'][0]):
                self.logger.warning(f"Tool {tool_name} not available")
                return vulnerabilities

            # Prepare command
            command = tool_config['command'].copy()

            # Tool-specific command preparation
            if tool_name == 'checkov':
                command.extend(['--directory', project_path])
            elif tool_name == 'tfsec':
                command.append(project_path)
            elif tool_name == 'terrascan':
                command.extend(['--iac-dir', project_path])
            elif tool_name == 'kics':
                command.extend(['--path', project_path])
            elif tool_name == 'cfn_nag':
                # CFN-nag scans individual files
                cf_files = [f for f in iac_files if self._is_cloudformation_file(f)]
                if cf_files:
                    command.append(str(cf_files[0]))  # Scan first CF file
                else:
                    return vulnerabilities
            else:
                command.append(project_path)

            self.logger.debug(f"Running: {' '.join(command)}")

            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=project_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=300  # 5 minute timeout
            )

            # Parse output using tool-specific parser
            if process.returncode == 0 or stdout:
                parser = tool_config['parser']
                vulnerabilities = await parser(stdout.decode(), stderr.decode(), project_path)

        except asyncio.TimeoutError:
            self.logger.error(f"Tool {tool_name} timed out")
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

    def _is_cloudformation_file(self, file_path: Path) -> bool:
        """Check if file is a CloudFormation template"""
        file_name = file_path.name.lower()
        return 'template' in file_name or file_name.endswith('.cfn')

    async def _analyze_by_framework(self, iac_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Perform framework-specific security analysis"""
        vulnerabilities = []

        # Group files by framework
        framework_files = {}
        for file_path in iac_files:
            framework = self._determine_framework(str(file_path))
            if framework:
                if framework not in framework_files:
                    framework_files[framework] = []
                framework_files[framework].append(file_path)

        # Analyze each framework
        for framework, files in framework_files.items():
            try:
                if framework == 'terraform':
                    tf_vulns = await self._analyze_terraform_files(files)
                    vulnerabilities.extend(tf_vulns)
                elif framework == 'kubernetes':
                    k8s_vulns = await self._analyze_kubernetes_files(files)
                    vulnerabilities.extend(k8s_vulns)
                elif framework == 'docker_compose':
                    compose_vulns = await self._analyze_compose_files(files)
                    vulnerabilities.extend(compose_vulns)

            except Exception as e:
                self.logger.error(f"Framework analysis failed for {framework}: {str(e)}")

        return vulnerabilities

    async def _analyze_terraform_files(self, tf_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Analyze Terraform files for security issues"""
        vulnerabilities = []

        for file_path in tf_files:
            try:
                async with aiofiles.open(file_path, 'r') as f:
                    content = await f.read()

                # Check for common Terraform security issues
                lines = content.split('\n')

                for line_num, line in enumerate(lines, 1):
                    line = line.strip()

                    # Check for missing encryption
                    if ('aws_s3_bucket' in line and
                        'server_side_encryption_configuration' not in content):
                        vuln = InfrastructureVulnerability(
                            rule_id='s3_encryption_missing',
                            title='S3 Bucket Missing Encryption',
                            description='S3 bucket does not have server-side encryption configured',
                            severity='high',
                            resource_type='aws_s3_bucket',
                            resource_name=self._extract_resource_name(line),
                            file_path=str(file_path),
                            line_number=line_num,
                            remediation='Add server_side_encryption_configuration block',
                            category='cryptography'
                        )
                        vulnerabilities.append(vuln)

                    # Check for default VPC usage
                    if 'default' in line and 'vpc' in line.lower():
                        vuln = InfrastructureVulnerability(
                            rule_id='default_vpc_usage',
                            title='Default VPC Usage',
                            description='Using default VPC instead of custom VPC',
                            severity='medium',
                            resource_type='aws_vpc',
                            resource_name='default',
                            file_path=str(file_path),
                            line_number=line_num,
                            remediation='Create custom VPC with proper security groups',
                            category='network_security'
                        )
                        vulnerabilities.append(vuln)

            except Exception as e:
                self.logger.error(f"Failed to analyze Terraform file {file_path}: {str(e)}")

        return vulnerabilities

    async def _analyze_kubernetes_files(self, k8s_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Analyze Kubernetes files for security issues"""
        vulnerabilities = []

        for file_path in k8s_files:
            try:
                async with aiofiles.open(file_path, 'r') as f:
                    content = await f.read()

                # Parse YAML content
                try:
                    docs = yaml.safe_load_all(content)

                    for doc in docs:
                        if not isinstance(doc, dict):
                            continue

                        k8s_vulns = await self._analyze_k8s_resource(doc, str(file_path))
                        vulnerabilities.extend(k8s_vulns)

                except yaml.YAMLError as e:
                    self.logger.error(f"Failed to parse YAML in {file_path}: {str(e)}")

            except Exception as e:
                self.logger.error(f"Failed to analyze Kubernetes file {file_path}: {str(e)}")

        return vulnerabilities

    async def _analyze_k8s_resource(self, resource: Dict[str, Any], file_path: str) -> List[InfrastructureVulnerability]:
        """Analyze a single Kubernetes resource"""
        vulnerabilities = []

        kind = resource.get('kind', 'Unknown')
        metadata = resource.get('metadata', {})
        name = metadata.get('name', 'unknown')

        # Check for missing resource limits
        if kind in ['Deployment', 'Pod', 'StatefulSet', 'DaemonSet']:
            spec = resource.get('spec', {})

            # For Deployment, check template spec
            if kind == 'Deployment':
                template = spec.get('template', {})
                spec = template.get('spec', {})

            containers = spec.get('containers', [])

            for container in containers:
                if 'resources' not in container:
                    vuln = InfrastructureVulnerability(
                        rule_id='k8s_missing_resources',
                        title='Missing Resource Limits',
                        description=f'Container in {kind} {name} has no resource limits',
                        severity='medium',
                        resource_type=kind.lower(),
                        resource_name=name,
                        file_path=file_path,
                        remediation='Add resources.limits and resources.requests',
                        category='configuration'
                    )
                    vulnerabilities.append(vuln)

                # Check for latest image tag
                image = container.get('image', '')
                if ':latest' in image or ':' not in image:
                    vuln = InfrastructureVulnerability(
                        rule_id='k8s_latest_image_tag',
                        title='Using Latest Image Tag',
                        description=f'Container uses latest tag or no tag specified',
                        severity='medium',
                        resource_type=kind.lower(),
                        resource_name=name,
                        file_path=file_path,
                        remediation='Use specific version tags',
                        category='configuration'
                    )
                    vulnerabilities.append(vuln)

        # Check for missing security context
        if kind in ['Deployment', 'Pod', 'StatefulSet', 'DaemonSet']:
            spec = resource.get('spec', {})

            if kind == 'Deployment':
                template = spec.get('template', {})
                spec = template.get('spec', {})

            if 'securityContext' not in spec:
                vuln = InfrastructureVulnerability(
                    rule_id='k8s_missing_security_context',
                    title='Missing Security Context',
                    description=f'{kind} {name} has no security context defined',
                    severity='medium',
                    resource_type=kind.lower(),
                    resource_name=name,
                    file_path=file_path,
                    remediation='Add securityContext with runAsNonRoot: true',
                    category='privilege_escalation'
                )
                vulnerabilities.append(vuln)

        return vulnerabilities

    async def _analyze_compose_files(self, compose_files: List[Path]) -> List[InfrastructureVulnerability]:
        """Analyze Docker Compose files for security issues"""
        vulnerabilities = []

        for file_path in compose_files:
            try:
                async with aiofiles.open(file_path, 'r') as f:
                    content = await f.read()

                compose_data = yaml.safe_load(content)
                services = compose_data.get('services', {})

                for service_name, service_config in services.items():
                    # Check for restart policy
                    restart = service_config.get('restart', 'no')
                    if restart == 'always':
                        vuln = InfrastructureVulnerability(
                            rule_id='compose_always_restart',
                            title='Always Restart Policy',
                            description=f'Service {service_name} has restart: always',
                            severity='low',
                            resource_type='service',
                            resource_name=service_name,
                            file_path=str(file_path),
                            remediation='Consider using unless-stopped instead of always',
                            category='configuration'
                        )
                        vulnerabilities.append(vuln)

                    # Check for bind mounts to sensitive directories
                    volumes = service_config.get('volumes', [])
                    for volume in volumes:
                        if isinstance(volume, str) and volume.startswith('/'):
                            host_path = volume.split(':')[0]
                            if host_path in ['/etc', '/var', '/root', '/home']:
                                vuln = InfrastructureVulnerability(
                                    rule_id='compose_sensitive_volume',
                                    title='Sensitive Directory Mount',
                                    description=f'Service {service_name} mounts sensitive directory {host_path}',
                                    severity='high',
                                    resource_type='service',
                                    resource_name=service_name,
                                    file_path=str(file_path),
                                    remediation='Avoid mounting sensitive host directories',
                                    category='file_security'
                                )
                                vulnerabilities.append(vuln)

            except Exception as e:
                self.logger.error(f"Failed to analyze compose file {file_path}: {str(e)}")

        return vulnerabilities

    def _extract_resource_name(self, line: str) -> str:
        """Extract resource name from Terraform line"""
        match = re.search(r'"([^"]+)"', line)
        return match.group(1) if match else 'unknown'

    # Tool output parsers
    async def _parse_checkov_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse Checkov JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for result in data.get('results', {}).get('failed_checks', []):
                severity_map = {
                    'CRITICAL': 'critical',
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }

                vuln = InfrastructureVulnerability(
                    rule_id=result.get('check_id', 'unknown'),
                    title=f"Checkov: {result.get('check_name', 'Security Issue')}",
                    description=result.get('description', ''),
                    severity=severity_map.get(result.get('severity', 'MEDIUM'), 'medium'),
                    resource_type=result.get('resource', '').split('.')[0] if '.' in result.get('resource', '') else 'unknown',
                    resource_name=result.get('resource', '').split('.')[1] if '.' in result.get('resource', '') else 'unknown',
                    file_path=result.get('file_path', ''),
                    line_number=result.get('file_line_range', [0])[0] if result.get('file_line_range') else None,
                    remediation=result.get('guideline', ''),
                    source_tool='checkov'
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Checkov output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Checkov output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_tfsec_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse TFSec JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for result in data.get('results', []):
                severity_map = {
                    'CRITICAL': 'critical',
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }

                vuln = InfrastructureVulnerability(
                    rule_id=result.get('rule_id', 'unknown'),
                    title=f"TFSec: {result.get('rule_description', 'Security Issue')}",
                    description=result.get('description', ''),
                    severity=severity_map.get(result.get('severity', 'MEDIUM'), 'medium'),
                    resource_type='terraform',
                    resource_name=result.get('resource', 'unknown'),
                    file_path=result.get('location', {}).get('filename', ''),
                    line_number=result.get('location', {}).get('start_line'),
                    remediation=result.get('impact', ''),
                    source_tool='tfsec'
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse TFSec output: {str(e)}")
        except Exception as e:
            self.logger.error(f"TFSec output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_terrascan_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse Terrascan JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for result in data.get('results', {}).get('violations', []):
                severity_map = {
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }

                vuln = InfrastructureVulnerability(
                    rule_id=result.get('rule_id', 'unknown'),
                    title=f"Terrascan: {result.get('rule_name', 'Security Issue')}",
                    description=result.get('description', ''),
                    severity=severity_map.get(result.get('severity', 'MEDIUM'), 'medium'),
                    resource_type=result.get('resource_type', 'unknown'),
                    resource_name=result.get('resource_name', 'unknown'),
                    file_path=result.get('file', ''),
                    line_number=result.get('line', 0),
                    source_tool='terrascan'
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Terrascan output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Terrascan output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_kics_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse KICS JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for query in data.get('queries', []):
                for file_result in query.get('files', []):
                    severity_map = {
                        'HIGH': 'high',
                        'MEDIUM': 'medium',
                        'LOW': 'low',
                        'INFO': 'info'
                    }

                    vuln = InfrastructureVulnerability(
                        rule_id=query.get('query_id', 'unknown'),
                        title=f"KICS: {query.get('query_name', 'Security Issue')}",
                        description=query.get('description', ''),
                        severity=severity_map.get(query.get('severity', 'MEDIUM'), 'medium'),
                        resource_type=file_result.get('resource_type', 'unknown'),
                        resource_name=file_result.get('resource_name', 'unknown'),
                        file_path=file_result.get('file_name', ''),
                        line_number=file_result.get('line', 0),
                        source_tool='kics'
                    )
                    vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse KICS output: {str(e)}")
        except Exception as e:
            self.logger.error(f"KICS output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_cfn_nag_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse CFN-Nag JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for file_result in data:
                file_path = file_result.get('filename', '')

                for violation in file_result.get('file_results', {}).get('violations', []):
                    vuln = InfrastructureVulnerability(
                        rule_id=violation.get('id', 'unknown'),
                        title=f"CFN-Nag: {violation.get('type', 'Security Issue')}",
                        description=violation.get('message', ''),
                        severity='medium',  # CFN-Nag doesn't provide severity
                        resource_type=violation.get('logical_resource_ids', ['unknown'])[0],
                        resource_name=violation.get('logical_resource_ids', ['unknown'])[0],
                        file_path=file_path,
                        line_number=violation.get('line_numbers', [0])[0] if violation.get('line_numbers') else None,
                        source_tool='cfn_nag'
                    )
                    vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse CFN-Nag output: {str(e)}")
        except Exception as e:
            self.logger.error(f"CFN-Nag output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_prowler_output(self, stdout: str, stderr: str, project_path: str) -> List[InfrastructureVulnerability]:
        """Parse Prowler JSON output (placeholder)"""
        # Prowler requires AWS credentials and scans live AWS environment
        return []


# CLI interface for standalone usage
async def main():
    """CLI entry point for infrastructure scanner"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Infrastructure Scanner")
    parser.add_argument("project_path", help="Path to project directory")
    parser.add_argument("--tools", nargs="+", help="Specific tools to run")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", choices=["json", "text"], default="json", help="Output format")

    args = parser.parse_args()

    # Run scanner
    scanner = InfrastructureScanner()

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
                await f.write(f"Infrastructure Scan Results\n")
                await f.write(f"=" * 50 + "\n")
                await f.write(f"Summary: {results['summary']}\n\n")

                for finding in results['findings']:
                    await f.write(f"Issue: {finding['title']}\n")
                    await f.write(f"Severity: {finding['severity']}\n")
                    await f.write(f"File: {finding['file_path']}:{finding.get('line_number', 'N/A')}\n")
                    await f.write(f"Description: {finding['description']}\n")
                    await f.write("-" * 30 + "\n")
    else:
        if args.format == "json":
            print(json.dumps(results, indent=2))
        else:
            print("Infrastructure Scan Results")
            print("=" * 50)
            print(f"Summary: {results['summary']}")
            print()

            for finding in results['findings']:
                print(f"Issue: {finding['title']}")
                print(f"Severity: {finding['severity']}")
                print(f"File: {finding['file_path']}:{finding.get('line_number', 'N/A')}")
                print(f"Description: {finding['description']}")
                print("-" * 30)


if __name__ == "__main__":
    asyncio.run(main())