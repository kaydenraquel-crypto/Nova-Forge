"""
Open Policy Agent (OPA) Integration
Provides client interface for policy evaluation with OPA server
"""

import asyncio
import logging
import json
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
import aioredis
from functools import wraps
import hashlib


logger = logging.getLogger(__name__)


@dataclass
class PolicyDecision:
    """Result of a policy evaluation"""
    allow: bool
    decision_id: str
    result: Any
    reasons: List[str] = field(default_factory=list)
    violations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    evaluated_at: datetime = field(default_factory=datetime.utcnow)
    cached: bool = False

    @property
    def denied(self) -> bool:
        """Check if the decision is a denial"""
        return not self.allow

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'allow': self.allow,
            'decision_id': self.decision_id,
            'result': self.result,
            'reasons': self.reasons,
            'violations': self.violations,
            'metadata': self.metadata,
            'evaluated_at': self.evaluated_at.isoformat(),
            'cached': self.cached
        }


@dataclass
class PolicyInput:
    """Input data for policy evaluation"""
    resource: str
    action: str
    subject: Dict[str, Any]
    context: Dict[str, Any] = field(default_factory=dict)
    attributes: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to OPA input format"""
        return {
            'input': {
                'resource': self.resource,
                'action': self.action,
                'subject': self.subject,
                'context': self.context,
                'attributes': self.attributes,
                'timestamp': datetime.now(datetime.timezone.utc).isoformat()
            }
        }

    def cache_key(self) -> str:
        """Generate cache key for this input"""
        data = f"{self.resource}:{self.action}:{json.dumps(self.subject, sort_keys=True)}"
        return hashlib.md5(data.encode()).hexdigest()


class OPAClient:
    """Client for interacting with Open Policy Agent"""

    def __init__(
        self,
        opa_url: str = "http://localhost:8181",
        timeout: float = 5.0,
        cache_ttl: int = 300,  # 5 minutes
        redis_url: Optional[str] = None,
        bundle_name: str = "nova_forge"
    ):
        self.opa_url = opa_url.rstrip('/')
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self.bundle_name = bundle_name
        self.redis_url = redis_url
        self.redis_client: Optional[aioredis.Redis] = None
        self.http_client: Optional[httpx.AsyncClient] = None
        self._health_check_interval = 30
        self._last_health_check: Optional[datetime] = None
        self._is_healthy = False

    async def connect(self) -> None:
        """Initialize connections"""
        # Initialize HTTP client
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            limits=httpx.Limits(max_connections=100)
        )

        # Initialize Redis cache if URL provided
        if self.redis_url:
            try:
                self.redis_client = await aioredis.from_url(
                    self.redis_url,
                    encoding="utf-8",
                    decode_responses=False
                )
                logger.info("Connected to Redis cache for OPA decisions")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis cache: {e}")
                self.redis_client = None

        # Initial health check
        await self.health_check()

    async def disconnect(self) -> None:
        """Close connections"""
        if self.http_client:
            await self.http_client.aclose()

        if self.redis_client:
            await self.redis_client.close()

    async def health_check(self) -> bool:
        """Check OPA server health"""
        try:
            # Check if we need a new health check
            if self._last_health_check:
                elapsed = (datetime.now(datetime.timezone.utc) - self._last_health_check).total_seconds()
                if elapsed < self._health_check_interval:
                    return self._is_healthy

            response = await self.http_client.get(f"{self.opa_url}/health")
            self._is_healthy = response.status_code == 200
            self._last_health_check = datetime.now(datetime.timezone.utc)

            if self._is_healthy:
                logger.debug("OPA server health check passed")
            else:
                logger.warning(f"OPA server health check failed: {response.status_code}")

            return self._is_healthy

        except Exception as e:
            logger.error(f"OPA health check failed: {e}")
            self._is_healthy = False
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def evaluate_policy(
        self,
        policy_path: str,
        input_data: Union[PolicyInput, Dict[str, Any]],
        use_cache: bool = True
    ) -> PolicyDecision:
        """
        Evaluate a policy against input data

        Args:
            policy_path: Path to the policy (e.g., "nova_forge/authz/allow")
            input_data: Input data for evaluation
            use_cache: Whether to use caching

        Returns:
            PolicyDecision with the evaluation result
        """
        # Convert input to dictionary if needed
        if isinstance(input_data, PolicyInput):
            cache_key = f"opa:{input_data.cache_key()}:{policy_path}"
            input_dict = input_data.to_dict()
        else:
            cache_key = f"opa:{hashlib.md5(json.dumps(input_data, sort_keys=True).encode()).hexdigest()}:{policy_path}"
            input_dict = {'input': input_data} if 'input' not in input_data else input_data

        # Check cache if enabled
        if use_cache and self.redis_client:
            cached = await self._get_cached_decision(cache_key)
            if cached:
                cached.cached = True
                return cached

        # Evaluate policy
        try:
            url = f"{self.opa_url}/v1/data/{policy_path}"
            response = await self.http_client.post(
                url,
                json=input_dict,
                headers={'Content-Type': 'application/json'}
            )

            if response.status_code != 200:
                logger.error(f"OPA evaluation failed: {response.status_code} - {response.text}")
                return PolicyDecision(
                    allow=False,
                    decision_id=self._generate_decision_id(),
                    result=None,
                    reasons=[f"Policy evaluation failed: {response.status_code}"]
                )

            result = response.json()
            decision = self._parse_decision(result, policy_path)

            # Cache the decision if enabled
            if use_cache and self.redis_client:
                await self._cache_decision(cache_key, decision)

            return decision

        except Exception as e:
            logger.error(f"Failed to evaluate policy {policy_path}: {e}")
            return PolicyDecision(
                allow=False,
                decision_id=self._generate_decision_id(),
                result=None,
                reasons=[f"Policy evaluation error: {str(e)}"]
            )

    async def evaluate_batch(
        self,
        policy_path: str,
        inputs: List[Union[PolicyInput, Dict[str, Any]]],
        use_cache: bool = True
    ) -> List[PolicyDecision]:
        """
        Evaluate multiple inputs against the same policy

        Args:
            policy_path: Path to the policy
            inputs: List of input data
            use_cache: Whether to use caching

        Returns:
            List of PolicyDecisions
        """
        tasks = [
            self.evaluate_policy(policy_path, input_data, use_cache)
            for input_data in inputs
        ]

        return await asyncio.gather(*tasks)

    async def load_policy(
        self,
        policy_name: str,
        policy_content: str,
        overwrite: bool = False
    ) -> bool:
        """
        Load a Rego policy into OPA

        Args:
            policy_name: Name of the policy
            policy_content: Rego policy content
            overwrite: Whether to overwrite existing policy

        Returns:
            True if successful
        """
        try:
            # Check if policy exists
            if not overwrite:
                existing = await self.get_policy(policy_name)
                if existing:
                    logger.warning(f"Policy {policy_name} already exists")
                    return False

            url = f"{self.opa_url}/v1/policies/{policy_name}"
            response = await self.http_client.put(
                url,
                content=policy_content,
                headers={'Content-Type': 'text/plain'}
            )

            if response.status_code == 200:
                logger.info(f"Successfully loaded policy {policy_name}")
                return True
            else:
                logger.error(f"Failed to load policy: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            logger.error(f"Failed to load policy {policy_name}: {e}")
            return False

    async def get_policy(self, policy_name: str) -> Optional[str]:
        """
        Retrieve a policy from OPA

        Args:
            policy_name: Name of the policy

        Returns:
            Policy content or None if not found
        """
        try:
            url = f"{self.opa_url}/v1/policies/{policy_name}"
            response = await self.http_client.get(url)

            if response.status_code == 200:
                result = response.json()
                return result.get('result', {}).get('raw', '')
            elif response.status_code == 404:
                return None
            else:
                logger.error(f"Failed to get policy: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"Failed to get policy {policy_name}: {e}")
            return None

    async def delete_policy(self, policy_name: str) -> bool:
        """
        Delete a policy from OPA

        Args:
            policy_name: Name of the policy to delete

        Returns:
            True if successful
        """
        try:
            url = f"{self.opa_url}/v1/policies/{policy_name}"
            response = await self.http_client.delete(url)

            if response.status_code in [200, 204]:
                logger.info(f"Successfully deleted policy {policy_name}")
                return True
            else:
                logger.error(f"Failed to delete policy: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Failed to delete policy {policy_name}: {e}")
            return False

    async def list_policies(self) -> List[str]:
        """
        List all loaded policies

        Returns:
            List of policy names
        """
        try:
            url = f"{self.opa_url}/v1/policies"
            response = await self.http_client.get(url)

            if response.status_code == 200:
                result = response.json()
                return result.get('result', [])
            else:
                logger.error(f"Failed to list policies: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to list policies: {e}")
            return []

    async def load_data(
        self,
        path: str,
        data: Dict[str, Any]
    ) -> bool:
        """
        Load data into OPA

        Args:
            path: Data path (e.g., "users", "roles")
            data: Data to load

        Returns:
            True if successful
        """
        try:
            url = f"{self.opa_url}/v1/data/{path}"
            response = await self.http_client.put(
                url,
                json=data,
                headers={'Content-Type': 'application/json'}
            )

            if response.status_code in [200, 204]:
                logger.info(f"Successfully loaded data to {path}")
                return True
            else:
                logger.error(f"Failed to load data: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            logger.error(f"Failed to load data to {path}: {e}")
            return False

    async def query(
        self,
        query: str,
        input_data: Optional[Dict[str, Any]] = None
    ) -> Any:
        """
        Execute an arbitrary Rego query

        Args:
            query: Rego query string
            input_data: Optional input data

        Returns:
            Query result
        """
        try:
            url = f"{self.opa_url}/v1/query"
            payload = {'query': query}
            if input_data:
                payload['input'] = input_data

            response = await self.http_client.post(
                url,
                json=payload,
                headers={'Content-Type': 'application/json'}
            )

            if response.status_code == 200:
                result = response.json()
                return result.get('result', [])
            else:
                logger.error(f"Query failed: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            return None

    async def _get_cached_decision(self, cache_key: str) -> Optional[PolicyDecision]:
        """Get cached policy decision"""
        if not self.redis_client:
            return None

        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                return PolicyDecision(
                    allow=data['allow'],
                    decision_id=data['decision_id'],
                    result=data['result'],
                    reasons=data.get('reasons', []),
                    violations=data.get('violations', []),
                    metadata=data.get('metadata', {}),
                    evaluated_at=datetime.fromisoformat(data['evaluated_at'])
                )
            return None

        except Exception as e:
            logger.error(f"Failed to get cached decision: {e}")
            return None

    async def _cache_decision(self, cache_key: str, decision: PolicyDecision) -> None:
        """Cache policy decision"""
        if not self.redis_client:
            return

        try:
            await self.redis_client.setex(
                cache_key,
                self.cache_ttl,
                json.dumps(decision.to_dict(), default=str)
            )
        except Exception as e:
            logger.error(f"Failed to cache decision: {e}")

    def _parse_decision(self, result: Dict[str, Any], policy_path: str) -> PolicyDecision:
        """Parse OPA response into PolicyDecision"""
        decision_id = self._generate_decision_id()

        # Extract the actual result based on policy path
        path_parts = policy_path.split('/')
        current = result.get('result', {})

        for part in path_parts:
            if isinstance(current, dict):
                current = current.get(part, current)

        # Handle different response formats
        if isinstance(current, bool):
            return PolicyDecision(
                allow=current,
                decision_id=decision_id,
                result=current
            )
        elif isinstance(current, dict):
            return PolicyDecision(
                allow=current.get('allow', False),
                decision_id=decision_id,
                result=current,
                reasons=current.get('reasons', []),
                violations=current.get('violations', []),
                metadata=current.get('metadata', {})
            )
        else:
            # Default to deny if we can't parse the result
            return PolicyDecision(
                allow=False,
                decision_id=decision_id,
                result=current,
                reasons=["Unable to parse policy decision"]
            )

    def _generate_decision_id(self) -> str:
        """Generate unique decision ID"""
        import uuid
        return str(uuid.uuid4())


class OPADecorator:
    """Decorator for policy-based access control"""

    def __init__(self, opa_client: OPAClient):
        self.opa_client = opa_client

    def require_permission(
        self,
        resource: str,
        action: str,
        policy_path: str = "nova_forge/authz/allow"
    ):
        """
        Decorator to enforce policy-based permissions

        Args:
            resource: Resource being accessed
            action: Action being performed
            policy_path: Policy to evaluate
        """
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                # Extract subject from request context
                # This assumes the first argument is a request object
                request = args[0] if args else None
                subject = {}

                if hasattr(request, 'user'):
                    subject = {
                        'id': getattr(request.user, 'id', 'anonymous'),
                        'roles': getattr(request.user, 'roles', []),
                        'attributes': getattr(request.user, 'attributes', {})
                    }

                # Create policy input
                policy_input = PolicyInput(
                    resource=resource,
                    action=action,
                    subject=subject,
                    context={'function': func.__name__}
                )

                # Evaluate policy
                decision = await self.opa_client.evaluate_policy(
                    policy_path,
                    policy_input
                )

                if decision.allow:
                    # Add decision to kwargs for audit logging
                    kwargs['_policy_decision'] = decision
                    return await func(*args, **kwargs)
                else:
                    from fastapi import HTTPException
                    raise HTTPException(
                        status_code=403,
                        detail={
                            'error': 'Permission denied',
                            'reasons': decision.reasons,
                            'violations': decision.violations,
                            'decision_id': decision.decision_id
                        }
                    )

            return wrapper
        return decorator

    def enforce_policy(self, policy_path: str):
        """
        Generic decorator for policy enforcement

        Args:
            policy_path: Policy to evaluate
        """
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                # Extract input from function arguments
                input_data = kwargs.get('policy_input', {})

                # Evaluate policy
                decision = await self.opa_client.evaluate_policy(
                    policy_path,
                    input_data
                )

                if decision.allow:
                    kwargs['_policy_decision'] = decision
                    return await func(*args, **kwargs)
                else:
                    from fastapi import HTTPException
                    raise HTTPException(
                        status_code=403,
                        detail={
                            'error': 'Policy violation',
                            'policy': policy_path,
                            'violations': decision.violations,
                            'decision_id': decision.decision_id
                        }
                    )

            return wrapper
        return decorator


# Global OPA client instance
_opa_client: Optional[OPAClient] = None


async def get_opa_client() -> OPAClient:
    """Get or create global OPA client"""
    global _opa_client

    if _opa_client is None:
        _opa_client = OPAClient()
        await _opa_client.connect()

    return _opa_client


async def shutdown_opa_client() -> None:
    """Shutdown global OPA client"""
    global _opa_client

    if _opa_client:
        await _opa_client.disconnect()
        _opa_client = None