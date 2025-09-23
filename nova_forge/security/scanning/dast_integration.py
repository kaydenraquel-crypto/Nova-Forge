"""
Dynamic Application Security Testing (DAST) Integration for Nova Forge

This module provides comprehensive DAST capabilities using OWASP ZAP
with advanced configuration, automated scanning, and custom attack profiles.
"""

import asyncio
import json
import logging
import os
import time
import requests
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse
import base64


@dataclass
class ZAPConfig:
    """ZAP configuration settings."""
    zap_path: Optional[str] = None
    api_key: Optional[str] = None
    proxy_host: str = "127.0.0.1"
    proxy_port: int = 8080
    api_host: str = "127.0.0.1"
    api_port: int = 8080
    timeout: int = 3600
    max_scan_time: int = 1800  # 30 minutes
    memory_size: str = "2g"
    headless: bool = True


@dataclass
class ScanProfile:
    """DAST scanning profile configuration."""
    name: str
    description: str
    scan_types: List[str]  # spider, passive, active, ajax_spider
    attack_strength: str  # LOW, MEDIUM, HIGH, INSANE
    alert_threshold: str  # LOW, MEDIUM, HIGH
    max_duration: int = 1800  # seconds
    include_patterns: List[str] = None
    exclude_patterns: List[str] = None
    authentication: Optional[Dict[str, Any]] = None
    custom_policies: List[str] = None

    def __post_init__(self):
        if self.include_patterns is None:
            self.include_patterns = []
        if self.exclude_patterns is None:
            self.exclude_patterns = []
        if self.custom_policies is None:
            self.custom_policies = []


@dataclass
class ZAPFinding:
    """Represents a ZAP security finding."""
    alert_id: str
    name: str
    risk: str
    confidence: str
    description: str
    uri: str
    method: str
    param: str
    attack: str
    evidence: str
    other_info: str
    solution: str
    reference: str
    cwe_id: str
    wasc_id: str
    source_id: str

    # Additional metadata
    plugin_id: str = ""
    instance_count: int = 1
    compliance_frameworks: List[str] = None

    def __post_init__(self):
        if self.compliance_frameworks is None:
            self.compliance_frameworks = []

    @classmethod
    def from_zap_alert(cls, alert: Dict[str, Any]) -> "ZAPFinding":
        """Create ZAPFinding from ZAP alert data."""
        return cls(
            alert_id=alert.get("alertId", ""),
            name=alert.get("name", ""),
            risk=alert.get("risk", ""),
            confidence=alert.get("confidence", ""),
            description=alert.get("description", ""),
            uri=alert.get("uri", ""),
            method=alert.get("method", ""),
            param=alert.get("param", ""),
            attack=alert.get("attack", ""),
            evidence=alert.get("evidence", ""),
            other_info=alert.get("otherinfo", ""),
            solution=alert.get("solution", ""),
            reference=alert.get("reference", ""),
            cwe_id=alert.get("cweid", ""),
            wasc_id=alert.get("wascid", ""),
            source_id=alert.get("sourceid", ""),
            plugin_id=alert.get("pluginId", "")
        )


