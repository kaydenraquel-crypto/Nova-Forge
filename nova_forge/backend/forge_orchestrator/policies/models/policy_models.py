"""Database models for policy management."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Dict, List, Optional
from enum import Enum

from sqlalchemy import Column, JSON, Text
from sqlmodel import Field, SQLModel


class PolicyStatus(str, Enum):
    """Policy status enumeration."""
    ACTIVE = "active"
    DRAFT = "draft"
    DISABLED = "disabled"
    ARCHIVED = "archived"


class PolicyType(str, Enum):
    """Policy type enumeration."""
    AUTHORIZATION = "authorization"
    VALIDATION = "validation"
    COMPLIANCE = "compliance"
    RESOURCE_QUOTA = "resource_quota"
    DATA_GOVERNANCE = "data_governance"


class EvaluationResult(str, Enum):
    """Policy evaluation result."""
    ALLOW = "allow"
    DENY = "deny"
    ERROR = "error"


class PolicyDefinition(SQLModel, table=True):
    """Database model for policy definitions."""

    __tablename__ = "policy_definitions"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True, max_length=255)
    description: str
    policy_type: PolicyType = Field(index=True)
    status: PolicyStatus = Field(default=PolicyStatus.DRAFT, index=True)
    version: str = Field(default="1.0.0")
    rego_content: str = Field(sa_column=Column(Text))
    dsl_content: Optional[str] = Field(default=None, sa_column=Column(Text))
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    author: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    activated_at: Optional[datetime] = None
    deactivated_at: Optional[datetime] = None


class PolicyRule(SQLModel, table=True):
    """Database model for policy rules."""

    __tablename__ = "policy_rules"

    id: Optional[int] = Field(default=None, primary_key=True)
    policy_id: int = Field(foreign_key="policy_definitions.id", index=True)
    rule_name: str = Field(index=True)
    description: str
    priority: int = Field(default=100)  # Lower numbers = higher priority
    condition: str = Field(sa_column=Column(Text))
    action: str = Field(sa_column=Column(Text))
    enabled: bool = Field(default=True, index=True)
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PolicyEvaluation(SQLModel, table=True):
    """Database model for policy evaluation logs."""

    __tablename__ = "policy_evaluations"

    id: Optional[int] = Field(default=None, primary_key=True)
    evaluation_id: str = Field(unique=True, index=True)
    policy_id: int = Field(foreign_key="policy_definitions.id", index=True)
    policy_name: str = Field(index=True)
    policy_version: str
    resource: str = Field(index=True)
    action: str = Field(index=True)
    subject_id: str = Field(index=True)
    subject_type: str
    result: EvaluationResult = Field(index=True)
    decision_data: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    reasons: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    violations: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    execution_time_ms: Optional[float] = None
    cached: bool = Field(default=False, index=True)
    context: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class PolicyData(SQLModel, table=True):
    """Database model for policy data storage."""

    __tablename__ = "policy_data"

    id: Optional[int] = Field(default=None, primary_key=True)
    data_path: str = Field(unique=True, index=True)
    data_type: str = Field(index=True)  # users, roles, resources, etc.
    data_content: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    version: str = Field(default="1.0.0")
    checksum: str
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PolicyAudit(SQLModel, table=True):
    """Database model for policy audit logs."""

    __tablename__ = "policy_audit"

    id: Optional[int] = Field(default=None, primary_key=True)
    audit_id: str = Field(unique=True, index=True)
    policy_id: Optional[int] = Field(foreign_key="policy_definitions.id", index=True)
    policy_name: Optional[str] = Field(index=True)
    operation: str = Field(index=True)  # create, update, delete, evaluate, etc.
    operation_data: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    actor_id: str = Field(index=True)
    actor_type: str
    resource_type: str = Field(index=True)
    resource_id: str
    result: str = Field(index=True)  # success, failure, error
    error_message: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class GovernancePolicy(SQLModel, table=True):
    """Database model for governance policies."""

    __tablename__ = "governance_policies"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    description: str
    governance_type: str = Field(index=True)  # resource_quota, compliance, security, etc.
    scope: str = Field(index=True)  # global, project, user, etc.
    target_resources: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    rules: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    thresholds: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    enforcement_level: str = Field(default="warn", index=True)  # warn, block, audit
    enabled: bool = Field(default=True, index=True)
    priority: int = Field(default=100)
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResourceQuota(SQLModel, table=True):
    """Database model for resource quotas."""

    __tablename__ = "resource_quotas"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    description: str
    scope: str = Field(index=True)  # user, project, organization, global
    scope_id: str = Field(index=True)  # ID of the scoped entity
    resource_type: str = Field(index=True)  # cpu, memory, storage, api_calls, etc.
    limit_value: float
    current_usage: float = Field(default=0.0)
    limit_unit: str  # GB, MB, requests/hour, etc.
    enforcement_policy: str = Field(default="warn")  # warn, throttle, block
    reset_period: Optional[str] = None  # daily, weekly, monthly, none
    reset_at: Optional[datetime] = None
    enabled: bool = Field(default=True, index=True)
    alerts_enabled: bool = Field(default=True)
    alert_thresholds: List[float] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_usage_update: Optional[datetime] = None


class QuotaUsageLog(SQLModel, table=True):
    """Database model for tracking quota usage."""

    __tablename__ = "quota_usage_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    quota_id: int = Field(foreign_key="resource_quotas.id", index=True)
    usage_amount: float
    usage_type: str = Field(index=True)  # increment, decrement, reset
    operation_id: str = Field(index=True)
    operation_type: str  # api_call, storage_write, compute_job, etc.
    actor_id: str = Field(index=True)
    actor_type: str
    previous_usage: float
    new_usage: float
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class ApprovalWorkflow(SQLModel, table=True):
    """Database model for approval workflows."""

    __tablename__ = "approval_workflows"

    id: Optional[int] = Field(default=None, primary_key=True)
    workflow_id: str = Field(unique=True, index=True)
    name: str = Field(index=True)
    description: str
    workflow_type: str = Field(index=True)  # policy_approval, resource_request, etc.
    trigger_conditions: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    approval_steps: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    auto_approval_rules: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    timeout_hours: int = Field(default=72)  # 3 days default
    escalation_rules: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    enabled: bool = Field(default=True, index=True)
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ApprovalRequest(SQLModel, table=True):
    """Database model for approval requests."""

    __tablename__ = "approval_requests"

    id: Optional[int] = Field(default=None, primary_key=True)
    request_id: str = Field(unique=True, index=True)
    workflow_id: str = Field(foreign_key="approval_workflows.workflow_id", index=True)
    requester_id: str = Field(index=True)
    requester_type: str
    request_type: str = Field(index=True)
    request_data: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    current_step: int = Field(default=0)
    status: str = Field(default="pending", index=True)  # pending, approved, rejected, expired
    approvals: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    rejections: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    comments: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    expires_at: datetime
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))