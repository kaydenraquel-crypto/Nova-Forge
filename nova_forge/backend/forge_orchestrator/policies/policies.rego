# Nova Forge Policy Rules
# Open Policy Agent (OPA) Rego policies for authorization and control

package nova_forge.authz

import future.keywords.contains
import future.keywords.if
import future.keywords.in

# Default deny
default allow := false

# Allow super admins everything
allow if {
    input.subject.role == "super_admin"
}

# Allow admins most operations (except system config)
allow if {
    input.subject.role == "admin"
    not input.resource == "system/config"
}

# Role-based permissions
allow if {
    role_has_permission[input.subject.role][input.action]
    resource_matches
}

# Check if resource matches user's allowed patterns
resource_matches if {
    some pattern in role_resource_patterns[input.subject.role]
    glob.match(pattern, ["/"], input.resource)
}

# Define role permissions
role_has_permission := {
    "operator": {
        "create": true,
        "read": true,
        "update": true,
        "execute": true,
        "list": true
    },
    "developer": {
        "read": true,
        "list": true,
        "execute": true
    },
    "viewer": {
        "read": true,
        "list": true
    },
    "user": {
        "read": true
    }
}

# Define resource patterns per role
role_resource_patterns := {
    "operator": [
        "tasks/*",
        "agents/*",
        "workspaces/*",
        "jobs/*"
    ],
    "developer": [
        "tasks/*",
        "agents/*/status",
        "workspaces/*",
        "docs/*"
    ],
    "viewer": [
        "tasks/*/status",
        "agents/*/status",
        "docs/*",
        "reports/*"
    ],
    "user": [
        "docs/*",
        "user/profile/*"
    ]
}

# Task-specific rules
allow if {
    input.resource == "tasks/create"
    input.subject.role in ["operator", "admin"]
    valid_task_creation
}

valid_task_creation if {
    input.attributes.task_type in allowed_task_types
    input.attributes.priority in ["low", "medium", "high", "critical"]
}

allowed_task_types := [
    "orchestration",
    "migration",
    "deployment",
    "analysis",
    "testing"
]

# Agent execution rules
allow if {
    input.resource == "agents/execute"
    input.subject.role in ["operator", "admin", "developer"]
    valid_agent_execution
}

valid_agent_execution if {
    input.attributes.agent_type in allowed_agent_types
    not input.attributes.privileged == true
}

allowed_agent_types := [
    "claude",
    "codex",
    "gemini",
    "cursor",
    "aider"
]

# Workspace access rules
allow if {
    input.action == "read"
    input.resource == concat("/", ["workspaces", input.subject.id, "*"])
}

allow if {
    input.action in ["create", "update", "delete"]
    input.resource == concat("/", ["workspaces", input.subject.id, "*"])
    input.subject.role in ["developer", "operator", "admin"]
}

# API rate limiting rules
rate_limit := 60 if {
    input.subject.role == "user"
}

rate_limit := 300 if {
    input.subject.role == "developer"
}

rate_limit := 1000 if {
    input.subject.role in ["operator", "admin"]
}

rate_limit := 10000 if {
    input.subject.role == "super_admin"
}

# Data access rules
allow if {
    input.action == "read"
    input.resource == "data/public/*"
}

allow if {
    input.action in ["read", "write"]
    data_owner_match
}

data_owner_match if {
    input.resource == concat("/", ["data", "users", input.subject.id, "*"])
}

# Audit requirements
audit_required if {
    input.action in ["delete", "modify", "execute"]
    input.resource in sensitive_resources
}

sensitive_resources := [
    "system/*",
    "users/*",
    "roles/*",
    "policies/*",
    "secrets/*"
]

# Time-based access control
allow if {
    time_window_valid
    input.subject.role in ["operator", "admin"]
}

time_window_valid if {
    current_time := time.now_ns()
    start_time := time.parse_ns("2006-01-02T15:04:05Z", input.context.valid_from)
    end_time := time.parse_ns("2006-01-02T15:04:05Z", input.context.valid_until)
    current_time >= start_time
    current_time <= end_time
}

