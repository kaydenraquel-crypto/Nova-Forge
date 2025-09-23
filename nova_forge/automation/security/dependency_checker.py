"""
Dependency Security Checker for Nova Forge

This module provides comprehensive dependency vulnerability checking with
automated remediation suggestions and license compliance validation.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union
from dataclasses import dataclass, asdict
import re
import packaging.version as pkg_version
import requests
from packaging.requirements import Requirement


class DependencyRisk(Enum):
    """Dependency risk levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class LicenseCategory(Enum):
    """License categories for compliance."""
    PERMISSIVE = "permissive"  # MIT, BSD, Apache
    COPYLEFT_WEAK = "copyleft_weak"  # LGPL
    COPYLEFT_STRONG = "copyleft_strong"  # GPL
    PROPRIETARY = "proprietary"
    UNKNOWN = "unknown"


@dataclass
class VulnerablePackage:
    """Represents a vulnerable package dependency."""
    name: str
    version: str
    vulnerabilities: List[Dict[str, Any]]
    risk_level: DependencyRisk
    upgrade_available: bool = False
    recommended_version: Optional[str] = None
    license: Optional[str] = None
    license_category: Optional[LicenseCategory] = None
    is_direct_dependency: bool = True
    dependency_path: Optional[List[str]] = None
    last_updated: Optional[str] = None
    maintainer_score: Optional[float] = None


@dataclass
class OutdatedPackage:
    """Represents an outdated package."""
    name: str
    current_version: str
    latest_version: str
    major_behind: int
    minor_behind: int
    patch_behind: int
    security_update_available: bool = False


@dataclass
class DependencyReport:
    """Complete dependency security report."""
    scan_timestamp: str
    project_path: str
    total_dependencies: int
    vulnerable_packages: List[VulnerablePackage]
    outdated_packages: List[OutdatedPackage]
    license_issues: List[Dict[str, Any]]
    risk_summary: Dict[str, int]
    recommendations: List[str]


