"""
Security Scanning Orchestrator for Nova Forge

This module orchestrates comprehensive security scanning across all
components: SAST, DAST, container security, and compliance checks.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict

# Import Nova Forge security components
from .sonarqube_integration import SonarQubeIntegration, SonarQubeConfig
from .semgrep_integration import SemgrepIntegration
from .bandit_integration import BanditIntegration
from .dast_integration import ZAPIntegration, ZAPConfig
from .container_security import ContainerSecurityScanner, ContainerSecurityConfig
from .security_metrics import SecurityMetricsCollector, SecurityIssue, SecurityMetric, SeverityLevel, SecurityMetricType
from backend.forge_orchestrator.audit.audit_logger import AuditLogger, EventType, EventLevel
from backend.forge_orchestrator.cache.redis_client import RedisManager


@dataclass
class ScanConfiguration:
    """Comprehensive security scan configuration."""
    # Scan types to execute
    enable_sast: bool = True
    enable_dast: bool = False  # Requires running application
    enable_container_security: bool = True
    enable_dependency_scanning: bool = True
    enable_secret_scanning: bool = True
    enable_compliance_scanning: bool = True

    # SAST configuration
    sast_tools: List[str] = None  # bandit, semgrep, sonarqube
    sonarqube_config: Optional[SonarQubeConfig] = None
    semgrep_rule_sets: List[str] = None
    bandit_profile: str = "nova_forge_comprehensive"

    # DAST configuration
    dast_target_url: Optional[str] = None
    zap_config: Optional[ZAPConfig] = None
    dast_profile: str = "nova_forge_web"

    # Container security configuration
    container_images: List[str] = None
    dockerfile_paths: List[str] = None
    container_config: Optional[ContainerSecurityConfig] = None

    # General configuration
    severity_threshold: SeverityLevel = SeverityLevel.LOW
    compliance_frameworks: List[str] = None  # SOX, GDPR, HIPAA, PCI_DSS, OWASP_TOP10
    output_formats: List[str] = None  # json, sarif, html, pdf
    parallel_execution: bool = True
    max_scan_time: int = 3600  # 1 hour
    generate_baseline: bool = True

    def __post_init__(self):
        if self.sast_tools is None:
            self.sast_tools = ["bandit", "semgrep"]
        if self.semgrep_rule_sets is None:
            self.semgrep_rule_sets = ["nova_forge_security", "compliance_sox"]
        if self.container_images is None:
            self.container_images = []
        if self.dockerfile_paths is None:
            self.dockerfile_paths = []
        if self.compliance_frameworks is None:
            self.compliance_frameworks = ["SOX", "GDPR", "OWASP_TOP10"]
        if self.output_formats is None:
            self.output_formats = ["json"]


@dataclass
class SecurityScanResult:
    """Comprehensive security scan result."""
    scan_id: str
    target_path: str
    scan_timestamp: datetime
    configuration: ScanConfiguration
    duration: int  # seconds

    # Individual scan results
    sast_results: Dict[str, Any]
    dast_results: Dict[str, Any]
    container_results: Dict[str, Any]
    compliance_results: Dict[str, Any]

    # Aggregated metrics
    total_issues: int
    critical_issues: int
    high_issues: int
    medium_issues: int
    low_issues: int

    # Compliance scores
    compliance_scores: Dict[str, float]

    # Risk assessment
    overall_risk_score: float
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL

    success: bool = True
    error_message: Optional[str] = None


class SecurityOrchestrator:
    """
    Comprehensive security scanning orchestrator.

    Coordinates SAST, DAST, container security, and compliance scanning
    to provide unified security assessment for Nova Forge projects.
    """

    def __init__(
        self,
        redis_manager: Optional[RedisManager] = None,
        audit_logger: Optional[AuditLogger] = None
    ):
        """Initialize security orchestrator."""
        self.logger = logging.getLogger(__name__)
        self.redis_manager = redis_manager
        self.audit_logger = audit_logger

        # Initialize metrics collector
        self.metrics_collector = SecurityMetricsCollector(
            redis_manager=redis_manager,
            audit_logger=audit_logger
        )

        # Initialize security scanners
        self.bandit_scanner = BanditIntegration()
        self.semgrep_scanner = SemgrepIntegration()
        self.container_scanner = None  # Initialized with config

        # Track scan sessions
        self.active_scans: Dict[str, Dict[str, Any]] = {}

    async def scan_project(
        self,
        target_path: Union[str, Path],
        config: ScanConfiguration,
        project_id: Optional[str] = None
    ) -> SecurityScanResult:
        """
        Perform comprehensive security scan of a project.

        Args:
            target_path: Path to the project to scan
            config: Scanning configuration
            project_id: Optional project identifier

        Returns:
            SecurityScanResult with comprehensive findings
        """
        target_path = Path(target_path)
        scan_id = f"scan_{int(datetime.now().timestamp())}"
        project_id = project_id or str(target_path.name)

        self.logger.info(f"Starting comprehensive security scan: {scan_id}")
        start_time = datetime.now(timezone.utc)

        # Log scan initiation
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type=EventType.SYSTEM_STARTUP,
                message=f"Security scan initiated: {scan_id}",
                details={
                    "scan_id": scan_id,
                    "target_path": str(target_path),
                    "project_id": project_id,
                    "config": asdict(config)
                },
                security_labels=["security_scanning"],
                compliance_tags=config.compliance_frameworks
            )

        try:
            # Initialize result structure
            result = SecurityScanResult(
                scan_id=scan_id,
                target_path=str(target_path),
                scan_timestamp=start_time,
                configuration=config,
                duration=0,
                sast_results={},
                dast_results={},
                container_results={},
                compliance_results={},
                total_issues=0,
                critical_issues=0,
                high_issues=0,
                medium_issues=0,
                low_issues=0,
                compliance_scores={},
                overall_risk_score=0.0,
                risk_level="LOW"
            )

            # Track active scan
            self.active_scans[scan_id] = {
                "start_time": start_time,
                "target_path": str(target_path),
                "status": "running",
                "progress": 0
            }

            # Execute scans based on configuration
            scan_tasks = []

            # SAST scanning
            if config.enable_sast:
                scan_tasks.append(self._execute_sast_scanning(target_path, config, scan_id))

            # DAST scanning
            if config.enable_dast and config.dast_target_url:
                scan_tasks.append(self._execute_dast_scanning(config, scan_id))

            # Container security scanning
            if config.enable_container_security:
                scan_tasks.append(self._execute_container_scanning(target_path, config, scan_id))

            # Execute scans
            if config.parallel_execution:
                scan_results = await asyncio.gather(*scan_tasks, return_exceptions=True)
            else:
                scan_results = []
                for task in scan_tasks:
                    try:
                        result_item = await task
                        scan_results.append(result_item)
                    except Exception as e:
                        scan_results.append(e)

            # Process scan results
            await self._process_scan_results(result, scan_results, config)

            # Calculate compliance scores
            result.compliance_scores = await self._calculate_compliance_scores(
                result, config, project_id
            )

            # Calculate overall risk assessment
            await self._calculate_risk_assessment(result)

            # Record metrics
            await self._record_scan_metrics(result, project_id)

            # Calculate duration
            result.duration = int((datetime.now(timezone.utc) - start_time).total_seconds())

            # Update scan status
            self.active_scans[scan_id]["status"] = "completed"
            self.active_scans[scan_id]["duration"] = result.duration

            self.logger.info(f"Security scan completed: {scan_id} ({result.duration}s)")

            return result

        except Exception as e:
            self.logger.error(f"Security scan failed: {e}")

            # Update scan status
            if scan_id in self.active_scans:
                self.active_scans[scan_id]["status"] = "failed"
                self.active_scans[scan_id]["error"] = str(e)

            # Log scan failure
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.SYSTEM_ERROR,
                    message=f"Security scan failed: {scan_id}",
                    level=EventLevel.ERROR,
                    details={
                        "scan_id": scan_id,
                        "error": str(e)
                    },
                    security_labels=["security_scanning", "scan_failure"]
                )

            # Return failed result
            result = SecurityScanResult(
                scan_id=scan_id,
                target_path=str(target_path),
                scan_timestamp=start_time,
                configuration=config,
                duration=int((datetime.now(timezone.utc) - start_time).total_seconds()),
                sast_results={},
                dast_results={},
                container_results={},
                compliance_results={},
                total_issues=0,
                critical_issues=0,
                high_issues=0,
                medium_issues=0,
                low_issues=0,
                compliance_scores={},
                overall_risk_score=0.0,
                risk_level="UNKNOWN",
                success=False,
                error_message=str(e)
            )

            return result

        finally:
            # Clean up active scan tracking
            if scan_id in self.active_scans:
                # Keep completed/failed scans for a while for status queries
                pass

    async def _execute_sast_scanning(
        self,
        target_path: Path,
        config: ScanConfiguration,
        scan_id: str
    ) -> Dict[str, Any]:
        """Execute SAST scanning with configured tools."""
        sast_results = {}

        try:
            # Bandit scanning
            if "bandit" in config.sast_tools:
                self.logger.info("Running Bandit SAST scan")
                bandit_result = await self.bandit_scanner.scan_project(
                    target_path,
                    profile_name=config.bandit_profile
                )
                sast_results["bandit"] = bandit_result

            # Semgrep scanning
            if "semgrep" in config.sast_tools:
                self.logger.info("Running Semgrep SAST scan")
                semgrep_result = await self.semgrep_scanner.scan_project(
                    target_path,
                    rule_sets=config.semgrep_rule_sets
                )
                sast_results["semgrep"] = semgrep_result

            # SonarQube scanning
            if "sonarqube" in config.sast_tools and config.sonarqube_config:
                self.logger.info("Running SonarQube SAST scan")
                async with SonarQubeIntegration(config.sonarqube_config) as sonar_scanner:
                    sonar_result = await sonar_scanner.scan_project(target_path)
                    sast_results["sonarqube"] = sonar_result

        except Exception as e:
            self.logger.error(f"SAST scanning failed: {e}")
            sast_results["error"] = str(e)

        return sast_results

    async def _execute_dast_scanning(
        self,
        config: ScanConfiguration,
        scan_id: str
    ) -> Dict[str, Any]:
        """Execute DAST scanning with ZAP."""
        dast_results = {}

        try:
            if config.zap_config and config.dast_target_url:
                self.logger.info("Running ZAP DAST scan")
                zap_scanner = ZAPIntegration(config.zap_config)
                dast_result = await zap_scanner.scan_target(
                    config.dast_target_url,
                    profile_name=config.dast_profile
                )
                dast_results["zap"] = dast_result

                # Stop ZAP after scan
                await zap_scanner.stop_zap()

        except Exception as e:
            self.logger.error(f"DAST scanning failed: {e}")
            dast_results["error"] = str(e)

        return dast_results

    async def _execute_container_scanning(
        self,
        target_path: Path,
        config: ScanConfiguration,
        scan_id: str
    ) -> Dict[str, Any]:
        """Execute container security scanning."""
        container_results = {}

        try:
            # Initialize container scanner
            container_config = config.container_config or ContainerSecurityConfig()
            self.container_scanner = ContainerSecurityScanner(container_config)

            # Scan container images
            if config.container_images:
                image_results = []
                for image in config.container_images:
                    self.logger.info(f"Scanning container image: {image}")
                    result = await self.container_scanner.scan_image(image)
                    report = self.container_scanner.generate_report(result)
                    image_results.append(report)
                container_results["images"] = image_results

            # Scan Dockerfiles
            dockerfile_results = []
            if config.dockerfile_paths:
                dockerfiles = [Path(p) for p in config.dockerfile_paths]
            else:
                # Auto-discover Dockerfiles
                dockerfiles = list(target_path.rglob("Dockerfile")) + list(target_path.rglob("*.dockerfile"))

            for dockerfile in dockerfiles:
                if dockerfile.exists():
                    self.logger.info(f"Scanning Dockerfile: {dockerfile}")
                    result = await self.container_scanner.scan_dockerfile(dockerfile)
                    report = self.container_scanner.generate_report(result)
                    dockerfile_results.append(report)

            container_results["dockerfiles"] = dockerfile_results

        except Exception as e:
            self.logger.error(f"Container scanning failed: {e}")
            container_results["error"] = str(e)

        return container_results

    async def _process_scan_results(
        self,
        result: SecurityScanResult,
        scan_results: List[Any],
        config: ScanConfiguration
    ):
        """Process and aggregate scan results."""
        for scan_result in scan_results:
            if isinstance(scan_result, Exception):
                self.logger.error(f"Scan task failed: {scan_result}")
                continue

            if isinstance(scan_result, dict):
                # Determine result type and merge
                if any(tool in scan_result for tool in ["bandit", "semgrep", "sonarqube"]):
                    result.sast_results.update(scan_result)
                elif "zap" in scan_result:
                    result.dast_results.update(scan_result)
                elif any(key in scan_result for key in ["images", "dockerfiles"]):
                    result.container_results.update(scan_result)

        # Count issues by severity
        await self._count_issues_by_severity(result)

    async def _count_issues_by_severity(self, result: SecurityScanResult):
        """Count issues by severity across all scan types."""
        severity_counts = {
            SeverityLevel.CRITICAL: 0,
            SeverityLevel.HIGH: 0,
            SeverityLevel.MEDIUM: 0,
            SeverityLevel.LOW: 0,
            SeverityLevel.INFO: 0
        }

        # Count SAST issues
        for tool, tool_result in result.sast_results.items():
            if tool == "error":
                continue

            findings = tool_result.get("findings", [])
            for finding in findings:
                severity = self._normalize_severity(finding.get("severity", "low"))
                severity_counts[severity] += 1

        # Count DAST issues
        for tool, tool_result in result.dast_results.items():
            if tool == "error":
                continue

            findings = tool_result.get("findings", [])
            for finding in findings:
                risk = finding.get("risk", "low").lower()
                severity = self._map_risk_to_severity(risk)
                severity_counts[severity] += 1

        # Count container issues
        for scan_type, scan_results in result.container_results.items():
            if scan_type == "error":
                continue

            if isinstance(scan_results, list):
                for scan_result in scan_results:
                    # Vulnerabilities
                    vulnerabilities = scan_result.get("findings", {}).get("vulnerabilities", [])
                    for vuln in vulnerabilities:
                        severity = self._normalize_severity(vuln.get("severity", "low"))
                        severity_counts[severity] += 1

                    # Dockerfile issues
                    dockerfile_issues = scan_result.get("findings", {}).get("dockerfile_issues", [])
                    for issue in dockerfile_issues:
                        severity = self._normalize_severity(issue.get("severity", "low"))
                        severity_counts[severity] += 1

        # Update result counts
        result.critical_issues = severity_counts[SeverityLevel.CRITICAL]
        result.high_issues = severity_counts[SeverityLevel.HIGH]
        result.medium_issues = severity_counts[SeverityLevel.MEDIUM]
        result.low_issues = severity_counts[SeverityLevel.LOW]
        result.total_issues = sum(severity_counts.values())

    def _normalize_severity(self, severity: str) -> SeverityLevel:
        """Normalize severity string to SeverityLevel enum."""
        severity_lower = severity.lower()

        if severity_lower in ["critical", "insane"]:
            return SeverityLevel.CRITICAL
        elif severity_lower in ["high", "error"]:
            return SeverityLevel.HIGH
        elif severity_lower in ["medium", "warning", "warn"]:
            return SeverityLevel.MEDIUM
        elif severity_lower in ["low", "info", "note"]:
            return SeverityLevel.LOW
        else:
            return SeverityLevel.INFO

    def _map_risk_to_severity(self, risk: str) -> SeverityLevel:
        """Map DAST risk levels to severity."""
        risk_mapping = {
            "critical": SeverityLevel.CRITICAL,
            "high": SeverityLevel.HIGH,
            "medium": SeverityLevel.MEDIUM,
            "low": SeverityLevel.LOW,
            "informational": SeverityLevel.INFO,
            "info": SeverityLevel.INFO
        }
        return risk_mapping.get(risk.lower(), SeverityLevel.LOW)

    async def _calculate_compliance_scores(
        self,
        result: SecurityScanResult,
        config: ScanConfiguration,
        project_id: str
    ) -> Dict[str, float]:
        """Calculate compliance scores for requested frameworks."""
        compliance_scores = {}

        for framework in config.compliance_frameworks:
            score = await self.metrics_collector.get_compliance_score(project_id, framework)
            compliance_scores[framework] = score

        return compliance_scores

    async def _calculate_risk_assessment(self, result: SecurityScanResult):
        """Calculate overall risk assessment."""
        # Weighted scoring based on severity
        weights = {
            "critical": 10,
            "high": 7,
            "medium": 4,
            "low": 2,
            "info": 1
        }

        total_weighted_score = (
            result.critical_issues * weights["critical"] +
            result.high_issues * weights["high"] +
            result.medium_issues * weights["medium"] +
            result.low_issues * weights["low"]
        )

        # Normalize to 0-100 scale
        max_possible_score = result.total_issues * weights["critical"]
        if max_possible_score > 0:
            risk_score = (total_weighted_score / max_possible_score) * 100
        else:
            risk_score = 0

        result.overall_risk_score = round(risk_score, 2)

        # Determine risk level
        if risk_score >= 80:
            result.risk_level = "CRITICAL"
        elif risk_score >= 60:
            result.risk_level = "HIGH"
        elif risk_score >= 30:
            result.risk_level = "MEDIUM"
        else:
            result.risk_level = "LOW"

    async def _record_scan_metrics(self, result: SecurityScanResult, project_id: str):
        """Record scan metrics for tracking and analysis."""
        try:
            # Record vulnerability count
            await self.metrics_collector.record_metric(
                SecurityMetric(
                    metric_type=SecurityMetricType.VULNERABILITY_COUNT,
                    value=result.total_issues,
                    project_id=project_id,
                    scan_id=result.scan_id
                )
            )

            # Record security debt (weighted by severity)
            security_debt = (
                result.critical_issues * 8 +  # 8 hours per critical
                result.high_issues * 4 +      # 4 hours per high
                result.medium_issues * 2 +    # 2 hours per medium
                result.low_issues * 0.5       # 30 minutes per low
            )

            await self.metrics_collector.record_metric(
                SecurityMetric(
                    metric_type=SecurityMetricType.SECURITY_DEBT,
                    value=security_debt,
                    project_id=project_id,
                    scan_id=result.scan_id
                )
            )

            # Record compliance scores
            for framework, score in result.compliance_scores.items():
                await self.metrics_collector.record_metric(
                    SecurityMetric(
                        metric_type=SecurityMetricType.COMPLIANCE_SCORE,
                        value=score,
                        project_id=project_id,
                        scan_id=result.scan_id,
                        metadata={"framework": framework}
                    )
                )

        except Exception as e:
            self.logger.error(f"Failed to record scan metrics: {e}")

    def get_scan_status(self, scan_id: str) -> Optional[Dict[str, Any]]:
        """Get status of an active or completed scan."""
        return self.active_scans.get(scan_id)

    def list_active_scans(self) -> List[Dict[str, Any]]:
        """List all active scans."""
        return list(self.active_scans.values())

    def generate_report(
        self,
        result: SecurityScanResult,
        format_type: str = "json"
    ) -> str:
        """Generate comprehensive security report."""
        if format_type == "json":
            return json.dumps(asdict(result), indent=2, default=str)
        elif format_type == "summary":
            return self._generate_summary_report(result)
        else:
            raise ValueError(f"Unsupported format: {format_type}")

    def _generate_summary_report(self, result: SecurityScanResult) -> str:
        """Generate human-readable summary report."""
        lines = [
            f"Nova Forge Security Scan Report",
            f"=" * 40,
            f"Scan ID: {result.scan_id}",
            f"Target: {result.target_path}",
            f"Timestamp: {result.scan_timestamp.isoformat()}",
            f"Duration: {result.duration} seconds",
            f"",
            f"Risk Assessment: {result.risk_level} ({result.overall_risk_score:.1f}/100)",
            f"",
            f"Issue Summary:",
            f"  Critical: {result.critical_issues}",
            f"  High: {result.high_issues}",
            f"  Medium: {result.medium_issues}",
            f"  Low: {result.low_issues}",
            f"  Total: {result.total_issues}",
            f"",
            f"Compliance Scores:",
        ]

        for framework, score in result.compliance_scores.items():
            lines.append(f"  {framework}: {score:.1f}%")

        lines.extend([
            f"",
            f"Scan Types Executed:",
        ])

        if result.sast_results:
            lines.append(f"  ✓ SAST (Static Analysis)")
        if result.dast_results:
            lines.append(f"  ✓ DAST (Dynamic Analysis)")
        if result.container_results:
            lines.append(f"  ✓ Container Security")

        return "\n".join(lines)


# CLI Interface
async def main():
    """Main CLI interface for security orchestrator."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Orchestrator")
    parser.add_argument("target", help="Target path to scan")
    parser.add_argument("--project-id", help="Project identifier")
    parser.add_argument("--config", help="Path to scan configuration file")
    parser.add_argument("--enable-sast", action="store_true", default=True,
                       help="Enable SAST scanning")
    parser.add_argument("--enable-dast", action="store_true",
                       help="Enable DAST scanning")
    parser.add_argument("--dast-url", help="Target URL for DAST scanning")
    parser.add_argument("--enable-container", action="store_true", default=True,
                       help="Enable container security scanning")
    parser.add_argument("--severity", default="LOW",
                       choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
                       help="Minimum severity threshold")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", default="json", choices=["json", "summary"],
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

    # Create scan configuration
    config = ScanConfiguration(
        enable_sast=args.enable_sast,
        enable_dast=args.enable_dast,
        enable_container_security=args.enable_container,
        dast_target_url=args.dast_url,
        severity_threshold=SeverityLevel(args.severity.lower())
    )

    # Load configuration file if provided
    if args.config:
        with open(args.config, 'r') as f:
            config_data = json.load(f)
            # Update config with file data
            for key, value in config_data.items():
                if hasattr(config, key):
                    setattr(config, key, value)

    # Initialize orchestrator
    orchestrator = SecurityOrchestrator()

    try:
        # Run comprehensive security scan
        result = await orchestrator.scan_project(
            args.target,
            config,
            project_id=args.project_id
        )

        # Generate report
        report = orchestrator.generate_report(result, args.format)

        if args.output:
            with open(args.output, 'w') as f:
                f.write(report)
            print(f"Results saved to {args.output}")
        else:
            print(report)

        # Exit with appropriate code
        if not result.success:
            exit(1)
        elif result.critical_issues > 0:
            exit(2)  # Critical issues found
        elif result.high_issues > 0:
            exit(3)  # High severity issues found

    except Exception as e:
        logging.error(f"Security scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())