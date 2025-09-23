"""
Policy Engine for Nova Forge
Manages policy evaluation, caching, and rule execution
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Set, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
from pathlib import Path

from .opa_integration import OPAClient, PolicyDecision, PolicyInput


logger = logging.getLogger(__name__)


class PolicyEffect(str, Enum):
    """Policy effect types"""
    ALLOW = "allow"
    DENY = "deny"
    AUDIT = "audit"  # Allow but log
    CHALLENGE = "challenge"  # Require additional verification


class PolicyScope(str, Enum):
    """Policy evaluation scope"""
    GLOBAL = "global"
    ORGANIZATION = "organization"
    PROJECT = "project"
    RESOURCE = "resource"
    USER = "user"


@dataclass
class PolicyRule:
    """Individual policy rule"""
    id: str
    name: str
    description: str
    effect: PolicyEffect
    scope: PolicyScope
    resource_pattern: str  # e.g., "tasks/*", "agents/*/execute"
    actions: List[str]  # e.g., ["create", "read", "update", "delete"]
    conditions: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def matches_resource(self, resource: str) -> bool:
        """Check if resource matches pattern"""
        import fnmatch
        return fnmatch.fnmatch(resource, self.resource_pattern)

    def matches_action(self, action: str) -> bool:
        """Check if action is covered by this rule"""
        return action in self.actions or "*" in self.actions


@dataclass
class PolicySet:
    """Collection of related policies"""
    id: str
    name: str
    description: str
    version: str
    rules: List[PolicyRule] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)

    def add_rule(self, rule: PolicyRule) -> None:
        """Add a rule to the policy set"""
        self.rules.append(rule)
        self.rules.sort(key=lambda r: r.priority, reverse=True)

    def get_matching_rules(self, resource: str, action: str) -> List[PolicyRule]:
        """Get all rules matching resource and action"""
        matching = []
        for rule in self.rules:
            if rule.enabled and rule.matches_resource(resource) and rule.matches_action(action):
                matching.append(rule)
        return matching


@dataclass
class PolicyContext:
    """Context for policy evaluation"""
    request_id: str
    timestamp: datetime
    source_ip: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None
    correlation_id: Optional[str] = None
    environment: str = "production"
    additional_data: Dict[str, Any] = field(default_factory=dict)


class PolicyEngine:
    """Main policy engine for Nova Forge"""

    def __init__(
        self,
        opa_client: Optional[OPAClient] = None,
        policy_dir: Optional[str] = None,
        cache_decisions: bool = True,
        audit_log: bool = True
    ):
        self.opa_client = opa_client or OPAClient()
        self.policy_dir = Path(policy_dir) if policy_dir else Path(__file__).parent
        self.cache_decisions = cache_decisions
        self.audit_log = audit_log
        self.policy_sets: Dict[str, PolicySet] = {}
        self.custom_evaluators: Dict[str, Callable] = {}
        self.decision_cache: Dict[str, PolicyDecision] = {}
        self._cache_ttl = timedelta(minutes=5)
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the policy engine"""
        if self._initialized:
            return

        # Connect OPA client
        await self.opa_client.connect()

        # Load default policies
        await self.load_default_policies()

        # Load custom policies from directory
        await self.load_policies_from_directory()

        self._initialized = True
        logger.info("Policy engine initialized")

    async def shutdown(self) -> None:
        """Shutdown the policy engine"""
        await self.opa_client.disconnect()
        self._initialized = False
        logger.info("Policy engine shutdown")

    async def evaluate(
        self,
        resource: str,
        action: str,
        subject: Dict[str, Any],
        context: Optional[PolicyContext] = None,
        attributes: Optional[Dict[str, Any]] = None
    ) -> PolicyDecision:
        """
        Evaluate a policy for a given request

        Args:
            resource: Resource being accessed
            action: Action being performed
            subject: Subject (user/service) performing the action
            context: Additional context
            attributes: Additional attributes

        Returns:
            PolicyDecision with the evaluation result
        """
        # Create context if not provided
        if not context:
            import uuid
            context = PolicyContext(
                request_id=str(uuid.uuid4()),
                timestamp=datetime.now(datetime.timezone.utc)
            )

        # Check cache
        cache_key = self._generate_cache_key(resource, action, subject)
        if self.cache_decisions:
            cached = self._get_cached_decision(cache_key)
            if cached:
                if self.audit_log:
                    await self._audit_decision(cached, context, from_cache=True)
                return cached

        # Evaluate using local rules first
        local_decision = await self._evaluate_local_rules(
            resource, action, subject, context, attributes
        )

        # If local rules provide definitive answer, use it
        if local_decision and local_decision.allow is not None:
            decision = local_decision
        else:
            # Evaluate using OPA
            policy_input = PolicyInput(
                resource=resource,
                action=action,
                subject=subject,
                context=context.__dict__ if context else {},
                attributes=attributes or {}
            )

            decision = await self.opa_client.evaluate_policy(
                "nova_forge/authz/allow",
                policy_input
            )

        # Cache decision
        if self.cache_decisions:
            self._cache_decision(cache_key, decision)

        # Audit log
        if self.audit_log:
            await self._audit_decision(decision, context)

        return decision

    async def evaluate_batch(
        self,
        requests: List[Dict[str, Any]]
    ) -> List[PolicyDecision]:
        """
        Evaluate multiple policy requests

        Args:
            requests: List of evaluation requests

        Returns:
            List of PolicyDecisions
        """
        tasks = []
        for request in requests:
            tasks.append(
                self.evaluate(
                    resource=request['resource'],
                    action=request['action'],
                    subject=request['subject'],
                    context=request.get('context'),
                    attributes=request.get('attributes')
                )
            )

        return await asyncio.gather(*tasks)

    async def check_permission(
        self,
        user_id: str,
        resource: str,
        action: str,
        **kwargs
    ) -> bool:
        """
        Simple permission check for a user

        Args:
            user_id: User ID
            resource: Resource being accessed
            action: Action being performed
            **kwargs: Additional attributes

        Returns:
            True if allowed, False otherwise
        """
        subject = {
            'id': user_id,
            'type': 'user',
            **kwargs.get('subject_attrs', {})
        }

        decision = await self.evaluate(
            resource=resource,
            action=action,
            subject=subject,
            attributes=kwargs.get('attributes')
        )

        return decision.allow

    async def get_user_permissions(
        self,
        user_id: str,
        resource_prefix: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """
        Get all permissions for a user

        Args:
            user_id: User ID
            resource_prefix: Optional resource prefix filter

        Returns:
            Dictionary of resource -> allowed actions
        """
        # This would query OPA for all user permissions
        query = f"""
        permissions[resource] = actions {{
            input.subject.id = "{user_id}"
            data.nova_forge.permissions[resource] = actions
            {"startswith(resource, '{}')" .format(resource_prefix) if resource_prefix else "true"}
        }}
        """

        result = await self.opa_client.query(
            query,
            {'subject': {'id': user_id}}
        )

        if result:
            return result[0] if result else {}
        return {}

    async def add_policy_set(self, policy_set: PolicySet) -> None:
        """Add a policy set to the engine"""
        self.policy_sets[policy_set.id] = policy_set
        logger.info(f"Added policy set: {policy_set.name}")

    async def remove_policy_set(self, policy_set_id: str) -> None:
        """Remove a policy set from the engine"""
        if policy_set_id in self.policy_sets:
            del self.policy_sets[policy_set_id]
            logger.info(f"Removed policy set: {policy_set_id}")

    def register_custom_evaluator(
        self,
        name: str,
        evaluator: Callable
    ) -> None:
        """Register a custom policy evaluator"""
        self.custom_evaluators[name] = evaluator
        logger.info(f"Registered custom evaluator: {name}")

    async def load_default_policies(self) -> None:
        """Load default Nova Forge policies"""
        # Load default Rego policies
        default_policy_path = self.policy_dir / "policies.rego"
        if default_policy_path.exists():
            with open(default_policy_path, 'r') as f:
                policy_content = f.read()

            await self.opa_client.load_policy(
                "nova_forge",
                policy_content,
                overwrite=True
            )

        # Create default policy sets
        await self._create_default_policy_sets()

    async def load_policies_from_directory(self) -> None:
        """Load all .rego policies from directory"""
        if not self.policy_dir.exists():
            return

        for policy_file in self.policy_dir.glob("*.rego"):
            if policy_file.name == "policies.rego":
                continue  # Already loaded

            with open(policy_file, 'r') as f:
                policy_content = f.read()

            policy_name = policy_file.stem
            await self.opa_client.load_policy(
                policy_name,
                policy_content,
                overwrite=True
            )

            logger.info(f"Loaded policy: {policy_name}")

    async def _evaluate_local_rules(
        self,
        resource: str,
        action: str,
        subject: Dict[str, Any],
        context: Optional[PolicyContext],
        attributes: Optional[Dict[str, Any]]
    ) -> Optional[PolicyDecision]:
        """Evaluate using local policy rules"""
        import uuid

        # Collect matching rules from all policy sets
        all_rules = []
        for policy_set in self.policy_sets.values():
            if policy_set.enabled:
                matching_rules = policy_set.get_matching_rules(resource, action)
                all_rules.extend(matching_rules)

        if not all_rules:
            return None

        # Sort by priority (highest first)
        all_rules.sort(key=lambda r: r.priority, reverse=True)

        # Apply rules in order
        allow = False
        reasons = []
        violations = []

        for rule in all_rules:
            # Check conditions
            if rule.conditions:
                if not self._check_conditions(rule.conditions, subject, context, attributes):
                    continue

            # Apply effect
            if rule.effect == PolicyEffect.DENY:
                violations.append(f"Denied by rule: {rule.name}")
                return PolicyDecision(
                    allow=False,
                    decision_id=str(uuid.uuid4()),
                    result={'rule': rule.name},
                    reasons=[rule.description],
                    violations=violations
                )
            elif rule.effect == PolicyEffect.ALLOW:
                allow = True
                reasons.append(f"Allowed by rule: {rule.name}")
                break
            elif rule.effect == PolicyEffect.AUDIT:
                # Log but continue
                logger.info(f"Audit rule triggered: {rule.name}")
                allow = True
                reasons.append(f"Audit rule: {rule.name}")
            elif rule.effect == PolicyEffect.CHALLENGE:
                # Would trigger additional verification
                violations.append(f"Challenge required: {rule.name}")

        if allow:
            return PolicyDecision(
                allow=True,
                decision_id=str(uuid.uuid4()),
                result={'rules': [r.name for r in all_rules]},
                reasons=reasons
            )

        return None

    def _check_conditions(
        self,
        conditions: Dict[str, Any],
        subject: Dict[str, Any],
        context: Optional[PolicyContext],
        attributes: Optional[Dict[str, Any]]
    ) -> bool:
        """Check if conditions are met"""
        for key, expected in conditions.items():
            actual = None

            # Check in different sources
            if key.startswith("subject."):
                field = key[8:]
                actual = subject.get(field)
            elif key.startswith("context."):
                field = key[8:]
                actual = getattr(context, field, None) if context else None
            elif key.startswith("attributes."):
                field = key[11:]
                actual = attributes.get(field) if attributes else None
            else:
                # Check in attributes directly
                actual = attributes.get(key) if attributes else None

            # Compare values
            if isinstance(expected, list):
                if actual not in expected:
                    return False
            elif actual != expected:
                return False

        return True

    async def _create_default_policy_sets(self) -> None:
        """Create default policy sets"""
        # Admin policy set
        admin_set = PolicySet(
            id="admin_policies",
            name="Administrator Policies",
            description="Policies for system administrators",
            version="1.0.0"
        )

        admin_set.add_rule(PolicyRule(
            id="admin_all",
            name="Admin Full Access",
            description="Administrators have full access",
            effect=PolicyEffect.ALLOW,
            scope=PolicyScope.GLOBAL,
            resource_pattern="*",
            actions=["*"],
            conditions={"subject.role": ["admin", "super_admin"]},
            priority=100
        ))

        await self.add_policy_set(admin_set)

        # Security policy set
        security_set = PolicySet(
            id="security_policies",
            name="Security Policies",
            description="Security-related policies",
            version="1.0.0"
        )

        security_set.add_rule(PolicyRule(
            id="deny_suspicious",
            name="Deny Suspicious Activity",
            description="Deny requests with suspicious patterns",
            effect=PolicyEffect.DENY,
            scope=PolicyScope.GLOBAL,
            resource_pattern="*",
            actions=["*"],
            conditions={"context.threat_level": ["high", "critical"]},
            priority=1000
        ))

        security_set.add_rule(PolicyRule(
            id="audit_sensitive",
            name="Audit Sensitive Operations",
            description="Log all sensitive operations",
            effect=PolicyEffect.AUDIT,
            scope=PolicyScope.GLOBAL,
            resource_pattern="*/sensitive/*",
            actions=["*"],
            priority=90
        ))

        await self.add_policy_set(security_set)

    def _generate_cache_key(
        self,
        resource: str,
        action: str,
        subject: Dict[str, Any]
    ) -> str:
        """Generate cache key for decision"""
        import hashlib
        data = f"{resource}:{action}:{json.dumps(subject, sort_keys=True)}"
        return hashlib.md5(data.encode()).hexdigest()

    def _get_cached_decision(self, cache_key: str) -> Optional[PolicyDecision]:
        """Get cached decision if valid"""
        if cache_key in self.decision_cache:
            decision = self.decision_cache[cache_key]
            # Check if still valid
            age = datetime.now(datetime.timezone.utc) - decision.evaluated_at
            if age < self._cache_ttl:
                return decision
            else:
                del self.decision_cache[cache_key]
        return None

    def _cache_decision(self, cache_key: str, decision: PolicyDecision) -> None:
        """Cache a decision"""
        self.decision_cache[cache_key] = decision
        # Clean old entries periodically
        self._clean_cache()

    def _clean_cache(self) -> None:
        """Clean expired cache entries"""
        now = datetime.now(datetime.timezone.utc)
        expired_keys = []

        for key, decision in self.decision_cache.items():
            age = now - decision.evaluated_at
            if age >= self._cache_ttl:
                expired_keys.append(key)

        for key in expired_keys:
            del self.decision_cache[key]

    async def _audit_decision(
        self,
        decision: PolicyDecision,
        context: PolicyContext,
        from_cache: bool = False
    ) -> None:
        """Audit a policy decision"""
        audit_entry = {
            'decision_id': decision.decision_id,
            'request_id': context.request_id,
            'timestamp': context.timestamp.isoformat(),
            'allow': decision.allow,
            'from_cache': from_cache,
            'reasons': decision.reasons,
            'violations': decision.violations,
            'environment': context.environment
        }

        # Log to file or external system
        logger.info(f"Policy decision: {json.dumps(audit_entry)}")


# Global policy engine instance
_policy_engine: Optional[PolicyEngine] = None


async def get_policy_engine() -> PolicyEngine:
    """Get or create global policy engine"""
    global _policy_engine

    if _policy_engine is None:
        _policy_engine = PolicyEngine()
        await _policy_engine.initialize()

    return _policy_engine


async def shutdown_policy_engine() -> None:
    """Shutdown global policy engine"""
    global _policy_engine

    if _policy_engine:
        await _policy_engine.shutdown()
        _policy_engine = None