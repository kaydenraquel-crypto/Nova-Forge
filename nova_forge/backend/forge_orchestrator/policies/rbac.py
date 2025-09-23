"""
Role-Based Access Control (RBAC) for Nova Forge
Manages roles, permissions, and user access control
"""

import logging
from typing import Dict, List, Optional, Set, Any, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
from functools import lru_cache

from .policy_engine import PolicyEngine, PolicyDecision, PolicyContext
from .opa_integration import PolicyInput


logger = logging.getLogger(__name__)


class Role(str, Enum):
    """System roles"""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    OPERATOR = "operator"
    DEVELOPER = "developer"
    VIEWER = "viewer"
    USER = "user"


class Permission(str, Enum):
    """System permissions"""
    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"

    # Task management
    TASK_CREATE = "task:create"
    TASK_READ = "task:read"
    TASK_UPDATE = "task:update"
    TASK_DELETE = "task:delete"
    TASK_EXECUTE = "task:execute"

    # Agent management
    AGENT_CREATE = "agent:create"
    AGENT_READ = "agent:read"
    AGENT_UPDATE = "agent:update"
    AGENT_DELETE = "agent:delete"
    AGENT_EXECUTE = "agent:execute"

    # Workspace management
    WORKSPACE_CREATE = "workspace:create"
    WORKSPACE_READ = "workspace:read"
    WORKSPACE_UPDATE = "workspace:update"
    WORKSPACE_DELETE = "workspace:delete"

    # System management
    SYSTEM_ADMIN = "system:admin"
    SYSTEM_CONFIG = "system:config"
    SYSTEM_MONITOR = "system:monitor"

    # Policy management
    POLICY_CREATE = "policy:create"
    POLICY_READ = "policy:read"
    POLICY_UPDATE = "policy:update"
    POLICY_DELETE = "policy:delete"


@dataclass
class RoleDefinition:
    """Role definition with permissions"""
    name: Role
    display_name: str
    description: str
    permissions: Set[Permission] = field(default_factory=set)
    inherits_from: Optional[Role] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def get_all_permissions(self, role_hierarchy: Dict[Role, 'RoleDefinition']) -> Set[Permission]:
        """Get all permissions including inherited ones"""
        all_perms = self.permissions.copy()

        if self.inherits_from and self.inherits_from in role_hierarchy:
            parent_role = role_hierarchy[self.inherits_from]
            all_perms.update(parent_role.get_all_permissions(role_hierarchy))

        return all_perms


@dataclass
class User:
    """User with roles and permissions"""
    id: str
    username: str
    email: str
    roles: Set[Role] = field(default_factory=set)
    custom_permissions: Set[Permission] = field(default_factory=set)
    attributes: Dict[str, Any] = field(default_factory=dict)
    active: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def has_role(self, role: Role) -> bool:
        """Check if user has a specific role"""
        return role in self.roles

    def has_any_role(self, roles: List[Role]) -> bool:
        """Check if user has any of the specified roles"""
        return bool(set(roles) & self.roles)

    def has_all_roles(self, roles: List[Role]) -> bool:
        """Check if user has all specified roles"""
        return set(roles).issubset(self.roles)


@dataclass
class ResourcePolicy:
    """Policy for resource access"""
    resource_pattern: str  # e.g., "tasks/*", "users/{user_id}/*"
    allowed_roles: Set[Role]
    required_permissions: Set[Permission]
    conditions: Dict[str, Any] = field(default_factory=dict)
    effect: str = "allow"  # "allow" or "deny"

    def matches_resource(self, resource: str) -> bool:
        """Check if resource matches pattern"""
        import fnmatch
        return fnmatch.fnmatch(resource, self.resource_pattern)


