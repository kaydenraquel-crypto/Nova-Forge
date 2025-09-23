"""
Advanced Threat Analyzer for Nova Forge
Provides sophisticated threat detection and attack pattern analysis
"""

import asyncio
import json
import logging
import os
import re
import hashlib
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import networkx as nx
from concurrent.futures import ThreadPoolExecutor


class ThreatLevel(Enum):
    """Threat severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AttackVector(Enum):
    """Common attack vectors"""
    NETWORK = "network"
    ADJACENT_NETWORK = "adjacent_network"
    LOCAL = "local"
    PHYSICAL = "physical"
    WEB_APPLICATION = "web_application"
    EMAIL = "email"
    SOCIAL_ENGINEERING = "social_engineering"
    SUPPLY_CHAIN = "supply_chain"


class ThreatCategory(Enum):
    """Categories of threats"""
    MALWARE = "malware"
    INJECTION_ATTACK = "injection_attack"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    DENIAL_OF_SERVICE = "denial_of_service"
    AUTHENTICATION_BYPASS = "authentication_bypass"
    CRYPTOGRAPHIC_ATTACK = "cryptographic_attack"
    CONFIGURATION_WEAKNESS = "configuration_weakness"
    LOGIC_FLAW = "logic_flaw"
    INFORMATION_DISCLOSURE = "information_disclosure"


@dataclass
class ThreatIndicator:
    """Represents a threat indicator"""
    id: str
    name: str
    description: str
    category: ThreatCategory
    threat_level: ThreatLevel
    attack_vectors: List[AttackVector]
    patterns: List[str] = field(default_factory=list)
    file_paths: List[str] = field(default_factory=list)
    mitre_techniques: List[str] = field(default_factory=list)
    confidence_score: float = 1.0
    evidence: Dict[str, Any] = field(default_factory=dict)
    related_cves: List[str] = field(default_factory=list)
    timeline: List[datetime] = field(default_factory=list)
    impact_assessment: str = ""
    remediation_priority: int = 1  # 1-5, 1 being highest

    def to_dict(self) -> Dict[str, Any]:
        """Convert threat indicator to dictionary"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "threat_level": self.threat_level.value,
            "attack_vectors": [av.value for av in self.attack_vectors],
            "patterns": self.patterns,
            "file_paths": self.file_paths,
            "mitre_techniques": self.mitre_techniques,
            "confidence_score": self.confidence_score,
            "evidence": self.evidence,
            "related_cves": self.related_cves,
            "timeline": [t.isoformat() for t in self.timeline],
            "impact_assessment": self.impact_assessment,
            "remediation_priority": self.remediation_priority
        }


@dataclass
class ThreatPattern:
    """Represents a threat pattern for detection"""
    id: str
    name: str
    description: str
    category: ThreatCategory
    patterns: List[str]
    file_extensions: Set[str] = field(default_factory=set)
    context_patterns: List[str] = field(default_factory=list)
    exclusion_patterns: List[str] = field(default_factory=list)
    weight: float = 1.0
    mitre_technique: Optional[str] = None
    references: List[str] = field(default_factory=list)


@dataclass
class AttackChain:
    """Represents a potential attack chain"""
    id: str
    name: str
    description: str
    steps: List[str]
    threat_indicators: List[str]
    attack_vectors: List[AttackVector]
    likelihood: float
    impact: float
    risk_score: float
    mitre_tactics: List[str] = field(default_factory=list)
    kill_chain_phases: List[str] = field(default_factory=list)

    def calculate_risk_score(self) -> float:
        """Calculate overall risk score"""
        self.risk_score = (self.likelihood * self.impact) / 2
        return self.risk_score