class ZAPIntegration:
    """
    OWASP ZAP integration for dynamic application security testing.

    Provides automated web application security scanning with custom
    profiles, authentication handling, and comprehensive reporting.
    """

    def __init__(self, config: ZAPConfig):
        """Initialize ZAP integration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.zap_process = None
        self.session = None

        # Scan profiles for different use cases
        self.profiles = {
            "nova_forge_web": self._get_nova_forge_web_profile(),
            "nova_forge_api": self._get_nova_forge_api_profile(),
            "nova_forge_comprehensive": self._get_nova_forge_comprehensive_profile(),
            "compliance_owasp_top10": self._get_owasp_top10_profile(),
            "compliance_pci_dss": self._get_pci_dss_profile(),
            "quick_scan": self._get_quick_scan_profile(),
            "deep_scan": self._get_deep_scan_profile(),
        }

        # ZAP API base URL
        self.api_base_url = f"http://{self.config.api_host}:{self.config.api_port}"

    def _get_nova_forge_web_profile(self) -> ScanProfile:
        """Get Nova Forge web application scanning profile."""
        return ScanProfile(
            name="nova_forge_web",
            description="Comprehensive web application security testing for Nova Forge",
            scan_types=["spider", "ajax_spider", "passive", "active"],
            attack_strength="HIGH",
            alert_threshold="LOW",
            max_duration=2400,  # 40 minutes
            include_patterns=[
                ".*nova.*",
                ".*forge.*",
                ".*/api/.*",
                ".*/admin/.*"
            ],
            exclude_patterns=[
                ".*/logout.*",
                ".*/delete.*",
                ".*/static/.*",
                ".*/assets/.*",
                ".*\\.css.*",
                ".*\\.js.*",
                ".*\\.png.*",
                ".*\\.jpg.*",
                ".*\\.gif.*"
            ],
            custom_policies=[
                "nova_forge_xss_policy",
                "nova_forge_injection_policy",
                "nova_forge_auth_policy"
            ]
        )

    def _get_nova_forge_api_profile(self) -> ScanProfile:
        """Get Nova Forge API scanning profile."""
        return ScanProfile(
            name="nova_forge_api",
            description="API security testing for Nova Forge REST APIs",
            scan_types=["spider", "passive", "active"],
            attack_strength="HIGH",
            alert_threshold="LOW",
            max_duration=1800,  # 30 minutes
            include_patterns=[
                ".*/api/.*",
                ".*/v1/.*",
                ".*/v2/.*"
            ],
            exclude_patterns=[
                ".*/static/.*",
                ".*/docs/.*",
                ".*/swagger.*"
            ],
            custom_policies=[
                "api_injection_policy",
                "api_auth_policy",
                "api_data_exposure_policy"
            ]
        )

    def _get_nova_forge_comprehensive_profile(self) -> ScanProfile:
        """Get comprehensive Nova Forge scanning profile."""
        return ScanProfile(
            name="nova_forge_comprehensive",
            description="Comprehensive security testing covering all Nova Forge components",
            scan_types=["spider", "ajax_spider", "passive", "active"],
            attack_strength="HIGH",
            alert_threshold="LOW",
            max_duration=3600,  # 60 minutes
            include_patterns=[".*"],
            exclude_patterns=[
                ".*/logout.*",
                ".*/delete.*",
                ".*/static/.*",
                ".*/assets/.*",
                ".*\\.css.*",
                ".*\\.js.*",
                ".*\\.(png|jpg|gif|ico).*"
            ]
        )

    def _get_owasp_top10_profile(self) -> ScanProfile:
        """Get OWASP Top 10 compliance scanning profile."""
        return ScanProfile(
            name="compliance_owasp_top10",
            description="OWASP Top 10 compliance testing",
            scan_types=["spider", "passive", "active"],
            attack_strength="MEDIUM",
            alert_threshold="MEDIUM",
            max_duration=2400,
            custom_policies=[
                "owasp_injection_policy",
                "owasp_broken_auth_policy",
                "owasp_sensitive_data_policy",
                "owasp_xxe_policy",
                "owasp_broken_access_policy",
                "owasp_security_misconfig_policy",
                "owasp_xss_policy",
                "owasp_insecure_deserialization_policy",
                "owasp_vulnerable_components_policy",
                "owasp_insufficient_logging_policy"
            ]
        )

    def _get_pci_dss_profile(self) -> ScanProfile:
        """Get PCI DSS compliance scanning profile."""
        return ScanProfile(
            name="compliance_pci_dss",
            description="PCI DSS compliance security testing",
            scan_types=["spider", "passive", "active"],
            attack_strength="HIGH",
            alert_threshold="LOW",
            max_duration=2400,
            custom_policies=[
                "pci_encryption_policy",
                "pci_access_control_policy",
                "pci_network_security_policy"
            ]
        )

    def _get_quick_scan_profile(self) -> ScanProfile:
        """Get quick scanning profile."""
        return ScanProfile(
            name="quick_scan",
            description="Quick security scan for rapid feedback",
            scan_types=["spider", "passive"],
            attack_strength="LOW",
            alert_threshold="MEDIUM",
            max_duration=600,  # 10 minutes
            exclude_patterns=[
                ".*/static/.*",
                ".*/assets/.*",
                ".*\\.(css|js|png|jpg|gif|ico).*"
            ]
        )

    def _get_deep_scan_profile(self) -> ScanProfile:
        """Get deep scanning profile."""
        return ScanProfile(
            name="deep_scan",
            description="Deep security scan with maximum coverage",
            scan_types=["spider", "ajax_spider", "passive", "active"],
            attack_strength="INSANE",
            alert_threshold="LOW",
            max_duration=7200,  # 2 hours
            include_patterns=[".*"]
        )

    async def start_zap(self) -> bool:
        """Start ZAP daemon."""
        if self.zap_process and self.zap_process.poll() is None:
            self.logger.info("ZAP is already running")
            return True

        try:
            # Find ZAP executable
            zap_path = await self._find_zap_executable()
            if not zap_path:
                raise Exception("ZAP executable not found")

            # Build command
            cmd = [
                str(zap_path),
                "-daemon",
                "-host", self.config.api_host,
                "-port", str(self.config.api_port),
                "-config", f"api.key={self.config.api_key or ''}",
                "-config", f"proxy.ip={self.config.proxy_host}",
                "-config", f"proxy.port={self.config.proxy_port}",
                "-config", f"api.addrs.addr.name=.*",
                "-config", f"api.addrs.addr.regex=true"
            ]

            # Add memory configuration
            if self.config.memory_size:
                cmd.extend(["-Xmx" + self.config.memory_size])

            # Start ZAP process
            self.logger.info(f"Starting ZAP: {' '.join(cmd)}")
            self.zap_process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            # Wait for ZAP to be ready
            await self._wait_for_zap_ready()

            self.logger.info("ZAP started successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to start ZAP: {e}")
            return False

    async def stop_zap(self) -> bool:
        """Stop ZAP daemon."""
        try:
            if self.zap_process:
                # Try graceful shutdown via API
                try:
                    await self._make_api_request("core/action/shutdown/")
                    await asyncio.sleep(5)
                except:
                    pass

                # Force terminate if still running
                if self.zap_process.poll() is None:
                    self.zap_process.terminate()
                    await asyncio.sleep(2)

                    if self.zap_process.poll() is None:
                        self.zap_process.kill()

                self.zap_process = None

            self.logger.info("ZAP stopped successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to stop ZAP: {e}")
            return False

    async def scan_target(
        self,
        target_url: str,
        profile_name: str = "nova_forge_web",
        authentication: Optional[Dict[str, Any]] = None,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive DAST scan of target application.

        Args:
            target_url: URL of the target application
            profile_name: Scanning profile to use
            authentication: Authentication configuration
            scan_options: Additional scanning options

        Returns:
            Dictionary containing scan results
        """
        if profile_name not in self.profiles:
            raise ValueError(f"Unknown profile: {profile_name}")

        profile = self.profiles[profile_name]
        scan_options = scan_options or {}

        self.logger.info(f"Starting DAST scan of {target_url} with profile {profile_name}")

        try:
            # Ensure ZAP is running
            if not await self.start_zap():
                raise Exception("Failed to start ZAP")

            # Setup scan session
            scan_session = await self._setup_scan_session(target_url, profile, authentication)

            # Configure scanning policies
            await self._configure_scan_policies(profile)

            # Execute scan phases
            scan_results = await self._execute_scan_phases(target_url, profile, scan_session)

            # Process and enrich results
            processed_results = await self._process_scan_results(scan_results, profile)

            return {
                "success": True,
                "scan_timestamp": datetime.now(timezone.utc).isoformat(),
                "target_url": target_url,
                "profile_used": profile_name,
                "session_id": scan_session["session_id"],
                "findings": processed_results["findings"],
                "metrics": processed_results["metrics"],
                "summary": processed_results["summary"],
                "scan_duration": processed_results["scan_duration"]
            }

        except Exception as e:
            self.logger.error(f"DAST scan failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "findings": []
            }

    async def _find_zap_executable(self) -> Optional[Path]:
        """Find ZAP executable path."""
        if self.config.zap_path and Path(self.config.zap_path).exists():
            return Path(self.config.zap_path)

        # Common ZAP installation paths
        possible_paths = [
            # Linux
            "/usr/bin/zaproxy",
            "/usr/local/bin/zaproxy",
            "/opt/zaproxy/zap.sh",

            # macOS
            "/Applications/OWASP ZAP.app/Contents/Java/zap.sh",
            "/usr/local/bin/zap.sh",

            # Windows
            "C:\\Program Files\\OWASP\\Zed Attack Proxy\\zap.bat",
            "C:\\Program Files (x86)\\OWASP\\Zed Attack Proxy\\zap.bat",

            # Generic
            "zap.sh",
            "zap.bat",
            "zaproxy"
        ]

        for path in possible_paths:
            path_obj = Path(path)
            if path_obj.exists():
                return path_obj

        # Try to find in PATH
        try:
            result = subprocess.run(
                ["which", "zaproxy"], capture_output=True, text=True
            )
            if result.returncode == 0 and result.stdout.strip():
                return Path(result.stdout.strip())
        except:
            pass

        try:
            result = subprocess.run(
                ["where", "zap.bat"], capture_output=True, text=True
            )
            if result.returncode == 0 and result.stdout.strip():
                return Path(result.stdout.strip().split('\n')[0])
        except:
            pass

        return None

    async def _wait_for_zap_ready(self, timeout: int = 60) -> bool:
        """Wait for ZAP to be ready for API calls."""
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                response = await self._make_api_request("core/view/version/")
                if response and "version" in response:
                    return True
            except:
                pass

            await asyncio.sleep(2)

        return False

    async def _make_api_request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        method: str = "GET"
    ) -> Dict[str, Any]:
        """Make API request to ZAP."""
        url = urljoin(self.api_base_url, f"/JSON/{endpoint}")
        params = params or {}

        if self.config.api_key:
            params["apikey"] = self.config.api_key

        try:
            if method == "GET":
                response = requests.get(url, params=params, timeout=30)
            else:
                response = requests.post(url, data=params, timeout=30)

            response.raise_for_status()
            return response.json()

        except Exception as e:
            self.logger.debug(f"API request failed: {e}")
            raise

    async def _setup_scan_session(
        self,
        target_url: str,
        profile: ScanProfile,
        authentication: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Setup ZAP scanning session."""
        # Create new session
        session_name = f"nova_forge_scan_{int(time.time())}"
        await self._make_api_request(
            "core/action/newSession/",
            {"name": session_name, "overwrite": "true"}
        )

        # Set target in scope
        await self._make_api_request(
            "core/action/includeInContext/",
            {"contextName": "Default Context", "regex": f"{target_url}.*"}
        )

        # Configure include/exclude patterns
        for pattern in profile.include_patterns:
            await self._make_api_request(
                "core/action/includeInContext/",
                {"contextName": "Default Context", "regex": pattern}
            )

        for pattern in profile.exclude_patterns:
            await self._make_api_request(
                "core/action/excludeFromContext/",
                {"contextName": "Default Context", "regex": pattern}
            )

        # Setup authentication if provided
        if authentication:
            await self._setup_authentication(authentication)

        return {
            "session_id": session_name,
            "target_url": target_url,
            "timestamp": datetime.now(timezone.utc)
        }

    async def _setup_authentication(self, auth_config: Dict[str, Any]):
        """Setup authentication for scanning."""
        auth_type = auth_config.get("type", "form")

        if auth_type == "form":
            # Form-based authentication
            await self._make_api_request(
                "authentication/action/setAuthenticationMethod/",
                {
                    "contextId": "1",
                    "authMethodName": "formBasedAuthentication",
                    "authMethodConfigParams": f"loginUrl={auth_config.get('login_url', '')}&"
                                            f"loginRequestData={auth_config.get('login_data', '')}"
                }
            )

        elif auth_type == "script":
            # Script-based authentication
            script_name = auth_config.get("script_name", "auth_script")
            script_content = auth_config.get("script_content", "")

            await self._make_api_request(
                "script/action/load/",
                {
                    "scriptName": script_name,
                    "scriptType": "authentication",
                    "scriptEngine": "JavaScript",
                    "scriptFile": script_content
                }
            )

        elif auth_type == "header":
            # Header-based authentication
            headers = auth_config.get("headers", {})
            for name, value in headers.items():
                await self._make_api_request(
                    "replacer/action/addRule/",
                    {
                        "description": f"Auth header {name}",
                        "enabled": "true",
                        "matchType": "REQ_HEADER",
                        "matchString": name,
                        "replacement": value
                    }
                )

    async def _configure_scan_policies(self, profile: ScanProfile):
        """Configure ZAP scanning policies."""
        # Set attack strength
        await self._make_api_request(
            "ascan/action/setOptionAttackPolicy/",
            {"String": profile.attack_strength}
        )

        # Set alert threshold
        await self._make_api_request(
            "ascan/action/setOptionAlertThreshold/",
            {"String": profile.alert_threshold}
        )

        # Configure custom policies
        for policy_name in profile.custom_policies:
            await self._configure_custom_policy(policy_name)

    async def _configure_custom_policy(self, policy_name: str):
        """Configure custom scanning policy."""
        policy_configs = {
            "nova_forge_xss_policy": {
                "scanners": ["40012", "40014", "40016", "40017"],
                "strength": "HIGH",
                "threshold": "LOW"
            },
            "nova_forge_injection_policy": {
                "scanners": ["40018", "40019", "40020", "40021", "40022"],
                "strength": "HIGH",
                "threshold": "LOW"
            },
            "nova_forge_auth_policy": {
                "scanners": ["10101", "10102", "10103"],
                "strength": "MEDIUM",
                "threshold": "MEDIUM"
            },
            "api_injection_policy": {
                "scanners": ["40018", "40019", "40020", "90018", "90019"],
                "strength": "HIGH",
                "threshold": "LOW"
            },
            "api_auth_policy": {
                "scanners": ["10101", "10102", "10103", "10105"],
                "strength": "HIGH",
                "threshold": "LOW"
            }
        }

        if policy_name in policy_configs:
            config = policy_configs[policy_name]

            for scanner_id in config["scanners"]:
                await self._make_api_request(
                    "ascan/action/setScannerAttackStrength/",
                    {"id": scanner_id, "attackStrength": config["strength"]}
                )

                await self._make_api_request(
                    "ascan/action/setScannerAlertThreshold/",
                    {"id": scanner_id, "alertThreshold": config["threshold"]}
                )

    async def _execute_scan_phases(
        self,
        target_url: str,
        profile: ScanProfile,
        scan_session: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute all scanning phases."""
        results = {
            "spider": {},
            "ajax_spider": {},
            "passive": {},
            "active": {},
            "scan_duration": 0
        }

        start_time = time.time()

        try:
            # Phase 1: Spider scan
            if "spider" in profile.scan_types:
                self.logger.info("Starting spider scan")
                results["spider"] = await self._run_spider_scan(target_url)

            # Phase 2: AJAX Spider scan
            if "ajax_spider" in profile.scan_types:
                self.logger.info("Starting AJAX spider scan")
                results["ajax_spider"] = await self._run_ajax_spider_scan(target_url)

            # Phase 3: Passive scan
            if "passive" in profile.scan_types:
                self.logger.info("Starting passive scan")
                results["passive"] = await self._run_passive_scan()

            # Phase 4: Active scan
            if "active" in profile.scan_types:
                self.logger.info("Starting active scan")
                results["active"] = await self._run_active_scan(target_url, profile)

            results["scan_duration"] = int(time.time() - start_time)

        except Exception as e:
            self.logger.error(f"Scan phase failed: {e}")
            results["error"] = str(e)

        return results

    async def _run_spider_scan(self, target_url: str) -> Dict[str, Any]:
        """Run spider scan to discover URLs."""
        # Start spider
        response = await self._make_api_request(
            "spider/action/scan/",
            {"url": target_url}
        )

        scan_id = response.get("scan")

        # Wait for completion
        while True:
            status_response = await self._make_api_request(
                "spider/view/status/",
                {"scanId": scan_id}
            )

            status = int(status_response.get("status", 0))
            if status >= 100:
                break

            await asyncio.sleep(5)

        # Get results
        results_response = await self._make_api_request(
            "spider/view/results/",
            {"scanId": scan_id}
        )

        return {
            "scan_id": scan_id,
            "urls_found": len(results_response.get("results", [])),
            "results": results_response.get("results", [])
        }

    async def _run_ajax_spider_scan(self, target_url: str) -> Dict[str, Any]:
        """Run AJAX spider scan."""
        # Start AJAX spider
        await self._make_api_request(
            "ajaxSpider/action/scan/",
            {"url": target_url}
        )

        # Wait for completion
        while True:
            status_response = await self._make_api_request("ajaxSpider/view/status/")
            status = status_response.get("status")

            if status == "stopped":
                break

            await asyncio.sleep(5)

        # Get results
        results_response = await self._make_api_request("ajaxSpider/view/results/")

        return {
            "urls_found": len(results_response.get("results", [])),
            "results": results_response.get("results", [])
        }

    async def _run_passive_scan(self) -> Dict[str, Any]:
        """Run passive scan on discovered URLs."""
        # Passive scanning runs automatically, just wait for completion
        while True:
            records_response = await self._make_api_request("pscan/view/recordsToScan/")
            records_to_scan = int(records_response.get("recordsToScan", 0))

            if records_to_scan == 0:
                break

            await asyncio.sleep(5)

        # Get scan records
        scan_records_response = await self._make_api_request("pscan/view/scannedCount/")

        return {
            "records_scanned": int(scan_records_response.get("scannedCount", 0))
        }

    async def _run_active_scan(self, target_url: str, profile: ScanProfile) -> Dict[str, Any]:
        """Run active security scan."""
        # Start active scan
        response = await self._make_api_request(
            "ascan/action/scan/",
            {"url": target_url}
        )

        scan_id = response.get("scan")

        # Monitor progress with timeout
        start_time = time.time()
        max_duration = profile.max_duration

        while time.time() - start_time < max_duration:
            status_response = await self._make_api_request(
                "ascan/view/status/",
                {"scanId": scan_id}
            )

            status = int(status_response.get("status", 0))
            if status >= 100:
                break

            await asyncio.sleep(10)

        # Stop scan if still running
        await self._make_api_request(
            "ascan/action/stop/",
            {"scanId": scan_id}
        )

        return {
            "scan_id": scan_id,
            "duration": int(time.time() - start_time)
        }

    async def _process_scan_results(
        self,
        scan_results: Dict[str, Any],
        profile: ScanProfile
    ) -> Dict[str, Any]:
        """Process and enrich scan results."""
        # Get all alerts
        alerts_response = await self._make_api_request("core/view/alerts/")
        alerts = alerts_response.get("alerts", [])

        findings = []
        for alert in alerts:
            finding = ZAPFinding.from_zap_alert(alert)

            # Enrich with compliance information
            finding.compliance_frameworks = self._get_compliance_frameworks(finding)

            findings.append(asdict(finding))

        # Generate metrics
        metrics = self._generate_metrics(findings, scan_results)

        # Generate summary
        summary = self._generate_summary(findings, scan_results)

        return {
            "findings": findings,
            "metrics": metrics,
            "summary": summary,
            "scan_duration": scan_results.get("scan_duration", 0)
        }

    def _get_compliance_frameworks(self, finding: ZAPFinding) -> List[str]:
        """Get applicable compliance frameworks for a finding."""
        frameworks = []

        # OWASP Top 10 mappings
        owasp_mappings = {
            "SQL Injection": ["OWASP_TOP10_A03"],
            "Cross Site Scripting": ["OWASP_TOP10_A03"],
            "Cross-Site Request Forgery": ["OWASP_TOP10_A01"],
            "Insecure Authentication": ["OWASP_TOP10_A02"],
            "Session Management": ["OWASP_TOP10_A02"],
            "Sensitive Data Exposure": ["OWASP_TOP10_A02"],
            "XML External Entity": ["OWASP_TOP10_A04"],
            "Broken Access Control": ["OWASP_TOP10_A01"],
            "Security Misconfiguration": ["OWASP_TOP10_A05"],
            "Insecure Deserialization": ["OWASP_TOP10_A08"],
            "Known Vulnerable Components": ["OWASP_TOP10_A06"],
            "Insufficient Logging": ["OWASP_TOP10_A09"]
        }

        # Check for OWASP mappings
        for pattern, frameworks_list in owasp_mappings.items():
            if pattern.lower() in finding.name.lower():
                frameworks.extend(frameworks_list)

        # PCI DSS mappings
        if any(term in finding.name.lower() for term in ["ssl", "tls", "encryption", "card", "payment"]):
            frameworks.append("PCI_DSS")

        # GDPR mappings
        if any(term in finding.name.lower() for term in ["data", "privacy", "personal", "consent"]):
            frameworks.append("GDPR")

        # HIPAA mappings
        if any(term in finding.name.lower() for term in ["medical", "health", "patient", "phi"]):
            frameworks.append("HIPAA")

        return list(set(frameworks))

    def _generate_metrics(
        self,
        findings: List[Dict[str, Any]],
        scan_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan metrics."""
        metrics = {
            "total_findings": len(findings),
            "scan_duration": scan_results.get("scan_duration", 0),
            "urls_discovered": (
                scan_results.get("spider", {}).get("urls_found", 0) +
                scan_results.get("ajax_spider", {}).get("urls_found", 0)
            )
        }

        # Count by risk level
        risk_counts = {}
        for finding in findings:
            risk = finding.get("risk", "").upper()
            risk_counts[risk] = risk_counts.get(risk, 0) + 1

        metrics["risk_counts"] = risk_counts

        # Count by confidence level
        confidence_counts = {}
        for finding in findings:
            confidence = finding.get("confidence", "").upper()
            confidence_counts[confidence] = confidence_counts.get(confidence, 0) + 1

        metrics["confidence_counts"] = confidence_counts

        # Count by compliance framework
        compliance_counts = {}
        for finding in findings:
            frameworks = finding.get("compliance_frameworks", [])
            for framework in frameworks:
                compliance_counts[framework] = compliance_counts.get(framework, 0) + 1

        metrics["compliance_counts"] = compliance_counts

        return metrics

    def _generate_summary(
        self,
        findings: List[Dict[str, Any]],
        scan_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan summary."""
        high_risk = [f for f in findings if f.get("risk", "").upper() == "HIGH"]
        medium_risk = [f for f in findings if f.get("risk", "").upper() == "MEDIUM"]

        return {
            "total_findings": len(findings),
            "high_risk": len(high_risk),
            "medium_risk": len(medium_risk),
            "unique_urls_tested": len(set(f.get("uri", "") for f in findings)),
            "most_common_vulnerabilities": self._get_most_common_vulnerabilities(findings),
            "owasp_top10_coverage": self._get_owasp_coverage(findings)
        }

    def _get_most_common_vulnerabilities(self, findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get most common vulnerability types."""
        vuln_counts = {}
        for finding in findings:
            name = finding.get("name", "Unknown")
            if name not in vuln_counts:
                vuln_counts[name] = {"name": name, "count": 0}
            vuln_counts[name]["count"] += 1

        return sorted(vuln_counts.values(), key=lambda x: x["count"], reverse=True)[:5]

    def _get_owasp_coverage(self, findings: List[Dict[str, Any]]) -> Dict[str, int]:
        """Get OWASP Top 10 coverage."""
        owasp_counts = {}
        for finding in findings:
            frameworks = finding.get("compliance_frameworks", [])
            for framework in frameworks:
                if framework.startswith("OWASP_TOP10"):
                    owasp_counts[framework] = owasp_counts.get(framework, 0) + 1

        return owasp_counts

    def get_available_profiles(self) -> List[str]:
        """Get list of available scanning profiles."""
        return list(self.profiles.keys())

    def get_profile_info(self, profile_name: str) -> Dict[str, Any]:
        """Get information about a specific profile."""
        if profile_name not in self.profiles:
            return {}

        profile = self.profiles[profile_name]
        return asdict(profile)


# CLI Interface
async def main():
    """Main CLI interface for DAST integration."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge DAST Integration")
    parser.add_argument("target_url", help="Target URL to scan")
    parser.add_argument("--profile", default="nova_forge_web",
                       help="Scanning profile to use")
    parser.add_argument("--zap-path", help="Path to ZAP executable")
    parser.add_argument("--api-key", help="ZAP API key")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--list-profiles", action="store_true",
                       help="List available scanning profiles")
    parser.add_argument("--profile-info", help="Get information about a profile")
    parser.add_argument("--headless", action="store_true", default=True,
                       help="Run ZAP in headless mode")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Create ZAP configuration
    zap_config = ZAPConfig(
        zap_path=args.zap_path,
        api_key=args.api_key,
        headless=args.headless
    )

    # Initialize scanner
    scanner = ZAPIntegration(zap_config)

    try:
        # Handle list profiles
        if args.list_profiles:
            profiles = scanner.get_available_profiles()
            print("Available scanning profiles:")
            for profile in profiles:
                print(f"  - {profile}")
            return

        # Handle profile info
        if args.profile_info:
            info = scanner.get_profile_info(args.profile_info)
            if info:
                print(json.dumps(info, indent=2))
            else:
                print(f"Profile not found: {args.profile_info}")
            return

        # Run scan
        results = await scanner.scan_target(
            args.target_url,
            profile_name=args.profile
        )

        if args.output:
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            print(f"Results saved to {args.output}")
        else:
            print(json.dumps(results, indent=2, default=str))

        # Print summary
        if results["success"]:
            summary = results["summary"]
            print(f"\nScan Summary:")
            print(f"Total findings: {summary['total_findings']}")
            print(f"High risk: {summary['high_risk']}")
            print(f"Medium risk: {summary['medium_risk']}")
            print(f"URLs tested: {summary['unique_urls_tested']}")
            print(f"Scan duration: {results['scan_duration']} seconds")
        else:
            print(f"Scan failed: {results.get('error', 'Unknown error')}")
            exit(1)

    finally:
        # Ensure ZAP is stopped
        await scanner.stop_zap()


if __name__ == "__main__":
    asyncio.run(main())