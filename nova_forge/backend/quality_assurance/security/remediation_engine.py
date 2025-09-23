"""
Automated Remediation Engine for Security Vulnerabilities
Provides intelligent fix suggestions and automated remediation capabilities
"""

import asyncio
import json
import logging
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import yaml
from concurrent.futures import ThreadPoolExecutor


class RemediationType(Enum):
    """Types of automated remediation"""
    CODE_REPLACEMENT = "code_replacement"
    DEPENDENCY_UPDATE = "dependency_update"
    CONFIGURATION_CHANGE = "configuration_change"
    FILE_PERMISSION = "file_permission"
    ENVIRONMENT_VARIABLE = "environment_variable"
    PACKAGE_REMOVAL = "package_removal"
    SECURITY_ANNOTATION = "security_annotation"
    PATTERN_REPLACEMENT = "pattern_replacement"


class ConfidenceLevel(Enum):
    """Confidence levels for remediation suggestions"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class RemediationSuggestion:
    """Represents an automated remediation suggestion"""
    id: str
    vulnerability_id: str
    title: str
    description: str
    remediation_type: RemediationType
    confidence: ConfidenceLevel
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    original_code: Optional[str] = None
    suggested_code: Optional[str] = None
    command: Optional[str] = None
    explanation: str = ""
    references: List[str] = field(default_factory=list)
    tags: Set[str] = field(default_factory=set)
    automated: bool = False
    backup_required: bool = True
    risk_level: str = "low"
    estimated_effort: str = "low"  # low, medium, high
    prerequisites: List[str] = field(default_factory=list)
    validation_steps: List[str] = field(default_factory=list)
    rollback_steps: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert suggestion to dictionary"""
        return {
            "id": self.id,
            "vulnerability_id": self.vulnerability_id,
            "title": self.title,
            "description": self.description,
            "remediation_type": self.remediation_type.value,
            "confidence": self.confidence.value,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "original_code": self.original_code,
            "suggested_code": self.suggested_code,
            "command": self.command,
            "explanation": self.explanation,
            "references": self.references,
            "tags": list(self.tags),
            "automated": self.automated,
            "backup_required": self.backup_required,
            "risk_level": self.risk_level,
            "estimated_effort": self.estimated_effort,
            "prerequisites": self.prerequisites,
            "validation_steps": self.validation_steps,
            "rollback_steps": self.rollback_steps
        }


