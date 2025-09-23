"""
Security Remediation Advisor for Nova Forge

This module provides intelligent remediation suggestions for security vulnerabilities,
code quality issues, and compliance violations with actionable guidance and examples.
"""

import json
import logging
import re
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, asdict


class RemediationType(Enum):
    """Types of remediation actions."""
    CODE_CHANGE = "code_change"
    CONFIGURATION = "configuration"
    DEPENDENCY_UPDATE = "dependency_update"
    POLICY_UPDATE = "policy_update"
    TRAINING = "training"
    MONITORING = "monitoring"


class RemediationPriority(Enum):
    """Remediation priority levels."""
    IMMEDIATE = "immediate"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class RemediationAction:
    """Represents a specific remediation action."""
    id: str
    title: str
    description: str
    action_type: RemediationType
    priority: RemediationPriority
    effort_estimate: str  # e.g., "30 minutes", "2 hours", "1 day"
    cost_estimate: Optional[str] = None
    risk_reduction: float = 0.0  # 0.0 to 1.0
    code_example: Optional[str] = None
    before_example: Optional[str] = None
    after_example: Optional[str] = None
    tools_required: Optional[List[str]] = None
    references: Optional[List[str]] = None
    verification_steps: Optional[List[str]] = None


@dataclass
class RemediationPlan:
    """Complete remediation plan for a vulnerability or issue."""
    vulnerability_id: str
    vulnerability_title: str
    severity: str
    primary_actions: List[RemediationAction]
    alternative_actions: List[RemediationAction]
    preventive_measures: List[RemediationAction]
    total_effort_estimate: str
    risk_reduction_score: float
    implementation_order: List[str]  # Action IDs in recommended order
    prerequisites: Optional[List[str]] = None
    success_criteria: Optional[List[str]] = None