# Environment-specific rules
allow if {
    input.context.environment == "development"
    input.subject.role in ["developer", "operator", "admin"]
}

allow if {
    input.context.environment == "staging"
    input.subject.role in ["operator", "admin"]
    not input.action == "delete"
}

allow if {
    input.context.environment == "production"
    input.subject.role in ["operator", "admin"]
    production_safeguards
}

production_safeguards if {
    not input.action == "delete"
    not input.attributes.force == true
}

# Multi-factor authentication requirements
mfa_required if {
    input.context.environment == "production"
    input.action in ["delete", "modify"]
    input.resource in critical_resources
}

critical_resources := [
    "system/config",
    "users/admin/*",
    "policies/*",
    "secrets/*"
]

# IP-based access control
allow if {
    ip_allowed
    input.subject.authenticated == true
}

ip_allowed if {
    input.context.source_ip in allowed_ips[input.context.environment]
}

allowed_ips := {
    "development": ["*"],
    "staging": ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"],
    "production": ["10.0.0.0/8", "203.0.113.0/24"]  # Example production IPs
}

# Service account rules
allow if {
    input.subject.type == "service_account"
    service_account_valid
}

service_account_valid if {
    input.subject.service in registered_services
    input.attributes.api_key_valid == true
}

registered_services := [
    "orchestrator",
    "connector",
    "monitor",
    "scheduler"
]

# Delegation rules
allow if {
    delegation_valid
}

delegation_valid if {
    input.attributes.delegated_by in get_superiors[input.subject.id]
    input.attributes.delegation_expires > time.now_ns()
}

get_superiors[user_id] := superiors if {
    # This would normally query a database
    superiors := data.users[user_id].superiors
}

# Resource quotas
quota_exceeded if {
    resource_usage[input.subject.id][input.attributes.resource_type] >= resource_quota[input.subject.role][input.attributes.resource_type]
}

resource_quota := {
    "user": {
        "tasks": 10,
        "workspaces": 1,
        "storage_gb": 10
    },
    "developer": {
        "tasks": 50,
        "workspaces": 5,
        "storage_gb": 100
    },
    "operator": {
        "tasks": 200,
        "workspaces": 20,
        "storage_gb": 500
    },
    "admin": {
        "tasks": 1000,
        "workspaces": 100,
        "storage_gb": 5000
    }
}

# Compliance rules
compliance_check if {
    input.attributes.data_classification in ["confidential", "restricted"]
    input.subject.clearance_level >= required_clearance[input.attributes.data_classification]
}

required_clearance := {
    "public": 0,
    "internal": 1,
    "confidential": 2,
    "restricted": 3,
    "secret": 4
}

# Break-glass emergency access
allow if {
    emergency_access_valid
}

emergency_access_valid if {
    input.attributes.emergency_code_valid == true
    input.attributes.emergency_reason != ""
    # This would trigger immediate alerts and audit
}

# Output decision with reasons
decision := {
    "allow": allow,
    "reasons": reasons,
    "requirements": requirements,
    "quotas": quotas
}

reasons[reason] if {
    allow
    reason := "Permission granted based on role"
}

reasons[reason] if {
    not allow
    reason := "Permission denied - insufficient privileges"
}

requirements[req] if {
    mfa_required
    req := "Multi-factor authentication required"
}

requirements[req] if {
    audit_required
    req := "Action will be audited"
}

quotas := {
    "remaining": remaining_quota,
    "used": current_usage,
    "limit": quota_limit
} if {
    remaining_quota := resource_quota[input.subject.role][input.attributes.resource_type] - resource_usage[input.subject.id][input.attributes.resource_type]
    current_usage := resource_usage[input.subject.id][input.attributes.resource_type]
    quota_limit := resource_quota[input.subject.role][input.attributes.resource_type]
}

# Helper function for resource usage (would query database)
resource_usage[user_id] := usage if {
    # This would normally query a database
    usage := data.usage[user_id]
}

# Default empty usage if not found
resource_usage[user_id] := {} if {
    not data.usage[user_id]
}