class ThreatAnalyzer:
    """
    Advanced Threat Analyzer
    Provides sophisticated threat detection and attack pattern analysis
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.threat_patterns = self._load_threat_patterns()
        self.threat_graph = nx.DiGraph()
        self.executor = ThreadPoolExecutor(max_workers=4)

        # Threat intelligence database
        self.threat_intel = {
            'known_malware_signatures': set(),
            'suspicious_domains': set(),
            'malicious_ips': set(),
            'attack_patterns': {},
            'iocs': set()  # Indicators of Compromise
        }

        self._initialize_threat_intelligence()
        self.logger.info("ThreatAnalyzer initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("ThreatAnalyzer")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _load_threat_patterns(self) -> Dict[str, ThreatPattern]:
        """Load comprehensive threat detection patterns"""
        patterns = {}

        # Malware patterns
        patterns["malware_001"] = ThreatPattern(
            id="malware_001",
            name="Potential Backdoor",
            description="Detects potential backdoor implementations",
            category=ThreatCategory.MALWARE,
            patterns=[
                r"exec\s*\(\s*input\s*\(\s*\)\s*\)",
                r"eval\s*\(\s*input\s*\(\s*\)\s*\)",
                r"os\.system\s*\(\s*input\s*\(\s*\)\s*\)",
                r"subprocess\..*shell\s*=\s*True",
                r"backdoor",
                r"reverse_shell",
                r"bind_shell"
            ],
            mitre_technique="T1059",  # Command and Scripting Interpreter
            weight=0.9
        )

        patterns["malware_002"] = ThreatPattern(
            id="malware_002",
            name="Code Obfuscation",
            description="Detects code obfuscation techniques",
            category=ThreatCategory.MALWARE,
            patterns=[
                r"base64\.b64decode",
                r"codecs\.decode.*rot13",
                r"\\x[0-9a-fA-F]{2}.*\\x[0-9a-fA-F]{2}.*\\x[0-9a-fA-F]{2}",
                r"chr\(\d+\)\s*\+\s*chr\(\d+\)",
                r"eval.*compile",
                r"__import__.*chr"
            ],
            mitre_technique="T1027",  # Obfuscated Files or Information
            weight=0.7
        )

        # Injection attack patterns
        patterns["injection_001"] = ThreatPattern(
            id="injection_001",
            name="Advanced SQL Injection",
            description="Detects sophisticated SQL injection attempts",
            category=ThreatCategory.INJECTION_ATTACK,
            patterns=[
                r"UNION\s+SELECT.*--",
                r"1=1.*--",
                r"OR\s+1=1",
                r";\s*DROP\s+TABLE",
                r"LOAD_FILE\s*\(",
                r"INTO\s+OUTFILE",
                r"@@version",
                r"information_schema"
            ],
            mitre_technique="T1190",  # Exploit Public-Facing Application
            weight=0.8
        )

        patterns["injection_002"] = ThreatPattern(
            id="injection_002",
            name="Command Injection",
            description="Detects command injection vulnerabilities",
            category=ThreatCategory.INJECTION_ATTACK,
            patterns=[
                r";\s*cat\s+/etc/passwd",
                r";\s*ls\s+-la",
                r";\s*whoami",
                r";\s*id",
                r"\|\s*nc\s+",
                r"&&\s*wget",
                r";\s*curl\s+",
                r"`.*`"
            ],
            mitre_technique="T1059",
            weight=0.9
        )

        # Privilege escalation patterns
        patterns["privesc_001"] = ThreatPattern(
            id="privesc_001",
            name="Privilege Escalation Attempt",
            description="Detects potential privilege escalation",
            category=ThreatCategory.PRIVILEGE_ESCALATION,
            patterns=[
                r"sudo\s+-u\s+root",
                r"su\s+-",
                r"chmod\s+777",
                r"chown\s+root",
                r"setuid",
                r"setgid",
                r"capabilities.*cap_sys_admin"
            ],
            mitre_technique="T1068",  # Exploitation for Privilege Escalation
            weight=0.8
        )

        # Data exfiltration patterns
        patterns["exfil_001"] = ThreatPattern(
            id="exfil_001",
            name="Data Exfiltration",
            description="Detects potential data exfiltration",
            category=ThreatCategory.DATA_EXFILTRATION,
            patterns=[
                r"wget.*http.*password",
                r"curl.*-d.*@.*\.txt",
                r"scp.*\.sql",
                r"rsync.*database",
                r"tar.*\|.*nc",
                r"zip.*password.*\|",
                r"mail.*attach.*\.sql"
            ],
            mitre_technique="T1041",  # Exfiltration Over C2 Channel
            weight=0.9
        )

        # Cryptographic attacks
        patterns["crypto_001"] = ThreatPattern(
            id="crypto_001",
            name="Cryptographic Weakness Exploitation",
            description="Detects exploitation of cryptographic weaknesses",
            category=ThreatCategory.CRYPTOGRAPHIC_ATTACK,
            patterns=[
                r"md5.*rainbow",
                r"sha1.*collision",
                r"dictionary.*attack",
                r"brute.*force.*password",
                r"crack.*hash",
                r"john.*ripper",
                r"hashcat"
            ],
            mitre_technique="T1110",  # Brute Force
            weight=0.7
        )

        # Logic flaws
        patterns["logic_001"] = ThreatPattern(
            id="logic_001",
            name="Authentication Bypass",
            description="Detects authentication bypass attempts",
            category=ThreatCategory.LOGIC_FLAW,
            patterns=[
                r"if.*password.*==.*['\"].*['\"]\s*:",
                r"user.*==.*admin.*or.*True",
                r"authenticated.*=.*True",
                r"bypass.*auth",
                r"skip.*login"
            ],
            mitre_technique="T1078",  # Valid Accounts
            weight=0.8
        )

        return patterns

    def _initialize_threat_intelligence(self):
        """Initialize threat intelligence database"""
        # Known malware file hashes (sample - in production would load from threat feed)
        self.threat_intel['known_malware_signatures'].update([
            "5d41402abc4b2a76b9719d911017c592",  # Sample MD5
            "adc83b19e793491b1c6ea0fd8b46cd9f32e592fc",  # Sample SHA1
        ])

        # Suspicious domains (sample)
        self.threat_intel['suspicious_domains'].update([
            "evil-domain.com",
            "malware-c2.net",
            "phishing-site.org"
        ])

        # Known attack patterns
        self.threat_intel['attack_patterns'] = {
            'web_shell': [
                r"<\?php.*system\(\$_GET.*\?\>",
                r"<\?php.*eval\(\$_POST.*\?\>",
                r"<%.*Runtime.*exec.*%>"
            ],
            'reverse_shell': [
                r"nc.*-e.*sh",
                r"bash.*-i.*>&.*dev/tcp",
                r"python.*socket.*subprocess"
            ],
            'persistence': [
                r"crontab.*-e",
                r"systemctl.*enable",
                r"chkconfig.*on"
            ]
        }

    async def analyze_project(self, project_path: str, existing_findings: List[Any]) -> List[ThreatIndicator]:
        """
        Perform comprehensive threat analysis of a project

        Args:
            project_path: Path to the project directory
            existing_findings: List of existing vulnerability findings

        Returns:
            List of threat indicators found
        """
        threat_indicators = []

        try:
            self.logger.info(f"Starting threat analysis for project: {project_path}")

            # Analyze existing findings for threat patterns
            finding_threats = await self._analyze_findings_for_threats(existing_findings)
            threat_indicators.extend(finding_threats)

            # Perform file-based threat analysis
            file_threats = await self._analyze_files_for_threats(project_path)
            threat_indicators.extend(file_threats)

            # Analyze project structure for threats
            structure_threats = await self._analyze_project_structure(project_path)
            threat_indicators.extend(structure_threats)

            # Detect attack chains
            attack_chains = await self._detect_attack_chains(threat_indicators, project_path)

            # Convert attack chains to threat indicators
            for chain in attack_chains:
                chain_indicator = ThreatIndicator(
                    id=f"attack_chain_{chain.id}",
                    name=f"Attack Chain: {chain.name}",
                    description=chain.description,
                    category=ThreatCategory.LOGIC_FLAW,
                    threat_level=self._calculate_threat_level(chain.risk_score),
                    attack_vectors=chain.attack_vectors,
                    confidence_score=chain.likelihood,
                    evidence={'attack_chain': chain.__dict__},
                    impact_assessment=f"Risk Score: {chain.risk_score:.2f}",
                    remediation_priority=self._calculate_priority(chain.risk_score)
                )
                threat_indicators.append(chain_indicator)

            # Perform behavioral analysis
            behavioral_threats = await self._perform_behavioral_analysis(project_path, threat_indicators)
            threat_indicators.extend(behavioral_threats)

            # Correlate threats
            correlated_threats = await self._correlate_threats(threat_indicators)
            threat_indicators.extend(correlated_threats)

            # Score and rank threats
            threat_indicators = self._rank_threats(threat_indicators)

            self.logger.info(f"Threat analysis completed. Found {len(threat_indicators)} threat indicators")

        except Exception as e:
            self.logger.error(f"Threat analysis failed: {str(e)}")

        return threat_indicators

    async def _analyze_findings_for_threats(self, findings: List[Any]) -> List[ThreatIndicator]:
        """Analyze existing findings for threat patterns"""
        threat_indicators = []

        # Group findings by file and category
        file_findings = defaultdict(list)
        category_counts = Counter()

        for finding in findings:
            if hasattr(finding, 'file_path') and finding.file_path:
                file_findings[finding.file_path].append(finding)

            if hasattr(finding, 'category'):
                category_counts[finding.category] += 1

        # Detect concentrated vulnerabilities (potential targeted attacks)
        for file_path, file_vulns in file_findings.items():
            if len(file_vulns) >= 3:  # Multiple vulnerabilities in single file
                threat_indicator = ThreatIndicator(
                    id=f"concentrated_vulns_{hash(file_path)}",
                    name="Concentrated Vulnerabilities",
                    description=f"Multiple vulnerabilities found in {file_path}",
                    category=ThreatCategory.LOGIC_FLAW,
                    threat_level=ThreatLevel.MEDIUM,
                    attack_vectors=[AttackVector.WEB_APPLICATION],
                    file_paths=[file_path],
                    confidence_score=0.7,
                    evidence={'vulnerability_count': len(file_vulns)},
                    impact_assessment="Multiple attack vectors in single component"
                )
                threat_indicators.append(threat_indicator)

        # Detect high-risk vulnerability combinations
        critical_categories = ['injection', 'authentication', 'authorization']
        for category in critical_categories:
            if category_counts[category] >= 2:
                threat_indicator = ThreatIndicator(
                    id=f"vuln_pattern_{category}",
                    name=f"Multiple {category.title()} Issues",
                    description=f"Multiple {category} vulnerabilities detected",
                    category=ThreatCategory.INJECTION_ATTACK if 'injection' in category else ThreatCategory.AUTHENTICATION_BYPASS,
                    threat_level=ThreatLevel.HIGH,
                    attack_vectors=[AttackVector.WEB_APPLICATION],
                    confidence_score=0.8,
                    evidence={'category_count': category_counts[category]},
                    impact_assessment=f"Systematic {category} vulnerabilities indicate potential attack surface"
                )
                threat_indicators.append(threat_indicator)

        return threat_indicators

    async def _analyze_files_for_threats(self, project_path: str) -> List[ThreatIndicator]:
        """Analyze files for threat patterns"""
        threat_indicators = []

        try:
            # Scan all files in project
            for root, dirs, files in os.walk(project_path):
                # Skip hidden directories and common ignore patterns
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__']]

                for file in files:
                    file_path = os.path.join(root, file)

                    # Skip binary files and large files
                    if self._should_skip_file(file_path):
                        continue

                    try:
                        async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = await f.read()

                        file_threats = await self._analyze_file_content(file_path, content)
                        threat_indicators.extend(file_threats)

                    except Exception as e:
                        self.logger.debug(f"Failed to analyze file {file_path}: {str(e)}")

        except Exception as e:
            self.logger.error(f"File threat analysis failed: {str(e)}")

        return threat_indicators

    def _should_skip_file(self, file_path: str) -> bool:
        """Determine if file should be skipped during analysis"""
        skip_extensions = {'.exe', '.dll', '.so', '.dylib', '.img', '.iso', '.zip', '.tar', '.gz'}
        skip_patterns = ['.git/', '__pycache__/', 'node_modules/', '.venv/']

        file_ext = Path(file_path).suffix.lower()
        if file_ext in skip_extensions:
            return True

        for pattern in skip_patterns:
            if pattern in file_path:
                return True

        # Skip very large files (>1MB)
        try:
            if os.path.getsize(file_path) > 1024 * 1024:
                return True
        except OSError:
            return True

        return False

    async def _analyze_file_content(self, file_path: str, content: str) -> List[ThreatIndicator]:
        """Analyze file content for threats"""
        threat_indicators = []

        # Check file hash against known malware
        file_hash = hashlib.md5(content.encode()).hexdigest()
        if file_hash in self.threat_intel['known_malware_signatures']:
            threat_indicator = ThreatIndicator(
                id=f"malware_hash_{file_hash}",
                name="Known Malware Signature",
                description=f"File matches known malware signature: {file_hash}",
                category=ThreatCategory.MALWARE,
                threat_level=ThreatLevel.CRITICAL,
                attack_vectors=[AttackVector.LOCAL],
                file_paths=[file_path],
                confidence_score=0.95,
                evidence={'file_hash': file_hash}
            )
            threat_indicators.append(threat_indicator)

        # Apply threat patterns
        for pattern_id, pattern in self.threat_patterns.items():
            if pattern.file_extensions and Path(file_path).suffix not in pattern.file_extensions:
                continue

            matches = []
            for regex_pattern in pattern.patterns:
                try:
                    pattern_matches = re.finditer(regex_pattern, content, re.IGNORECASE | re.MULTILINE)
                    matches.extend([(m.group(), m.start()) for m in pattern_matches])
                except re.error:
                    continue

            if matches:
                # Check exclusion patterns
                excluded = False
                for exclusion in pattern.exclusion_patterns:
                    if re.search(exclusion, content, re.IGNORECASE):
                        excluded = True
                        break

                if not excluded:
                    threat_indicator = ThreatIndicator(
                        id=f"pattern_{pattern_id}_{hash(file_path)}",
                        name=pattern.name,
                        description=pattern.description,
                        category=pattern.category,
                        threat_level=self._calculate_threat_level_from_pattern(pattern, matches),
                        attack_vectors=self._infer_attack_vectors(pattern, file_path),
                        file_paths=[file_path],
                        patterns=[m[0] for m in matches[:5]],  # Limit to first 5 matches
                        mitre_techniques=[pattern.mitre_technique] if pattern.mitre_technique else [],
                        confidence_score=pattern.weight,
                        evidence={'matches': len(matches), 'pattern_id': pattern_id}
                    )
                    threat_indicators.append(threat_indicator)

        return threat_indicators

    def _calculate_threat_level_from_pattern(self, pattern: ThreatPattern, matches: List[Tuple[str, int]]) -> ThreatLevel:
        """Calculate threat level based on pattern and matches"""
        base_score = pattern.weight
        match_count_factor = min(len(matches) / 10, 1.0)  # More matches = higher threat

        final_score = base_score + (match_count_factor * 0.3)

        if final_score >= 0.9:
            return ThreatLevel.CRITICAL
        elif final_score >= 0.7:
            return ThreatLevel.HIGH
        elif final_score >= 0.5:
            return ThreatLevel.MEDIUM
        elif final_score >= 0.3:
            return ThreatLevel.LOW
        else:
            return ThreatLevel.INFO

    def _infer_attack_vectors(self, pattern: ThreatPattern, file_path: str) -> List[AttackVector]:
        """Infer likely attack vectors based on pattern and file context"""
        vectors = []

        # Web application files
        web_extensions = {'.html', '.php', '.js', '.py', '.java', '.cs'}
        if Path(file_path).suffix in web_extensions:
            vectors.append(AttackVector.WEB_APPLICATION)

        # Network-related patterns
        if any(net_term in pattern.description.lower() for net_term in ['network', 'socket', 'tcp', 'udp']):
            vectors.append(AttackVector.NETWORK)

        # Local execution patterns
        if any(local_term in pattern.description.lower() for local_term in ['local', 'file', 'system']):
            vectors.append(AttackVector.LOCAL)

        # Default to web application if no specific vectors identified
        if not vectors:
            vectors.append(AttackVector.WEB_APPLICATION)

        return vectors

    async def _analyze_project_structure(self, project_path: str) -> List[ThreatIndicator]:
        """Analyze project structure for security threats"""
        threat_indicators = []

        try:
            # Check for suspicious file locations
            suspicious_locations = [
                ('uploads/', 'Unrestricted Upload Directory'),
                ('tmp/', 'Temporary Files in Web Root'),
                ('backup/', 'Backup Files in Web Root'),
                ('.git/', 'Git Repository Exposed'),
                ('admin/', 'Admin Interface Exposed')
            ]

            for location, description in suspicious_locations:
                location_path = os.path.join(project_path, location)
                if os.path.exists(location_path) and os.path.isdir(location_path):
                    threat_indicator = ThreatIndicator(
                        id=f"suspicious_location_{location.replace('/', '_')}",
                        name=f"Suspicious Directory: {location}",
                        description=description,
                        category=ThreatCategory.CONFIGURATION_WEAKNESS,
                        threat_level=ThreatLevel.MEDIUM,
                        attack_vectors=[AttackVector.WEB_APPLICATION],
                        file_paths=[location_path],
                        confidence_score=0.6,
                        evidence={'directory': location}
                    )
                    threat_indicators.append(threat_indicator)

            # Check for exposed configuration files
            config_files = [
                '.env', 'config.ini', 'database.yml', 'secrets.json',
                'private.key', 'id_rsa', 'shadow', 'passwd'
            ]

            for config_file in config_files:
                config_path = os.path.join(project_path, config_file)
                if os.path.exists(config_path):
                    threat_indicator = ThreatIndicator(
                        id=f"exposed_config_{config_file.replace('.', '_')}",
                        name=f"Exposed Configuration: {config_file}",
                        description=f"Sensitive configuration file {config_file} may be exposed",
                        category=ThreatCategory.INFORMATION_DISCLOSURE,
                        threat_level=ThreatLevel.HIGH,
                        attack_vectors=[AttackVector.WEB_APPLICATION],
                        file_paths=[config_path],
                        confidence_score=0.8,
                        evidence={'config_file': config_file}
                    )
                    threat_indicators.append(threat_indicator)

        except Exception as e:
            self.logger.error(f"Project structure analysis failed: {str(e)}")

        return threat_indicators

    async def _detect_attack_chains(self, threat_indicators: List[ThreatIndicator], project_path: str) -> List[AttackChain]:
        """Detect potential attack chains"""
        attack_chains = []

        try:
            # Group threats by category and file
            category_threats = defaultdict(list)
            file_threats = defaultdict(list)

            for threat in threat_indicators:
                category_threats[threat.category].append(threat)
                for file_path in threat.file_paths:
                    file_threats[file_path].append(threat)

            # Detect common attack chain patterns

            # 1. Injection -> Privilege Escalation -> Data Exfiltration
            if (ThreatCategory.INJECTION_ATTACK in category_threats and
                ThreatCategory.PRIVILEGE_ESCALATION in category_threats):

                chain = AttackChain(
                    id="injection_to_privesc",
                    name="Injection to Privilege Escalation",
                    description="Potential attack chain from injection to privilege escalation",
                    steps=[
                        "Exploit injection vulnerability",
                        "Escalate privileges",
                        "Access sensitive data"
                    ],
                    threat_indicators=[t.id for t in category_threats[ThreatCategory.INJECTION_ATTACK] +
                                     category_threats[ThreatCategory.PRIVILEGE_ESCALATION]],
                    attack_vectors=[AttackVector.WEB_APPLICATION, AttackVector.LOCAL],
                    likelihood=0.7,
                    impact=0.9,
                    mitre_tactics=["Initial Access", "Privilege Escalation", "Impact"]
                )
                chain.calculate_risk_score()
                attack_chains.append(chain)

            # 2. Authentication Bypass -> Data Access
            if (ThreatCategory.AUTHENTICATION_BYPASS in category_threats and
                ThreatCategory.INFORMATION_DISCLOSURE in category_threats):

                chain = AttackChain(
                    id="auth_bypass_to_data",
                    name="Authentication Bypass to Data Access",
                    description="Attack chain bypassing authentication to access sensitive data",
                    steps=[
                        "Bypass authentication",
                        "Access unauthorized data",
                        "Exfiltrate information"
                    ],
                    threat_indicators=[t.id for t in category_threats[ThreatCategory.AUTHENTICATION_BYPASS] +
                                     category_threats[ThreatCategory.INFORMATION_DISCLOSURE]],
                    attack_vectors=[AttackVector.WEB_APPLICATION],
                    likelihood=0.8,
                    impact=0.8,
                    mitre_tactics=["Defense Evasion", "Collection", "Exfiltration"]
                )
                chain.calculate_risk_score()
                attack_chains.append(chain)

            # 3. Multiple threats in single file (concentrated attack)
            for file_path, threats in file_threats.items():
                if len(threats) >= 3:
                    chain = AttackChain(
                        id=f"concentrated_attack_{hash(file_path)}",
                        name=f"Concentrated Attack on {os.path.basename(file_path)}",
                        description=f"Multiple attack vectors concentrated in {file_path}",
                        steps=[
                            "Identify vulnerable component",
                            "Exploit multiple vulnerabilities",
                            "Achieve attack objectives"
                        ],
                        threat_indicators=[t.id for t in threats],
                        attack_vectors=list(set(av for t in threats for av in t.attack_vectors)),
                        likelihood=0.6,
                        impact=0.7,
                        mitre_tactics=["Initial Access", "Execution"]
                    )
                    chain.calculate_risk_score()
                    attack_chains.append(chain)

        except Exception as e:
            self.logger.error(f"Attack chain detection failed: {str(e)}")

        return attack_chains

    async def _perform_behavioral_analysis(self, project_path: str, threat_indicators: List[ThreatIndicator]) -> List[ThreatIndicator]:
        """Perform behavioral analysis to detect anomalous patterns"""
        behavioral_threats = []

        try:
            # Analyze file access patterns
            suspicious_patterns = await self._analyze_file_patterns(project_path)

            # Convert patterns to threat indicators
            for pattern_name, pattern_data in suspicious_patterns.items():
                threat_indicator = ThreatIndicator(
                    id=f"behavioral_{pattern_name}",
                    name=f"Behavioral Anomaly: {pattern_name}",
                    description=pattern_data['description'],
                    category=ThreatCategory.LOGIC_FLAW,
                    threat_level=ThreatLevel.MEDIUM,
                    attack_vectors=[AttackVector.LOCAL],
                    confidence_score=pattern_data['confidence'],
                    evidence=pattern_data['evidence'],
                    impact_assessment=pattern_data.get('impact', 'Unknown impact')
                )
                behavioral_threats.append(threat_indicator)

        except Exception as e:
            self.logger.error(f"Behavioral analysis failed: {str(e)}")

        return behavioral_threats

    async def _analyze_file_patterns(self, project_path: str) -> Dict[str, Any]:
        """Analyze file patterns for anomalies"""
        patterns = {}

        try:
            # Collect file statistics
            file_stats = {
                'total_files': 0,
                'file_types': Counter(),
                'large_files': [],
                'hidden_files': [],
                'executable_files': [],
                'recent_files': []
            }

            cutoff_time = datetime.now() - timedelta(days=7)

            for root, dirs, files in os.walk(project_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    file_stats['total_files'] += 1

                    # File type analysis
                    file_ext = Path(file).suffix.lower()
                    file_stats['file_types'][file_ext] += 1

                    try:
                        stat = os.stat(file_path)

                        # Large files (>10MB)
                        if stat.st_size > 10 * 1024 * 1024:
                            file_stats['large_files'].append(file_path)

                        # Hidden files
                        if file.startswith('.'):
                            file_stats['hidden_files'].append(file_path)

                        # Executable files
                        if stat.st_mode & 0o111:
                            file_stats['executable_files'].append(file_path)

                        # Recently modified files
                        if datetime.fromtimestamp(stat.st_mtime) > cutoff_time:
                            file_stats['recent_files'].append(file_path)

                    except OSError:
                        continue

            # Detect anomalous patterns

            # Too many executable files
            if len(file_stats['executable_files']) > file_stats['total_files'] * 0.1:
                patterns['excessive_executables'] = {
                    'description': 'Unusually high number of executable files',
                    'confidence': 0.6,
                    'evidence': {
                        'executable_count': len(file_stats['executable_files']),
                        'total_files': file_stats['total_files'],
                        'ratio': len(file_stats['executable_files']) / file_stats['total_files']
                    },
                    'impact': 'Potential malware deployment or privilege escalation'
                }

            # Unusual file types
            suspicious_extensions = {'.exe', '.scr', '.bat', '.cmd', '.vbs', '.ps1'}
            found_suspicious = [ext for ext in file_stats['file_types'] if ext in suspicious_extensions]
            if found_suspicious:
                patterns['suspicious_file_types'] = {
                    'description': 'Suspicious file types detected',
                    'confidence': 0.7,
                    'evidence': {
                        'suspicious_extensions': found_suspicious,
                        'counts': {ext: file_stats['file_types'][ext] for ext in found_suspicious}
                    },
                    'impact': 'Potential malware or unauthorized execution'
                }

        except Exception as e:
            self.logger.error(f"File pattern analysis failed: {str(e)}")

        return patterns

    async def _correlate_threats(self, threat_indicators: List[ThreatIndicator]) -> List[ThreatIndicator]:
        """Correlate threats to identify relationships and escalated risks"""
        correlated_threats = []

        try:
            # Group threats by various criteria
            file_groups = defaultdict(list)
            category_groups = defaultdict(list)
            technique_groups = defaultdict(list)

            for threat in threat_indicators:
                for file_path in threat.file_paths:
                    file_groups[file_path].append(threat)

                category_groups[threat.category].append(threat)

                for technique in threat.mitre_techniques:
                    technique_groups[technique].append(threat)

            # Detect correlated threat patterns

            # Same MITRE technique used multiple times
            for technique, threats in technique_groups.items():
                if len(threats) >= 3:
                    correlated_threat = ThreatIndicator(
                        id=f"correlated_technique_{technique}",
                        name=f"Correlated Attack Technique: {technique}",
                        description=f"Multiple instances of MITRE technique {technique}",
                        category=ThreatCategory.LOGIC_FLAW,
                        threat_level=ThreatLevel.HIGH,
                        attack_vectors=list(set(av for t in threats for av in t.attack_vectors)),
                        mitre_techniques=[technique],
                        confidence_score=0.8,
                        evidence={
                            'technique': technique,
                            'instance_count': len(threats),
                            'related_threats': [t.id for t in threats]
                        },
                        impact_assessment=f"Systematic use of {technique} technique across project"
                    )
                    correlated_threats.append(correlated_threat)

            # High-risk file concentrations
            for file_path, threats in file_groups.items():
                if len(threats) >= 2:
                    avg_threat_level = self._calculate_average_threat_level(threats)
                    if avg_threat_level >= ThreatLevel.HIGH:
                        correlated_threat = ThreatIndicator(
                            id=f"high_risk_file_{hash(file_path)}",
                            name=f"High-Risk File: {os.path.basename(file_path)}",
                            description=f"Multiple high-severity threats in {file_path}",
                            category=ThreatCategory.LOGIC_FLAW,
                            threat_level=ThreatLevel.CRITICAL,
                            attack_vectors=list(set(av for t in threats for av in t.attack_vectors)),
                            file_paths=[file_path],
                            confidence_score=0.9,
                            evidence={
                                'file_path': file_path,
                                'threat_count': len(threats),
                                'related_threats': [t.id for t in threats]
                            },
                            impact_assessment="Critical component with multiple attack vectors",
                            remediation_priority=1
                        )
                        correlated_threats.append(correlated_threat)

        except Exception as e:
            self.logger.error(f"Threat correlation failed: {str(e)}")

        return correlated_threats

    def _calculate_average_threat_level(self, threats: List[ThreatIndicator]) -> ThreatLevel:
        """Calculate average threat level"""
        level_values = {
            ThreatLevel.INFO: 1,
            ThreatLevel.LOW: 2,
            ThreatLevel.MEDIUM: 3,
            ThreatLevel.HIGH: 4,
            ThreatLevel.CRITICAL: 5
        }

        total_value = sum(level_values[t.threat_level] for t in threats)
        avg_value = total_value / len(threats)

        if avg_value >= 4.5:
            return ThreatLevel.CRITICAL
        elif avg_value >= 3.5:
            return ThreatLevel.HIGH
        elif avg_value >= 2.5:
            return ThreatLevel.MEDIUM
        elif avg_value >= 1.5:
            return ThreatLevel.LOW
        else:
            return ThreatLevel.INFO

    def _calculate_threat_level(self, risk_score: float) -> ThreatLevel:
        """Calculate threat level from risk score"""
        if risk_score >= 0.8:
            return ThreatLevel.CRITICAL
        elif risk_score >= 0.6:
            return ThreatLevel.HIGH
        elif risk_score >= 0.4:
            return ThreatLevel.MEDIUM
        elif risk_score >= 0.2:
            return ThreatLevel.LOW
        else:
            return ThreatLevel.INFO

    def _calculate_priority(self, risk_score: float) -> int:
        """Calculate remediation priority (1-5, 1 being highest)"""
        if risk_score >= 0.8:
            return 1
        elif risk_score >= 0.6:
            return 2
        elif risk_score >= 0.4:
            return 3
        elif risk_score >= 0.2:
            return 4
        else:
            return 5

    def _rank_threats(self, threat_indicators: List[ThreatIndicator]) -> List[ThreatIndicator]:
        """Rank threats by severity and priority"""
        def threat_score(threat):
            level_values = {
                ThreatLevel.CRITICAL: 5,
                ThreatLevel.HIGH: 4,
                ThreatLevel.MEDIUM: 3,
                ThreatLevel.LOW: 2,
                ThreatLevel.INFO: 1
            }

            base_score = level_values[threat.threat_level]
            confidence_bonus = threat.confidence_score * 2
            priority_penalty = threat.remediation_priority * 0.5

            return base_score + confidence_bonus - priority_penalty

        return sorted(threat_indicators, key=threat_score, reverse=True)

    async def generate_threat_report(self, threat_indicators: List[ThreatIndicator], output_path: str):
        """Generate comprehensive threat analysis report"""
        try:
            report = {
                'metadata': {
                    'generation_time': datetime.utcnow().isoformat(),
                    'total_threats': len(threat_indicators),
                    'threat_levels': Counter(t.threat_level.value for t in threat_indicators),
                    'threat_categories': Counter(t.category.value for t in threat_indicators)
                },
                'executive_summary': self._generate_executive_summary(threat_indicators),
                'threat_indicators': [t.to_dict() for t in threat_indicators],
                'recommendations': self._generate_recommendations(threat_indicators)
            }

            async with aiofiles.open(output_path, 'w') as f:
                await f.write(json.dumps(report, indent=2))

            self.logger.info(f"Threat report generated: {output_path}")

        except Exception as e:
            self.logger.error(f"Failed to generate threat report: {str(e)}")

    def _generate_executive_summary(self, threat_indicators: List[ThreatIndicator]) -> Dict[str, Any]:
        """Generate executive summary of threats"""
        critical_count = len([t for t in threat_indicators if t.threat_level == ThreatLevel.CRITICAL])
        high_count = len([t for t in threat_indicators if t.threat_level == ThreatLevel.HIGH])

        return {
            'overall_risk': 'Critical' if critical_count > 0 else 'High' if high_count > 0 else 'Medium',
            'critical_threats': critical_count,
            'high_threats': high_count,
            'key_risks': [
                'Multiple injection vulnerabilities detected',
                'Potential privilege escalation paths identified',
                'Weak authentication mechanisms found'
            ][:3],  # Top 3 risks
            'immediate_actions': [
                'Address critical-level threats immediately',
                'Implement additional access controls',
                'Review and strengthen authentication mechanisms'
            ]
        }

    def _generate_recommendations(self, threat_indicators: List[ThreatIndicator]) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = [
            "Implement comprehensive input validation and output encoding",
            "Deploy Web Application Firewall (WAF) to filter malicious requests",
            "Establish security monitoring and incident response procedures",
            "Conduct regular security assessments and penetration testing",
            "Implement principle of least privilege for all system access",
            "Enable comprehensive logging and monitoring",
            "Establish secure coding practices and security training for developers"
        ]

        # Add specific recommendations based on threat categories
        categories = set(t.category for t in threat_indicators)

        if ThreatCategory.INJECTION_ATTACK in categories:
            recommendations.insert(0, "Immediately implement parameterized queries and input validation")

        if ThreatCategory.AUTHENTICATION_BYPASS in categories:
            recommendations.insert(0, "Strengthen authentication mechanisms and implement multi-factor authentication")

        if ThreatCategory.PRIVILEGE_ESCALATION in categories:
            recommendations.insert(0, "Review and restrict system privileges and access controls")

        return recommendations[:10]  # Limit to top 10 recommendations

    def __del__(self):
        """Cleanup resources"""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)


# CLI interface for standalone usage
async def main():
    """CLI entry point for threat analyzer"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Threat Analyzer")
    parser.add_argument("project_path", help="Path to project directory")
    parser.add_argument("--findings", help="Path to existing findings JSON file")
    parser.add_argument("--output", help="Output file for threat report")
    parser.add_argument("--format", choices=["json", "txt"], default="json", help="Output format")

    args = parser.parse_args()

    # Load existing findings if provided
    existing_findings = []
    if args.findings:
        with open(args.findings, 'r') as f:
            findings_data = json.load(f)
            existing_findings = findings_data.get('findings', [])

    # Run threat analysis
    analyzer = ThreatAnalyzer()
    threat_indicators = await analyzer.analyze_project(args.project_path, existing_findings)

    # Generate output
    if args.output:
        if args.format == "json":
            await analyzer.generate_threat_report(threat_indicators, args.output)
        else:
            # Generate text report
            with open(args.output, 'w') as f:
                f.write("THREAT ANALYSIS REPORT\n")
                f.write("=" * 50 + "\n\n")
                for threat in threat_indicators:
                    f.write(f"Threat: {threat.name}\n")
                    f.write(f"Level: {threat.threat_level.value}\n")
                    f.write(f"Description: {threat.description}\n")
                    f.write("-" * 30 + "\n")
    else:
        # Print to console
        for threat in threat_indicators[:10]:  # Show top 10
            print(f"{threat.threat_level.value.upper()}: {threat.name}")
            print(f"  {threat.description}")
            print()


if __name__ == "__main__":
    asyncio.run(main())