class RBACManager:
    """Role-Based Access Control Manager"""

    def __init__(self, policy_engine: Optional[PolicyEngine] = None):
        self.policy_engine = policy_engine
        self.role_definitions: Dict[Role, RoleDefinition] = {}
        self.users: Dict[str, User] = {}
        self.resource_policies: List[ResourcePolicy] = []
        self._initialized = False

        # Initialize default roles
        self._init_default_roles()

    def _init_default_roles(self) -> None:
        """Initialize default role definitions"""
        # Super Admin - Full access
        self.role_definitions[Role.SUPER_ADMIN] = RoleDefinition(
            name=Role.SUPER_ADMIN,
            display_name="Super Administrator",
            description="Full system access with no restrictions",
            permissions={p for p in Permission}  # All permissions
        )

        # Admin - Almost full access
        self.role_definitions[Role.ADMIN] = RoleDefinition(
            name=Role.ADMIN,
            display_name="Administrator",
            description="Administrative access with limited system config",
            permissions={
                p for p in Permission
                if not p.value.startswith("system:")
            }.union({Permission.SYSTEM_MONITOR})
        )

        # Operator - Operational access
        self.role_definitions[Role.OPERATOR] = RoleDefinition(
            name=Role.OPERATOR,
            display_name="Operator",
            description="Can create and manage tasks and agents",
            permissions={
                Permission.TASK_CREATE,
                Permission.TASK_READ,
                Permission.TASK_UPDATE,
                Permission.TASK_EXECUTE,
                Permission.AGENT_READ,
                Permission.AGENT_EXECUTE,
                Permission.WORKSPACE_CREATE,
                Permission.WORKSPACE_READ,
                Permission.WORKSPACE_UPDATE
            }
        )

        # Developer - Development access
        self.role_definitions[Role.DEVELOPER] = RoleDefinition(
            name=Role.DEVELOPER,
            display_name="Developer",
            description="Can read and execute but not modify",
            permissions={
                Permission.TASK_READ,
                Permission.TASK_EXECUTE,
                Permission.AGENT_READ,
                Permission.AGENT_EXECUTE,
                Permission.WORKSPACE_READ
            }
        )

        # Viewer - Read-only access
        self.role_definitions[Role.VIEWER] = RoleDefinition(
            name=Role.VIEWER,
            display_name="Viewer",
            description="Read-only access to most resources",
            permissions={
                Permission.TASK_READ,
                Permission.AGENT_READ,
                Permission.WORKSPACE_READ,
                Permission.USER_READ
            }
        )

        # User - Basic access
        self.role_definitions[Role.USER] = RoleDefinition(
            name=Role.USER,
            display_name="User",
            description="Basic user access",
            permissions={
                Permission.USER_READ,  # Own profile only
                Permission.TASK_READ   # Own tasks only
            }
        )

        # Initialize default resource policies
        self._init_default_resource_policies()

    def _init_default_resource_policies(self) -> None:
        """Initialize default resource policies"""
        # Admin resources
        self.resource_policies.append(
            ResourcePolicy(
                resource_pattern="system/*",
                allowed_roles={Role.SUPER_ADMIN},
                required_permissions={Permission.SYSTEM_ADMIN}
            )
        )

        # User management
        self.resource_policies.append(
            ResourcePolicy(
                resource_pattern="users/*",
                allowed_roles={Role.SUPER_ADMIN, Role.ADMIN},
                required_permissions={Permission.USER_READ}
            )
        )

        # Task management
        self.resource_policies.append(
            ResourcePolicy(
                resource_pattern="tasks/*",
                allowed_roles={Role.OPERATOR, Role.ADMIN, Role.SUPER_ADMIN},
                required_permissions={Permission.TASK_READ}
            )
        )

        # Agent management
        self.resource_policies.append(
            ResourcePolicy(
                resource_pattern="agents/*",
                allowed_roles={Role.OPERATOR, Role.DEVELOPER, Role.ADMIN, Role.SUPER_ADMIN},
                required_permissions={Permission.AGENT_READ}
            )
        )

    async def check_permission(
        self,
        user: User,
        permission: Permission,
        resource: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Check if user has a specific permission

        Args:
            user: User object
            permission: Permission to check
            resource: Optional resource path
            context: Optional context

        Returns:
            True if permission granted
        """
        # Check if user is active
        if not user.active:
            return False

        # Get all user permissions
        user_permissions = self.get_user_permissions(user)

        # Check direct permission
        if permission in user_permissions:
            # If resource specified, check resource policy
            if resource:
                return self._check_resource_access(user, resource, permission)
            return True

        # Check via policy engine if available
        if self.policy_engine:
            decision = await self.policy_engine.evaluate(
                resource=resource or "*",
                action=permission.value.split(":")[1],
                subject={
                    'id': user.id,
                    'roles': [r.value for r in user.roles],
                    'permissions': [p.value for p in user_permissions]
                },
                attributes=context
            )
            return decision.allow

        return False

    def get_user_permissions(self, user: User) -> Set[Permission]:
        """Get all permissions for a user"""
        permissions = user.custom_permissions.copy()

        # Add permissions from roles
        for role in user.roles:
            if role in self.role_definitions:
                role_def = self.role_definitions[role]
                permissions.update(role_def.get_all_permissions(self.role_definitions))

        return permissions

    def _check_resource_access(
        self,
        user: User,
        resource: str,
        permission: Permission
    ) -> bool:
        """Check if user can access a specific resource"""
        for policy in self.resource_policies:
            if policy.matches_resource(resource):
                # Check if user has required role
                if not user.has_any_role(list(policy.allowed_roles)):
                    if policy.effect == "deny":
                        continue
                    return False

                # Check if user has required permission
                user_perms = self.get_user_permissions(user)
                if not policy.required_permissions.issubset(user_perms):
                    if policy.effect == "deny":
                        continue
                    return False

                # Check additional conditions
                if policy.conditions:
                    if not self._evaluate_conditions(policy.conditions, user, resource):
                        return False

                if policy.effect == "allow":
                    return True

        # Default deny if no policy matches
        return False

    def _evaluate_conditions(
        self,
        conditions: Dict[str, Any],
        user: User,
        resource: str
    ) -> bool:
        """Evaluate policy conditions"""
        for key, value in conditions.items():
            if key == "owner":
                # Check if user owns the resource
                if value and not self._is_resource_owner(user.id, resource):
                    return False
            elif key == "time_window":
                # Check time-based access
                if not self._check_time_window(value):
                    return False
            elif key == "ip_range":
                # Would check IP range if context available
                pass

        return True

    def _is_resource_owner(self, user_id: str, resource: str) -> bool:
        """Check if user owns the resource"""
        # This would query actual resource ownership
        # For now, check if user_id is in resource path
        return user_id in resource

    def _check_time_window(self, time_window: Dict[str, str]) -> bool:
        """Check if current time is within allowed window"""
        now = datetime.now(datetime.timezone.utc)

        if "start" in time_window:
            start = datetime.fromisoformat(time_window["start"])
            if now < start:
                return False

        if "end" in time_window:
            end = datetime.fromisoformat(time_window["end"])
            if now > end:
                return False

        return True

    def add_user(self, user: User) -> None:
        """Add a user to the RBAC system"""
        self.users[user.id] = user
        logger.info(f"Added user {user.username} with roles {user.roles}")

    def remove_user(self, user_id: str) -> None:
        """Remove a user from the RBAC system"""
        if user_id in self.users:
            del self.users[user_id]
            logger.info(f"Removed user {user_id}")

    def grant_role(self, user_id: str, role: Role) -> bool:
        """Grant a role to a user"""
        if user_id in self.users:
            self.users[user_id].roles.add(role)
            self.users[user_id].updated_at = datetime.now(datetime.timezone.utc)
            logger.info(f"Granted role {role} to user {user_id}")
            return True
        return False

    def revoke_role(self, user_id: str, role: Role) -> bool:
        """Revoke a role from a user"""
        if user_id in self.users:
            self.users[user_id].roles.discard(role)
            self.users[user_id].updated_at = datetime.now(datetime.timezone.utc)
            logger.info(f"Revoked role {role} from user {user_id}")
            return True
        return False

    def grant_permission(self, user_id: str, permission: Permission) -> bool:
        """Grant a custom permission to a user"""
        if user_id in self.users:
            self.users[user_id].custom_permissions.add(permission)
            self.users[user_id].updated_at = datetime.now(datetime.timezone.utc)
            logger.info(f"Granted permission {permission} to user {user_id}")
            return True
        return False

    def revoke_permission(self, user_id: str, permission: Permission) -> bool:
        """Revoke a custom permission from a user"""
        if user_id in self.users:
            self.users[user_id].custom_permissions.discard(permission)
            self.users[user_id].updated_at = datetime.now(datetime.timezone.utc)
            logger.info(f"Revoked permission {permission} from user {user_id}")
            return True
        return False

    def get_user_roles(self, user_id: str) -> Set[Role]:
        """Get all roles for a user"""
        if user_id in self.users:
            return self.users[user_id].roles.copy()
        return set()

    def get_role_users(self, role: Role) -> List[str]:
        """Get all users with a specific role"""
        return [
            user_id for user_id, user in self.users.items()
            if role in user.roles
        ]

    def create_custom_role(
        self,
        name: str,
        display_name: str,
        description: str,
        permissions: Set[Permission],
        inherits_from: Optional[Role] = None
    ) -> None:
        """Create a custom role"""
        # Note: This would need to extend the Role enum in practice
        # For now, store as custom role definition
        custom_role = RoleDefinition(
            name=name,  # type: ignore
            display_name=display_name,
            description=description,
            permissions=permissions,
            inherits_from=inherits_from
        )

        # Store in metadata
        custom_role.metadata["is_custom"] = True

        logger.info(f"Created custom role {name}")

    def add_resource_policy(self, policy: ResourcePolicy) -> None:
        """Add a resource access policy"""
        self.resource_policies.append(policy)
        logger.info(f"Added resource policy for {policy.resource_pattern}")

    @lru_cache(maxsize=1000)
    def can_access(
        self,
        user_id: str,
        resource: str,
        action: str
    ) -> bool:
        """
        Cached permission check

        Args:
            user_id: User ID
            resource: Resource path
            action: Action to perform

        Returns:
            True if access allowed
        """
        if user_id not in self.users:
            return False

        user = self.users[user_id]

        # Super admin can do anything
        if Role.SUPER_ADMIN in user.roles:
            return True

        # Try to map action to permission
        permission_str = f"{resource.split('/')[0]}:{action}"
        try:
            permission = Permission(permission_str)
        except:
            # If no exact permission, check general access
            permission = None

        if permission:
            user_perms = self.get_user_permissions(user)
            if permission in user_perms:
                return self._check_resource_access(user, resource, permission)

        return False

    def export_rbac_config(self) -> Dict[str, Any]:
        """Export RBAC configuration"""
        return {
            "roles": {
                role.value: {
                    "display_name": role_def.display_name,
                    "description": role_def.description,
                    "permissions": [p.value for p in role_def.permissions],
                    "inherits_from": role_def.inherits_from.value if role_def.inherits_from else None
                }
                for role, role_def in self.role_definitions.items()
            },
            "resource_policies": [
                {
                    "resource_pattern": policy.resource_pattern,
                    "allowed_roles": [r.value for r in policy.allowed_roles],
                    "required_permissions": [p.value for p in policy.required_permissions],
                    "conditions": policy.conditions,
                    "effect": policy.effect
                }
                for policy in self.resource_policies
            ]
        }

    def import_rbac_config(self, config: Dict[str, Any]) -> None:
        """Import RBAC configuration"""
        # Import roles
        for role_name, role_data in config.get("roles", {}).items():
            try:
                role = Role(role_name)
                self.role_definitions[role] = RoleDefinition(
                    name=role,
                    display_name=role_data["display_name"],
                    description=role_data["description"],
                    permissions={Permission(p) for p in role_data["permissions"]},
                    inherits_from=Role(role_data["inherits_from"]) if role_data.get("inherits_from") else None
                )
            except Exception as e:
                logger.error(f"Failed to import role {role_name}: {e}")

        # Import resource policies
        for policy_data in config.get("resource_policies", []):
            try:
                self.resource_policies.append(
                    ResourcePolicy(
                        resource_pattern=policy_data["resource_pattern"],
                        allowed_roles={Role(r) for r in policy_data["allowed_roles"]},
                        required_permissions={Permission(p) for p in policy_data["required_permissions"]},
                        conditions=policy_data.get("conditions", {}),
                        effect=policy_data.get("effect", "allow")
                    )
                )
            except Exception as e:
                logger.error(f"Failed to import resource policy: {e}")


# Global RBAC manager instance
_rbac_manager: Optional[RBACManager] = None


def get_rbac_manager() -> RBACManager:
    """Get or create global RBAC manager"""
    global _rbac_manager

    if _rbac_manager is None:
        _rbac_manager = RBACManager()

    return _rbac_manager


# Decorator for role-based access control
def require_role(*roles: Role):
    """Decorator to require specific roles"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract user from request context
            # This assumes first argument is a request object
            request = args[0] if args else None

            if not hasattr(request, 'user'):
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="Not authenticated")

            user = request.user
            rbac = get_rbac_manager()

            if not isinstance(user, User):
                # Convert to User object if needed
                user = rbac.users.get(user.id)

            if not user or not user.has_any_role(list(roles)):
                from fastapi import HTTPException
                raise HTTPException(
                    status_code=403,
                    detail=f"Requires one of roles: {[r.value for r in roles]}"
                )

            return await func(*args, **kwargs)
        return wrapper
    return decorator


def require_permission(*permissions: Permission):
    """Decorator to require specific permissions"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract user from request context
            request = args[0] if args else None

            if not hasattr(request, 'user'):
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="Not authenticated")

            user = request.user
            rbac = get_rbac_manager()

            if not isinstance(user, User):
                user = rbac.users.get(user.id)

            if not user:
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="User not found")

            user_perms = rbac.get_user_permissions(user)
            required_perms = set(permissions)

            if not required_perms.issubset(user_perms):
                from fastapi import HTTPException
                missing = required_perms - user_perms
                raise HTTPException(
                    status_code=403,
                    detail=f"Missing permissions: {[p.value for p in missing]}"
                )

            return await func(*args, **kwargs)
        return wrapper
    return decorator