class RemediationAdvisor:
    """
    Intelligent security remediation advisor.

    Provides actionable remediation guidance for security vulnerabilities,
    code quality issues, and compliance violations with specific examples
    and implementation guidance.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the remediation advisor."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Load remediation knowledge base
        self.knowledge_base = self._load_knowledge_base()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default advisor configuration."""
        return {
            "include_code_examples": True,
            "include_alternative_solutions": True,
            "include_preventive_measures": True,
            "max_actions_per_plan": 5,
            "prefer_automated_fixes": True,
            "consider_development_workflow": True,
            "risk_tolerance": "medium",  # low, medium, high
            "supported_languages": ["python", "javascript", "typescript", "java", "go"],
            "framework_awareness": {
                "python": ["django", "flask", "fastapi"],
                "javascript": ["react", "vue", "angular", "node"],
                "java": ["spring", "struts"]
            }
        }

    def _load_knowledge_base(self) -> Dict[str, Any]:
        """Load the remediation knowledge base."""
        return {
            "sql_injection": {
                "patterns": ["B608", "CWE-89", "sql.*inject", "execute.*\\+"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Use Parameterized Queries",
                            "description": "Replace string concatenation with parameterized queries or prepared statements",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "15-30 minutes",
                            "risk_reduction": 0.95,
                            "before": "cursor.execute(\"SELECT * FROM users WHERE id = \" + user_id)",
                            "after": "cursor.execute(\"SELECT * FROM users WHERE id = ?\", (user_id,))",
                            "verification": [
                                "Test with SQL injection payloads",
                                "Review database logs for malformed queries",
                                "Run SAST tools to confirm fix"
                            ]
                        },
                        {
                            "title": "Use ORM Query Methods",
                            "description": "Replace raw SQL with ORM query methods that provide automatic escaping",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "30-60 minutes",
                            "risk_reduction": 0.90,
                            "before": "raw_query = f\"SELECT * FROM users WHERE name = '{username}'\"",
                            "after": "User.objects.filter(name=username).first()",
                            "tools": ["Django ORM", "SQLAlchemy", "Hibernate"]
                        }
                    ],
                    "preventive": [
                        {
                            "title": "Input Validation Framework",
                            "description": "Implement comprehensive input validation for all user inputs",
                            "type": "code_change",
                            "priority": "high",
                            "effort": "2-4 hours"
                        },
                        {
                            "title": "SQL Injection Testing",
                            "description": "Add automated tests to detect SQL injection vulnerabilities",
                            "type": "code_change",
                            "priority": "medium",
                            "effort": "1-2 hours"
                        }
                    ]
                }
            },

            "xss": {
                "patterns": ["CWE-79", "xss", "innerHTML", "document.write"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Output Encoding",
                            "description": "Properly encode output before rendering in HTML context",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "15-30 minutes",
                            "risk_reduction": 0.90,
                            "before": "element.innerHTML = userInput;",
                            "after": "element.textContent = userInput; // or use proper encoding library",
                            "verification": [
                                "Test with XSS payloads",
                                "Review rendered HTML for unescaped content",
                                "Use browser security tools"
                            ]
                        },
                        {
                            "title": "Content Security Policy",
                            "description": "Implement CSP headers to prevent XSS execution",
                            "type": "configuration",
                            "priority": "high",
                            "effort": "1-2 hours",
                            "risk_reduction": 0.80,
                            "code_example": "Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'"
                        }
                    ]
                }
            },

            "hardcoded_secrets": {
                "patterns": ["B105", "CWE-798", "password.*=", "secret.*=", "api_key.*="],
                "remediation": {
                    "primary": [
                        {
                            "title": "Environment Variables",
                            "description": "Move secrets to environment variables or secure configuration",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "10-20 minutes",
                            "risk_reduction": 0.95,
                            "before": "API_KEY = 'sk-1234567890abcdef'",
                            "after": "API_KEY = os.environ.get('API_KEY')",
                            "verification": [
                                "Confirm secrets removed from code",
                                "Test application with environment variables",
                                "Run secret scanning tools"
                            ]
                        },
                        {
                            "title": "Secret Management Service",
                            "description": "Use dedicated secret management service (e.g., HashiCorp Vault, AWS Secrets Manager)",
                            "type": "configuration",
                            "priority": "high",
                            "effort": "2-4 hours",
                            "risk_reduction": 0.98,
                            "tools": ["HashiCorp Vault", "AWS Secrets Manager", "Azure Key Vault"]
                        }
                    ]
                }
            },

            "weak_crypto": {
                "patterns": ["B303", "CWE-327", "md5", "sha1", "des"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Upgrade Hash Algorithm",
                            "description": "Replace weak hash algorithms with secure alternatives",
                            "type": "code_change",
                            "priority": "high",
                            "effort": "20-40 minutes",
                            "risk_reduction": 0.85,
                            "before": "hashlib.md5(password.encode()).hexdigest()",
                            "after": "hashlib.sha256(password.encode()).hexdigest()",
                            "verification": [
                                "Test password verification still works",
                                "Update existing hashes if needed",
                                "Run cryptography scanning tools"
                            ]
                        },
                        {
                            "title": "Use bcrypt for Passwords",
                            "description": "Use bcrypt or similar for password hashing with salt",
                            "type": "code_change",
                            "priority": "high",
                            "effort": "30-60 minutes",
                            "risk_reduction": 0.95,
                            "after": "bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())",
                            "tools": ["bcrypt", "scrypt", "argon2"]
                        }
                    ]
                }
            },

            "command_injection": {
                "patterns": ["B602", "CWE-78", "subprocess.*shell=True", "os.system"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Remove Shell Execution",
                            "description": "Use subprocess without shell=True and with list arguments",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "15-30 minutes",
                            "risk_reduction": 0.95,
                            "before": "subprocess.run(f'ls {user_input}', shell=True)",
                            "after": "subprocess.run(['ls', user_input], shell=False)",
                            "verification": [
                                "Test with command injection payloads",
                                "Verify functionality still works",
                                "Review system logs"
                            ]
                        },
                        {
                            "title": "Input Sanitization",
                            "description": "Validate and sanitize all user inputs before system commands",
                            "type": "code_change",
                            "priority": "immediate",
                            "effort": "30-60 minutes",
                            "risk_reduction": 0.80
                        }
                    ]
                }
            },

            "insecure_dependencies": {
                "patterns": ["vulnerable.*version", "outdated.*package", "CVE-"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Update Dependencies",
                            "description": "Update vulnerable dependencies to secure versions",
                            "type": "dependency_update",
                            "priority": "immediate",
                            "effort": "30-60 minutes",
                            "risk_reduction": 0.90,
                            "verification": [
                                "Run dependency vulnerability scan",
                                "Test application functionality",
                                "Review changelog for breaking changes"
                            ],
                            "tools": ["pip", "npm", "yarn", "composer"]
                        },
                        {
                            "title": "Pin Dependency Versions",
                            "description": "Pin dependencies to specific secure versions",
                            "type": "configuration",
                            "priority": "high",
                            "effort": "15-30 minutes",
                            "risk_reduction": 0.70
                        }
                    ],
                    "preventive": [
                        {
                            "title": "Automated Dependency Scanning",
                            "description": "Set up automated dependency vulnerability scanning in CI/CD",
                            "type": "monitoring",
                            "priority": "medium",
                            "effort": "1-2 hours"
                        }
                    ]
                }
            },

            "insufficient_logging": {
                "patterns": ["missing.*log", "no.*audit", "CWE-778"],
                "remediation": {
                    "primary": [
                        {
                            "title": "Add Security Event Logging",
                            "description": "Implement logging for security-relevant events",
                            "type": "code_change",
                            "priority": "medium",
                            "effort": "1-2 hours",
                            "risk_reduction": 0.60,
                            "code_example": "logger.warning(f'Failed login attempt from {request.remote_addr} for user {username}')",
                            "verification": [
                                "Verify logs are generated for security events",
                                "Test log rotation and retention",
                                "Review log format and content"
                            ]
                        }
                    ]
                }
            }
        }

    async def get_remediation_suggestion(self, vulnerability: Any) -> Optional[str]:
        """
        Get a simple remediation suggestion for a vulnerability.

        Args:
            vulnerability: Vulnerability object with description and other attributes

        Returns:
            Simple remediation suggestion string
        """
        try:
            # Extract key information from vulnerability
            description = getattr(vulnerability, 'description', '').lower()
            title = getattr(vulnerability, 'title', '').lower()
            cwe_id = getattr(vulnerability, 'cwe_id', '')

            # Match against known patterns
            for vuln_type, knowledge in self.knowledge_base.items():
                patterns = knowledge.get('patterns', [])

                # Check if any pattern matches
                for pattern in patterns:
                    if (pattern.lower() in description or
                        pattern.lower() in title or
                        pattern == cwe_id):

                        # Get primary remediation
                        primary_actions = knowledge.get('remediation', {}).get('primary', [])
                        if primary_actions:
                            action = primary_actions[0]  # Get first/best action
                            return action.get('description', 'Update code to follow secure coding practices')

            # Generic fallback
            if 'injection' in description:
                return "Use parameterized queries and input validation to prevent injection attacks"
            elif 'crypto' in description or 'hash' in description:
                return "Use strong cryptographic algorithms and proper key management"
            elif 'secret' in description or 'password' in description:
                return "Remove hardcoded secrets and use secure configuration management"
            else:
                return "Follow security best practices and update to secure implementations"

        except Exception as e:
            self.logger.error(f"Error generating remediation suggestion: {e}")
            return "Review code for security issues and apply appropriate fixes"

    async def generate_remediation_plan(self, vulnerability: Any) -> RemediationPlan:
        """
        Generate comprehensive remediation plan for a vulnerability.

        Args:
            vulnerability: Vulnerability object or dictionary

        Returns:
            Complete remediation plan with actions and guidance
        """
        # Extract vulnerability information
        if hasattr(vulnerability, '__dict__'):
            vuln_data = vulnerability.__dict__
        else:
            vuln_data = vulnerability

        vuln_id = vuln_data.get('id', 'UNKNOWN')
        title = vuln_data.get('title', 'Security Issue')
        description = vuln_data.get('description', '').lower()
        severity = vuln_data.get('severity', 'medium')
        cwe_id = vuln_data.get('cwe_id', '')

        # Find matching remediation knowledge
        matched_knowledge = self._find_matching_knowledge(description, title, cwe_id)

        if matched_knowledge:
            return await self._build_remediation_plan(
                vuln_id, title, severity, matched_knowledge
            )
        else:
            # Generate generic plan
            return await self._generate_generic_plan(vuln_id, title, severity, description)

    def _find_matching_knowledge(
        self,
        description: str,
        title: str,
        cwe_id: str
    ) -> Optional[Dict[str, Any]]:
        """Find matching knowledge base entry for vulnerability."""
        description_lower = description.lower()
        title_lower = title.lower()

        for vuln_type, knowledge in self.knowledge_base.items():
            patterns = knowledge.get('patterns', [])

            for pattern in patterns:
                pattern_lower = pattern.lower()
                if (pattern_lower in description_lower or
                    pattern_lower in title_lower or
                    pattern == cwe_id or
                    re.search(pattern_lower, description_lower)):
                    return knowledge

        return None

    async def _build_remediation_plan(
        self,
        vuln_id: str,
        title: str,
        severity: str,
        knowledge: Dict[str, Any]
    ) -> RemediationPlan:
        """Build remediation plan from knowledge base."""
        remediation_data = knowledge.get('remediation', {})

        # Convert knowledge base data to RemediationAction objects
        primary_actions = []
        for action_data in remediation_data.get('primary', []):
            action = RemediationAction(
                id=f"{vuln_id}-primary-{len(primary_actions)}",
                title=action_data.get('title', 'Fix Security Issue'),
                description=action_data.get('description', ''),
                action_type=RemediationType(action_data.get('type', 'code_change')),
                priority=RemediationPriority(action_data.get('priority', 'medium')),
                effort_estimate=action_data.get('effort', 'Unknown'),
                risk_reduction=action_data.get('risk_reduction', 0.7),
                before_example=action_data.get('before'),
                after_example=action_data.get('after'),
                code_example=action_data.get('code_example'),
                tools_required=action_data.get('tools', []),
                verification_steps=action_data.get('verification', [])
            )
            primary_actions.append(action)

        # Alternative actions
        alternative_actions = []
        for action_data in remediation_data.get('alternative', []):
            action = RemediationAction(
                id=f"{vuln_id}-alt-{len(alternative_actions)}",
                title=action_data.get('title', 'Alternative Fix'),
                description=action_data.get('description', ''),
                action_type=RemediationType(action_data.get('type', 'code_change')),
                priority=RemediationPriority(action_data.get('priority', 'medium')),
                effort_estimate=action_data.get('effort', 'Unknown'),
                risk_reduction=action_data.get('risk_reduction', 0.5)
            )
            alternative_actions.append(action)

        # Preventive measures
        preventive_measures = []
        for action_data in remediation_data.get('preventive', []):
            action = RemediationAction(
                id=f"{vuln_id}-prev-{len(preventive_measures)}",
                title=action_data.get('title', 'Preventive Measure'),
                description=action_data.get('description', ''),
                action_type=RemediationType(action_data.get('type', 'monitoring')),
                priority=RemediationPriority(action_data.get('priority', 'low')),
                effort_estimate=action_data.get('effort', 'Unknown'),
                risk_reduction=action_data.get('risk_reduction', 0.3)
            )
            preventive_measures.append(action)

        # Calculate totals
        total_effort = self._estimate_total_effort(primary_actions + alternative_actions)
        total_risk_reduction = sum(action.risk_reduction for action in primary_actions) / len(primary_actions) if primary_actions else 0.0

        # Implementation order
        all_actions = primary_actions + alternative_actions + preventive_measures
        implementation_order = self._determine_implementation_order(all_actions)

        return RemediationPlan(
            vulnerability_id=vuln_id,
            vulnerability_title=title,
            severity=severity,
            primary_actions=primary_actions,
            alternative_actions=alternative_actions,
            preventive_measures=preventive_measures,
            total_effort_estimate=total_effort,
            risk_reduction_score=total_risk_reduction,
            implementation_order=implementation_order,
            success_criteria=self._generate_success_criteria(primary_actions)
        )

    async def _generate_generic_plan(
        self,
        vuln_id: str,
        title: str,
        severity: str,
        description: str
    ) -> RemediationPlan:
        """Generate generic remediation plan for unknown vulnerability types."""
        # Generic remediation actions based on common patterns
        primary_actions = []

        if 'input' in description or 'validation' in description:
            action = RemediationAction(
                id=f"{vuln_id}-generic-1",
                title="Implement Input Validation",
                description="Add comprehensive input validation and sanitization",
                action_type=RemediationType.CODE_CHANGE,
                priority=RemediationPriority.HIGH,
                effort_estimate="1-2 hours",
                risk_reduction=0.7,
                verification_steps=[
                    "Test with malicious inputs",
                    "Review validation logic",
                    "Run security tests"
                ]
            )
            primary_actions.append(action)

        if 'output' in description or 'encoding' in description:
            action = RemediationAction(
                id=f"{vuln_id}-generic-2",
                title="Implement Output Encoding",
                description="Properly encode output to prevent injection attacks",
                action_type=RemediationType.CODE_CHANGE,
                priority=RemediationPriority.HIGH,
                effort_estimate="30-60 minutes",
                risk_reduction=0.8
            )
            primary_actions.append(action)

        # Default action if no specific patterns matched
        if not primary_actions:
            action = RemediationAction(
                id=f"{vuln_id}-generic-default",
                title="Review and Fix Security Issue",
                description="Manually review the security issue and implement appropriate fixes following security best practices",
                action_type=RemediationType.CODE_CHANGE,
                priority=RemediationPriority.MEDIUM,
                effort_estimate="1-3 hours",
                risk_reduction=0.6,
                references=[
                    "https://owasp.org/www-project-top-ten/",
                    "https://cwe.mitre.org/",
                    "https://cheatsheetseries.owasp.org/"
                ]
            )
            primary_actions.append(action)

        return RemediationPlan(
            vulnerability_id=vuln_id,
            vulnerability_title=title,
            severity=severity,
            primary_actions=primary_actions,
            alternative_actions=[],
            preventive_measures=[],
            total_effort_estimate="1-3 hours",
            risk_reduction_score=0.6,
            implementation_order=[action.id for action in primary_actions]
        )

    def _estimate_total_effort(self, actions: List[RemediationAction]) -> str:
        """Estimate total effort for a list of actions."""
        # Simple effort estimation logic
        if not actions:
            return "Unknown"

        effort_mapping = {
            "15": 0.25, "30": 0.5, "60": 1.0,
            "1": 1.0, "2": 2.0, "3": 3.0, "4": 4.0,
            "minutes": 0.5, "hour": 1.0, "hours": 2.0, "day": 8.0, "days": 16.0
        }

        total_hours = 0
        for action in actions:
            effort_str = action.effort_estimate.lower()
            for key, hours in effort_mapping.items():
                if key in effort_str:
                    total_hours += hours
                    break
            else:
                total_hours += 2.0  # Default 2 hours for unknown

        if total_hours < 1:
            return f"{int(total_hours * 60)} minutes"
        elif total_hours < 8:
            return f"{total_hours:.1f} hours"
        else:
            return f"{total_hours / 8:.1f} days"

    def _determine_implementation_order(self, actions: List[RemediationAction]) -> List[str]:
        """Determine optimal implementation order for actions."""
        # Sort by priority (immediate first) and risk reduction
        priority_order = {
            RemediationPriority.IMMEDIATE: 0,
            RemediationPriority.HIGH: 1,
            RemediationPriority.MEDIUM: 2,
            RemediationPriority.LOW: 3
        }

        sorted_actions = sorted(
            actions,
            key=lambda a: (priority_order.get(a.priority, 3), -a.risk_reduction)
        )

        return [action.id for action in sorted_actions]

    def _generate_success_criteria(self, actions: List[RemediationAction]) -> List[str]:
        """Generate success criteria for remediation plan."""
        criteria = []

        # Generic success criteria
        criteria.extend([
            "Security vulnerability is resolved",
            "Application functionality remains intact",
            "Security tests pass",
            "Code review approves changes"
        ])

        # Add specific verification steps from actions
        for action in actions:
            if action.verification_steps:
                criteria.extend(action.verification_steps)

        # Remove duplicates while preserving order
        seen = set()
        unique_criteria = []
        for criterion in criteria:
            if criterion not in seen:
                seen.add(criterion)
                unique_criteria.append(criterion)

        return unique_criteria

    def export_plan(self, plan: RemediationPlan, format: str = "json") -> str:
        """Export remediation plan in specified format."""
        if format.lower() == "json":
            return json.dumps(asdict(plan), indent=2, default=str)
        elif format.lower() == "markdown":
            return self._export_markdown_plan(plan)
        elif format.lower() == "html":
            return self._export_html_plan(plan)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def _export_markdown_plan(self, plan: RemediationPlan) -> str:
        """Export remediation plan as Markdown."""
        md_lines = [
            f"# Remediation Plan: {plan.vulnerability_title}",
            "",
            f"**Vulnerability ID:** {plan.vulnerability_id}",
            f"**Severity:** {plan.severity.upper()}",
            f"**Estimated Effort:** {plan.total_effort_estimate}",
            f"**Risk Reduction:** {plan.risk_reduction_score:.0%}",
            "",
            "## Primary Actions",
            ""
        ]

        for action in plan.primary_actions:
            md_lines.extend([
                f"### {action.title}",
                f"**Priority:** {action.priority.value.title()}",
                f"**Effort:** {action.effort_estimate}",
                f"**Risk Reduction:** {action.risk_reduction:.0%}",
                "",
                action.description,
                ""
            ])

            if action.before_example and action.after_example:
                md_lines.extend([
                    "**Before:**",
                    f"```",
                    action.before_example,
                    "```",
                    "",
                    "**After:**",
                    f"```",
                    action.after_example,
                    "```",
                    ""
                ])

            if action.verification_steps:
                md_lines.extend([
                    "**Verification:**",
                    ""
                ])
                for step in action.verification_steps:
                    md_lines.append(f"- {step}")
                md_lines.append("")

        # Alternative actions
        if plan.alternative_actions:
            md_lines.extend([
                "## Alternative Actions",
                ""
            ])
            for action in plan.alternative_actions:
                md_lines.extend([
                    f"### {action.title}",
                    action.description,
                    ""
                ])

        # Preventive measures
        if plan.preventive_measures:
            md_lines.extend([
                "## Preventive Measures",
                ""
            ])
            for action in plan.preventive_measures:
                md_lines.extend([
                    f"### {action.title}",
                    action.description,
                    ""
                ])

        # Success criteria
        if plan.success_criteria:
            md_lines.extend([
                "## Success Criteria",
                ""
            ])
            for criterion in plan.success_criteria:
                md_lines.append(f"- {criterion}")

        return "\n".join(md_lines)

    def _export_html_plan(self, plan: RemediationPlan) -> str:
        """Export remediation plan as HTML."""
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Remediation Plan: {plan.vulnerability_title}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background: #f5f5f5; padding: 20px; border-radius: 5px; }}
                .action {{ border: 1px solid #ddd; margin: 10px 0; padding: 15px; border-radius: 5px; }}
                .priority-immediate {{ border-left: 5px solid #d32f2f; }}
                .priority-high {{ border-left: 5px solid #f57c00; }}
                .priority-medium {{ border-left: 5px solid #fbc02d; }}
                .priority-low {{ border-left: 5px solid #388e3c; }}
                .code {{ background: #f4f4f4; padding: 10px; border-radius: 3px; font-family: monospace; }}
                .before {{ background: #ffebee; }}
                .after {{ background: #e8f5e8; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Remediation Plan: {plan.vulnerability_title}</h1>
                <p><strong>Vulnerability ID:</strong> {plan.vulnerability_id}</p>
                <p><strong>Severity:</strong> {plan.severity.upper()}</p>
                <p><strong>Estimated Effort:</strong> {plan.total_effort_estimate}</p>
                <p><strong>Risk Reduction:</strong> {plan.risk_reduction_score:.0%}</p>
            </div>

            <h2>Primary Actions</h2>
        """

        for action in plan.primary_actions:
            priority_class = f"priority-{action.priority.value}"
            html += f"""
            <div class="action {priority_class}">
                <h3>{action.title}</h3>
                <p><strong>Priority:</strong> {action.priority.value.title()}</p>
                <p><strong>Effort:</strong> {action.effort_estimate}</p>
                <p><strong>Risk Reduction:</strong> {action.risk_reduction:.0%}</p>
                <p>{action.description}</p>
            """

            if action.before_example and action.after_example:
                html += f"""
                <div class="code before">
                    <strong>Before:</strong><br>
                    {action.before_example}
                </div>
                <div class="code after">
                    <strong>After:</strong><br>
                    {action.after_example}
                </div>
                """

            html += "</div>"

        html += """
        </body>
        </html>
        """

        return html


# CLI Interface
async def main():
    """Main CLI interface for remediation advisor."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Remediation Advisor")
    parser.add_argument("--vulnerability-file", required=True,
                       help="JSON file containing vulnerability data")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "markdown", "html"],
                       help="Output format for remediation plan")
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

    # Load vulnerability data
    try:
        with open(args.vulnerability_file, 'r') as f:
            vulnerability_data = json.load(f)
    except Exception as e:
        print(f"Error loading vulnerability file: {e}")
        exit(1)

    # Initialize advisor
    advisor = RemediationAdvisor()

    try:
        # Generate remediation plan
        plan = await advisor.generate_remediation_plan(vulnerability_data)

        # Export plan
        output = advisor.export_plan(plan, args.output_format)

        # Output results
        if args.output_file:
            with open(args.output_file, 'w') as f:
                f.write(output)
            print(f"Remediation plan saved to {args.output_file}")
        else:
            print(output)

        # Print summary
        print(f"\nRemediation Summary:")
        print(f"Primary actions: {len(plan.primary_actions)}")
        print(f"Total effort: {plan.total_effort_estimate}")
        print(f"Risk reduction: {plan.risk_reduction_score:.0%}")

    except Exception as e:
        logging.error(f"Error generating remediation plan: {e}")
        exit(1)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())