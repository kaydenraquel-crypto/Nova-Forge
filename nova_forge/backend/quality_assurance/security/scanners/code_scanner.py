"""
Code Scanner for Nova Forge Security System
Integrates with popular security tools like Bandit, Safety, and Semgrep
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


@dataclass
class CodeVulnerability:
    """Represents a code vulnerability finding"""
    rule_id: str
    title: str
    description: str
    severity: str
    file_path: str
    line_number: int
    column_number: Optional[int]
    code_snippet: str
    cwe_id: Optional[str] = None
    category: str = "code_quality"
    confidence: float = 1.0
    source_tool: str = "code_scanner"
    remediation_advice: str = ""
    references: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            "id": f"code_{self.rule_id}_{hash(self.file_path + str(self.line_number))}",
            "title": self.title,
            "description": self.description,
            "severity": self.severity.lower(),
            "category": self.category,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "column_number": self.column_number,
            "code_snippet": self.code_snippet,
            "cwe_id": self.cwe_id,
            "scanner_name": self.source_tool,
            "remediation_suggestions": [self.remediation_advice] if self.remediation_advice else [],
            "references": self.references,
            "tags": ["code", "static_analysis", self.category],
            "confidence": self.confidence
        }


class CodeScanner:
    """
    Code Scanner with Security Tool Integration
    Integrates with Bandit, Semgrep, ESLint, and other static analysis tools
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.security_tools = self._initialize_security_tools()
        self.language_extensions = {
            'python': {'.py', '.pyx', '.pyi'},
            'javascript': {'.js', '.jsx', '.mjs'},
            'typescript': {'.ts', '.tsx'},
            'java': {'.java'},
            'csharp': {'.cs'},
            'cpp': {'.cpp', '.cxx', '.cc', '.c'},
            'go': {'.go'},
            'php': {'.php', '.php3', '.php4', '.php5'},
            'ruby': {'.rb', '.rbw'},
            'rust': {'.rs'},
            'swift': {'.swift'},
            'kotlin': {'.kt', '.kts'}
        }

        self.logger.info("CodeScanner initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("CodeScanner")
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
        """Initialize security tools configuration"""
        return {
            'bandit': {
                'command': ['bandit', '-f', 'json', '-r'],
                'languages': ['python'],
                'enabled': True,
                'parser': self._parse_bandit_output
            },
            'semgrep': {
                'command': ['semgrep', '--config=auto', '--json'],
                'languages': ['python', 'javascript', 'typescript', 'java', 'go', 'php', 'ruby', 'csharp'],
                'enabled': True,
                'parser': self._parse_semgrep_output
            },
            'eslint': {
                'command': ['eslint', '--format=json', '--ext', '.js,.jsx,.ts,.tsx'],
                'languages': ['javascript', 'typescript'],
                'enabled': True,
                'parser': self._parse_eslint_output
            },
            'sonarjs': {
                'command': ['sonar-scanner', '-Dsonar.sources=.'],
                'languages': ['javascript', 'typescript'],
                'enabled': False,  # Requires SonarQube server
                'parser': self._parse_sonar_output
            },
            'gosec': {
                'command': ['gosec', '-fmt=json', './...'],
                'languages': ['go'],
                'enabled': True,
                'parser': self._parse_gosec_output
            },
            'brakeman': {
                'command': ['brakeman', '--format=json', '--quiet'],
                'languages': ['ruby'],
                'enabled': True,
                'parser': self._parse_brakeman_output
            },
            'phpcs': {
                'command': ['phpcs', '--report=json', '--standard=Security'],
                'languages': ['php'],
                'enabled': True,
                'parser': self._parse_phpcs_output
            },
            'cppcheck': {
                'command': ['cppcheck', '--enable=all', '--xml'],
                'languages': ['cpp'],
                'enabled': True,
                'parser': self._parse_cppcheck_output
            }
        }

    async def scan_async(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform asynchronous code scanning

        Args:
            config: Scanner configuration

        Returns:
            Dictionary with scan results
        """
        try:
            project_path = config.get('project_path', '.')
            target_files = config.get('target_files', [])

            self.logger.info(f"Starting code scan for: {project_path}")

            # Detect languages in the project
            detected_languages = await self._detect_languages(project_path, target_files)
            self.logger.info(f"Detected languages: {detected_languages}")

            # Run security tools for detected languages
            all_vulnerabilities = []
            scanned_files = 0
            errors = []

            for language in detected_languages:
                try:
                    lang_files = await self._get_files_for_language(project_path, target_files, language)
                    if not lang_files:
                        continue

                    self.logger.info(f"Scanning {len(lang_files)} {language} files")

                    # Run applicable tools for this language
                    for tool_name, tool_config in self.security_tools.items():
                        if not tool_config['enabled']:
                            continue

                        if language not in tool_config['languages']:
                            continue

                        try:
                            self.logger.info(f"Running {tool_name} for {language}")
                            tool_vulns = await self._run_security_tool(
                                tool_name, tool_config, project_path, lang_files
                            )
                            all_vulnerabilities.extend(tool_vulns)

                        except Exception as e:
                            error_msg = f"{tool_name} failed for {language}: {str(e)}"
                            self.logger.error(error_msg)
                            errors.append(error_msg)

                    scanned_files += len(lang_files)

                except Exception as e:
                    error_msg = f"Language scanning failed for {language}: {str(e)}"
                    self.logger.error(error_msg)
                    errors.append(error_msg)

            # Run pattern-based scanning as fallback
            pattern_vulns = await self._run_pattern_analysis(project_path, target_files)
            all_vulnerabilities.extend(pattern_vulns)

            # Convert to findings format
            findings = [vuln.to_dict() for vuln in all_vulnerabilities]

            result = {
                'findings': findings,
                'scanned_files': scanned_files,
                'languages_detected': detected_languages,
                'tools_used': [name for name, config in self.security_tools.items()
                              if config['enabled']],
                'errors': errors,
                'summary': f"Scanned {scanned_files} files, found {len(all_vulnerabilities)} vulnerabilities"
            }

            self.logger.info(f"Code scan completed. Found {len(all_vulnerabilities)} vulnerabilities")
            return result

        except Exception as e:
            error_msg = f"Code scan failed: {str(e)}"
            self.logger.error(error_msg)
            return {
                'findings': [],
                'scanned_files': 0,
                'errors': [error_msg],
                'summary': 'Scan failed'
            }

    def scan(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Synchronous wrapper for code scanning"""
        return asyncio.run(self.scan_async(config))

    async def _detect_languages(self, project_path: str, target_files: List[str]) -> Set[str]:
        """Detect programming languages in the project"""
        detected_languages = set()

        files_to_check = target_files if target_files else []

        if not files_to_check:
            # Scan all files in project
            for root, dirs, files in os.walk(project_path):
                # Skip hidden directories
                dirs[:] = [d for d in dirs if not d.startswith('.')]

                for file in files:
                    files_to_check.append(os.path.join(root, file))

        # Check file extensions
        for file_path in files_to_check:
            file_ext = Path(file_path).suffix.lower()

            for language, extensions in self.language_extensions.items():
                if file_ext in extensions:
                    detected_languages.add(language)

        return detected_languages

    async def _get_files_for_language(self, project_path: str, target_files: List[str],
                                    language: str) -> List[str]:
        """Get files for a specific language"""
        language_files = []
        extensions = self.language_extensions.get(language, set())

        files_to_check = target_files if target_files else []

        if not files_to_check:
            # Scan all files in project
            for root, dirs, files in os.walk(project_path):
                dirs[:] = [d for d in dirs if not d.startswith('.')]

                for file in files:
                    files_to_check.append(os.path.join(root, file))

        # Filter by language extensions
        for file_path in files_to_check:
            file_ext = Path(file_path).suffix.lower()
            if file_ext in extensions:
                language_files.append(file_path)

        return language_files

    async def _run_security_tool(self, tool_name: str, tool_config: Dict[str, Any],
                               project_path: str, target_files: List[str]) -> List[CodeVulnerability]:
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
            if tool_name == 'bandit':
                command.append(project_path)
            elif tool_name == 'semgrep':
                command.append(project_path)
            elif tool_name == 'eslint':
                # Add specific files for ESLint
                if target_files:
                    js_files = [f for f in target_files
                              if Path(f).suffix.lower() in {'.js', '.jsx', '.ts', '.tsx'}]
                    if js_files:
                        command.extend(js_files[:50])  # Limit to avoid command line length issues
                    else:
                        command.append(project_path)
                else:
                    command.append(project_path)
            elif tool_name == 'gosec':
                # gosec uses ./... to scan current directory recursively
                pass
            else:
                command.append(project_path)

            # Run the tool
            self.logger.debug(f"Running command: {' '.join(command)}")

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
            self.logger.warning(f"Tool {tool_name} not found")
        except Exception as e:
            self.logger.error(f"Tool {tool_name} execution failed: {str(e)}")

        return vulnerabilities

    async def _is_tool_available(self, tool_command: str) -> bool:
        """Check if a security tool is available"""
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

    async def _parse_bandit_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse Bandit JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for result in data.get('results', []):
                # Map Bandit severity to standard severity
                severity_map = {
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }

                vuln = CodeVulnerability(
                    rule_id=result.get('test_id', 'unknown'),
                    title=result.get('test_name', 'Security Issue'),
                    description=result.get('issue_text', ''),
                    severity=severity_map.get(result.get('issue_severity', 'MEDIUM'), 'medium'),
                    file_path=result.get('filename', ''),
                    line_number=result.get('line_number', 0),
                    column_number=result.get('col_offset'),
                    code_snippet=result.get('code', ''),
                    cwe_id=result.get('cwe', {}).get('id') if result.get('cwe') else None,
                    category='security',
                    confidence=self._map_bandit_confidence(result.get('issue_confidence', 'MEDIUM')),
                    source_tool='bandit',
                    remediation_advice=self._get_bandit_remediation(result.get('test_id', '')),
                    references=[f"https://bandit.readthedocs.io/en/latest/plugins/{result.get('test_id', '')}.html"]
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Bandit output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Bandit output parsing failed: {str(e)}")

        return vulnerabilities

    def _map_bandit_confidence(self, confidence: str) -> float:
        """Map Bandit confidence to numeric value"""
        confidence_map = {
            'HIGH': 0.9,
            'MEDIUM': 0.7,
            'LOW': 0.5
        }
        return confidence_map.get(confidence, 0.7)

    def _get_bandit_remediation(self, test_id: str) -> str:
        """Get remediation advice for Bandit test ID"""
        remediation_map = {
            'B101': 'Avoid using assert statements in production code',
            'B102': 'Use subprocess with shell=False to prevent shell injection',
            'B103': 'Set file permissions explicitly instead of using 0o777',
            'B104': 'Validate network bindings to prevent exposure on all interfaces',
            'B105': 'Use secure methods to handle passwords and secrets',
            'B106': 'Avoid hardcoded passwords in source code',
            'B107': 'Validate file paths to prevent directory traversal',
            'B108': 'Use secure temporary file creation methods',
            'B110': 'Handle try/except/pass blocks properly to avoid masking errors',
            'B112': 'Implement proper request timeouts to prevent hanging',
            'B201': 'Use secure Flask configuration in production',
            'B301': 'Use safe pickling methods or avoid pickle altogether',
            'B302': 'Use marshal.loads() with caution on untrusted data',
            'B303': 'Validate MD5 usage and consider stronger algorithms',
            'B304': 'Use secure ciphers instead of weak encryption',
            'B305': 'Use secure hash algorithms (SHA-256 or better)',
            'B306': 'Use secure temporary file creation',
            'B307': 'Use eval() with extreme caution or avoid entirely',
            'B308': 'Validate mark_safe() usage in templates',
            'B309': 'Use HTTPSConnection instead of HTTPConnection',
            'B310': 'Validate URLs to prevent SSRF attacks',
            'B311': 'Use cryptographically secure random number generators',
            'B312': 'Validate Telnet usage and consider secure alternatives',
            'B313': 'Use secure XML parsing to prevent XXE attacks',
            'B314': 'Use secure XML processing methods',
            'B315': 'Use secure XML processing methods',
            'B316': 'Use secure XML processing methods',
            'B317': 'Use secure XML-RPC methods',
            'B318': 'Use secure XML processing methods',
            'B319': 'Use secure XML processing methods',
            'B320': 'Use secure XML processing methods',
            'B321': 'Use secure FTP methods or SFTP',
            'B322': 'Validate input parameters to prevent injection',
            'B323': 'Use secure methods for unverified HTTPS requests',
            'B324': 'Use secure hash algorithms for cryptographic purposes',
            'B325': 'Use secure temporary file handling methods',
            'B401': 'Use secure import methods and validate imports',
            'B402': 'Use secure import methods and validate imports',
            'B403': 'Use secure import methods and validate imports',
            'B404': 'Use secure import methods and validate imports',
            'B405': 'Use secure import methods and validate imports',
            'B406': 'Use secure import methods and validate imports',
            'B407': 'Use secure XML processing to prevent XXE',
            'B408': 'Use secure XML processing to prevent XXE',
            'B409': 'Use secure XML processing to prevent XXE',
            'B410': 'Use secure XML processing to prevent XXE',
            'B411': 'Use secure XML processing to prevent XXE',
            'B412': 'Use secure telnet alternatives like SSH',
            'B413': 'Use secure encryption methods and key management',
            'B501': 'Validate certificate verification settings',
            'B502': 'Use secure SSL/TLS context settings',
            'B503': 'Use secure SSL/TLS cipher suites',
            'B504': 'Use secure SSL/TLS protocol versions',
            'B505': 'Use secure cryptographic key lengths',
            'B506': 'Use secure YAML loading methods',
            'B507': 'Use secure SSH connection methods',
            'B601': 'Avoid shell injection in subprocess calls',
            'B602': 'Use subprocess with shell=False',
            'B603': 'Validate subprocess calls for shell injection',
            'B604': 'Use secure process execution methods',
            'B605': 'Use secure process execution methods',
            'B606': 'Use secure process execution methods',
            'B607': 'Use absolute paths for executables',
            'B608': 'Use secure SQL query methods',
            'B609': 'Use secure wildcard imports',
            'B610': 'Use secure Django settings',
            'B611': 'Use secure Django settings for injections',
            'B701': 'Use secure Jinja2 settings',
            'B702': 'Use secure test methods',
            'B703': 'Use secure Django settings'
        }

        return remediation_map.get(test_id, 'Review the code for security best practices')

    async def _parse_semgrep_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse Semgrep JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for result in data.get('results', []):
                # Map Semgrep severity
                severity_map = {
                    'ERROR': 'high',
                    'WARNING': 'medium',
                    'INFO': 'low'
                }

                extra = result.get('extra', {})

                vuln = CodeVulnerability(
                    rule_id=result.get('check_id', 'unknown'),
                    title=extra.get('message', 'Security Issue'),
                    description=extra.get('message', ''),
                    severity=severity_map.get(extra.get('severity', 'WARNING'), 'medium'),
                    file_path=result.get('path', ''),
                    line_number=result.get('start', {}).get('line', 0),
                    column_number=result.get('start', {}).get('col'),
                    code_snippet=extra.get('lines', ''),
                    cwe_id=self._extract_cwe_from_metadata(extra.get('metadata', {})),
                    category=self._categorize_semgrep_rule(result.get('check_id', '')),
                    confidence=0.8,  # Semgrep generally has good accuracy
                    source_tool='semgrep',
                    references=extra.get('metadata', {}).get('references', [])
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Semgrep output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Semgrep output parsing failed: {str(e)}")

        return vulnerabilities

    def _extract_cwe_from_metadata(self, metadata: Dict[str, Any]) -> Optional[str]:
        """Extract CWE ID from Semgrep metadata"""
        cwe = metadata.get('cwe')
        if cwe:
            if isinstance(cwe, list) and cwe:
                return f"CWE-{cwe[0]}"
            elif isinstance(cwe, str):
                return cwe if cwe.startswith('CWE-') else f"CWE-{cwe}"
            elif isinstance(cwe, int):
                return f"CWE-{cwe}"

        # Check in references for CWE links
        refs = metadata.get('references', [])
        for ref in refs:
            if 'cwe.mitre.org' in ref:
                cwe_match = re.search(r'CWE-(\d+)', ref)
                if cwe_match:
                    return f"CWE-{cwe_match.group(1)}"

        return None

    def _categorize_semgrep_rule(self, rule_id: str) -> str:
        """Categorize Semgrep rule by rule ID"""
        rule_id_lower = rule_id.lower()

        if any(pattern in rule_id_lower for pattern in ['sql', 'inject', 'sqli']):
            return 'injection'
        elif any(pattern in rule_id_lower for pattern in ['xss', 'cross-site']):
            return 'injection'
        elif any(pattern in rule_id_lower for pattern in ['auth', 'authz', 'authentication', 'authorization']):
            return 'authentication'
        elif any(pattern in rule_id_lower for pattern in ['crypto', 'hash', 'encrypt', 'cipher']):
            return 'cryptography'
        elif any(pattern in rule_id_lower for pattern in ['path', 'traversal', 'directory']):
            return 'file_security'
        elif any(pattern in rule_id_lower for pattern in ['log', 'logging']):
            return 'logging'
        elif any(pattern in rule_id_lower for pattern in ['csrf', 'xsrf']):
            return 'session_management'
        else:
            return 'security'

    async def _parse_eslint_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse ESLint JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for file_result in data:
                file_path = file_result.get('filePath', '')

                for message in file_result.get('messages', []):
                    # Only include security-related rules
                    rule_id = message.get('ruleId', '')
                    if not self._is_security_rule(rule_id):
                        continue

                    severity_map = {
                        1: 'low',    # Warning
                        2: 'medium'  # Error
                    }

                    vuln = CodeVulnerability(
                        rule_id=rule_id,
                        title=f"ESLint: {rule_id}",
                        description=message.get('message', ''),
                        severity=severity_map.get(message.get('severity', 1), 'low'),
                        file_path=file_path,
                        line_number=message.get('line', 0),
                        column_number=message.get('column', 0),
                        code_snippet='',  # ESLint doesn't provide code snippet
                        category=self._categorize_eslint_rule(rule_id),
                        confidence=0.7,
                        source_tool='eslint',
                        references=[f"https://eslint.org/docs/rules/{rule_id}"] if rule_id else []
                    )
                    vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse ESLint output: {str(e)}")
        except Exception as e:
            self.logger.error(f"ESLint output parsing failed: {str(e)}")

        return vulnerabilities

    def _is_security_rule(self, rule_id: str) -> bool:
        """Check if ESLint rule is security-related"""
        security_rules = {
            'no-eval', 'no-implied-eval', 'no-new-func', 'no-script-url',
            'no-unsafe-innerhtml', 'no-danger', 'jsx-no-target-blank',
            'security/detect-object-injection', 'security/detect-non-literal-regexp',
            'security/detect-non-literal-fs-filename', 'security/detect-unsafe-regex',
            'security/detect-buffer-noassert', 'security/detect-child-process',
            'security/detect-disable-mustache-escape', 'security/detect-eval-with-expression',
            'security/detect-new-buffer', 'security/detect-no-csrf-before-method-override',
            'security/detect-possible-timing-attacks', 'security/detect-pseudoRandomBytes'
        }

        return rule_id in security_rules or 'security' in rule_id

    def _categorize_eslint_rule(self, rule_id: str) -> str:
        """Categorize ESLint rule"""
        if 'eval' in rule_id or 'function' in rule_id:
            return 'injection'
        elif 'innerHTML' in rule_id or 'xss' in rule_id:
            return 'injection'
        elif 'crypto' in rule_id or 'random' in rule_id:
            return 'cryptography'
        elif 'csrf' in rule_id:
            return 'session_management'
        else:
            return 'security'

    async def _parse_gosec_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse Gosec JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for issue in data.get('Issues', []):
                severity_map = {
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }

                vuln = CodeVulnerability(
                    rule_id=issue.get('rule_id', 'unknown'),
                    title=issue.get('details', 'Go Security Issue'),
                    description=issue.get('details', ''),
                    severity=severity_map.get(issue.get('severity', 'MEDIUM'), 'medium'),
                    file_path=issue.get('file', ''),
                    line_number=int(issue.get('line', 0)),
                    column_number=int(issue.get('column', 0)),
                    code_snippet=issue.get('code', ''),
                    cwe_id=issue.get('cwe', {}).get('id') if issue.get('cwe') else None,
                    category='security',
                    confidence=self._map_gosec_confidence(issue.get('confidence', 'MEDIUM')),
                    source_tool='gosec'
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Gosec output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Gosec output parsing failed: {str(e)}")

        return vulnerabilities

    def _map_gosec_confidence(self, confidence: str) -> float:
        """Map Gosec confidence to numeric value"""
        confidence_map = {
            'HIGH': 0.9,
            'MEDIUM': 0.7,
            'LOW': 0.5
        }
        return confidence_map.get(confidence, 0.7)

    async def _parse_brakeman_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse Brakeman JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for warning in data.get('warnings', []):
                confidence_map = {
                    'High': 0.9,
                    'Medium': 0.7,
                    'Weak': 0.5
                }

                vuln = CodeVulnerability(
                    rule_id=warning.get('warning_type', 'unknown'),
                    title=f"Brakeman: {warning.get('warning_type', 'Security Issue')}",
                    description=warning.get('message', ''),
                    severity='medium',  # Brakeman doesn't provide severity levels
                    file_path=warning.get('file', ''),
                    line_number=warning.get('line', 0),
                    column_number=None,
                    code_snippet=warning.get('code', ''),
                    category='security',
                    confidence=confidence_map.get(warning.get('confidence', 'Medium'), 0.7),
                    source_tool='brakeman',
                    references=[warning.get('link', '')] if warning.get('link') else []
                )
                vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Brakeman output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Brakeman output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_phpcs_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse PHP_CodeSniffer JSON output"""
        vulnerabilities = []

        try:
            if not stdout.strip():
                return vulnerabilities

            data = json.loads(stdout)

            for file_path, file_data in data.get('files', {}).items():
                for message in file_data.get('messages', []):
                    # Only include security-related messages
                    if 'security' not in message.get('source', '').lower():
                        continue

                    severity_map = {
                        'ERROR': 'high',
                        'WARNING': 'medium'
                    }

                    vuln = CodeVulnerability(
                        rule_id=message.get('source', 'unknown'),
                        title=f"PHPCS: {message.get('source', 'Security Issue')}",
                        description=message.get('message', ''),
                        severity=severity_map.get(message.get('type', 'WARNING'), 'medium'),
                        file_path=file_path,
                        line_number=message.get('line', 0),
                        column_number=message.get('column', 0),
                        code_snippet='',
                        category='security',
                        confidence=0.7,
                        source_tool='phpcs'
                    )
                    vulnerabilities.append(vuln)

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse PHPCS output: {str(e)}")
        except Exception as e:
            self.logger.error(f"PHPCS output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_cppcheck_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse Cppcheck XML output"""
        vulnerabilities = []

        try:
            # Cppcheck outputs XML, need to parse it
            import xml.etree.ElementTree as ET

            if not stderr.strip():  # Cppcheck outputs to stderr
                return vulnerabilities

            # Parse XML from stderr
            root = ET.fromstring(stderr)

            for error in root.findall('.//error'):
                severity_map = {
                    'error': 'high',
                    'warning': 'medium',
                    'style': 'low',
                    'performance': 'low',
                    'portability': 'low',
                    'information': 'info'
                }

                location = error.find('location')
                if location is not None:
                    file_path = location.get('file', '')
                    line_number = int(location.get('line', 0))
                else:
                    file_path = ''
                    line_number = 0

                vuln = CodeVulnerability(
                    rule_id=error.get('id', 'unknown'),
                    title=f"Cppcheck: {error.get('id', 'C++ Issue')}",
                    description=error.get('msg', ''),
                    severity=severity_map.get(error.get('severity', 'warning'), 'medium'),
                    file_path=file_path,
                    line_number=line_number,
                    column_number=None,
                    code_snippet='',
                    category='security' if 'security' in error.get('id', '') else 'code_quality',
                    confidence=0.7,
                    source_tool='cppcheck'
                )
                vulnerabilities.append(vuln)

        except ET.ParseError as e:
            self.logger.error(f"Failed to parse Cppcheck XML output: {str(e)}")
        except Exception as e:
            self.logger.error(f"Cppcheck output parsing failed: {str(e)}")

        return vulnerabilities

    async def _parse_sonar_output(self, stdout: str, stderr: str, project_path: str) -> List[CodeVulnerability]:
        """Parse SonarQube output (placeholder - requires SonarQube server)"""
        # This would require integration with SonarQube API
        # For now, return empty list
        return []

    async def _run_pattern_analysis(self, project_path: str, target_files: List[str]) -> List[CodeVulnerability]:
        """Run pattern-based security analysis as fallback"""
        vulnerabilities = []

        # Define security patterns
        security_patterns = {
            'hardcoded_secrets': {
                'pattern': r'(password|secret|key|token)\s*=\s*["\'][^"\']{8,}["\']',
                'severity': 'high',
                'description': 'Potential hardcoded secret or password',
                'category': 'authentication'
            },
            'sql_injection': {
                'pattern': r'(execute|query)\s*\(\s*["\'].*["\'].*\+.*\)',
                'severity': 'high',
                'description': 'Potential SQL injection vulnerability',
                'category': 'injection'
            },
            'command_injection': {
                'pattern': r'(system|exec|shell_exec|eval)\s*\([^)]*\$',
                'severity': 'high',
                'description': 'Potential command injection vulnerability',
                'category': 'injection'
            },
            'weak_crypto': {
                'pattern': r'(MD5|SHA1|DES)\s*\(',
                'severity': 'medium',
                'description': 'Use of weak cryptographic algorithm',
                'category': 'cryptography'
            }
        }

        files_to_scan = target_files if target_files else []

        if not files_to_scan:
            for root, dirs, files in os.walk(project_path):
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                for file in files:
                    files_to_scan.append(os.path.join(root, file))

        # Scan files for patterns
        for file_path in files_to_scan:
            try:
                # Skip binary files
                if not self._is_text_file(file_path):
                    continue

                async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = await f.read()

                lines = content.split('\n')

                for pattern_name, pattern_config in security_patterns.items():
                    pattern = pattern_config['pattern']

                    for line_num, line in enumerate(lines, 1):
                        matches = re.finditer(pattern, line, re.IGNORECASE)

                        for match in matches:
                            vuln = CodeVulnerability(
                                rule_id=f"pattern_{pattern_name}",
                                title=f"Pattern Detection: {pattern_name.replace('_', ' ').title()}",
                                description=pattern_config['description'],
                                severity=pattern_config['severity'],
                                file_path=file_path,
                                line_number=line_num,
                                column_number=match.start(),
                                code_snippet=line.strip(),
                                category=pattern_config['category'],
                                confidence=0.6,  # Lower confidence for pattern matching
                                source_tool='pattern_analysis'
                            )
                            vulnerabilities.append(vuln)

            except Exception as e:
                self.logger.debug(f"Failed to scan file {file_path}: {str(e)}")

        return vulnerabilities

    def _is_text_file(self, file_path: str) -> bool:
        """Check if file is a text file"""
        try:
            # Check file extension
            text_extensions = {
                '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.cs', '.cpp', '.c', '.h',
                '.go', '.php', '.rb', '.rs', '.swift', '.kt', '.scala', '.pl', '.r',
                '.sql', '.html', '.css', '.xml', '.json', '.yaml', '.yml', '.toml',
                '.sh', '.bash', '.ps1', '.bat', '.md', '.txt', '.cfg', '.ini'
            }

            file_ext = Path(file_path).suffix.lower()
            if file_ext in text_extensions:
                return True

            # Check file size (skip very large files)
            if os.path.getsize(file_path) > 1024 * 1024:  # 1MB
                return False

            # Try to read a small portion to check if it's text
            with open(file_path, 'rb') as f:
                chunk = f.read(1024)
                if b'\x00' in chunk:  # Binary files often contain null bytes
                    return False

            return True

        except Exception:
            return False


# CLI interface for standalone usage
async def main():
    """CLI entry point for code scanner"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Code Scanner")
    parser.add_argument("project_path", help="Path to project directory")
    parser.add_argument("--tools", nargs="+", help="Specific tools to run")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--format", choices=["json", "text"], default="json", help="Output format")

    args = parser.parse_args()

    # Run scanner
    scanner = CodeScanner()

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
                await f.write(f"Code Scan Results\n")
                await f.write(f"=" * 50 + "\n")
                await f.write(f"Summary: {results['summary']}\n\n")

                for finding in results['findings']:
                    await f.write(f"Vulnerability: {finding['title']}\n")
                    await f.write(f"Severity: {finding['severity']}\n")
                    await f.write(f"File: {finding['file_path']}:{finding['line_number']}\n")
                    await f.write(f"Description: {finding['description']}\n")
                    await f.write("-" * 30 + "\n")
    else:
        if args.format == "json":
            print(json.dumps(results, indent=2))
        else:
            print("Code Scan Results")
            print("=" * 50)
            print(f"Summary: {results['summary']}")
            print()

            for finding in results['findings']:
                print(f"Vulnerability: {finding['title']}")
                print(f"Severity: {finding['severity']}")
                print(f"File: {finding['file_path']}:{finding['line_number']}")
                print(f"Description: {finding['description']}")
                print("-" * 30)


if __name__ == "__main__":
    asyncio.run(main())