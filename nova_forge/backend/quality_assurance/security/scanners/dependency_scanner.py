"""
Dependency Scanner for Nova Forge Security System
Scans for vulnerable dependencies and packages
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
import aiohttp
import packaging.version as version_parser


@dataclass
class DependencyVulnerability:
    """Represents a dependency vulnerability"""
    package_name: str
    current_version: str
    vulnerable_versions: str
    fixed_version: Optional[str]
    cve_id: Optional[str]
    severity: str
    description: str
    advisory_url: Optional[str] = None
    cvss_score: Optional[float] = None
    source: str = "dependency_scanner"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            "id": f"dep_{self.package_name}_{self.cve_id or 'unknown'}",
            "title": f"Vulnerable dependency: {self.package_name}",
            "description": self.description,
            "severity": self.severity.lower(),
            "category": "dependency",
            "file_path": None,
            "line_number": None,
            "code_snippet": f"{self.package_name}=={self.current_version}",
            "cwe_id": "CWE-1104",  # Use of Unmaintained Third Party Components
            "cvss_score": self.cvss_score,
            "scanner_name": self.source,
            "remediation_suggestions": [
                f"Update {self.package_name} to version {self.fixed_version}" if self.fixed_version
                else f"Review and update {self.package_name} to a secure version"
            ],
            "references": [self.advisory_url] if self.advisory_url else [],
            "tags": ["dependency", "package", self.package_name],
            "confidence": 0.9
        }


class DependencyScanner:
    """
    Dependency Scanner
    Scans for vulnerable dependencies across multiple package managers
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.vulnerability_databases = self._initialize_vulnerability_databases()
        self.package_managers = {
            'python': {
                'files': ['requirements.txt', 'Pipfile', 'setup.py', 'pyproject.toml'],
                'parser': self._parse_python_dependencies
            },
            'javascript': {
                'files': ['package.json', 'yarn.lock', 'package-lock.json'],
                'parser': self._parse_javascript_dependencies
            },
            'java': {
                'files': ['pom.xml', 'build.gradle', 'build.gradle.kts'],
                'parser': self._parse_java_dependencies
            },
            'ruby': {
                'files': ['Gemfile', 'Gemfile.lock'],
                'parser': self._parse_ruby_dependencies
            },
            'php': {
                'files': ['composer.json', 'composer.lock'],
                'parser': self._parse_php_dependencies
            },
            'go': {
                'files': ['go.mod', 'go.sum'],
                'parser': self._parse_go_dependencies
            },
            'csharp': {
                'files': ['packages.config', '*.csproj', '*.nuspec'],
                'parser': self._parse_csharp_dependencies
            }
        }

        self.logger.info("DependencyScanner initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("DependencyScanner")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _initialize_vulnerability_databases(self) -> Dict[str, Any]:
        """Initialize vulnerability databases and APIs"""
        return {
            'osv': {
                'base_url': 'https://api.osv.dev/v1/query',
                'enabled': True
            },
            'snyk': {
                'base_url': 'https://snyk.io/vuln',
                'enabled': False  # Requires API key
            },
            'github': {
                'base_url': 'https://api.github.com/advisories',
                'enabled': True
            },
            'npm_audit': {
                'command': 'npm audit --json',
                'enabled': True
            },
            'pip_audit': {
                'command': 'pip-audit --format=json',
                'enabled': True
            },
            'bundler_audit': {
                'command': 'bundler-audit check --format=json',
                'enabled': True
            },
            'safety': {
                'command': 'safety check --json',
                'enabled': True
            }
        }

    async def scan_async(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform asynchronous dependency scanning

        Args:
            config: Scanner configuration

        Returns:
            Dictionary with scan results
        """
        try:
            project_path = config.get('project_path', '.')
            self.logger.info(f"Starting dependency scan for: {project_path}")

            # Discover dependency files
            dependency_files = await self._discover_dependency_files(project_path)

            if not dependency_files:
                self.logger.info("No dependency files found")
                return {
                    'findings': [],
                    'scanned_files': 0,
                    'errors': [],
                    'summary': 'No dependency files found'
                }

            # Parse dependencies from all files
            all_dependencies = {}
            scanned_files = 0

            for file_path, package_manager in dependency_files:
                try:
                    self.logger.info(f"Parsing {package_manager} dependencies from {file_path}")
                    dependencies = await self._parse_dependencies(file_path, package_manager)

                    if dependencies:
                        all_dependencies[file_path] = {
                            'package_manager': package_manager,
                            'dependencies': dependencies
                        }
                        scanned_files += 1

                except Exception as e:
                    self.logger.error(f"Failed to parse {file_path}: {str(e)}")

            # Check for vulnerabilities
            vulnerabilities = []

            for file_path, file_data in all_dependencies.items():
                package_manager = file_data['package_manager']
                dependencies = file_data['dependencies']

                # Use package manager specific tools if available
                tool_vulns = await self._scan_with_tools(file_path, package_manager, dependencies)
                vulnerabilities.extend(tool_vulns)

                # Check against vulnerability databases
                db_vulns = await self._check_vulnerability_databases(dependencies, package_manager)
                vulnerabilities.extend(db_vulns)

            # Convert to findings format
            findings = [vuln.to_dict() for vuln in vulnerabilities]

            # Add file paths to findings
            for finding in findings:
                # Try to match package to file
                package_name = finding.get('code_snippet', '').split('==')[0]
                for file_path, file_data in all_dependencies.items():
                    if any(dep['name'] == package_name for dep in file_data['dependencies']):
                        finding['file_path'] = file_path
                        break

            result = {
                'findings': findings,
                'scanned_files': scanned_files,
                'total_dependencies': sum(len(fd['dependencies']) for fd in all_dependencies.values()),
                'dependency_files': list(all_dependencies.keys()),
                'package_managers': list(set(fd['package_manager'] for fd in all_dependencies.values())),
                'errors': [],
                'summary': f"Scanned {scanned_files} dependency files, found {len(vulnerabilities)} vulnerabilities"
            }

            self.logger.info(f"Dependency scan completed. Found {len(vulnerabilities)} vulnerabilities")
            return result

        except Exception as e:
            error_msg = f"Dependency scan failed: {str(e)}"
            self.logger.error(error_msg)
            return {
                'findings': [],
                'scanned_files': 0,
                'errors': [error_msg],
                'summary': 'Scan failed'
            }

    def scan(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Synchronous wrapper for dependency scanning"""
        return asyncio.run(self.scan_async(config))

    async def _discover_dependency_files(self, project_path: str) -> List[Tuple[str, str]]:
        """Discover dependency files in the project"""
        dependency_files = []

        for root, dirs, files in os.walk(project_path):
            # Skip hidden directories and common ignore patterns
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__']]

            for file in files:
                file_path = os.path.join(root, file)

                # Check which package manager this file belongs to
                for package_manager, config in self.package_managers.items():
                    for pattern in config['files']:
                        if self._matches_pattern(file, pattern):
                            dependency_files.append((file_path, package_manager))
                            break

        return dependency_files

    def _matches_pattern(self, filename: str, pattern: str) -> bool:
        """Check if filename matches a pattern"""
        if '*' in pattern:
            # Simple glob pattern matching
            import fnmatch
            return fnmatch.fnmatch(filename, pattern)
        else:
            return filename == pattern

    async def _parse_dependencies(self, file_path: str, package_manager: str) -> List[Dict[str, Any]]:
        """Parse dependencies from a file"""
        try:
            if package_manager in self.package_managers:
                parser = self.package_managers[package_manager]['parser']
                return await parser(file_path)
        except Exception as e:
            self.logger.error(f"Failed to parse {file_path}: {str(e)}")

        return []

    async def _parse_python_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Python dependencies"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            if file_path.endswith('requirements.txt'):
                dependencies = self._parse_requirements_txt(content)
            elif file_path.endswith('Pipfile'):
                dependencies = self._parse_pipfile(content)
            elif file_path.endswith('setup.py'):
                dependencies = self._parse_setup_py(content)
            elif file_path.endswith('pyproject.toml'):
                dependencies = self._parse_pyproject_toml(content)

        except Exception as e:
            self.logger.error(f"Failed to parse Python dependencies from {file_path}: {str(e)}")

        return dependencies

    def _parse_requirements_txt(self, content: str) -> List[Dict[str, Any]]:
        """Parse requirements.txt file"""
        dependencies = []

        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('-'):
                continue

            # Parse package specification
            match = re.match(r'^([a-zA-Z0-9\-_\.]+)([><=!~]+)([0-9\.]+)', line)
            if match:
                name, operator, version = match.groups()
                dependencies.append({
                    'name': name,
                    'version': version,
                    'operator': operator,
                    'raw': line
                })
            else:
                # Handle package names without version specifiers
                name_match = re.match(r'^([a-zA-Z0-9\-_\.]+)', line)
                if name_match:
                    dependencies.append({
                        'name': name_match.group(1),
                        'version': None,
                        'operator': None,
                        'raw': line
                    })

        return dependencies

    def _parse_pipfile(self, content: str) -> List[Dict[str, Any]]:
        """Parse Pipfile"""
        dependencies = []

        try:
            # Simple TOML-like parsing for Pipfile
            lines = content.split('\n')
            in_packages = False

            for line in lines:
                line = line.strip()

                if line == '[packages]':
                    in_packages = True
                    continue
                elif line.startswith('[') and in_packages:
                    in_packages = False
                    continue

                if in_packages and '=' in line:
                    parts = line.split('=', 1)
                    if len(parts) == 2:
                        name = parts[0].strip()
                        version_spec = parts[1].strip().strip('"\'')

                        # Extract version if present
                        version_match = re.search(r'[0-9\.]+', version_spec)
                        version = version_match.group() if version_match else None

                        dependencies.append({
                            'name': name,
                            'version': version,
                            'operator': None,
                            'raw': line
                        })

        except Exception as e:
            self.logger.error(f"Failed to parse Pipfile: {str(e)}")

        return dependencies

    def _parse_setup_py(self, content: str) -> List[Dict[str, Any]]:
        """Parse setup.py file"""
        dependencies = []

        try:
            # Extract install_requires from setup.py
            install_requires_match = re.search(
                r'install_requires\s*=\s*\[(.*?)\]',
                content,
                re.DOTALL
            )

            if install_requires_match:
                requires_content = install_requires_match.group(1)

                # Extract package specifications
                package_matches = re.findall(r'[\'"]([^\'"]+)[\'"]', requires_content)

                for package_spec in package_matches:
                    match = re.match(r'^([a-zA-Z0-9\-_\.]+)([><=!~]+)([0-9\.]+)', package_spec)
                    if match:
                        name, operator, version = match.groups()
                        dependencies.append({
                            'name': name,
                            'version': version,
                            'operator': operator,
                            'raw': package_spec
                        })

        except Exception as e:
            self.logger.error(f"Failed to parse setup.py: {str(e)}")

        return dependencies

    def _parse_pyproject_toml(self, content: str) -> List[Dict[str, Any]]:
        """Parse pyproject.toml file"""
        dependencies = []

        try:
            # Simple parsing for dependencies section
            lines = content.split('\n')
            in_dependencies = False

            for line in lines:
                line = line.strip()

                if 'dependencies' in line and '=' in line:
                    in_dependencies = True
                    continue
                elif line.startswith('[') and in_dependencies:
                    in_dependencies = False
                    continue

                if in_dependencies and line.startswith('"'):
                    # Extract package specification from quoted string
                    package_match = re.search(r'"([^"]+)"', line)
                    if package_match:
                        package_spec = package_match.group(1)

                        match = re.match(r'^([a-zA-Z0-9\-_\.]+)([><=!~]+)([0-9\.]+)', package_spec)
                        if match:
                            name, operator, version = match.groups()
                            dependencies.append({
                                'name': name,
                                'version': version,
                                'operator': operator,
                                'raw': package_spec
                            })

        except Exception as e:
            self.logger.error(f"Failed to parse pyproject.toml: {str(e)}")

        return dependencies

    async def _parse_javascript_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse JavaScript dependencies"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            if file_path.endswith('package.json'):
                dependencies = self._parse_package_json(content)
            elif file_path.endswith(('package-lock.json', 'yarn.lock')):
                dependencies = self._parse_lock_file(content)

        except Exception as e:
            self.logger.error(f"Failed to parse JavaScript dependencies from {file_path}: {str(e)}")

        return dependencies

    def _parse_package_json(self, content: str) -> List[Dict[str, Any]]:
        """Parse package.json file"""
        dependencies = []

        try:
            data = json.loads(content)

            # Parse dependencies and devDependencies
            for dep_type in ['dependencies', 'devDependencies']:
                if dep_type in data:
                    for name, version_spec in data[dep_type].items():
                        # Clean version specification
                        version = re.sub(r'[^0-9\.]', '', version_spec)

                        dependencies.append({
                            'name': name,
                            'version': version,
                            'operator': None,
                            'raw': f"{name}@{version_spec}",
                            'dev_dependency': dep_type == 'devDependencies'
                        })

        except Exception as e:
            self.logger.error(f"Failed to parse package.json: {str(e)}")

        return dependencies

    def _parse_lock_file(self, content: str) -> List[Dict[str, Any]]:
        """Parse lock files (simplified)"""
        dependencies = []

        # This is a simplified parser - in production you'd want more robust parsing
        try:
            if content.strip().startswith('{'):
                # JSON format (package-lock.json)
                data = json.loads(content)
                if 'dependencies' in data:
                    for name, info in data['dependencies'].items():
                        version = info.get('version', '')
                        dependencies.append({
                            'name': name,
                            'version': version,
                            'operator': '==',
                            'raw': f"{name}@{version}"
                        })
            else:
                # Yarn lock format (simplified)
                lines = content.split('\n')
                current_package = None

                for line in lines:
                    line = line.strip()
                    if line and not line.startswith(' ') and '@' in line:
                        # Package name line
                        package_match = re.match(r'^([^@]+)@', line)
                        if package_match:
                            current_package = package_match.group(1)
                    elif line.startswith('version ') and current_package:
                        # Version line
                        version_match = re.search(r'"([^"]+)"', line)
                        if version_match:
                            version = version_match.group(1)
                            dependencies.append({
                                'name': current_package,
                                'version': version,
                                'operator': '==',
                                'raw': f"{current_package}@{version}"
                            })
                            current_package = None

        except Exception as e:
            self.logger.error(f"Failed to parse lock file: {str(e)}")

        return dependencies

    async def _parse_java_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Java dependencies (simplified)"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            if file_path.endswith('pom.xml'):
                dependencies = self._parse_pom_xml(content)
            elif file_path.endswith(('build.gradle', 'build.gradle.kts')):
                dependencies = self._parse_gradle(content)

        except Exception as e:
            self.logger.error(f"Failed to parse Java dependencies from {file_path}: {str(e)}")

        return dependencies

    def _parse_pom_xml(self, content: str) -> List[Dict[str, Any]]:
        """Parse Maven pom.xml (simplified)"""
        dependencies = []

        try:
            # Simple regex-based parsing for dependencies
            dependency_pattern = r'<dependency>.*?<groupId>([^<]+)</groupId>.*?<artifactId>([^<]+)</artifactId>.*?<version>([^<]+)</version>.*?</dependency>'

            matches = re.findall(dependency_pattern, content, re.DOTALL)

            for group_id, artifact_id, version in matches:
                dependencies.append({
                    'name': f"{group_id}:{artifact_id}",
                    'version': version.strip(),
                    'operator': '==',
                    'raw': f"{group_id}:{artifact_id}:{version.strip()}"
                })

        except Exception as e:
            self.logger.error(f"Failed to parse pom.xml: {str(e)}")

        return dependencies

    def _parse_gradle(self, content: str) -> List[Dict[str, Any]]:
        """Parse Gradle build file (simplified)"""
        dependencies = []

        try:
            # Simple regex-based parsing for dependencies
            lines = content.split('\n')

            for line in lines:
                # Look for dependency declarations
                dep_match = re.search(r"implementation\s+['\"]([^:]+):([^:]+):([^'\"]+)['\"]", line)
                if not dep_match:
                    dep_match = re.search(r"compile\s+['\"]([^:]+):([^:]+):([^'\"]+)['\"]", line)

                if dep_match:
                    group_id, artifact_id, version = dep_match.groups()
                    dependencies.append({
                        'name': f"{group_id}:{artifact_id}",
                        'version': version,
                        'operator': '==',
                        'raw': f"{group_id}:{artifact_id}:{version}"
                    })

        except Exception as e:
            self.logger.error(f"Failed to parse Gradle file: {str(e)}")

        return dependencies

    async def _parse_ruby_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Ruby dependencies (simplified)"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            # Simple parsing for Gemfile
            lines = content.split('\n')

            for line in lines:
                line = line.strip()
                if line.startswith('gem '):
                    # Parse gem declaration
                    gem_match = re.search(r"gem\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]+)['\"])?", line)
                    if gem_match:
                        name = gem_match.group(1)
                        version = gem_match.group(2) if gem_match.group(2) else None

                        dependencies.append({
                            'name': name,
                            'version': version,
                            'operator': None,
                            'raw': line
                        })

        except Exception as e:
            self.logger.error(f"Failed to parse Ruby dependencies from {file_path}: {str(e)}")

        return dependencies

    async def _parse_php_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse PHP dependencies (simplified)"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            if file_path.endswith('composer.json'):
                data = json.loads(content)

                for dep_type in ['require', 'require-dev']:
                    if dep_type in data:
                        for name, version_spec in data[dep_type].items():
                            if name.startswith('php') or name.startswith('ext-'):
                                continue  # Skip PHP core and extensions

                            dependencies.append({
                                'name': name,
                                'version': version_spec,
                                'operator': None,
                                'raw': f"{name}:{version_spec}",
                                'dev_dependency': dep_type == 'require-dev'
                            })

        except Exception as e:
            self.logger.error(f"Failed to parse PHP dependencies from {file_path}: {str(e)}")

        return dependencies

    async def _parse_go_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Go dependencies (simplified)"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            if file_path.endswith('go.mod'):
                lines = content.split('\n')
                in_require = False

                for line in lines:
                    line = line.strip()

                    if line == 'require (':
                        in_require = True
                        continue
                    elif line == ')' and in_require:
                        in_require = False
                        continue

                    if in_require or line.startswith('require '):
                        # Parse require line
                        parts = line.replace('require ', '').strip().split()
                        if len(parts) >= 2:
                            name = parts[0]
                            version = parts[1]

                            dependencies.append({
                                'name': name,
                                'version': version,
                                'operator': '==',
                                'raw': f"{name} {version}"
                            })

        except Exception as e:
            self.logger.error(f"Failed to parse Go dependencies from {file_path}: {str(e)}")

        return dependencies

    async def _parse_csharp_dependencies(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse C# dependencies (simplified)"""
        dependencies = []

        try:
            async with aiofiles.open(file_path, 'r') as f:
                content = await f.read()

            # Parse PackageReference from .csproj files
            package_pattern = r'<PackageReference\s+Include="([^"]+)"\s+Version="([^"]+)"'
            matches = re.findall(package_pattern, content)

            for name, version in matches:
                dependencies.append({
                    'name': name,
                    'version': version,
                    'operator': '==',
                    'raw': f"{name} {version}"
                })

        except Exception as e:
            self.logger.error(f"Failed to parse C# dependencies from {file_path}: {str(e)}")

        return dependencies

    async def _scan_with_tools(self, file_path: str, package_manager: str,
                              dependencies: List[Dict[str, Any]]) -> List[DependencyVulnerability]:
        """Scan using package manager specific tools"""
        vulnerabilities = []

        try:
            file_dir = os.path.dirname(file_path)

            # Try package manager specific tools
            if package_manager == 'python' and self.vulnerability_databases['safety']['enabled']:
                vulns = await self._run_safety_check(file_dir)
                vulnerabilities.extend(vulns)

            elif package_manager == 'javascript' and self.vulnerability_databases['npm_audit']['enabled']:
                vulns = await self._run_npm_audit(file_dir)
                vulnerabilities.extend(vulns)

            elif package_manager == 'ruby' and self.vulnerability_databases['bundler_audit']['enabled']:
                vulns = await self._run_bundler_audit(file_dir)
                vulnerabilities.extend(vulns)

        except Exception as e:
            self.logger.error(f"Tool scanning failed for {file_path}: {str(e)}")

        return vulnerabilities

    async def _run_safety_check(self, directory: str) -> List[DependencyVulnerability]:
        """Run Python Safety check"""
        vulnerabilities = []

        try:
            process = await asyncio.create_subprocess_exec(
                'safety', 'check', '--json',
                cwd=directory,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0 or stdout:
                try:
                    results = json.loads(stdout.decode())

                    for result in results:
                        vuln = DependencyVulnerability(
                            package_name=result.get('package', ''),
                            current_version=result.get('installed_version', ''),
                            vulnerable_versions=result.get('vulnerability_id', ''),
                            fixed_version=None,
                            cve_id=result.get('vulnerability_id', ''),
                            severity='medium',  # Safety doesn't provide severity
                            description=result.get('advisory', ''),
                            advisory_url=None,
                            source='safety'
                        )
                        vulnerabilities.append(vuln)

                except json.JSONDecodeError:
                    self.logger.warning("Safety check returned invalid JSON")

        except FileNotFoundError:
            self.logger.debug("Safety tool not found")
        except Exception as e:
            self.logger.error(f"Safety check failed: {str(e)}")

        return vulnerabilities

    async def _run_npm_audit(self, directory: str) -> List[DependencyVulnerability]:
        """Run npm audit"""
        vulnerabilities = []

        try:
            process = await asyncio.create_subprocess_exec(
                'npm', 'audit', '--json',
                cwd=directory,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if stdout:
                try:
                    results = json.loads(stdout.decode())

                    if 'vulnerabilities' in results:
                        for package_name, vuln_data in results['vulnerabilities'].items():
                            if isinstance(vuln_data, dict):
                                vuln = DependencyVulnerability(
                                    package_name=package_name,
                                    current_version=vuln_data.get('range', ''),
                                    vulnerable_versions=vuln_data.get('range', ''),
                                    fixed_version=vuln_data.get('fixAvailable', {}).get('version') if isinstance(vuln_data.get('fixAvailable'), dict) else None,
                                    cve_id=None,
                                    severity=vuln_data.get('severity', 'medium'),
                                    description=vuln_data.get('title', ''),
                                    advisory_url=vuln_data.get('url'),
                                    source='npm_audit'
                                )
                                vulnerabilities.append(vuln)

                except json.JSONDecodeError:
                    self.logger.warning("npm audit returned invalid JSON")

        except FileNotFoundError:
            self.logger.debug("npm not found")
        except Exception as e:
            self.logger.error(f"npm audit failed: {str(e)}")

        return vulnerabilities

    async def _run_bundler_audit(self, directory: str) -> List[DependencyVulnerability]:
        """Run bundler-audit"""
        vulnerabilities = []

        try:
            process = await asyncio.create_subprocess_exec(
                'bundler-audit', 'check', '--format=json',
                cwd=directory,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if stdout:
                try:
                    results = json.loads(stdout.decode())

                    for result in results.get('results', []):
                        vuln = DependencyVulnerability(
                            package_name=result.get('gem', ''),
                            current_version=result.get('version', ''),
                            vulnerable_versions='',
                            fixed_version=result.get('patched_versions', [None])[0],
                            cve_id=result.get('cve'),
                            severity='medium',
                            description=result.get('title', ''),
                            advisory_url=result.get('url'),
                            source='bundler_audit'
                        )
                        vulnerabilities.append(vuln)

                except json.JSONDecodeError:
                    self.logger.warning("bundler-audit returned invalid JSON")

        except FileNotFoundError:
            self.logger.debug("bundler-audit not found")
        except Exception as e:
            self.logger.error(f"bundler-audit failed: {str(e)}")

        return vulnerabilities

    async def _check_vulnerability_databases(self, dependencies: List[Dict[str, Any]],
                                           package_manager: str) -> List[DependencyVulnerability]:
        """Check dependencies against vulnerability databases"""
        vulnerabilities = []

        # Check against OSV database
        if self.vulnerability_databases['osv']['enabled']:
            osv_vulns = await self._check_osv_database(dependencies, package_manager)
            vulnerabilities.extend(osv_vulns)

        return vulnerabilities

    async def _check_osv_database(self, dependencies: List[Dict[str, Any]],
                                 package_manager: str) -> List[DependencyVulnerability]:
        """Check against OSV (Open Source Vulnerabilities) database"""
        vulnerabilities = []

        try:
            # Map package manager to OSV ecosystem
            ecosystem_map = {
                'python': 'PyPI',
                'javascript': 'npm',
                'java': 'Maven',
                'ruby': 'RubyGems',
                'php': 'Packagist',
                'go': 'Go'
            }

            ecosystem = ecosystem_map.get(package_manager)
            if not ecosystem:
                return vulnerabilities

            # Check each dependency
            async with aiohttp.ClientSession() as session:
                for dep in dependencies:
                    if not dep.get('version'):
                        continue

                    query = {
                        "package": {
                            "ecosystem": ecosystem,
                            "name": dep['name']
                        },
                        "version": dep['version']
                    }

                    try:
                        async with session.post(
                            self.vulnerability_databases['osv']['base_url'],
                            json=query,
                            timeout=aiohttp.ClientTimeout(total=10)
                        ) as response:

                            if response.status == 200:
                                result = await response.json()

                                if 'vulns' in result:
                                    for vuln_data in result['vulns']:
                                        severity = self._extract_severity_from_osv(vuln_data)

                                        vuln = DependencyVulnerability(
                                            package_name=dep['name'],
                                            current_version=dep['version'],
                                            vulnerable_versions=self._extract_affected_versions(vuln_data),
                                            fixed_version=self._extract_fixed_version(vuln_data),
                                            cve_id=self._extract_cve_id(vuln_data),
                                            severity=severity,
                                            description=vuln_data.get('summary', ''),
                                            advisory_url=self._extract_advisory_url(vuln_data),
                                            cvss_score=self._extract_cvss_score(vuln_data),
                                            source='osv'
                                        )
                                        vulnerabilities.append(vuln)

                    except asyncio.TimeoutError:
                        self.logger.warning(f"OSV check timeout for {dep['name']}")
                    except Exception as e:
                        self.logger.error(f"OSV check failed for {dep['name']}: {str(e)}")

        except Exception as e:
            self.logger.error(f"OSV database check failed: {str(e)}")

        return vulnerabilities

    def _extract_severity_from_osv(self, vuln_data: Dict[str, Any]) -> str:
        """Extract severity from OSV vulnerability data"""
        severity = vuln_data.get('database_specific', {}).get('severity', 'medium')

        if isinstance(severity, str):
            return severity.lower()
        elif isinstance(severity, list) and severity:
            return severity[0].lower()

        return 'medium'

    def _extract_affected_versions(self, vuln_data: Dict[str, Any]) -> str:
        """Extract affected version ranges from OSV data"""
        affected = vuln_data.get('affected', [])
        if affected and isinstance(affected, list):
            ranges = affected[0].get('ranges', [])
            if ranges:
                return str(ranges[0].get('events', []))

        return 'unknown'

    def _extract_fixed_version(self, vuln_data: Dict[str, Any]) -> Optional[str]:
        """Extract fixed version from OSV data"""
        affected = vuln_data.get('affected', [])
        if affected and isinstance(affected, list):
            ranges = affected[0].get('ranges', [])
            if ranges:
                events = ranges[0].get('events', [])
                for event in events:
                    if 'fixed' in event:
                        return event['fixed']

        return None

    def _extract_cve_id(self, vuln_data: Dict[str, Any]) -> Optional[str]:
        """Extract CVE ID from OSV data"""
        aliases = vuln_data.get('aliases', [])
        for alias in aliases:
            if alias.startswith('CVE-'):
                return alias

        return vuln_data.get('id')

    def _extract_advisory_url(self, vuln_data: Dict[str, Any]) -> Optional[str]:
        """Extract advisory URL from OSV data"""
        references = vuln_data.get('references', [])
        for ref in references:
            if ref.get('type') == 'ADVISORY':
                return ref.get('url')

        return None

    def _extract_cvss_score(self, vuln_data: Dict[str, Any]) -> Optional[float]:
        """Extract CVSS score from OSV data"""
        severity = vuln_data.get('severity', [])
        for sev in severity:
            if sev.get('type') == 'CVSS_V3':
                score = sev.get('score')
                if isinstance(score, (int, float)):
                    return float(score)

        return None


# CLI interface for standalone usage
async def main():
    """CLI entry point for dependency scanner"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Dependency Scanner")
    parser.add_argument("project_path", help="Path to project directory")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", choices=["json", "text"], default="json", help="Output format")

    args = parser.parse_args()

    # Run scanner
    scanner = DependencyScanner()
    config = {'project_path': args.project_path}
    results = await scanner.scan_async(config)

    # Output results
    if args.output:
        async with aiofiles.open(args.output, 'w') as f:
            if args.format == "json":
                await f.write(json.dumps(results, indent=2))
            else:
                await f.write(f"Dependency Scan Results\n")
                await f.write(f"=" * 50 + "\n")
                await f.write(f"Summary: {results['summary']}\n\n")

                for finding in results['findings']:
                    await f.write(f"Vulnerability: {finding['title']}\n")
                    await f.write(f"Severity: {finding['severity']}\n")
                    await f.write(f"Description: {finding['description']}\n")
                    await f.write("-" * 30 + "\n")
    else:
        if args.format == "json":
            print(json.dumps(results, indent=2))
        else:
            print("Dependency Scan Results")
            print("=" * 50)
            print(f"Summary: {results['summary']}")
            print()

            for finding in results['findings']:
                print(f"Vulnerability: {finding['title']}")
                print(f"Severity: {finding['severity']}")
                print(f"Description: {finding['description']}")
                print("-" * 30)


if __name__ == "__main__":
    asyncio.run(main())