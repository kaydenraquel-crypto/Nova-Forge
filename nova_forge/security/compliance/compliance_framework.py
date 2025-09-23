"""
Compliance Automation Framework for Nova Forge

This module provides comprehensive compliance automation for regulatory
frameworks including SOX, GDPR, HIPAA, PCI DSS, and ISO 27001.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict, field
from enum import Enum
import yaml
import re


class ComplianceFramework(str, Enum):
    """Supported compliance frameworks."""
    SOX = "SOX"  # Sarbanes-Oxley Act
    GDPR = "GDPR"  # General Data Protection Regulation
    HIPAA = "HIPAA"  # Health Insurance Portability and Accountability Act
    PCI_DSS = "PCI_DSS"  # Payment Card Industry Data Security Standard
    ISO_27001 = "ISO_27001"  # Information Security Management
    NIST_CSF = "NIST_CSF"  # NIST Cybersecurity Framework
    SOC2 = "SOC2"  # Service Organization Control 2
    CCPA = "CCPA"  # California Consumer Privacy Act


class ComplianceStatus(str, Enum):
    """Compliance check status."""
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    PARTIALLY_COMPLIANT = "partially_compliant"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class ControlSeverity(str, Enum):
    """Control severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class ComplianceControl:
    """Represents a compliance control requirement."""
    id: str
    framework: ComplianceFramework
    title: str
    description: str
    requirements: List[str]
    evidence_requirements: List[str]
    severity: ControlSeverity
    category: str  # e.g., "access_control", "data_protection", "audit_logging"
    automated_checks: List[str] = field(default_factory=list)
    manual_verification: bool = False
    remediation_guidance: str = ""
    references: List[str] = field(default_factory=list)


@dataclass
class ComplianceEvidence:
    """Evidence for compliance control verification."""
    control_id: str
    evidence_type: str  # "automated", "manual", "document", "screenshot"
    description: str
    collected_date: datetime
    validity_period: timedelta  # How long this evidence is valid
    data: Dict[str, Any] = field(default_factory=dict)
    file_paths: List[str] = field(default_factory=list)
    verified_by: Optional[str] = None
    notes: str = ""


@dataclass
class ComplianceViolation:
    """Represents a compliance violation."""
    id: str
    control_id: str
    framework: ComplianceFramework
    title: str
    description: str
    severity: ControlSeverity
    detected_date: datetime
    status: str = "open"  # open, investigating, resolved, accepted
    remediation_plan: str = ""
    target_resolution_date: Optional[datetime] = None
    resolution_notes: str = ""
    evidence: List[ComplianceEvidence] = field(default_factory=list)


@dataclass
class ComplianceAssessment:
    """Comprehensive compliance assessment result."""
    framework: ComplianceFramework
    assessment_date: datetime
    overall_score: float  # 0-100 percentage
    status: ComplianceStatus

    # Control results
    total_controls: int
    compliant_controls: int
    non_compliant_controls: int
    partially_compliant_controls: int
    not_applicable_controls: int

    # Violations and evidence
    violations: List[ComplianceViolation]
    evidence_collected: List[ComplianceEvidence]

    # Summary by category
    category_scores: Dict[str, float]
    recommendations: List[str]

    # Metadata
    assessment_id: str
    project_id: str
    assessor: str = "Nova Forge Compliance Engine"


