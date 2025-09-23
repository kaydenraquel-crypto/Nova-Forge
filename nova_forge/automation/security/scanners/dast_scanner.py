"""
Dynamic Application Security Testing (DAST) Scanner for Nova Forge

This module provides comprehensive DAST scanning capabilities for web applications
and APIs, integrating multiple tools for dynamic security testing.
"""

import asyncio
import json
import logging
import os
import requests
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import aiohttp


@dataclass
class DASTFinding:
    """Represents a DAST finding."""
    id: str
    title: str
    description: str
    severity: str
    confidence: float
    url: Optional[str] = None
    method: Optional[str] = None
    parameter: Optional[str] = None
    payload: Optional[str] = None
    response_evidence: Optional[str] = None
    cwe_id: Optional[str] = None
    owasp_category: Optional[str] = None
    tool_source: Optional[str] = None
    remediation: Optional[str] = None


class DASTScanner:
    """
    Dynamic Application Security Testing scanner.

    Integrates multiple DAST tools to provide comprehensive dynamic security
    testing for web applications and APIs.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize DAST scanner."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Tool availability
        self._tool_availability = {}
        self._check_tool_availability()

        # Session for HTTP requests
        self._session = None

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default DAST scanner configuration."""
        return {
            "tools": {
                "zap": {
                    "enabled": True,
                    "api_key": None,
                    "host": "localhost",
                    "port": 8080,
                    "timeout": 600,  # 10 minutes
                    "scan_policy": "Default Policy",
                    "attack_strength": "MEDIUM",
                    "alert_threshold": "MEDIUM"
                },
                "nuclei": {
                    "enabled": True,
                    "templates_path": None,
                    "severity_filter": ["critical", "high", "medium"],
                    "rate_limit": 150,  # requests per second
                    "timeout": 300,
                    "retries": 1
                },
                "custom_crawler": {
                    "enabled": True,
                    "max_depth": 3,
                    "max_pages": 100,
                    "follow_redirects": True,
                    "timeout": 30
                }
            },
            "target_validation": {
                "check_connectivity": True,
                "require_https": False,
                "allowed_domains": [],
                "blocked_domains": ["localhost", "127.0.0.1"]
            },
            "authentication": {
                "type": None,  # basic, bearer, session, custom
                "credentials": {},
                "session_management": False,
                "login_url": None
            },
            "scan_scope": {
                "include_paths": [],
                "exclude_paths": ["/admin", "/api/internal"],
                "include_status_codes": [200, 201, 302, 400, 401, 403, 404, 500],
                "max_scan_duration": 1800  # 30 minutes
            },
            "output_formats": ["json", "xml"],
            "reporting": {
                "include_false_positives": False,
                "confidence_threshold": 0.5,
                "severity_threshold": "low"
            }
        }

    def _check_tool_availability(self):
        """Check availability of DAST tools."""
        # Check ZAP availability (via API)
        zap_config = self.config["tools"]["zap"]
        try:
            zap_url = f"http://{zap_config['host']}:{zap_config['port']}"
            response = requests.get(f"{zap_url}/JSON/core/view/version/", timeout=5)
            self._tool_availability["zap"] = response.status_code == 200
            if self._tool_availability["zap"]:
                self.logger.debug("ZAP API is available")
            else:
                self.logger.warning("ZAP API is not available")
        except Exception as e:
            self._tool_availability["zap"] = False
            self.logger.warning(f"ZAP not available: {e}")

        # Check Nuclei availability
        try:
            result = subprocess.run(
                ["nuclei", "-version"], capture_output=True, text=True, timeout=10
            )
            self._tool_availability["nuclei"] = result.returncode == 0
            if self._tool_availability["nuclei"]:
                self.logger.debug("Nuclei is available")
            else:
                self.logger.warning("Nuclei is not available")
        except Exception as e:
            self._tool_availability["nuclei"] = False
            self.logger.warning(f"Nuclei not available: {e}")

    async def scan(
        self,
        target_url: str,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform DAST scan on target URL.

        Args:
            target_url: URL to scan
            scan_options: Additional scan options

        Returns:
            List of findings from all DAST tools
        """
        scan_options = scan_options or {}

        self.logger.info(f"Starting DAST scan of {target_url}")

        # Validate target
        if not await self._validate_target(target_url):
            raise ValueError(f"Target validation failed for {target_url}")

        all_findings = []

        # Initialize session
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            connector=aiohttp.TCPConnector(ssl=False)  # For testing
        )

        try:
            # Run discovery/crawling first
            discovered_urls = await self._discover_endpoints(target_url, scan_options)
            self.logger.info(f"Discovered {len(discovered_urls)} endpoints")

            # Run ZAP scan
            if self._should_run_tool("zap"):
                zap_findings = await self._run_zap_scan(target_url, discovered_urls, scan_options)
                all_findings.extend(zap_findings)

            # Run Nuclei scan
            if self._should_run_tool("nuclei"):
                nuclei_findings = await self._run_nuclei_scan(target_url, scan_options)
                all_findings.extend(nuclei_findings)

            # Run custom security tests
            custom_findings = await self._run_custom_tests(target_url, discovered_urls, scan_options)
            all_findings.extend(custom_findings)

        finally:
            if self._session:
                await self._session.close()

        self.logger.info(f"DAST scan complete: found {len(all_findings)} issues")
        return all_findings

    async def _validate_target(self, target_url: str) -> bool:
        """Validate target URL before scanning."""
        validation_config = self.config["target_validation"]

        # Parse URL
        try:
            parsed = urlparse(target_url)
            if not parsed.scheme or not parsed.netloc:
                self.logger.error(f"Invalid URL format: {target_url}")
                return False
        except Exception as e:
            self.logger.error(f"Failed to parse URL {target_url}: {e}")
            return False

        # Check HTTPS requirement
        if validation_config.get("require_https", False) and parsed.scheme != "https":
            self.logger.error(f"HTTPS required but URL uses {parsed.scheme}")
            return False

        # Check domain restrictions
        hostname = parsed.hostname
        blocked_domains = validation_config.get("blocked_domains", [])
        if hostname in blocked_domains:
            self.logger.error(f"Domain {hostname} is blocked")
            return False

        allowed_domains = validation_config.get("allowed_domains", [])
        if allowed_domains and hostname not in allowed_domains:
            self.logger.error(f"Domain {hostname} is not in allowed list")
            return False

        # Check connectivity
        if validation_config.get("check_connectivity", True):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(target_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        if response.status >= 400:
                            self.logger.warning(f"Target returned status {response.status}")
                        return True
            except Exception as e:
                self.logger.error(f"Failed to connect to {target_url}: {e}")
                return False

        return True

    def _should_run_tool(self, tool_name: str) -> bool:
        """Check if a tool should be run."""
        tool_config = self.config["tools"].get(tool_name, {})

        if not tool_config.get("enabled", False):
            return False

        if not self._tool_availability.get(tool_name, False):
            self.logger.warning(f"Skipping {tool_name}: tool not available")
            return False

        return True

    async def _discover_endpoints(
        self,
        base_url: str,
        scan_options: Dict[str, Any]
    ) -> List[str]:
        """Discover application endpoints through crawling."""
        if not self.config["tools"]["custom_crawler"]["enabled"]:
            return [base_url]

        discovered_urls = set([base_url])
        crawler_config = self.config["tools"]["custom_crawler"]

        try:
            # Simple crawler implementation
            to_crawl = [base_url]
            crawled = set()
            max_depth = crawler_config.get("max_depth", 3)
            max_pages = crawler_config.get("max_pages", 100)

            for depth in range(max_depth):
                if not to_crawl or len(discovered_urls) >= max_pages:
                    break

                current_level = to_crawl.copy()
                to_crawl.clear()

                for url in current_level:
                    if url in crawled or len(discovered_urls) >= max_pages:
                        continue

                    try:
                        new_urls = await self._crawl_page(url)
                        for new_url in new_urls:
                            if self._should_include_url(new_url, base_url):
                                discovered_urls.add(new_url)
                                if new_url not in crawled:
                                    to_crawl.append(new_url)

                        crawled.add(url)

                    except Exception as e:
                        self.logger.debug(f"Failed to crawl {url}: {e}")

        except Exception as e:
            self.logger.error(f"Error during endpoint discovery: {e}")

        return list(discovered_urls)

    async def _crawl_page(self, url: str) -> List[str]:
        """Crawl a single page and extract URLs."""
        urls = []

        try:
            async with self._session.get(url) as response:
                if response.status == 200:
                    text = await response.text()

                    # Simple URL extraction (would use proper parser in production)
                    import re
                    url_pattern = r'href=[\'"]?([^\'" >]+)'
                    matches = re.findall(url_pattern, text, re.IGNORECASE)

                    for match in matches:
                        full_url = urljoin(url, match)
                        urls.append(full_url)

        except Exception as e:
            self.logger.debug(f"Error crawling {url}: {e}")

        return urls

    def _should_include_url(self, url: str, base_url: str) -> bool:
        """Check if URL should be included in scan scope."""
        scope_config = self.config["scan_scope"]

        try:
            parsed_url = urlparse(url)
            parsed_base = urlparse(base_url)

            # Same domain only
            if parsed_url.netloc != parsed_base.netloc:
                return False

            path = parsed_url.path

            # Check exclude paths
            exclude_paths = scope_config.get("exclude_paths", [])
            for exclude in exclude_paths:
                if path.startswith(exclude):
                    return False

            # Check include paths (if specified)
            include_paths = scope_config.get("include_paths", [])
            if include_paths:
                for include in include_paths:
                    if path.startswith(include):
                        return True
                return False

            return True

        except Exception:
            return False

    async def _run_zap_scan(
        self,
        target_url: str,
        discovered_urls: List[str],
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run OWASP ZAP scan."""
        findings = []
        zap_config = self.config["tools"]["zap"]

        try:
            zap_base_url = f"http://{zap_config['host']}:{zap_config['port']}"
            api_key = zap_config.get("api_key")

            # Prepare ZAP session
            await self._prepare_zap_session(zap_base_url, api_key, target_url)

            # Add URLs to ZAP
            for url in discovered_urls:
                await self._add_url_to_zap(zap_base_url, api_key, url)

            # Run active scan
            scan_id = await self._start_zap_active_scan(zap_base_url, api_key, target_url)

            if scan_id:
                # Wait for scan completion
                await self._wait_for_zap_scan(zap_base_url, api_key, scan_id)

                # Get results
                findings = await self._get_zap_results(zap_base_url, api_key, target_url)

        except Exception as e:
            self.logger.error(f"Error running ZAP scan: {e}")

        return findings

    async def _prepare_zap_session(self, zap_url: str, api_key: Optional[str], target_url: str):
        """Prepare ZAP session for scanning."""
        params = {}
        if api_key:
            params["apikey"] = api_key

        # Create new session
        session_name = f"dast_scan_{int(time.time())}"
        url = f"{zap_url}/JSON/core/action/newSession/"
        params["name"] = session_name

        async with self._session.get(url, params=params) as response:
            if response.status != 200:
                raise Exception(f"Failed to create ZAP session: {response.status}")

    async def _add_url_to_zap(self, zap_url: str, api_key: Optional[str], url: str):
        """Add URL to ZAP context."""
        params = {"url": url}
        if api_key:
            params["apikey"] = api_key

        zap_request_url = f"{zap_url}/JSON/core/action/accessUrl/"

        try:
            async with self._session.get(zap_request_url, params=params) as response:
                if response.status != 200:
                    self.logger.debug(f"Failed to add URL {url} to ZAP: {response.status}")
        except Exception as e:
            self.logger.debug(f"Error adding URL to ZAP: {e}")

    async def _start_zap_active_scan(self, zap_url: str, api_key: Optional[str], target_url: str) -> Optional[str]:
        """Start ZAP active scan."""
        params = {"url": target_url}
        if api_key:
            params["apikey"] = api_key

        request_url = f"{zap_url}/JSON/ascan/action/scan/"

        try:
            async with self._session.get(request_url, params=params) as response:
                if response.status == 200:
                    result = await response.json()
                    return result.get("scan")
        except Exception as e:
            self.logger.error(f"Failed to start ZAP active scan: {e}")

        return None

    async def _wait_for_zap_scan(self, zap_url: str, api_key: Optional[str], scan_id: str):
        """Wait for ZAP scan to complete."""
        params = {"scanId": scan_id}
        if api_key:
            params["apikey"] = api_key

        status_url = f"{zap_url}/JSON/ascan/view/status/"

        timeout = self.config["tools"]["zap"]["timeout"]
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                async with self._session.get(status_url, params=params) as response:
                    if response.status == 200:
                        result = await response.json()
                        status = int(result.get("status", "0"))

                        if status >= 100:  # Scan complete
                            self.logger.info("ZAP active scan completed")
                            return

                        self.logger.debug(f"ZAP scan progress: {status}%")

                await asyncio.sleep(10)  # Wait 10 seconds before checking again

            except Exception as e:
                self.logger.error(f"Error checking ZAP scan status: {e}")
                break

        self.logger.warning("ZAP scan timed out")

    async def _get_zap_results(self, zap_url: str, api_key: Optional[str], target_url: str) -> List[Dict[str, Any]]:
        """Get ZAP scan results."""
        findings = []
        params = {"baseurl": target_url}
        if api_key:
            params["apikey"] = api_key

        alerts_url = f"{zap_url}/JSON/core/view/alerts/"

        try:
            async with self._session.get(alerts_url, params=params) as response:
                if response.status == 200:
                    result = await response.json()
                    alerts = result.get("alerts", [])

                    for alert in alerts:
                        finding = {
                            "id": f"ZAP-{alert.get('pluginId', 'UNKNOWN')}",
                            "title": alert.get("alert", "Security Issue"),
                            "description": alert.get("description", ""),
                            "severity": self._map_zap_severity(alert.get("risk", "Medium")),
                            "confidence": self._map_zap_confidence(alert.get("confidence", "Medium")),
                            "url": alert.get("url", ""),
                            "method": alert.get("method", "GET"),
                            "parameter": alert.get("param", ""),
                            "payload": alert.get("attack", ""),
                            "response_evidence": alert.get("evidence", ""),
                            "cwe_id": f"CWE-{alert.get('cweid', '')}" if alert.get('cweid') else None,
                            "owasp_category": alert.get("wascid", ""),
                            "tool_source": "zap",
                            "remediation": alert.get("solution", "")
                        }
                        findings.append(finding)

        except Exception as e:
            self.logger.error(f"Error getting ZAP results: {e}")

        return findings

    async def _run_nuclei_scan(
        self,
        target_url: str,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Nuclei vulnerability scanner."""
        findings = []
        nuclei_config = self.config["tools"]["nuclei"]

        try:
            # Build Nuclei command
            cmd = ["nuclei", "-json", "-silent", "-target", target_url]

            # Add severity filter
            severity_filter = nuclei_config.get("severity_filter", [])
            if severity_filter:
                cmd.extend(["-severity", ",".join(severity_filter)])

            # Add rate limit
            rate_limit = nuclei_config.get("rate_limit", 150)
            cmd.extend(["-rate-limit", str(rate_limit)])

            # Add timeout
            timeout = nuclei_config.get("timeout", 300)
            cmd.extend(["-timeout", str(timeout)])

            # Add retries
            retries = nuclei_config.get("retries", 1)
            cmd.extend(["-retries", str(retries)])

            # Templates path
            templates_path = nuclei_config.get("templates_path")
            if templates_path:
                cmd.extend(["-templates", templates_path])

            # Execute Nuclei
            self.logger.debug(f"Running Nuclei: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout + 60  # Extra buffer
            )

            # Parse Nuclei output (JSON lines)
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        try:
                            nuclei_result = json.loads(line)

                            finding = {
                                "id": f"NUCLEI-{nuclei_result.get('template-id', 'UNKNOWN')}",
                                "title": nuclei_result.get("info", {}).get("name", "Nuclei Finding"),
                                "description": nuclei_result.get("info", {}).get("description", ""),
                                "severity": nuclei_result.get("info", {}).get("severity", "medium"),
                                "confidence": 0.8,  # Nuclei has good accuracy
                                "url": nuclei_result.get("matched-at", target_url),
                                "tool_source": "nuclei"
                            }

                            # Extract CWE if available
                            classification = nuclei_result.get("info", {}).get("classification", {})
                            if "cwe-id" in classification:
                                finding["cwe_id"] = f"CWE-{classification['cwe-id'][0]}"

                            findings.append(finding)

                        except json.JSONDecodeError:
                            self.logger.debug(f"Failed to parse Nuclei output line: {line}")

        except subprocess.TimeoutExpired:
            self.logger.error("Nuclei scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Nuclei scan: {e}")

        return findings

    async def _run_custom_tests(
        self,
        target_url: str,
        discovered_urls: List[str],
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run custom security tests."""
        findings = []

        # Basic HTTP security header checks
        header_findings = await self._check_security_headers(target_url)
        findings.extend(header_findings)

        # SSL/TLS configuration check
        if target_url.startswith("https"):
            ssl_findings = await self._check_ssl_config(target_url)
            findings.extend(ssl_findings)

        return findings

    async def _check_security_headers(self, url: str) -> List[Dict[str, Any]]:
        """Check for missing security headers."""
        findings = []

        required_headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": ["DENY", "SAMEORIGIN"],
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": None,  # Any value is good for HTTPS
            "Content-Security-Policy": None,
            "Referrer-Policy": None
        }

        try:
            async with self._session.get(url) as response:
                headers = response.headers

                for header, expected_value in required_headers.items():
                    if header not in headers:
                        finding = {
                            "id": f"CUSTOM-HEADER-{header.replace('-', '_').upper()}",
                            "title": f"Missing {header} Header",
                            "description": f"The {header} security header is not set",
                            "severity": "medium",
                            "confidence": 0.9,
                            "url": url,
                            "tool_source": "custom_tests",
                            "remediation": f"Add {header} header to HTTP responses"
                        }
                        findings.append(finding)

        except Exception as e:
            self.logger.debug(f"Error checking security headers for {url}: {e}")

        return findings

    async def _check_ssl_config(self, url: str) -> List[Dict[str, Any]]:
        """Check SSL/TLS configuration."""
        findings = []

        try:
            parsed = urlparse(url)
            hostname = parsed.hostname
            port = parsed.port or 443

            # This is a simplified check - would use SSL libraries in production
            import ssl
            context = ssl.create_default_context()

            with ssl.create_connection((hostname, port)) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cipher = ssock.cipher()
                    protocol = ssock.version()

                    # Check for weak protocols
                    if protocol in ["SSLv2", "SSLv3", "TLSv1", "TLSv1.1"]:
                        finding = {
                            "id": "CUSTOM-SSL-WEAK_PROTOCOL",
                            "title": "Weak SSL/TLS Protocol",
                            "description": f"Server supports weak protocol: {protocol}",
                            "severity": "high",
                            "confidence": 0.9,
                            "url": url,
                            "tool_source": "custom_tests",
                            "remediation": "Disable weak SSL/TLS protocols and use TLS 1.2 or higher"
                        }
                        findings.append(finding)

                    # Check for weak ciphers
                    if cipher and "RC4" in cipher[0] or "DES" in cipher[0]:
                        finding = {
                            "id": "CUSTOM-SSL-WEAK_CIPHER",
                            "title": "Weak SSL/TLS Cipher",
                            "description": f"Server uses weak cipher: {cipher[0]}",
                            "severity": "medium",
                            "confidence": 0.8,
                            "url": url,
                            "tool_source": "custom_tests",
                            "remediation": "Configure strong cipher suites"
                        }
                        findings.append(finding)

        except Exception as e:
            self.logger.debug(f"Error checking SSL config for {url}: {e}")

        return findings

    def _map_zap_severity(self, risk: str) -> str:
        """Map ZAP risk level to severity."""
        mapping = {
            "High": "high",
            "Medium": "medium",
            "Low": "low",
            "Informational": "info"
        }
        return mapping.get(risk, "medium")

    def _map_zap_confidence(self, confidence: str) -> float:
        """Map ZAP confidence to float."""
        mapping = {
            "High": 0.9,
            "Medium": 0.7,
            "Low": 0.4,
            "User Confirmed": 1.0
        }
        return mapping.get(confidence, 0.5)


# CLI Interface
async def main():
    """Main CLI interface for DAST scanner."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge DAST Scanner")
    parser.add_argument("target_url", help="URL to scan")
    parser.add_argument("--tools", nargs="*",
                       choices=["zap", "nuclei", "custom"],
                       help="Specific tools to run")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "xml"],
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
    scanner = DASTScanner(config)

    # Override enabled tools if specified
    if args.tools:
        for tool in ["zap", "nuclei", "custom_crawler"]:
            if tool in scanner.config["tools"]:
                scanner.config["tools"][tool]["enabled"] = tool in args.tools or "custom" in args.tools

    try:
        # Run scan
        findings = await scanner.scan(args.target_url)

        # Output results
        if args.output_format == "json":
            output = json.dumps(findings, indent=2, default=str)
        elif args.output_format == "xml":
            # Convert to simple XML format
            xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<dast-results>']
            for finding in findings:
                xml_lines.append('  <finding>')
                for key, value in finding.items():
                    if value is not None:
                        xml_lines.append(f'    <{key}>{str(value)}</{key}>')
                xml_lines.append('  </finding>')
            xml_lines.append('</dast-results>')
            output = '\n'.join(xml_lines)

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
        logging.error(f"DAST scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())