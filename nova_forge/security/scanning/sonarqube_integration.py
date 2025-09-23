"""
SonarQube Integration for Nova Forge Security Scanning

This module provides comprehensive integration with SonarQube for advanced
static application security testing (SAST) and code quality analysis.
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
from dataclasses import dataclass, asdict
import aiohttp
import requests


@dataclass
class SonarQubeConfig:
    """SonarQube configuration settings."""
    server_url: str
    token: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    organization: Optional[str] = None
    project_key: Optional[str] = None
    project_name: Optional[str] = None
    quality_gate: str = "Sonar way"
    timeout: int = 3600
    scanner_path: Optional[str] = None


@dataclass
class SonarQubeFinding:
    """Represents a SonarQube security finding."""
    id: str
    key: str
    rule: str
    severity: str
    type: str
    component: str
    line: Optional[int] = None
    message: str = ""
    debt: Optional[str] = None
    effort: Optional[str] = None
    author: Optional[str] = None
    creation_date: Optional[str] = None
    update_date: Optional[str] = None
    tags: List[str] = None
    status: str = "OPEN"
    resolution: Optional[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = []


class SonarQubeIntegration:
    """
    SonarQube integration for advanced security scanning.

    Provides comprehensive SAST analysis with quality gates,
    security hotspots detection, and vulnerability management.
    """

    def __init__(self, config: SonarQubeConfig):
        """Initialize SonarQube integration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.session = None

        # Quality profiles for different languages
        self.quality_profiles = {
            "python": "Sonar way Python",
            "javascript": "Sonar way JavaScript",
            "typescript": "Sonar way TypeScript",
            "java": "Sonar way Java",
            "csharp": "Sonar way C#",
            "go": "Sonar way Go"
        }

        # Security-focused rule sets
        self.security_rules = {
            "python": [
                "python:S2077",  # SQL injection
                "python:S2078",  # LDAP injection
                "python:S2089",  # HTTP response splitting
                "python:S5122",  # Cross-site request forgery
                "python:S5131",  # XSS vulnerability
                "python:S5144",  # Server-side request forgery
                "python:S5332",  # Clear-text protocols
                "python:S5542",  # Encryption algorithms
                "python:S5547",  # Cipher block chaining
                "python:S6287",  # JWT verification
            ],
            "javascript": [
                "javascript:S2068",  # Hardcoded credentials
                "javascript:S2077",  # SQL injection
                "javascript:S2245",  # Pseudorandom generators
                "javascript:S3330",  # Cookie security
                "javascript:S4507",  # Debug features
                "javascript:S5122",  # CSRF protection
                "javascript:S5131",  # XSS vulnerability
                "javascript:S5144",  # SSRF vulnerability
                "javascript:S5332",  # Clear-text protocols
                "javascript:S5693",  # Cookie without secure flag
            ]
        }

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.timeout)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for SonarQube API."""
        headers = {"Content-Type": "application/json"}

        if self.config.token:
            # Token-based authentication (recommended)
            import base64
            token_auth = base64.b64encode(f"{self.config.token}:".encode()).decode()
            headers["Authorization"] = f"Basic {token_auth}"
        elif self.config.username and self.config.password:
            # Basic authentication
            import base64
            basic_auth = base64.b64encode(
                f"{self.config.username}:{self.config.password}".encode()
            ).decode()
            headers["Authorization"] = f"Basic {basic_auth}"

        return headers

    async def scan_project(
        self,
        project_path: Union[str, Path],
        scan_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive SonarQube scan of a project.

        Args:
            project_path: Path to the project to scan
            scan_options: Additional scanning options

        Returns:
            Dictionary containing scan results and analysis
        """
        project_path = Path(project_path)
        scan_options = scan_options or {}

        self.logger.info(f"Starting SonarQube scan of {project_path}")

        try:
            # Step 1: Prepare scanner properties
            scanner_properties = await self._prepare_scanner_properties(
                project_path, scan_options
            )

            # Step 2: Run SonarQube scanner
            scan_result = await self._run_scanner(project_path, scanner_properties)

            if not scan_result["success"]:
                return {
                    "success": False,
                    "error": scan_result.get("error", "Scanner execution failed"),
                    "findings": []
                }

            # Step 3: Wait for analysis to complete
            task_id = scan_result.get("task_id")
            if task_id:
                await self._wait_for_analysis(task_id)

            # Step 4: Fetch analysis results
            analysis_results = await self._fetch_analysis_results()

            # Step 5: Process security findings
            security_findings = await self._process_security_findings(analysis_results)

            # Step 6: Check quality gate status
            quality_gate_status = await self._check_quality_gate()

            return {
                "success": True,
                "project_key": self.config.project_key,
                "scan_timestamp": datetime.now(timezone.utc).isoformat(),
                "quality_gate_status": quality_gate_status,
                "findings": security_findings,
                "metrics": analysis_results.get("metrics", {}),
                "coverage": analysis_results.get("coverage", {}),
                "duplications": analysis_results.get("duplications", {}),
                "task_id": task_id
            }

        except Exception as e:
            self.logger.error(f"SonarQube scan failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "findings": []
            }

    async def _prepare_scanner_properties(
        self,
        project_path: Path,
        scan_options: Dict[str, Any]
    ) -> Dict[str, str]:
        """Prepare SonarQube scanner properties."""
        properties = {
            "sonar.host.url": self.config.server_url,
            "sonar.projectKey": self.config.project_key or f"nova-forge-{int(time.time())}",
            "sonar.projectName": self.config.project_name or "Nova Forge Security Scan",
            "sonar.projectVersion": "1.0",
            "sonar.sources": str(project_path),
            "sonar.sourceEncoding": "UTF-8",
            "sonar.qualitygate.wait": "true",
            "sonar.qualitygate.timeout": str(self.config.timeout),
        }

        # Add authentication
        if self.config.token:
            properties["sonar.login"] = self.config.token
        elif self.config.username and self.config.password:
            properties["sonar.login"] = self.config.username
            properties["sonar.password"] = self.config.password

        # Add organization if specified
        if self.config.organization:
            properties["sonar.organization"] = self.config.organization

        # Detect project languages and configure accordingly
        languages = await self._detect_languages(project_path)
        if languages:
            properties["sonar.languages"] = ",".join(languages)

        # Configure language-specific settings
        await self._configure_language_settings(project_path, properties, languages)

        # Add security-focused configuration
        properties.update({
            "sonar.security.hotspots.maxLinesToDisplay": "100",
            "sonar.security.file.permission.activate": "true",
            "sonar.security.hardcoded.password.activate": "true",
            "sonar.security.hardcoded.ip.activate": "true",
        })

        # Merge with scan options
        properties.update(scan_options.get("sonar_properties", {}))

        return properties

    async def _detect_languages(self, project_path: Path) -> List[str]:
        """Detect programming languages in the project."""
        languages = set()

        # File extension mappings
        extension_mappings = {
            ".py": "py",
            ".js": "js",
            ".ts": "ts",
            ".jsx": "js",
            ".tsx": "ts",
            ".java": "java",
            ".cs": "cs",
            ".go": "go",
            ".php": "php",
            ".rb": "ruby",
            ".cpp": "cpp",
            ".c": "c",
            ".h": "c",
            ".hpp": "cpp",
            ".scala": "scala",
            ".kt": "kotlin",
            ".swift": "swift"
        }

        # Scan for file extensions
        for ext, lang in extension_mappings.items():
            if any(project_path.rglob(f"*{ext}")):
                languages.add(lang)

        return list(languages)

    async def _configure_language_settings(
        self,
        project_path: Path,
        properties: Dict[str, str],
        languages: List[str]
    ):
        """Configure language-specific scanner settings."""

        # Python configuration
        if "py" in languages:
            python_files = list(project_path.rglob("*.py"))
            if python_files:
                properties["sonar.python.file.suffixes"] = ".py"

                # Look for test directories
                test_dirs = []
                for test_pattern in ["test*", "*test*", "tests"]:
                    test_dirs.extend([str(p) for p in project_path.rglob(test_pattern) if p.is_dir()])
                if test_dirs:
                    properties["sonar.python.coverage.reportPaths"] = ",".join([
                        f"{d}/coverage.xml" for d in test_dirs
                    ])

                # Bandit integration
                properties["sonar.python.bandit.reportPaths"] = "bandit-report.json"

        # JavaScript/TypeScript configuration
        if "js" in languages or "ts" in languages:
            properties["sonar.javascript.file.suffixes"] = ".js,.jsx"
            properties["sonar.typescript.file.suffixes"] = ".ts,.tsx"

            # ESLint integration
            properties["sonar.eslint.reportPaths"] = "eslint-report.json"

            # Coverage paths
            if (project_path / "coverage").exists():
                properties["sonar.javascript.lcov.reportPaths"] = "coverage/lcov.info"

        # Java configuration
        if "java" in languages:
            properties["sonar.java.source"] = "11"
            properties["sonar.java.target"] = "11"

            # Look for Maven/Gradle build files
            if (project_path / "pom.xml").exists():
                properties["sonar.java.binaries"] = "target/classes"
                properties["sonar.java.test.binaries"] = "target/test-classes"
            elif (project_path / "build.gradle").exists():
                properties["sonar.java.binaries"] = "build/classes"
                properties["sonar.java.test.binaries"] = "build/test-classes"

        # Go configuration
        if "go" in languages:
            properties["sonar.go.coverage.reportPaths"] = "coverage.out"

        # C# configuration
        if "cs" in languages:
            properties["sonar.cs.dotcover.reportsPaths"] = "dotCover.html"
            properties["sonar.cs.nunit.reportsPaths"] = "TestResult.xml"

    async def _run_scanner(
        self,
        project_path: Path,
        properties: Dict[str, str]
    ) -> Dict[str, Any]:
        """Execute SonarQube scanner."""

        # Find scanner executable
        scanner_cmd = await self._find_scanner_executable()
        if not scanner_cmd:
            return {
                "success": False,
                "error": "SonarQube scanner not found. Please install sonar-scanner."
            }

        # Create temporary properties file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.properties', delete=False) as f:
            for key, value in properties.items():
                f.write(f"{key}={value}\n")
            properties_file = f.name

        try:
            # Build scanner command
            cmd = [
                scanner_cmd,
                f"-Dproject.settings={properties_file}",
                f"-Dsonar.working.directory={project_path}/.sonarqube"
            ]

            self.logger.debug(f"Running SonarQube scanner: {' '.join(cmd)}")

            # Execute scanner
            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=project_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.timeout
            )

            # Parse output for task ID
            task_id = None
            stdout_text = stdout.decode('utf-8')

            for line in stdout_text.split('\n'):
                if 'task?id=' in line:
                    task_id = line.split('task?id=')[1].strip()
                    break

            return {
                "success": process.returncode == 0,
                "task_id": task_id,
                "stdout": stdout_text,
                "stderr": stderr.decode('utf-8'),
                "return_code": process.returncode
            }

        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": f"Scanner timed out after {self.config.timeout} seconds"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Scanner execution failed: {e}"
            }
        finally:
            # Clean up temporary file
            try:
                os.unlink(properties_file)
            except:
                pass

    async def _find_scanner_executable(self) -> Optional[str]:
        """Find SonarQube scanner executable."""
        if self.config.scanner_path and Path(self.config.scanner_path).exists():
            return self.config.scanner_path

        # Try common locations
        possible_paths = [
            "sonar-scanner",
            "/opt/sonar-scanner/bin/sonar-scanner",
            "/usr/local/bin/sonar-scanner",
            "C:\\sonar-scanner\\bin\\sonar-scanner.bat",
            "sonar-scanner.bat"
        ]

        for path in possible_paths:
            try:
                result = await asyncio.create_subprocess_exec(
                    path, "-h",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL
                )
                await result.wait()
                if result.returncode == 0:
                    return path
            except:
                continue

        return None

    async def _wait_for_analysis(self, task_id: str) -> bool:
        """Wait for SonarQube analysis to complete."""
        if not self.session:
            return False

        headers = self._get_auth_headers()
        max_attempts = 60  # 5 minutes with 5-second intervals

        for attempt in range(max_attempts):
            try:
                async with self.session.get(
                    f"{self.config.server_url}/api/ce/task",
                    params={"id": task_id},
                    headers=headers
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        task = data.get("task", {})
                        status = task.get("status")

                        if status == "SUCCESS":
                            self.logger.info("SonarQube analysis completed successfully")
                            return True
                        elif status == "FAILED":
                            error_msg = task.get("errorMessage", "Unknown error")
                            self.logger.error(f"SonarQube analysis failed: {error_msg}")
                            return False
                        elif status in ["PENDING", "IN_PROGRESS"]:
                            self.logger.debug(f"Analysis in progress... (attempt {attempt + 1})")
                            await asyncio.sleep(5)
                            continue

            except Exception as e:
                self.logger.warning(f"Error checking analysis status: {e}")

            await asyncio.sleep(5)

        self.logger.error("Analysis timeout - SonarQube analysis did not complete")
        return False

    async def _fetch_analysis_results(self) -> Dict[str, Any]:
        """Fetch comprehensive analysis results from SonarQube."""
        if not self.session:
            return {}

        headers = self._get_auth_headers()
        results = {}

        try:
            # Fetch project measures
            measures_response = await self._fetch_project_measures(headers)
            results["metrics"] = measures_response

            # Fetch security issues
            issues_response = await self._fetch_security_issues(headers)
            results["issues"] = issues_response

            # Fetch security hotspots
            hotspots_response = await self._fetch_security_hotspots(headers)
            results["hotspots"] = hotspots_response

            # Fetch code coverage
            coverage_response = await self._fetch_coverage_data(headers)
            results["coverage"] = coverage_response

            # Fetch duplications
            duplications_response = await self._fetch_duplications_data(headers)
            results["duplications"] = duplications_response

        except Exception as e:
            self.logger.error(f"Failed to fetch analysis results: {e}")

        return results

    async def _fetch_project_measures(self, headers: Dict[str, str]) -> Dict[str, Any]:
        """Fetch project metrics from SonarQube."""
        metrics = [
            "lines", "ncloc", "files", "functions", "classes",
            "bugs", "vulnerabilities", "security_hotspots",
            "code_smells", "coverage", "duplicated_lines_density",
            "sqale_index", "sqale_rating", "reliability_rating",
            "security_rating", "maintainability_rating"
        ]

        async with self.session.get(
            f"{self.config.server_url}/api/measures/component",
            params={
                "component": self.config.project_key,
                "metricKeys": ",".join(metrics)
            },
            headers=headers
        ) as response:
            if response.status == 200:
                data = await response.json()
                measures = {}
                for measure in data.get("component", {}).get("measures", []):
                    measures[measure["metric"]] = measure.get("value")
                return measures
            return {}

    async def _fetch_security_issues(self, headers: Dict[str, str]) -> List[Dict[str, Any]]:
        """Fetch security issues from SonarQube."""
        issues = []
        page = 1
        page_size = 500

        while True:
            async with self.session.get(
                f"{self.config.server_url}/api/issues/search",
                params={
                    "componentKeys": self.config.project_key,
                    "types": "VULNERABILITY,SECURITY_HOTSPOT",
                    "p": page,
                    "ps": page_size,
                    "facets": "severities,types"
                },
                headers=headers
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    issues.extend(data.get("issues", []))

                    if len(data.get("issues", [])) < page_size:
                        break
                    page += 1
                else:
                    break

        return issues

    async def _fetch_security_hotspots(self, headers: Dict[str, str]) -> List[Dict[str, Any]]:
        """Fetch security hotspots from SonarQube."""
        hotspots = []
        page = 1
        page_size = 500

        while True:
            async with self.session.get(
                f"{self.config.server_url}/api/hotspots/search",
                params={
                    "projectKey": self.config.project_key,
                    "p": page,
                    "ps": page_size
                },
                headers=headers
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    hotspots.extend(data.get("hotspots", []))

                    if len(data.get("hotspots", [])) < page_size:
                        break
                    page += 1
                else:
                    break

        return hotspots

    async def _fetch_coverage_data(self, headers: Dict[str, str]) -> Dict[str, Any]:
        """Fetch code coverage data from SonarQube."""
        coverage_metrics = [
            "coverage", "line_coverage", "branch_coverage",
            "uncovered_lines", "uncovered_conditions"
        ]

        async with self.session.get(
            f"{self.config.server_url}/api/measures/component",
            params={
                "component": self.config.project_key,
                "metricKeys": ",".join(coverage_metrics)
            },
            headers=headers
        ) as response:
            if response.status == 200:
                data = await response.json()
                coverage = {}
                for measure in data.get("component", {}).get("measures", []):
                    coverage[measure["metric"]] = measure.get("value")
                return coverage
            return {}

    async def _fetch_duplications_data(self, headers: Dict[str, str]) -> Dict[str, Any]:
        """Fetch code duplications data from SonarQube."""
        dup_metrics = [
            "duplicated_lines", "duplicated_lines_density",
            "duplicated_blocks", "duplicated_files"
        ]

        async with self.session.get(
            f"{self.config.server_url}/api/measures/component",
            params={
                "component": self.config.project_key,
                "metricKeys": ",".join(dup_metrics)
            },
            headers=headers
        ) as response:
            if response.status == 200:
                data = await response.json()
                duplications = {}
                for measure in data.get("component", {}).get("measures", []):
                    duplications[measure["metric"]] = measure.get("value")
                return duplications
            return {}

    async def _process_security_findings(self, analysis_results: Dict[str, Any]) -> List[SonarQubeFinding]:
        """Process and convert SonarQube results to standardized findings."""
        findings = []

        # Process regular security issues
        for issue in analysis_results.get("issues", []):
            finding = SonarQubeFinding(
                id=issue.get("key", ""),
                key=issue.get("key", ""),
                rule=issue.get("rule", ""),
                severity=issue.get("severity", "").lower(),
                type=issue.get("type", ""),
                component=issue.get("component", ""),
                line=issue.get("line"),
                message=issue.get("message", ""),
                debt=issue.get("debt"),
                effort=issue.get("effort"),
                author=issue.get("author"),
                creation_date=issue.get("creationDate"),
                update_date=issue.get("updateDate"),
                tags=issue.get("tags", []),
                status=issue.get("status", "OPEN"),
                resolution=issue.get("resolution")
            )
            findings.append(finding)

        # Process security hotspots
        for hotspot in analysis_results.get("hotspots", []):
            finding = SonarQubeFinding(
                id=hotspot.get("key", ""),
                key=hotspot.get("key", ""),
                rule=hotspot.get("ruleKey", ""),
                severity="medium",  # Hotspots don't have severity, assign medium
                type="SECURITY_HOTSPOT",
                component=hotspot.get("component", ""),
                line=hotspot.get("line"),
                message=hotspot.get("message", ""),
                creation_date=hotspot.get("creationDate"),
                update_date=hotspot.get("updateDate"),
                status=hotspot.get("status", "TO_REVIEW")
            )
            findings.append(finding)

        return findings

    async def _check_quality_gate(self) -> Dict[str, Any]:
        """Check quality gate status for the project."""
        if not self.session:
            return {"status": "UNKNOWN"}

        headers = self._get_auth_headers()

        try:
            async with self.session.get(
                f"{self.config.server_url}/api/qualitygates/project_status",
                params={"projectKey": self.config.project_key},
                headers=headers
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("projectStatus", {"status": "UNKNOWN"})

        except Exception as e:
            self.logger.error(f"Failed to check quality gate: {e}")

        return {"status": "UNKNOWN"}

    async def create_custom_quality_profile(
        self,
        language: str,
        profile_name: str,
        security_rules: List[str]
    ) -> bool:
        """Create a custom quality profile focused on security."""
        if not self.session:
            return False

        headers = self._get_auth_headers()

        try:
            # Create quality profile
            async with self.session.post(
                f"{self.config.server_url}/api/qualityprofiles/create",
                data={
                    "language": language,
                    "name": profile_name
                },
                headers=headers
            ) as response:
                if response.status != 200:
                    return False

            # Activate security rules
            for rule in security_rules:
                await self._activate_rule(profile_name, language, rule, headers)

            return True

        except Exception as e:
            self.logger.error(f"Failed to create quality profile: {e}")
            return False

    async def _activate_rule(
        self,
        profile_name: str,
        language: str,
        rule_key: str,
        headers: Dict[str, str]
    ):
        """Activate a specific rule in quality profile."""
        try:
            async with self.session.post(
                f"{self.config.server_url}/api/qualityprofiles/activate_rule",
                data={
                    "key": f"{language}:{profile_name}",
                    "rule": rule_key,
                    "severity": "CRITICAL"
                },
                headers=headers
            ) as response:
                if response.status == 200:
                    self.logger.debug(f"Activated rule {rule_key}")

        except Exception as e:
            self.logger.warning(f"Failed to activate rule {rule_key}: {e}")

    def generate_scanner_properties_file(
        self,
        project_path: Path,
        output_path: Optional[Path] = None
    ) -> Path:
        """Generate sonar-project.properties file for the project."""
        if output_path is None:
            output_path = project_path / "sonar-project.properties"

        # Basic properties
        properties = {
            "sonar.projectKey": self.config.project_key,
            "sonar.projectName": self.config.project_name,
            "sonar.projectVersion": "1.0",
            "sonar.sources": ".",
            "sonar.sourceEncoding": "UTF-8"
        }

        # Add authentication if available
        if self.config.token:
            properties["sonar.login"] = self.config.token
        elif self.config.username:
            properties["sonar.login"] = self.config.username

        # Add organization if specified
        if self.config.organization:
            properties["sonar.organization"] = self.config.organization

        # Write properties file
        with open(output_path, 'w') as f:
            f.write("# SonarQube project configuration\n")
            f.write("# Generated by Nova Forge Security Scanner\n\n")
            for key, value in properties.items():
                f.write(f"{key}={value}\n")

        return output_path


# CLI Interface
async def main():
    """Main CLI interface for SonarQube integration."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge SonarQube Integration")
    parser.add_argument("project_path", help="Path to project to scan")
    parser.add_argument("--server-url", required=True, help="SonarQube server URL")
    parser.add_argument("--token", help="SonarQube authentication token")
    parser.add_argument("--username", help="SonarQube username")
    parser.add_argument("--password", help="SonarQube password")
    parser.add_argument("--project-key", help="SonarQube project key")
    parser.add_argument("--project-name", help="SonarQube project name")
    parser.add_argument("--organization", help="SonarQube organization")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Create configuration
    config = SonarQubeConfig(
        server_url=args.server_url,
        token=args.token,
        username=args.username,
        password=args.password,
        project_key=args.project_key,
        project_name=args.project_name,
        organization=args.organization
    )

    # Run scan
    async with SonarQubeIntegration(config) as scanner:
        results = await scanner.scan_project(args.project_path)

        if args.output:
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            print(f"Results saved to {args.output}")
        else:
            print(json.dumps(results, indent=2, default=str))

        # Print summary
        if results["success"]:
            findings = results["findings"]
            print(f"\nScan Summary:")
            print(f"Total findings: {len(findings)}")
            print(f"Quality Gate: {results['quality_gate_status'].get('status', 'UNKNOWN')}")

            severity_counts = {}
            for finding in findings:
                severity = finding.severity
                severity_counts[severity] = severity_counts.get(severity, 0) + 1

            for severity, count in severity_counts.items():
                print(f"{severity.title()}: {count}")
        else:
            print(f"Scan failed: {results.get('error', 'Unknown error')}")
            exit(1)


if __name__ == "__main__":
    asyncio.run(main())