class ComplianceFrameworkManager:
    """
    Manages compliance frameworks and their controls.

    Provides automated compliance checking, evidence collection,
    and regulatory reporting capabilities.
    """

    def __init__(self):
        """Initialize compliance framework manager."""
        self.logger = logging.getLogger(__name__)

        # Load compliance frameworks
        self.frameworks = {
            ComplianceFramework.SOX: self._load_sox_framework(),
            ComplianceFramework.GDPR: self._load_gdpr_framework(),
            ComplianceFramework.HIPAA: self._load_hipaa_framework(),
            ComplianceFramework.PCI_DSS: self._load_pci_dss_framework(),
            ComplianceFramework.ISO_27001: self._load_iso_27001_framework(),
            ComplianceFramework.NIST_CSF: self._load_nist_csf_framework(),
            ComplianceFramework.SOC2: self._load_soc2_framework(),
            ComplianceFramework.CCPA: self._load_ccpa_framework(),
        }

    def _load_sox_framework(self) -> List[ComplianceControl]:
        """Load SOX (Sarbanes-Oxley) compliance controls."""
        return [
            ComplianceControl(
                id="SOX-302",
                framework=ComplianceFramework.SOX,
                title="Management Assessment of Internal Controls",
                description="Management must assess and report on internal controls over financial reporting",
                requirements=[
                    "Document internal control procedures",
                    "Implement controls over financial data access",
                    "Maintain audit trails for financial transactions",
                    "Regular testing of control effectiveness"
                ],
                evidence_requirements=[
                    "Control documentation",
                    "Access control logs",
                    "Audit trail reports",
                    "Control testing results"
                ],
                severity=ControlSeverity.CRITICAL,
                category="financial_controls",
                automated_checks=[
                    "check_financial_data_access_controls",
                    "verify_audit_logging_enabled",
                    "validate_segregation_of_duties"
                ],
                remediation_guidance="Implement proper access controls and audit logging for all financial systems",
                references=["SOX Section 302", "PCAOB AS 2201"]
            ),

            ComplianceControl(
                id="SOX-404",
                framework=ComplianceFramework.SOX,
                title="Management Assessment of Internal Controls Over Financial Reporting",
                description="Annual assessment of internal control effectiveness",
                requirements=[
                    "Annual internal control assessment",
                    "Documentation of control deficiencies",
                    "Management certification of controls",
                    "External auditor validation"
                ],
                evidence_requirements=[
                    "Annual assessment report",
                    "Deficiency documentation",
                    "Management certification",
                    "Auditor opinion"
                ],
                severity=ControlSeverity.CRITICAL,
                category="financial_controls",
                automated_checks=[
                    "check_annual_assessment_completion",
                    "verify_control_documentation",
                    "validate_management_certification"
                ],
                manual_verification=True,
                remediation_guidance="Establish annual internal control assessment process"
            ),

            ComplianceControl(
                id="SOX-ITGC-001",
                framework=ComplianceFramework.SOX,
                title="IT General Controls - Access Management",
                description="Controls over IT system access for financial applications",
                requirements=[
                    "User access provisioning controls",
                    "Privileged access management",
                    "Regular access reviews",
                    "Segregation of duties in IT"
                ],
                evidence_requirements=[
                    "User access reports",
                    "Privileged account inventory",
                    "Access review documentation",
                    "SOD conflict analysis"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_user_access_controls",
                    "verify_privileged_access_management",
                    "validate_access_reviews",
                    "check_segregation_of_duties"
                ]
            ),

            ComplianceControl(
                id="SOX-ITGC-002",
                framework=ComplianceFramework.SOX,
                title="IT General Controls - Change Management",
                description="Controls over changes to financial systems",
                requirements=[
                    "Formal change management process",
                    "Change approval workflows",
                    "Testing requirements for changes",
                    "Rollback procedures"
                ],
                evidence_requirements=[
                    "Change management procedures",
                    "Change approval records",
                    "Testing documentation",
                    "Rollback procedures"
                ],
                severity=ControlSeverity.HIGH,
                category="change_management",
                automated_checks=[
                    "verify_change_management_process",
                    "check_change_approvals",
                    "validate_testing_requirements"
                ]
            )
        ]

    def _load_gdpr_framework(self) -> List[ComplianceControl]:
        """Load GDPR compliance controls."""
        return [
            ComplianceControl(
                id="GDPR-ART-32",
                framework=ComplianceFramework.GDPR,
                title="Security of Processing",
                description="Implement appropriate technical and organizational measures",
                requirements=[
                    "Encryption of personal data",
                    "Data integrity and confidentiality",
                    "System availability and resilience",
                    "Incident response procedures"
                ],
                evidence_requirements=[
                    "Encryption implementation",
                    "Security configuration",
                    "Backup and recovery procedures",
                    "Incident response plan"
                ],
                severity=ControlSeverity.CRITICAL,
                category="data_protection",
                automated_checks=[
                    "check_data_encryption",
                    "verify_security_configurations",
                    "validate_backup_procedures",
                    "check_incident_response_plan"
                ]
            ),

            ComplianceControl(
                id="GDPR-ART-25",
                framework=ComplianceFramework.GDPR,
                title="Data Protection by Design and by Default",
                description="Implement data protection measures from system design",
                requirements=[
                    "Privacy impact assessments",
                    "Data minimization principles",
                    "Purpose limitation",
                    "Default privacy settings"
                ],
                evidence_requirements=[
                    "Privacy impact assessments",
                    "Data mapping documentation",
                    "Privacy by design documentation",
                    "Default configuration settings"
                ],
                severity=ControlSeverity.HIGH,
                category="privacy_by_design",
                automated_checks=[
                    "check_privacy_impact_assessments",
                    "verify_data_minimization",
                    "validate_purpose_limitation"
                ],
                manual_verification=True
            ),

            ComplianceControl(
                id="GDPR-ART-33",
                framework=ComplianceFramework.GDPR,
                title="Notification of Personal Data Breach to Supervisory Authority",
                description="Report breaches within 72 hours",
                requirements=[
                    "Breach detection procedures",
                    "Breach notification process",
                    "72-hour reporting timeline",
                    "Breach documentation"
                ],
                evidence_requirements=[
                    "Breach detection logs",
                    "Notification procedures",
                    "Breach reports",
                    "Timeline documentation"
                ],
                severity=ControlSeverity.CRITICAL,
                category="incident_response",
                automated_checks=[
                    "check_breach_detection_capability",
                    "verify_notification_procedures",
                    "validate_timeline_compliance"
                ]
            ),

            ComplianceControl(
                id="GDPR-ART-30",
                framework=ComplianceFramework.GDPR,
                title="Records of Processing Activities",
                description="Maintain records of data processing activities",
                requirements=[
                    "Data processing inventory",
                    "Legal basis documentation",
                    "Data subject categories",
                    "Data retention schedules"
                ],
                evidence_requirements=[
                    "Processing activity records",
                    "Legal basis documentation",
                    "Data mapping",
                    "Retention policies"
                ],
                severity=ControlSeverity.MEDIUM,
                category="data_governance",
                automated_checks=[
                    "check_processing_records",
                    "verify_legal_basis_documentation",
                    "validate_retention_policies"
                ],
                manual_verification=True
            )
        ]

    def _load_hipaa_framework(self) -> List[ComplianceControl]:
        """Load HIPAA compliance controls."""
        return [
            ComplianceControl(
                id="HIPAA-164.312-A1",
                framework=ComplianceFramework.HIPAA,
                title="Access Control - Unique User Identification",
                description="Assign unique name/number for identifying and tracking user identity",
                requirements=[
                    "Unique user identifiers",
                    "User identification procedures",
                    "User identity verification",
                    "Access logging and monitoring"
                ],
                evidence_requirements=[
                    "User account inventory",
                    "Identity verification procedures",
                    "Access logs",
                    "User access reviews"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_unique_user_identifiers",
                    "verify_user_identification",
                    "validate_access_logging"
                ]
            ),

            ComplianceControl(
                id="HIPAA-164.312-A2",
                framework=ComplianceFramework.HIPAA,
                title="Access Control - Emergency Access Procedure",
                description="Establish procedures for obtaining necessary ePHI during an emergency",
                requirements=[
                    "Emergency access procedures",
                    "Break-glass access controls",
                    "Emergency access logging",
                    "Post-emergency review procedures"
                ],
                evidence_requirements=[
                    "Emergency access procedures",
                    "Break-glass implementation",
                    "Emergency access logs",
                    "Review documentation"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_emergency_procedures",
                    "verify_break_glass_controls",
                    "validate_emergency_logging"
                ]
            ),

            ComplianceControl(
                id="HIPAA-164.312-E1",
                framework=ComplianceFramework.HIPAA,
                title="Transmission Security - Integrity",
                description="Implement security measures to ensure ePHI is not improperly altered or destroyed",
                requirements=[
                    "Data integrity controls",
                    "Transmission encryption",
                    "Data validation procedures",
                    "Error detection and correction"
                ],
                evidence_requirements=[
                    "Integrity control documentation",
                    "Encryption implementation",
                    "Validation procedures",
                    "Error handling logs"
                ],
                severity=ControlSeverity.CRITICAL,
                category="data_protection",
                automated_checks=[
                    "check_data_integrity_controls",
                    "verify_transmission_encryption",
                    "validate_error_detection"
                ]
            ),

            ComplianceControl(
                id="HIPAA-164.308-A1",
                framework=ComplianceFramework.HIPAA,
                title="Security Officer - Assigned Security Responsibilities",
                description="Assign security responsibilities to an individual",
                requirements=[
                    "Designated security officer",
                    "Security responsibilities documentation",
                    "Security oversight procedures",
                    "Regular security reviews"
                ],
                evidence_requirements=[
                    "Security officer designation",
                    "Responsibility documentation",
                    "Oversight procedures",
                    "Review records"
                ],
                severity=ControlSeverity.MEDIUM,
                category="governance",
                manual_verification=True,
                automated_checks=[
                    "check_security_officer_designation",
                    "verify_responsibility_documentation"
                ]
            )
        ]

    def _load_pci_dss_framework(self) -> List[ComplianceControl]:
        """Load PCI DSS compliance controls."""
        return [
            ComplianceControl(
                id="PCI-DSS-3.4",
                framework=ComplianceFramework.PCI_DSS,
                title="Render PAN Unreadable",
                description="Render Primary Account Number (PAN) unreadable anywhere it is stored",
                requirements=[
                    "Strong cryptography for PAN protection",
                    "Encryption key management",
                    "PAN masking in displays",
                    "Secure deletion of PAN"
                ],
                evidence_requirements=[
                    "Encryption implementation",
                    "Key management procedures",
                    "Masking documentation",
                    "Deletion procedures"
                ],
                severity=ControlSeverity.CRITICAL,
                category="data_protection",
                automated_checks=[
                    "check_pan_encryption",
                    "verify_key_management",
                    "validate_pan_masking",
                    "check_secure_deletion"
                ]
            ),

            ComplianceControl(
                id="PCI-DSS-8.1",
                framework=ComplianceFramework.PCI_DSS,
                title="User Identification",
                description="Define and implement policies for proper user identification management",
                requirements=[
                    "Unique user IDs for each person",
                    "User ID assignment procedures",
                    "Generic/shared account controls",
                    "User access provisioning"
                ],
                evidence_requirements=[
                    "User ID policies",
                    "User account inventory",
                    "Shared account documentation",
                    "Provisioning procedures"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_unique_user_ids",
                    "verify_user_policies",
                    "validate_shared_account_controls"
                ]
            ),

            ComplianceControl(
                id="PCI-DSS-10.1",
                framework=ComplianceFramework.PCI_DSS,
                title="Audit Trail Implementation",
                description="Implement audit trails to link all access to system components",
                requirements=[
                    "Audit trail for all access",
                    "User identification in logs",
                    "Type of action logging",
                    "Date and time logging",
                    "Success/failure indication"
                ],
                evidence_requirements=[
                    "Audit log configuration",
                    "Log samples",
                    "Log review procedures",
                    "Log retention policies"
                ],
                severity=ControlSeverity.HIGH,
                category="audit_logging",
                automated_checks=[
                    "check_audit_trail_coverage",
                    "verify_log_completeness",
                    "validate_log_retention"
                ]
            ),

            ComplianceControl(
                id="PCI-DSS-6.5.1",
                framework=ComplianceFramework.PCI_DSS,
                title="Injection Flaws Prevention",
                description="Address common vulnerabilities in public-facing web applications",
                requirements=[
                    "Input validation procedures",
                    "SQL injection prevention",
                    "Command injection prevention",
                    "LDAP injection prevention"
                ],
                evidence_requirements=[
                    "Input validation implementation",
                    "Code review results",
                    "Vulnerability scan reports",
                    "Penetration test results"
                ],
                severity=ControlSeverity.HIGH,
                category="application_security",
                automated_checks=[
                    "check_input_validation",
                    "scan_injection_vulnerabilities",
                    "verify_secure_coding_practices"
                ]
            )
        ]

    def _load_iso_27001_framework(self) -> List[ComplianceControl]:
        """Load ISO 27001 compliance controls."""
        return [
            ComplianceControl(
                id="ISO-A.9.1.2",
                framework=ComplianceFramework.ISO_27001,
                title="Access to Networks and Network Services",
                description="Users shall only be provided with access to networks and network services",
                requirements=[
                    "Network access policy",
                    "User access authorization",
                    "Network access controls",
                    "Access monitoring and review"
                ],
                evidence_requirements=[
                    "Network access policy",
                    "Authorization procedures",
                    "Access control implementation",
                    "Monitoring logs"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_network_access_policy",
                    "verify_access_authorization",
                    "validate_access_controls"
                ]
            ),

            ComplianceControl(
                id="ISO-A.12.6.1",
                framework=ComplianceFramework.ISO_27001,
                title="Management of Technical Vulnerabilities",
                description="Information about technical vulnerabilities shall be obtained in a timely fashion",
                requirements=[
                    "Vulnerability identification process",
                    "Vulnerability assessment procedures",
                    "Patch management process",
                    "Vulnerability tracking system"
                ],
                evidence_requirements=[
                    "Vulnerability scanning results",
                    "Assessment procedures",
                    "Patch management records",
                    "Tracking system documentation"
                ],
                severity=ControlSeverity.HIGH,
                category="vulnerability_management",
                automated_checks=[
                    "check_vulnerability_scanning",
                    "verify_patch_management",
                    "validate_vulnerability_tracking"
                ]
            )
        ]

    def _load_nist_csf_framework(self) -> List[ComplianceControl]:
        """Load NIST Cybersecurity Framework controls."""
        return [
            ComplianceControl(
                id="NIST-ID.AM-1",
                framework=ComplianceFramework.NIST_CSF,
                title="Physical devices and systems within the organization are inventoried",
                description="Maintain inventory of physical devices and systems",
                requirements=[
                    "Asset inventory management",
                    "Device identification and classification",
                    "Inventory accuracy maintenance",
                    "Regular inventory updates"
                ],
                evidence_requirements=[
                    "Asset inventory database",
                    "Inventory procedures",
                    "Update records",
                    "Accuracy verification"
                ],
                severity=ControlSeverity.MEDIUM,
                category="asset_management",
                automated_checks=[
                    "check_asset_inventory",
                    "verify_inventory_accuracy",
                    "validate_update_procedures"
                ]
            ),

            ComplianceControl(
                id="NIST-PR.AC-1",
                framework=ComplianceFramework.NIST_CSF,
                title="Identities and credentials are issued, managed, verified, revoked, and audited",
                description="Identity and credential lifecycle management",
                requirements=[
                    "Identity lifecycle management",
                    "Credential issuance procedures",
                    "Regular credential verification",
                    "Credential revocation process"
                ],
                evidence_requirements=[
                    "Identity management procedures",
                    "Credential issuance records",
                    "Verification logs",
                    "Revocation documentation"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_identity_lifecycle",
                    "verify_credential_management",
                    "validate_revocation_process"
                ]
            )
        ]

    def _load_soc2_framework(self) -> List[ComplianceControl]:
        """Load SOC 2 compliance controls."""
        return [
            ComplianceControl(
                id="SOC2-CC6.1",
                framework=ComplianceFramework.SOC2,
                title="Logical and Physical Access Controls",
                description="Implement logical and physical access controls",
                requirements=[
                    "Access control policies",
                    "Physical security measures",
                    "Logical access restrictions",
                    "Access monitoring procedures"
                ],
                evidence_requirements=[
                    "Access control documentation",
                    "Physical security assessment",
                    "Access control testing",
                    "Monitoring reports"
                ],
                severity=ControlSeverity.HIGH,
                category="access_control",
                automated_checks=[
                    "check_access_policies",
                    "verify_physical_security",
                    "validate_logical_access"
                ]
            )
        ]

    def _load_ccpa_framework(self) -> List[ComplianceControl]:
        """Load CCPA compliance controls."""
        return [
            ComplianceControl(
                id="CCPA-1798.100",
                framework=ComplianceFramework.CCPA,
                title="Consumer Right to Know",
                description="Right to know about personal information collection",
                requirements=[
                    "Privacy notice requirements",
                    "Information disclosure procedures",
                    "Consumer request handling",
                    "Data category documentation"
                ],
                evidence_requirements=[
                    "Privacy notices",
                    "Disclosure procedures",
                    "Request handling logs",
                    "Data categorization"
                ],
                severity=ControlSeverity.HIGH,
                category="privacy_rights",
                automated_checks=[
                    "check_privacy_notices",
                    "verify_disclosure_procedures",
                    "validate_request_handling"
                ],
                manual_verification=True
            )
        ]

    async def assess_compliance(
        self,
        framework: ComplianceFramework,
        project_id: str,
        evidence_sources: Optional[Dict[str, Any]] = None
    ) -> ComplianceAssessment:
        """
        Perform comprehensive compliance assessment.

        Args:
            framework: Compliance framework to assess
            project_id: Project identifier
            evidence_sources: Sources for automated evidence collection

        Returns:
            ComplianceAssessment with results
        """
        self.logger.info(f"Starting compliance assessment: {framework.value}")

        if framework not in self.frameworks:
            raise ValueError(f"Unsupported framework: {framework}")

        controls = self.frameworks[framework]
        assessment_id = f"assessment_{framework.value}_{int(datetime.now().timestamp())}"

        # Initialize assessment
        assessment = ComplianceAssessment(
            framework=framework,
            assessment_date=datetime.now(timezone.utc),
            overall_score=0.0,
            status=ComplianceStatus.UNKNOWN,
            total_controls=len(controls),
            compliant_controls=0,
            non_compliant_controls=0,
            partially_compliant_controls=0,
            not_applicable_controls=0,
            violations=[],
            evidence_collected=[],
            category_scores={},
            recommendations=[],
            assessment_id=assessment_id,
            project_id=project_id
        )

        # Assess each control
        for control in controls:
            try:
                control_result = await self._assess_control(
                    control, evidence_sources or {}
                )

                # Update assessment based on control result
                if control_result["status"] == ComplianceStatus.COMPLIANT:
                    assessment.compliant_controls += 1
                elif control_result["status"] == ComplianceStatus.NON_COMPLIANT:
                    assessment.non_compliant_controls += 1
                    # Add violation
                    violation = ComplianceViolation(
                        id=f"violation_{control.id}_{int(datetime.now().timestamp())}",
                        control_id=control.id,
                        framework=framework,
                        title=f"Non-compliance with {control.title}",
                        description=control_result.get("details", ""),
                        severity=control.severity,
                        detected_date=datetime.now(timezone.utc),
                        remediation_plan=control.remediation_guidance
                    )
                    assessment.violations.append(violation)
                elif control_result["status"] == ComplianceStatus.PARTIALLY_COMPLIANT:
                    assessment.partially_compliant_controls += 1
                else:
                    assessment.not_applicable_controls += 1

                # Collect evidence
                if "evidence" in control_result:
                    assessment.evidence_collected.extend(control_result["evidence"])

            except Exception as e:
                self.logger.error(f"Failed to assess control {control.id}: {e}")
                assessment.not_applicable_controls += 1

        # Calculate scores
        assessment = self._calculate_assessment_scores(assessment, controls)

        # Generate recommendations
        assessment.recommendations = self._generate_recommendations(assessment, controls)

        self.logger.info(f"Compliance assessment completed: {assessment.overall_score:.1f}%")
        return assessment

    async def _assess_control(
        self,
        control: ComplianceControl,
        evidence_sources: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Assess individual compliance control."""
        result = {
            "control_id": control.id,
            "status": ComplianceStatus.UNKNOWN,
            "evidence": [],
            "details": ""
        }

        try:
            # Run automated checks
            automated_results = []
            for check in control.automated_checks:
                check_result = await self._run_automated_check(check, evidence_sources)
                automated_results.append(check_result)

            # Determine overall status
            if automated_results:
                passing_checks = sum(1 for r in automated_results if r.get("passed", False))
                total_checks = len(automated_results)

                if passing_checks == total_checks:
                    result["status"] = ComplianceStatus.COMPLIANT
                elif passing_checks == 0:
                    result["status"] = ComplianceStatus.NON_COMPLIANT
                else:
                    result["status"] = ComplianceStatus.PARTIALLY_COMPLIANT

                result["details"] = f"{passing_checks}/{total_checks} automated checks passed"

                # Collect evidence from checks
                for check_result in automated_results:
                    if "evidence" in check_result:
                        evidence = ComplianceEvidence(
                            control_id=control.id,
                            evidence_type="automated",
                            description=check_result.get("description", "Automated check result"),
                            collected_date=datetime.now(timezone.utc),
                            validity_period=timedelta(days=30),
                            data=check_result
                        )
                        result["evidence"].append(evidence)

            # Handle manual verification requirement
            if control.manual_verification and result["status"] != ComplianceStatus.NON_COMPLIANT:
                result["status"] = ComplianceStatus.PARTIALLY_COMPLIANT
                result["details"] += " (Manual verification required)"

        except Exception as e:
            self.logger.error(f"Control assessment failed for {control.id}: {e}")
            result["status"] = ComplianceStatus.UNKNOWN
            result["details"] = f"Assessment error: {e}"

        return result

    async def _run_automated_check(
        self,
        check_name: str,
        evidence_sources: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Run automated compliance check."""
        # Map check names to implementation
        check_implementations = {
            "check_financial_data_access_controls": self._check_financial_data_access_controls,
            "verify_audit_logging_enabled": self._verify_audit_logging_enabled,
            "validate_segregation_of_duties": self._validate_segregation_of_duties,
            "check_data_encryption": self._check_data_encryption,
            "verify_security_configurations": self._verify_security_configurations,
            "check_unique_user_identifiers": self._check_unique_user_identifiers,
            "verify_user_identification": self._verify_user_identification,
            "check_pan_encryption": self._check_pan_encryption,
            "verify_key_management": self._verify_key_management,
            "check_audit_trail_coverage": self._check_audit_trail_coverage,
            "check_input_validation": self._check_input_validation,
            "scan_injection_vulnerabilities": self._scan_injection_vulnerabilities,
            "check_network_access_policy": self._check_network_access_policy,
            "check_vulnerability_scanning": self._check_vulnerability_scanning,
            "verify_patch_management": self._verify_patch_management,
            "check_asset_inventory": self._check_asset_inventory,
            "check_identity_lifecycle": self._check_identity_lifecycle,
            "check_access_policies": self._check_access_policies,
            "check_privacy_notices": self._check_privacy_notices
        }

        if check_name in check_implementations:
            try:
                return await check_implementations[check_name](evidence_sources)
            except Exception as e:
                return {
                    "check_name": check_name,
                    "passed": False,
                    "error": str(e),
                    "description": f"Check {check_name} failed with error"
                }
        else:
            return {
                "check_name": check_name,
                "passed": False,
                "error": "Check not implemented",
                "description": f"Automated check {check_name} not yet implemented"
            }

    # Automated check implementations
    async def _check_financial_data_access_controls(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check financial data access controls."""
        # This would integrate with actual access control systems
        return {
            "check_name": "check_financial_data_access_controls",
            "passed": False,  # Default to fail-safe
            "description": "Financial data access control check",
            "details": "Requires integration with access control system"
        }

    async def _verify_audit_logging_enabled(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Verify audit logging is enabled."""
        # Check if audit logging is configured
        audit_config = evidence_sources.get("audit_configuration", {})

        enabled = audit_config.get("enabled", False)
        comprehensive = audit_config.get("comprehensive_logging", False)
        retention = audit_config.get("retention_days", 0)

        passed = enabled and comprehensive and retention >= 90

        return {
            "check_name": "verify_audit_logging_enabled",
            "passed": passed,
            "description": "Audit logging configuration check",
            "details": {
                "enabled": enabled,
                "comprehensive": comprehensive,
                "retention_days": retention
            }
        }

    async def _validate_segregation_of_duties(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Validate segregation of duties implementation."""
        return {
            "check_name": "validate_segregation_of_duties",
            "passed": False,
            "description": "Segregation of duties validation",
            "details": "Requires role-based access control analysis"
        }

    async def _check_data_encryption(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check data encryption implementation."""
        encryption_config = evidence_sources.get("encryption_configuration", {})

        at_rest = encryption_config.get("data_at_rest_encrypted", False)
        in_transit = encryption_config.get("data_in_transit_encrypted", False)
        strong_algorithms = encryption_config.get("strong_algorithms", False)

        passed = at_rest and in_transit and strong_algorithms

        return {
            "check_name": "check_data_encryption",
            "passed": passed,
            "description": "Data encryption implementation check",
            "details": {
                "at_rest": at_rest,
                "in_transit": in_transit,
                "strong_algorithms": strong_algorithms
            }
        }

    async def _verify_security_configurations(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Verify security configurations."""
        return {
            "check_name": "verify_security_configurations",
            "passed": False,
            "description": "Security configuration verification",
            "details": "Requires security configuration scanning"
        }

    async def _check_unique_user_identifiers(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check for unique user identifiers."""
        user_config = evidence_sources.get("user_management", {})

        unique_ids = user_config.get("unique_identifiers", False)
        no_shared_accounts = user_config.get("no_shared_accounts", False)

        passed = unique_ids and no_shared_accounts

        return {
            "check_name": "check_unique_user_identifiers",
            "passed": passed,
            "description": "Unique user identifier check",
            "details": {
                "unique_identifiers": unique_ids,
                "no_shared_accounts": no_shared_accounts
            }
        }

    async def _verify_user_identification(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Verify user identification procedures."""
        return {
            "check_name": "verify_user_identification",
            "passed": False,
            "description": "User identification procedure verification",
            "details": "Requires identity verification system integration"
        }

    async def _check_pan_encryption(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check PAN encryption implementation."""
        return {
            "check_name": "check_pan_encryption",
            "passed": False,
            "description": "PAN encryption check",
            "details": "Requires payment processing system integration"
        }

    async def _verify_key_management(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Verify key management procedures."""
        return {
            "check_name": "verify_key_management",
            "passed": False,
            "description": "Key management verification",
            "details": "Requires key management system integration"
        }

    async def _check_audit_trail_coverage(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check audit trail coverage."""
        audit_config = evidence_sources.get("audit_trail", {})

        all_access_logged = audit_config.get("all_access_logged", False)
        user_identification = audit_config.get("user_identification_logged", False)
        action_types = audit_config.get("action_types_logged", False)
        timestamps = audit_config.get("timestamps_logged", False)

        passed = all([all_access_logged, user_identification, action_types, timestamps])

        return {
            "check_name": "check_audit_trail_coverage",
            "passed": passed,
            "description": "Audit trail coverage check",
            "details": {
                "all_access_logged": all_access_logged,
                "user_identification": user_identification,
                "action_types": action_types,
                "timestamps": timestamps
            }
        }

    async def _check_input_validation(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check input validation implementation."""
        security_scan = evidence_sources.get("security_scan_results", {})

        # Check for input validation vulnerabilities
        vulnerabilities = security_scan.get("vulnerabilities", [])
        injection_vulns = [v for v in vulnerabilities if "injection" in v.get("type", "").lower()]

        passed = len(injection_vulns) == 0

        return {
            "check_name": "check_input_validation",
            "passed": passed,
            "description": "Input validation check",
            "details": {
                "injection_vulnerabilities_found": len(injection_vulns),
                "vulnerabilities": injection_vulns[:5]  # Show first 5
            }
        }

    async def _scan_injection_vulnerabilities(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Scan for injection vulnerabilities."""
        return await self._check_input_validation(evidence_sources)

    async def _check_network_access_policy(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check network access policy implementation."""
        return {
            "check_name": "check_network_access_policy",
            "passed": False,
            "description": "Network access policy check",
            "details": "Requires network configuration analysis"
        }

    async def _check_vulnerability_scanning(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check vulnerability scanning implementation."""
        vulnerability_config = evidence_sources.get("vulnerability_scanning", {})

        regular_scans = vulnerability_config.get("regular_scans_enabled", False)
        automated_scans = vulnerability_config.get("automated_scanning", False)
        scan_frequency = vulnerability_config.get("scan_frequency_days", 0)

        passed = regular_scans and automated_scans and scan_frequency <= 30

        return {
            "check_name": "check_vulnerability_scanning",
            "passed": passed,
            "description": "Vulnerability scanning implementation check",
            "details": {
                "regular_scans": regular_scans,
                "automated_scans": automated_scans,
                "scan_frequency_days": scan_frequency
            }
        }

    async def _verify_patch_management(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Verify patch management process."""
        return {
            "check_name": "verify_patch_management",
            "passed": False,
            "description": "Patch management verification",
            "details": "Requires patch management system integration"
        }

    async def _check_asset_inventory(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check asset inventory implementation."""
        return {
            "check_name": "check_asset_inventory",
            "passed": False,
            "description": "Asset inventory check",
            "details": "Requires asset management system integration"
        }

    async def _check_identity_lifecycle(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check identity lifecycle management."""
        return {
            "check_name": "check_identity_lifecycle",
            "passed": False,
            "description": "Identity lifecycle management check",
            "details": "Requires identity management system integration"
        }

    async def _check_access_policies(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check access control policies."""
        return {
            "check_name": "check_access_policies",
            "passed": False,
            "description": "Access control policies check",
            "details": "Requires access control policy analysis"
        }

    async def _check_privacy_notices(self, evidence_sources: Dict[str, Any]) -> Dict[str, Any]:
        """Check privacy notice implementation."""
        return {
            "check_name": "check_privacy_notices",
            "passed": False,
            "description": "Privacy notice check",
            "details": "Requires privacy notice validation"
        }

    def _calculate_assessment_scores(
        self,
        assessment: ComplianceAssessment,
        controls: List[ComplianceControl]
    ) -> ComplianceAssessment:
        """Calculate assessment scores."""
        # Overall score
        if assessment.total_controls > 0:
            assessment.overall_score = (
                (assessment.compliant_controls + 0.5 * assessment.partially_compliant_controls) /
                assessment.total_controls * 100
            )
        else:
            assessment.overall_score = 0.0

        # Determine overall status
        if assessment.overall_score >= 95:
            assessment.status = ComplianceStatus.COMPLIANT
        elif assessment.overall_score >= 80:
            assessment.status = ComplianceStatus.PARTIALLY_COMPLIANT
        else:
            assessment.status = ComplianceStatus.NON_COMPLIANT

        # Category scores
        categories = {}
        for control in controls:
            if control.category not in categories:
                categories[control.category] = {"total": 0, "compliant": 0, "partial": 0}
            categories[control.category]["total"] += 1

        # Calculate category scores based on violations
        for violation in assessment.violations:
            control = next((c for c in controls if c.id == violation.control_id), None)
            if control and control.category in categories:
                # This violation reduces the category score
                pass  # Score calculation handled below

        for category, data in categories.items():
            if data["total"] > 0:
                category_score = (data["compliant"] + 0.5 * data["partial"]) / data["total"] * 100
                assessment.category_scores[category] = round(category_score, 2)

        return assessment

    def _generate_recommendations(
        self,
        assessment: ComplianceAssessment,
        controls: List[ComplianceControl]
    ) -> List[str]:
        """Generate compliance improvement recommendations."""
        recommendations = []

        # High-priority violations
        critical_violations = [v for v in assessment.violations if v.severity == ControlSeverity.CRITICAL]
        if critical_violations:
            recommendations.append(f"Address {len(critical_violations)} critical compliance violations immediately")

        # Category-based recommendations
        for category, score in assessment.category_scores.items():
            if score < 80:
                recommendations.append(f"Improve {category.replace('_', ' ')} controls (current score: {score:.1f}%)")

        # Framework-specific recommendations
        if assessment.framework == ComplianceFramework.SOX:
            recommendations.append("Implement segregation of duties controls for financial processes")
            recommendations.append("Enhance audit trail capabilities for financial transactions")
        elif assessment.framework == ComplianceFramework.GDPR:
            recommendations.append("Complete privacy impact assessments for all data processing")
            recommendations.append("Implement data protection by design principles")
        elif assessment.framework == ComplianceFramework.HIPAA:
            recommendations.append("Enhance access controls for protected health information")
            recommendations.append("Implement encryption for all PHI transmission")

        return recommendations[:10]  # Limit to top 10 recommendations

    def get_framework_info(self, framework: ComplianceFramework) -> Dict[str, Any]:
        """Get information about a compliance framework."""
        if framework not in self.frameworks:
            return {}

        controls = self.frameworks[framework]

        categories = {}
        for control in controls:
            if control.category not in categories:
                categories[control.category] = []
            categories[control.category].append(control.id)

        return {
            "framework": framework.value,
            "total_controls": len(controls),
            "categories": categories,
            "severity_distribution": {
                severity.value: len([c for c in controls if c.severity == severity])
                for severity in ControlSeverity
            },
            "automated_checks": sum(len(c.automated_checks) for c in controls),
            "manual_verification_required": len([c for c in controls if c.manual_verification])
        }

    def list_supported_frameworks(self) -> List[str]:
        """List all supported compliance frameworks."""
        return [framework.value for framework in self.frameworks.keys()]


# Example usage and testing
async def main():
    """Example usage of compliance framework."""
    manager = ComplianceFrameworkManager()

    # List supported frameworks
    frameworks = manager.list_supported_frameworks()
    print("Supported frameworks:", frameworks)

    # Get framework information
    sox_info = manager.get_framework_info(ComplianceFramework.SOX)
    print(f"SOX framework info: {json.dumps(sox_info, indent=2)}")

    # Perform compliance assessment
    evidence_sources = {
        "audit_configuration": {
            "enabled": True,
            "comprehensive_logging": True,
            "retention_days": 365
        },
        "encryption_configuration": {
            "data_at_rest_encrypted": True,
            "data_in_transit_encrypted": True,
            "strong_algorithms": True
        },
        "user_management": {
            "unique_identifiers": True,
            "no_shared_accounts": True
        },
        "audit_trail": {
            "all_access_logged": True,
            "user_identification_logged": True,
            "action_types_logged": True,
            "timestamps_logged": True
        },
        "vulnerability_scanning": {
            "regular_scans_enabled": True,
            "automated_scanning": True,
            "scan_frequency_days": 7
        }
    }

    assessment = await manager.assess_compliance(
        ComplianceFramework.SOX,
        "nova-forge-project",
        evidence_sources
    )

    print(f"Assessment completed: {assessment.overall_score:.1f}% compliance")
    print(f"Status: {assessment.status.value}")
    print(f"Violations: {len(assessment.violations)}")
    print("Recommendations:")
    for i, rec in enumerate(assessment.recommendations, 1):
        print(f"  {i}. {rec}")


if __name__ == "__main__":
    asyncio.run(main())