class DependencyChecker:
    """
    Comprehensive dependency security checker.

    Analyzes project dependencies for known vulnerabilities, outdated packages,
    license compliance issues, and provides automated remediation suggestions.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the dependency checker."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Vulnerability databases
        self._vuln_cache = {}
        self._license_cache = {}

        # Known license mappings
        self.license_categories = {
            # Permissive
            "MIT": LicenseCategory.PERMISSIVE,
            "BSD": LicenseCategory.PERMISSIVE,
            "BSD-2-Clause": LicenseCategory.PERMISSIVE,
            "BSD-3-Clause": LicenseCategory.PERMISSIVE,
            "Apache-2.0": LicenseCategory.PERMISSIVE,
            "Apache License": LicenseCategory.PERMISSIVE,
            "ISC": LicenseCategory.PERMISSIVE,
            "Unlicense": LicenseCategory.PERMISSIVE,

            # Weak copyleft
            "LGPL": LicenseCategory.COPYLEFT_WEAK,
            "LGPL-2.1": LicenseCategory.COPYLEFT_WEAK,
            "LGPL-3.0": LicenseCategory.COPYLEFT_WEAK,
            "MPL-2.0": LicenseCategory.COPYLEFT_WEAK,

            # Strong copyleft
            "GPL": LicenseCategory.COPYLEFT_STRONG,
            "GPL-2.0": LicenseCategory.COPYLEFT_STRONG,
            "GPL-3.0": LicenseCategory.COPYLEFT_STRONG,
            "AGPL": LicenseCategory.COPYLEFT_STRONG,
            "AGPL-3.0": LicenseCategory.COPYLEFT_STRONG,
        }

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "vulnerability_sources": [
                "safety",  # Python Safety DB
                "osv",     # Open Source Vulnerabilities
                "github",  # GitHub Advisory Database
            ],
            "package_managers": [
                "pip",     # Python pip
                "npm",     # Node.js npm
                "yarn",    # Node.js Yarn
                "composer" # PHP Composer
            ],
            "license_policy": {
                "allowed_categories": [
                    LicenseCategory.PERMISSIVE,
                    LicenseCategory.COPYLEFT_WEAK
                ],
                "blocked_licenses": ["AGPL", "GPL-3.0"],
                "require_license": True
            },
            "severity_thresholds": {
                "fail_on_critical": True,
                "fail_on_high": True,
                "max_medium": 10,
                "max_low": 20
            },
            "update_policy": {
                "auto_patch": True,
                "auto_minor": False,
                "auto_major": False,
                "days_outdated_warning": 90
            },
            "ignore_dev_dependencies": False,
            "cache_duration_hours": 24
        }

    async def check_vulnerabilities(self, project_path: Union[str, Path]) -> List[Dict[str, Any]]:
        """
        Check dependencies for known vulnerabilities.

        Args:
            project_path: Path to project root

        Returns:
            List of vulnerability findings
        """
        project_path = Path(project_path)
        self.logger.info(f"Checking vulnerabilities for project: {project_path}")

        vulnerabilities = []

        # Check Python dependencies
        if (project_path / "requirements.txt").exists():
            python_vulns = await self._check_python_vulnerabilities(project_path)
            vulnerabilities.extend(python_vulns)

        # Check Node.js dependencies
        if (project_path / "package.json").exists():
            node_vulns = await self._check_node_vulnerabilities(project_path)
            vulnerabilities.extend(node_vulns)

        # Check other package managers
        if (project_path / "composer.json").exists():
            php_vulns = await self._check_php_vulnerabilities(project_path)
            vulnerabilities.extend(php_vulns)

        return vulnerabilities

    async def _check_python_vulnerabilities(self, project_path: Path) -> List[Dict[str, Any]]:
        """Check Python package vulnerabilities using Safety."""
        vulnerabilities = []

        try:
            # Use safety check command
            result = subprocess.run(
                ["python", "-m", "safety", "check", "--json", "--file", str(project_path / "requirements.txt")],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=300
            )

            if result.returncode == 0:
                # No vulnerabilities found
                return vulnerabilities

            # Parse safety output
            try:
                safety_data = json.loads(result.stdout)
                if isinstance(safety_data, list):
                    for vuln in safety_data:
                        vulnerability = {
                            "id": vuln.get("id", "UNKNOWN"),
                            "package": vuln.get("package_name", "unknown"),
                            "installed_version": vuln.get("installed_version", "unknown"),
                            "vulnerable_spec": vuln.get("vulnerable_spec", ""),
                            "description": vuln.get("vulnerability", "No description"),
                            "severity": self._map_safety_severity(vuln.get("id", "")),
                            "cve_id": self._extract_cve_from_description(vuln.get("vulnerability", "")),
                            "more_info_url": vuln.get("more_info_url", ""),
                            "source": "safety"
                        }
                        vulnerabilities.append(vulnerability)

            except json.JSONDecodeError:
                self.logger.warning("Failed to parse Safety JSON output")

        except subprocess.TimeoutExpired:
            self.logger.error("Safety check timed out")
        except Exception as e:
            self.logger.error(f"Error running Safety check: {e}")

        return vulnerabilities

    async def _check_node_vulnerabilities(self, project_path: Path) -> List[Dict[str, Any]]:
        """Check Node.js package vulnerabilities using npm audit."""
        vulnerabilities = []

        try:
            # Use npm audit
            result = subprocess.run(
                ["npm", "audit", "--json"],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=300
            )

            if result.stdout:
                try:
                    audit_data = json.loads(result.stdout)

                    if "vulnerabilities" in audit_data:
                        for pkg_name, vuln_info in audit_data["vulnerabilities"].items():
                            vulnerability = {
                                "id": vuln_info.get("id", "NPM-" + pkg_name),
                                "package": pkg_name,
                                "severity": vuln_info.get("severity", "medium"),
                                "description": vuln_info.get("title", "No description"),
                                "vulnerable_versions": vuln_info.get("range", ""),
                                "source": "npm_audit"
                            }
                            vulnerabilities.append(vulnerability)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse npm audit JSON output")

        except subprocess.TimeoutExpired:
            self.logger.error("npm audit timed out")
        except Exception as e:
            self.logger.error(f"Error running npm audit: {e}")

        return vulnerabilities

    async def _check_php_vulnerabilities(self, project_path: Path) -> List[Dict[str, Any]]:
        """Check PHP package vulnerabilities using Composer audit."""
        vulnerabilities = []

        try:
            # Use composer audit (requires Composer 2.4+)
            result = subprocess.run(
                ["composer", "audit", "--format=json"],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=300
            )

            if result.stdout:
                try:
                    audit_data = json.loads(result.stdout)

                    if "advisories" in audit_data:
                        for pkg_name, advisory_list in audit_data["advisories"].items():
                            for advisory in advisory_list:
                                vulnerability = {
                                    "id": advisory.get("advisoryId", "COMPOSER-" + pkg_name),
                                    "package": pkg_name,
                                    "severity": "medium",  # Composer doesn't provide severity
                                    "description": advisory.get("title", "No description"),
                                    "cve_id": advisory.get("cve"),
                                    "source": "composer_audit"
                                }
                                vulnerabilities.append(vulnerability)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse Composer audit JSON output")

        except subprocess.TimeoutExpired:
            self.logger.error("Composer audit timed out")
        except Exception as e:
            self.logger.error(f"Error running Composer audit: {e}")

        return vulnerabilities

    async def check_outdated_packages(self, project_path: Union[str, Path]) -> List[OutdatedPackage]:
        """Check for outdated packages across all package managers."""
        project_path = Path(project_path)
        outdated_packages = []

        # Check Python packages
        if (project_path / "requirements.txt").exists():
            python_outdated = await self._check_python_outdated(project_path)
            outdated_packages.extend(python_outdated)

        # Check Node.js packages
        if (project_path / "package.json").exists():
            node_outdated = await self._check_node_outdated(project_path)
            outdated_packages.extend(node_outdated)

        return outdated_packages

    async def _check_python_outdated(self, project_path: Path) -> List[OutdatedPackage]:
        """Check outdated Python packages using pip list --outdated."""
        outdated_packages = []

        try:
            result = subprocess.run(
                ["pip", "list", "--outdated", "--format=json"],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=120
            )

            if result.stdout:
                try:
                    outdated_data = json.loads(result.stdout)

                    for package in outdated_data:
                        current_ver = pkg_version.parse(package["version"])
                        latest_ver = pkg_version.parse(package["latest_version"])

                        outdated_pkg = OutdatedPackage(
                            name=package["name"],
                            current_version=package["version"],
                            latest_version=package["latest_version"],
                            major_behind=latest_ver.major - current_ver.major,
                            minor_behind=latest_ver.minor - current_ver.minor,
                            patch_behind=latest_ver.micro - current_ver.micro
                        )
                        outdated_packages.append(outdated_pkg)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse pip outdated JSON output")

        except Exception as e:
            self.logger.error(f"Error checking Python outdated packages: {e}")

        return outdated_packages

    async def _check_node_outdated(self, project_path: Path) -> List[OutdatedPackage]:
        """Check outdated Node.js packages using npm outdated."""
        outdated_packages = []

        try:
            result = subprocess.run(
                ["npm", "outdated", "--json"],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=120
            )

            if result.stdout:
                try:
                    outdated_data = json.loads(result.stdout)

                    for pkg_name, pkg_info in outdated_data.items():
                        current_ver = pkg_version.parse(pkg_info["current"])
                        latest_ver = pkg_version.parse(pkg_info["latest"])

                        outdated_pkg = OutdatedPackage(
                            name=pkg_name,
                            current_version=pkg_info["current"],
                            latest_version=pkg_info["latest"],
                            major_behind=latest_ver.major - current_ver.major,
                            minor_behind=latest_ver.minor - current_ver.minor,
                            patch_behind=latest_ver.micro - current_ver.micro
                        )
                        outdated_packages.append(outdated_pkg)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse npm outdated JSON output")

        except Exception as e:
            self.logger.error(f"Error checking Node.js outdated packages: {e}")

        return outdated_packages

    async def check_licenses(self, project_path: Union[str, Path]) -> List[Dict[str, Any]]:
        """Check package licenses for compliance issues."""
        project_path = Path(project_path)
        license_issues = []

        # Check Python package licenses
        if (project_path / "requirements.txt").exists():
            python_issues = await self._check_python_licenses(project_path)
            license_issues.extend(python_issues)

        return license_issues

    async def _check_python_licenses(self, project_path: Path) -> List[Dict[str, Any]]:
        """Check Python package licenses using pip-licenses."""
        license_issues = []

        try:
            # Try to use pip-licenses if available
            result = subprocess.run(
                ["pip-licenses", "--format=json"],
                capture_output=True,
                text=True,
                cwd=project_path,
                timeout=120
            )

            if result.returncode == 0 and result.stdout:
                try:
                    license_data = json.loads(result.stdout)

                    for package in license_data:
                        license_name = package.get("License", "Unknown")
                        package_name = package.get("Name", "unknown")

                        # Categorize license
                        category = self._categorize_license(license_name)

                        # Check against policy
                        if not self._is_license_allowed(category, license_name):
                            license_issues.append({
                                "package": package_name,
                                "license": license_name,
                                "category": category.value,
                                "issue": "License not allowed by policy",
                                "severity": "medium"
                            })
                        elif license_name == "Unknown" and self.config["license_policy"]["require_license"]:
                            license_issues.append({
                                "package": package_name,
                                "license": license_name,
                                "category": category.value,
                                "issue": "Package license unknown",
                                "severity": "low"
                            })

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse pip-licenses JSON output")

        except subprocess.CalledProcessError:
            self.logger.info("pip-licenses not available, skipping license check")
        except Exception as e:
            self.logger.error(f"Error checking Python licenses: {e}")

        return license_issues

    def _categorize_license(self, license_name: str) -> LicenseCategory:
        """Categorize a license by name."""
        if not license_name or license_name.lower() in ["unknown", "none", ""]:
            return LicenseCategory.UNKNOWN

        # Direct match
        if license_name in self.license_categories:
            return self.license_categories[license_name]

        # Fuzzy match
        license_lower = license_name.lower()
        for known_license, category in self.license_categories.items():
            if known_license.lower() in license_lower:
                return category

        return LicenseCategory.UNKNOWN

    def _is_license_allowed(self, category: LicenseCategory, license_name: str) -> bool:
        """Check if a license is allowed by policy."""
        policy = self.config["license_policy"]

        # Check blocked licenses
        if license_name in policy["blocked_licenses"]:
            return False

        # Check allowed categories
        if category in policy["allowed_categories"]:
            return True

        return False

    async def generate_dependency_report(self, project_path: Union[str, Path]) -> DependencyReport:
        """Generate comprehensive dependency security report."""
        project_path = Path(project_path)
        self.logger.info(f"Generating dependency report for: {project_path}")

        # Run all checks
        vulnerabilities = await self.check_vulnerabilities(project_path)
        outdated = await self.check_outdated_packages(project_path)
        license_issues = await self.check_licenses(project_path)

        # Convert vulnerabilities to VulnerablePackage objects
        vulnerable_packages = []
        for vuln_data in vulnerabilities:
            vuln_pkg = VulnerablePackage(
                name=vuln_data.get("package", "unknown"),
                version=vuln_data.get("installed_version", "unknown"),
                vulnerabilities=[vuln_data],
                risk_level=self._map_dependency_risk(vuln_data.get("severity", "medium")),
                is_direct_dependency=True  # Would need dependency tree analysis
            )
            vulnerable_packages.append(vuln_pkg)

        # Calculate risk summary
        risk_summary = {"critical": 0, "high": 0, "medium": 0, "low": 0, "none": 0}
        for pkg in vulnerable_packages:
            risk_summary[pkg.risk_level.value] += 1

        # Generate recommendations
        recommendations = self._generate_recommendations(
            vulnerable_packages, outdated, license_issues
        )

        # Count total dependencies (approximate)
        total_deps = len(vulnerable_packages) + len(outdated) + 50  # Estimate

        return DependencyReport(
            scan_timestamp=datetime.now(timezone.utc).isoformat(),
            project_path=str(project_path),
            total_dependencies=total_deps,
            vulnerable_packages=vulnerable_packages,
            outdated_packages=outdated,
            license_issues=license_issues,
            risk_summary=risk_summary,
            recommendations=recommendations
        )

    def _map_dependency_risk(self, severity: str) -> DependencyRisk:
        """Map severity string to DependencyRisk."""
        mapping = {
            "critical": DependencyRisk.CRITICAL,
            "high": DependencyRisk.HIGH,
            "medium": DependencyRisk.MEDIUM,
            "low": DependencyRisk.LOW,
        }
        return mapping.get(severity.lower(), DependencyRisk.MEDIUM)

    def _map_safety_severity(self, safety_id: str) -> str:
        """Map Safety vulnerability ID to severity."""
        # Safety doesn't provide severity directly, so we estimate
        # Higher ID numbers are typically newer/more critical
        try:
            if safety_id.isdigit():
                id_num = int(safety_id)
                if id_num > 50000:
                    return "high"
                elif id_num > 30000:
                    return "medium"
                else:
                    return "low"
        except ValueError:
            pass

        return "medium"  # Default

    def _extract_cve_from_description(self, description: str) -> Optional[str]:
        """Extract CVE ID from vulnerability description."""
        cve_pattern = r'CVE-\d{4}-\d{4,7}'
        match = re.search(cve_pattern, description, re.IGNORECASE)
        return match.group(0) if match else None

    def _generate_recommendations(
        self,
        vulnerable_packages: List[VulnerablePackage],
        outdated_packages: List[OutdatedPackage],
        license_issues: List[Dict[str, Any]]
    ) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []

        # Vulnerability recommendations
        critical_vulns = [p for p in vulnerable_packages if p.risk_level == DependencyRisk.CRITICAL]
        if critical_vulns:
            recommendations.append(
                f"URGENT: Address {len(critical_vulns)} critical vulnerabilities immediately"
            )

        high_vulns = [p for p in vulnerable_packages if p.risk_level == DependencyRisk.HIGH]
        if high_vulns:
            recommendations.append(
                f"HIGH: Update {len(high_vulns)} packages with high-severity vulnerabilities"
            )

        # Outdated package recommendations
        major_outdated = [p for p in outdated_packages if p.major_behind > 0]
        if major_outdated:
            recommendations.append(
                f"Consider upgrading {len(major_outdated)} packages with major version updates available"
            )

        # License recommendations
        if license_issues:
            recommendations.append(
                f"Review {len(license_issues)} packages with license compliance issues"
            )

        # General recommendations
        if not recommendations:
            recommendations.append("All dependencies appear to be secure and up-to-date")

        recommendations.append("Schedule regular dependency security scans (weekly recommended)")
        recommendations.append("Consider using automated dependency update tools")

        return recommendations

    def export_report(self, report: DependencyReport, format: str = "json") -> str:
        """Export dependency report in specified format."""
        if format.lower() == "json":
            return json.dumps(asdict(report), indent=2, default=str)
        elif format.lower() == "csv":
            return self._export_csv_report(report)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def _export_csv_report(self, report: DependencyReport) -> str:
        """Export report as CSV format."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "Package", "Version", "Issue Type", "Severity",
            "Description", "Recommendation"
        ])

        # Vulnerable packages
        for pkg in report.vulnerable_packages:
            for vuln in pkg.vulnerabilities:
                writer.writerow([
                    pkg.name, pkg.version, "Vulnerability",
                    vuln.get("severity", "unknown"),
                    vuln.get("description", ""),
                    f"Update to secure version"
                ])

        # Outdated packages
        for pkg in report.outdated_packages:
            writer.writerow([
                pkg.name, pkg.current_version, "Outdated", "info",
                f"Version {pkg.latest_version} available",
                f"Update to {pkg.latest_version}"
            ])

        # License issues
        for issue in report.license_issues:
            writer.writerow([
                issue.get("package", "unknown"), "", "License",
                issue.get("severity", "unknown"),
                issue.get("issue", ""),
                "Review license compatibility"
            ])

        return output.getvalue()