@dataclass
class RemediationResult:
    """Result of applying a remediation"""
    suggestion_id: str
    success: bool
    message: str = ""
    files_modified: List[str] = field(default_factory=list)
    backup_paths: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary"""
        return {
            "suggestion_id": self.suggestion_id,
            "success": self.success,
            "message": self.message,
            "files_modified": self.files_modified,
            "backup_paths": self.backup_paths,
            "timestamp": self.timestamp.isoformat(),
            "errors": self.errors,
            "warnings": self.warnings
        }


class RemediationEngine:
    """
    Automated Remediation Engine
    Provides intelligent fix suggestions and automated remediation capabilities
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.remediation_patterns = self._load_remediation_patterns()
        self.dependency_mappings = self._load_dependency_mappings()
        self.executor = ThreadPoolExecutor(max_workers=4)

        self.logger.info("RemediationEngine initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("RemediationEngine")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _load_remediation_patterns(self) -> Dict[str, Any]:
        """Load predefined remediation patterns"""
        return {
            # SQL Injection patterns
            "sql_injection": {
                "patterns": [
                    r"cursor\.execute\([^)]*%[^)]*\)",
                    r"\.format\([^)]*\).*execute",
                    r"\".*\"\s*\+.*execute"
                ],
                "replacement": "Use parameterized queries or prepared statements",
                "example": "cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))",
                "confidence": ConfidenceLevel.HIGH
            },

            # XSS patterns
            "xss_vulnerability": {
                "patterns": [
                    r"innerHTML\s*=\s*[^;]*\+",
                    r"document\.write\([^)]*\+",
                    r"\.html\([^)]*\+[^)]*\)"
                ],
                "replacement": "Use textContent or proper HTML escaping",
                "example": "element.textContent = userInput; // or use proper escaping",
                "confidence": ConfidenceLevel.HIGH
            },

            # Hardcoded credentials
            "hardcoded_credentials": {
                "patterns": [
                    r"password\s*=\s*['\"][^'\"]+['\"]",
                    r"api_key\s*=\s*['\"][^'\"]+['\"]",
                    r"secret\s*=\s*['\"][^'\"]+['\"]"
                ],
                "replacement": "Use environment variables or secure key management",
                "example": "password = os.environ.get('DB_PASSWORD')",
                "confidence": ConfidenceLevel.HIGH
            },

            # Insecure random
            "insecure_random": {
                "patterns": [
                    r"random\.random\(\)",
                    r"Math\.random\(\)",
                    r"rand\(\)"
                ],
                "replacement": "Use cryptographically secure random number generator",
                "example": "import secrets; secure_random = secrets.randbelow(100)",
                "confidence": ConfidenceLevel.MEDIUM
            },

            # Path traversal
            "path_traversal": {
                "patterns": [
                    r"open\([^)]*\+[^)]*\)",
                    r"file\([^)]*\+[^)]*\)",
                    r"\.\./"
                ],
                "replacement": "Validate and sanitize file paths",
                "example": "safe_path = os.path.normpath(os.path.join(base_dir, filename))",
                "confidence": ConfidenceLevel.MEDIUM
            },

            # Weak encryption
            "weak_encryption": {
                "patterns": [
                    r"DES\(",
                    r"MD5\(",
                    r"SHA1\("
                ],
                "replacement": "Use strong encryption algorithms",
                "example": "Use AES-256 or SHA-256 instead",
                "confidence": ConfidenceLevel.HIGH
            }
        }

    def _load_dependency_mappings(self) -> Dict[str, Dict[str, str]]:
        """Load dependency vulnerability mappings"""
        return {
            "python": {
                "django<3.2.0": "django>=3.2.13",
                "flask<2.0.0": "flask>=2.2.0",
                "requests<2.20.0": "requests>=2.28.0",
                "pillow<8.3.2": "pillow>=9.2.0",
                "pyyaml<5.4.0": "pyyaml>=6.0",
                "jinja2<2.11.3": "jinja2>=3.1.0",
                "urllib3<1.26.5": "urllib3>=1.26.12"
            },
            "javascript": {
                "lodash<4.17.21": "lodash@^4.17.21",
                "axios<0.21.2": "axios@^0.27.0",
                "express<4.17.3": "express@^4.18.0",
                "moment<2.29.2": "moment@^2.29.4",
                "jquery<3.5.0": "jquery@^3.6.0",
                "handlebars<4.7.7": "handlebars@^4.7.7"
            },
            "java": {
                "jackson-databind<2.12.6.1": "com.fasterxml.jackson.core:jackson-databind:2.13.3",
                "spring-core<5.3.21": "org.springframework:spring-core:5.3.21",
                "log4j-core<2.17.1": "org.apache.logging.log4j:log4j-core:2.18.0"
            }
        }

    async def generate_suggestions(self, vulnerability_finding, project_path: str) -> List[RemediationSuggestion]:
        """
        Generate remediation suggestions for a vulnerability

        Args:
            vulnerability_finding: VulnerabilityFinding object
            project_path: Path to the project

        Returns:
            List of RemediationSuggestion objects
        """
        suggestions = []

        try:
            # Generate pattern-based suggestions
            pattern_suggestions = await self._generate_pattern_suggestions(vulnerability_finding)
            suggestions.extend(pattern_suggestions)

            # Generate dependency-based suggestions
            dependency_suggestions = await self._generate_dependency_suggestions(
                vulnerability_finding, project_path
            )
            suggestions.extend(dependency_suggestions)

            # Generate configuration-based suggestions
            config_suggestions = await self._generate_config_suggestions(
                vulnerability_finding, project_path
            )
            suggestions.extend(config_suggestions)

            # Generate context-aware suggestions
            context_suggestions = await self._generate_context_suggestions(
                vulnerability_finding, project_path
            )
            suggestions.extend(context_suggestions)

            # Rank and filter suggestions
            suggestions = self._rank_suggestions(suggestions)

            self.logger.info(
                f"Generated {len(suggestions)} remediation suggestions for vulnerability {vulnerability_finding.id}"
            )

        except Exception as e:
            self.logger.error(f"Failed to generate suggestions: {str(e)}")

        return suggestions

    async def _generate_pattern_suggestions(self, vulnerability_finding) -> List[RemediationSuggestion]:
        """Generate suggestions based on code patterns"""
        suggestions = []

        # Check if we have the vulnerability category in our patterns
        category = vulnerability_finding.category.lower()
        code_snippet = vulnerability_finding.code_snippet or ""

        for pattern_name, pattern_data in self.remediation_patterns.items():
            if category in pattern_name or any(
                re.search(pattern, code_snippet, re.IGNORECASE)
                for pattern in pattern_data.get("patterns", [])
            ):
                suggestion = RemediationSuggestion(
                    id=f"pattern_{pattern_name}_{vulnerability_finding.id}",
                    vulnerability_id=vulnerability_finding.id,
                    title=f"Fix {pattern_name.replace('_', ' ').title()}",
                    description=pattern_data.get("replacement", "Apply security fix"),
                    remediation_type=RemediationType.CODE_REPLACEMENT,
                    confidence=pattern_data.get("confidence", ConfidenceLevel.MEDIUM),
                    file_path=vulnerability_finding.file_path,
                    line_number=vulnerability_finding.line_number,
                    original_code=code_snippet,
                    suggested_code=pattern_data.get("example", ""),
                    explanation=f"Replace insecure pattern with secure implementation",
                    automated=True,
                    estimated_effort="low"
                )

                # Add specific remediation steps
                suggestion.validation_steps = [
                    "Test the functionality after applying the fix",
                    "Verify that the security vulnerability is resolved",
                    "Run security scan to confirm fix"
                ]

                suggestions.append(suggestion)

        return suggestions

    async def _generate_dependency_suggestions(self, vulnerability_finding, project_path: str) -> List[RemediationSuggestion]:
        """Generate suggestions for dependency vulnerabilities"""
        suggestions = []

        if "dependency" not in vulnerability_finding.category.lower():
            return suggestions

        try:
            # Detect package manager and find dependency files
            dependency_files = await self._find_dependency_files(project_path)

            for dep_file in dependency_files:
                file_type = self._get_dependency_file_type(dep_file)
                if file_type in self.dependency_mappings:
                    suggestions.extend(
                        await self._create_dependency_suggestions(
                            vulnerability_finding, dep_file, file_type
                        )
                    )

        except Exception as e:
            self.logger.error(f"Failed to generate dependency suggestions: {str(e)}")

        return suggestions

    async def _find_dependency_files(self, project_path: str) -> List[str]:
        """Find dependency files in the project"""
        dependency_files = []
        dependency_patterns = [
            "requirements.txt", "Pipfile", "setup.py", "pyproject.toml",
            "package.json", "yarn.lock", "package-lock.json",
            "pom.xml", "build.gradle", "Gemfile", "composer.json"
        ]

        for root, dirs, files in os.walk(project_path):
            for file in files:
                if file in dependency_patterns:
                    dependency_files.append(os.path.join(root, file))

        return dependency_files

    def _get_dependency_file_type(self, file_path: str) -> str:
        """Determine the type of dependency file"""
        filename = os.path.basename(file_path)

        if filename in ["requirements.txt", "Pipfile", "setup.py", "pyproject.toml"]:
            return "python"
        elif filename in ["package.json", "yarn.lock", "package-lock.json"]:
            return "javascript"
        elif filename in ["pom.xml", "build.gradle"]:
            return "java"
        elif filename == "Gemfile":
            return "ruby"
        elif filename == "composer.json":
            return "php"

        return "unknown"

    async def _create_dependency_suggestions(self, vulnerability_finding, dep_file: str, file_type: str) -> List[RemediationSuggestion]:
        """Create suggestions for dependency updates"""
        suggestions = []

        try:
            # Read dependency file
            async with aiofiles.open(dep_file, 'r') as f:
                content = await f.read()

            mappings = self.dependency_mappings.get(file_type, {})

            for vulnerable_version, safe_version in mappings.items():
                if vulnerable_version.split('<')[0] in vulnerability_finding.description:
                    suggestion = RemediationSuggestion(
                        id=f"dep_update_{vulnerable_version}_{vulnerability_finding.id}",
                        vulnerability_id=vulnerability_finding.id,
                        title=f"Update {vulnerable_version.split('<')[0]} to secure version",
                        description=f"Update {vulnerable_version} to {safe_version}",
                        remediation_type=RemediationType.DEPENDENCY_UPDATE,
                        confidence=ConfidenceLevel.HIGH,
                        file_path=dep_file,
                        command=self._get_update_command(file_type, safe_version),
                        explanation=f"This update resolves known security vulnerabilities",
                        automated=True,
                        estimated_effort="low",
                        prerequisites=["Backup current dependencies", "Test in development environment"],
                        validation_steps=[
                            "Run tests after update",
                            "Verify application functionality",
                            "Check for breaking changes"
                        ],
                        rollback_steps=[
                            "Restore backup dependencies",
                            "Reinstall previous versions"
                        ]
                    )
                    suggestions.append(suggestion)

        except Exception as e:
            self.logger.error(f"Failed to create dependency suggestions: {str(e)}")

        return suggestions

    def _get_update_command(self, file_type: str, package_version: str) -> str:
        """Get the appropriate update command for the package manager"""
        if file_type == "python":
            if "@" in package_version:
                package_name = package_version.split("@")[0]
                version = package_version.split("@")[1]
                return f"pip install {package_name}=={version}"
            else:
                return f"pip install {package_version}"
        elif file_type == "javascript":
            return f"npm install {package_version}"
        elif file_type == "java":
            return f"Update in pom.xml or build.gradle: {package_version}"
        else:
            return f"Update {package_version}"

    async def _generate_config_suggestions(self, vulnerability_finding, project_path: str) -> List[RemediationSuggestion]:
        """Generate configuration-based suggestions"""
        suggestions = []

        config_patterns = {
            "debug_mode": {
                "pattern": r"DEBUG\s*=\s*True",
                "fix": "DEBUG = False",
                "description": "Disable debug mode in production"
            },
            "weak_ssl": {
                "pattern": r"SSL_VERIFY\s*=\s*False",
                "fix": "SSL_VERIFY = True",
                "description": "Enable SSL certificate verification"
            },
            "insecure_headers": {
                "pattern": r"X-Frame-Options.*DENY",
                "fix": "X-Frame-Options: DENY",
                "description": "Add security headers"
            }
        }

        if vulnerability_finding.file_path and vulnerability_finding.code_snippet:
            for config_name, config_data in config_patterns.items():
                if re.search(config_data["pattern"], vulnerability_finding.code_snippet):
                    suggestion = RemediationSuggestion(
                        id=f"config_{config_name}_{vulnerability_finding.id}",
                        vulnerability_id=vulnerability_finding.id,
                        title=f"Fix {config_name.replace('_', ' ').title()}",
                        description=config_data["description"],
                        remediation_type=RemediationType.CONFIGURATION_CHANGE,
                        confidence=ConfidenceLevel.HIGH,
                        file_path=vulnerability_finding.file_path,
                        line_number=vulnerability_finding.line_number,
                        original_code=vulnerability_finding.code_snippet,
                        suggested_code=config_data["fix"],
                        automated=True,
                        estimated_effort="low"
                    )
                    suggestions.append(suggestion)

        return suggestions

    async def _generate_context_suggestions(self, vulnerability_finding, project_path: str) -> List[RemediationSuggestion]:
        """Generate context-aware suggestions based on project analysis"""
        suggestions = []

        try:
            # Analyze project structure
            project_info = await self._analyze_project_structure(project_path)

            # Generate framework-specific suggestions
            if project_info.get("framework"):
                framework_suggestions = await self._generate_framework_suggestions(
                    vulnerability_finding, project_info["framework"]
                )
                suggestions.extend(framework_suggestions)

            # Generate file permission suggestions
            if vulnerability_finding.file_path:
                permission_suggestions = await self._generate_permission_suggestions(
                    vulnerability_finding
                )
                suggestions.extend(permission_suggestions)

        except Exception as e:
            self.logger.error(f"Failed to generate context suggestions: {str(e)}")

        return suggestions

    async def _analyze_project_structure(self, project_path: str) -> Dict[str, Any]:
        """Analyze project structure to determine framework and technologies"""
        project_info = {"framework": None, "language": None, "technologies": []}

        try:
            # Check for common framework files
            framework_files = {
                "django": ["manage.py", "settings.py"],
                "flask": ["app.py", "application.py"],
                "express": ["package.json", "server.js"],
                "spring": ["pom.xml", "build.gradle"],
                "rails": ["Gemfile", "config/application.rb"]
            }

            for framework, files in framework_files.items():
                for file in files:
                    if os.path.exists(os.path.join(project_path, file)):
                        project_info["framework"] = framework
                        break

        except Exception as e:
            self.logger.error(f"Failed to analyze project structure: {str(e)}")

        return project_info

    async def _generate_framework_suggestions(self, vulnerability_finding, framework: str) -> List[RemediationSuggestion]:
        """Generate framework-specific suggestions"""
        suggestions = []

        framework_fixes = {
            "django": {
                "sql_injection": "Use Django ORM or parameterized queries",
                "xss": "Use Django's auto-escaping templates",
                "csrf": "Enable Django CSRF protection"
            },
            "flask": {
                "sql_injection": "Use SQLAlchemy ORM or parameterized queries",
                "xss": "Use Flask's escape() function or Jinja2 auto-escaping"
            },
            "express": {
                "sql_injection": "Use parameterized queries with database drivers",
                "xss": "Sanitize user input and use secure templating"
            }
        }

        if framework in framework_fixes:
            fixes = framework_fixes[framework]
            category = vulnerability_finding.category.lower()

            for vuln_type, fix_description in fixes.items():
                if vuln_type in category:
                    suggestion = RemediationSuggestion(
                        id=f"framework_{framework}_{vuln_type}_{vulnerability_finding.id}",
                        vulnerability_id=vulnerability_finding.id,
                        title=f"{framework.title()} {vuln_type.upper()} Fix",
                        description=fix_description,
                        remediation_type=RemediationType.CODE_REPLACEMENT,
                        confidence=ConfidenceLevel.HIGH,
                        file_path=vulnerability_finding.file_path,
                        explanation=f"Apply {framework}-specific security best practices",
                        automated=False,
                        estimated_effort="medium"
                    )
                    suggestions.append(suggestion)

        return suggestions

    async def _generate_permission_suggestions(self, vulnerability_finding) -> List[RemediationSuggestion]:
        """Generate file permission suggestions"""
        suggestions = []

        if vulnerability_finding.file_path and "permission" in vulnerability_finding.category.lower():
            suggestion = RemediationSuggestion(
                id=f"permission_{vulnerability_finding.id}",
                vulnerability_id=vulnerability_finding.id,
                title="Fix File Permissions",
                description="Set secure file permissions",
                remediation_type=RemediationType.FILE_PERMISSION,
                confidence=ConfidenceLevel.MEDIUM,
                file_path=vulnerability_finding.file_path,
                command=f"chmod 644 {vulnerability_finding.file_path}",
                explanation="Set appropriate file permissions to prevent unauthorized access",
                automated=True,
                estimated_effort="low"
            )
            suggestions.append(suggestion)

        return suggestions

    def _rank_suggestions(self, suggestions: List[RemediationSuggestion]) -> List[RemediationSuggestion]:
        """Rank suggestions by confidence and effectiveness"""
        def suggestion_score(suggestion):
            confidence_scores = {
                ConfidenceLevel.HIGH: 3,
                ConfidenceLevel.MEDIUM: 2,
                ConfidenceLevel.LOW: 1
            }

            effort_scores = {
                "low": 3,
                "medium": 2,
                "high": 1
            }

            automated_bonus = 1 if suggestion.automated else 0

            return (
                confidence_scores.get(suggestion.confidence, 1) +
                effort_scores.get(suggestion.estimated_effort, 1) +
                automated_bonus
            )

        return sorted(suggestions, key=suggestion_score, reverse=True)

    async def apply_suggestion(self, suggestion: RemediationSuggestion, project_path: str) -> RemediationResult:
        """
        Apply a remediation suggestion

        Args:
            suggestion: RemediationSuggestion to apply
            project_path: Path to the project

        Returns:
            RemediationResult with outcome
        """
        result = RemediationResult(
            suggestion_id=suggestion.id,
            success=False
        )

        try:
            self.logger.info(f"Applying remediation suggestion {suggestion.id}")

            # Create backup if required
            if suggestion.backup_required and suggestion.file_path:
                backup_path = await self._create_backup(suggestion.file_path)
                result.backup_paths.append(backup_path)

            # Apply remediation based on type
            if suggestion.remediation_type == RemediationType.CODE_REPLACEMENT:
                success = await self._apply_code_replacement(suggestion, result)
            elif suggestion.remediation_type == RemediationType.DEPENDENCY_UPDATE:
                success = await self._apply_dependency_update(suggestion, result)
            elif suggestion.remediation_type == RemediationType.CONFIGURATION_CHANGE:
                success = await self._apply_configuration_change(suggestion, result)
            elif suggestion.remediation_type == RemediationType.FILE_PERMISSION:
                success = await self._apply_permission_change(suggestion, result)
            else:
                result.errors.append(f"Unsupported remediation type: {suggestion.remediation_type}")
                success = False

            result.success = success
            if success:
                result.message = f"Successfully applied remediation {suggestion.id}"
                self.logger.info(result.message)
            else:
                result.message = f"Failed to apply remediation {suggestion.id}"
                self.logger.error(result.message)

        except Exception as e:
            error_msg = f"Error applying remediation {suggestion.id}: {str(e)}"
            self.logger.error(error_msg)
            result.errors.append(error_msg)
            result.message = error_msg

        return result

    async def _create_backup(self, file_path: str) -> str:
        """Create backup of file before modification"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{file_path}.backup_{timestamp}"

        async with aiofiles.open(file_path, 'r') as source:
            content = await source.read()

        async with aiofiles.open(backup_path, 'w') as backup:
            await backup.write(content)

        return backup_path

    async def _apply_code_replacement(self, suggestion: RemediationSuggestion, result: RemediationResult) -> bool:
        """Apply code replacement remediation"""
        try:
            if not suggestion.file_path or not suggestion.original_code or not suggestion.suggested_code:
                result.errors.append("Missing required fields for code replacement")
                return False

            async with aiofiles.open(suggestion.file_path, 'r') as f:
                content = await f.read()

            # Replace the code
            new_content = content.replace(suggestion.original_code, suggestion.suggested_code)

            if new_content == content:
                result.warnings.append("No changes made - original code not found")
                return False

            async with aiofiles.open(suggestion.file_path, 'w') as f:
                await f.write(new_content)

            result.files_modified.append(suggestion.file_path)
            return True

        except Exception as e:
            result.errors.append(f"Code replacement failed: {str(e)}")
            return False

    async def _apply_dependency_update(self, suggestion: RemediationSuggestion, result: RemediationResult) -> bool:
        """Apply dependency update remediation"""
        try:
            if not suggestion.command:
                result.errors.append("No update command specified")
                return False

            # Execute the update command
            process = await asyncio.create_subprocess_shell(
                suggestion.command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                result.message = f"Dependency updated successfully: {stdout.decode()}"
                return True
            else:
                result.errors.append(f"Dependency update failed: {stderr.decode()}")
                return False

        except Exception as e:
            result.errors.append(f"Dependency update failed: {str(e)}")
            return False

    async def _apply_configuration_change(self, suggestion: RemediationSuggestion, result: RemediationResult) -> bool:
        """Apply configuration change remediation"""
        return await self._apply_code_replacement(suggestion, result)

    async def _apply_permission_change(self, suggestion: RemediationSuggestion, result: RemediationResult) -> bool:
        """Apply file permission change remediation"""
        try:
            if not suggestion.command or not suggestion.file_path:
                result.errors.append("Missing command or file path for permission change")
                return False

            # Execute permission change command
            process = await asyncio.create_subprocess_shell(
                suggestion.command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                result.files_modified.append(suggestion.file_path)
                return True
            else:
                result.errors.append(f"Permission change failed: {stderr.decode()}")
                return False

        except Exception as e:
            result.errors.append(f"Permission change failed: {str(e)}")
            return False

    async def batch_apply_suggestions(self, suggestions: List[RemediationSuggestion],
                                    project_path: str) -> List[RemediationResult]:
        """Apply multiple remediation suggestions"""
        results = []

        for suggestion in suggestions:
            if suggestion.automated:
                result = await self.apply_suggestion(suggestion, project_path)
                results.append(result)
            else:
                result = RemediationResult(
                    suggestion_id=suggestion.id,
                    success=False,
                    message="Manual remediation required"
                )
                results.append(result)

        return results

    def __del__(self):
        """Cleanup resources"""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)


# CLI interface for standalone usage
async def main():
    """CLI entry point for remediation engine"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Remediation Engine")
    parser.add_argument("--suggestions", required=True, help="Path to suggestions JSON file")
    parser.add_argument("--project", required=True, help="Path to project directory")
    parser.add_argument("--apply", action="store_true", help="Apply automated suggestions")
    parser.add_argument("--output", help="Output file for results")

    args = parser.parse_args()

    # Load suggestions
    with open(args.suggestions, 'r') as f:
        suggestions_data = json.load(f)

    # Create suggestion objects
    suggestions = []
    for suggestion_data in suggestions_data:
        suggestion = RemediationSuggestion(**suggestion_data)
        suggestions.append(suggestion)

    # Initialize engine
    engine = RemediationEngine()

    if args.apply:
        # Apply automated suggestions
        results = await engine.batch_apply_suggestions(suggestions, args.project)

        if args.output:
            with open(args.output, 'w') as f:
                json.dump([r.to_dict() for r in results], f, indent=2)
        else:
            for result in results:
                print(json.dumps(result.to_dict(), indent=2))
    else:
        # Just show suggestions
        for suggestion in suggestions:
            print(json.dumps(suggestion.to_dict(), indent=2))


if __name__ == "__main__":
    asyncio.run(main())