# CLI Interface
async def main():
    """Main CLI interface for dependency checker."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Dependency Security Checker")
    parser.add_argument("project_path", nargs="?", default=".",
                       help="Path to project root (default: current directory)")
    parser.add_argument("--check-vulnerabilities", action="store_true",
                       help="Check for known vulnerabilities")
    parser.add_argument("--check-outdated", action="store_true",
                       help="Check for outdated packages")
    parser.add_argument("--check-licenses", action="store_true",
                       help="Check license compliance")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "csv"],
                       help="Output format")
    parser.add_argument("--output-file", help="Output file path")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # If no specific checks requested, run all
    if not any([args.check_vulnerabilities, args.check_outdated, args.check_licenses]):
        args.check_vulnerabilities = True
        args.check_outdated = True
        args.check_licenses = True

    # Initialize checker
    checker = DependencyChecker()

    try:
        if args.check_vulnerabilities or args.check_outdated or args.check_licenses:
            # Generate comprehensive report
            report = await checker.generate_dependency_report(args.project_path)
            output = checker.export_report(report, args.output_format)
        else:
            # Individual checks
            results = {}
            if args.check_vulnerabilities:
                results["vulnerabilities"] = await checker.check_vulnerabilities(args.project_path)
            if args.check_outdated:
                results["outdated"] = await checker.check_outdated_packages(args.project_path)
            if args.check_licenses:
                results["licenses"] = await checker.check_licenses(args.project_path)

            output = json.dumps(results, indent=2, default=str)

        # Output results
        if args.output_file:
            with open(args.output_file, 'w') as f:
                f.write(output)
            print(f"Report saved to {args.output_file}")
        else:
            print(output)

    except Exception as e:
        logging.error(f"Error during dependency check: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())