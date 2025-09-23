"""OPA service wrapper for enhanced policy management."""

from __future__ import annotations

import logging
from datetime import datetime, UTC
from typing import Any, Dict, List, Optional, Union
from uuid import uuid4

from sqlalchemy.orm import Session

from ..opa_integration import OPAClient, PolicyInput, PolicyDecision
from ..models.policy_models import (
    PolicyDefinition,
    PolicyEvaluation,
    PolicyAudit,
    PolicyData,
    PolicyStatus,
    PolicyType,
    EvaluationResult
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.policies.opa_service")


class OPAService:
    """Enhanced OPA service with database integration and audit logging."""

    def __init__(
        self,
        opa_client: OPAClient,
        session_manager: Optional[ForgeSessionManager] = None
    ):
        self.opa_client = opa_client
        self.session_manager = session_manager

    async def create_policy(
        self,
        name: str,
        content: str,
        description: str = "",
        tags: List[str] = None,
        enabled: bool = True,
        author: str = "system",
        policy_type: PolicyType = PolicyType.AUTHORIZATION
    ) -> bool:
        """Create a new policy with database tracking."""
        try:
            # Load policy into OPA
            success = await self.opa_client.load_policy(name, content)

            if success and self.session_manager:
                # Store in database
                with self.session_manager.get_session() as session:
                    policy = PolicyDefinition(
                        name=name,
                        description=description,
                        policy_type=policy_type,
                        status=PolicyStatus.ACTIVE if enabled else PolicyStatus.DRAFT,
                        rego_content=content,
                        tags=tags or [],
                        author=author,
                        activated_at=datetime.now(UTC) if enabled else None,
                    )
                    session.add(policy)
                    session.commit()

                    # Audit log
                    await self._log_audit(
                        session=session,
                        policy_id=policy.id,
                        policy_name=name,
                        operation="create",
                        operation_data={"enabled": enabled, "tags": tags},
                        actor_id=author,
                        result="success"
                    )

            return success

        except Exception as e:
            logger.error(f"Failed to create policy {name}: {e}")
            if self.session_manager:
                with self.session_manager.get_session() as session:
                    await self._log_audit(
                        session=session,
                        policy_name=name,
                        operation="create",
                        operation_data={"error": str(e)},
                        actor_id=author,
                        result="failure",
                        error_message=str(e)
                    )
            return False

    async def update_policy(
        self,
        name: str,
        description: Optional[str] = None,
        content: Optional[str] = None,
        tags: Optional[List[str]] = None,
        enabled: Optional[bool] = None
    ) -> bool:
        """Update an existing policy."""
        try:
            if self.session_manager:
                with self.session_manager.get_session() as session:
                    policy = session.query(PolicyDefinition).filter(
                        PolicyDefinition.name == name
                    ).first()

                    if not policy:
                        return False

                    # Update fields
                    if description is not None:
                        policy.description = description
                    if tags is not None:
                        policy.tags = tags
                    if enabled is not None:
                        policy.status = PolicyStatus.ACTIVE if enabled else PolicyStatus.DISABLED

                    if content is not None:
                        # Update policy content in OPA
                        success = await self.opa_client.load_policy(name, content, overwrite=True)
                        if success:
                            policy.rego_content = content
                            policy.updated_at = datetime.now(UTC)
                        else:
                            return False

                    session.commit()

                    # Audit log
                    await self._log_audit(
                        session=session,
                        policy_id=policy.id,
                        policy_name=name,
                        operation="update",
                        operation_data={
                            "description": description,
                            "content_updated": content is not None,
                            "tags": tags,
                            "enabled": enabled
                        },
                        actor_id="system",
                        result="success"
                    )

                    return True
            else:
                # Update only in OPA if no database integration
                if content is not None:
                    return await self.opa_client.load_policy(name, content, overwrite=True)
                return True

        except Exception as e:
            logger.error(f"Failed to update policy {name}: {e}")
            return False

    async def delete_policy(self, name: str) -> bool:
        """Delete a policy from OPA and database."""
        try:
            # Delete from OPA
            success = await self.opa_client.delete_policy(name)

            if success and self.session_manager:
                with self.session_manager.get_session() as session:
                    policy = session.query(PolicyDefinition).filter(
                        PolicyDefinition.name == name
                    ).first()

                    if policy:
                        policy.status = PolicyStatus.ARCHIVED
                        policy.deactivated_at = datetime.now(UTC)
                        session.commit()

                        # Audit log
                        await self._log_audit(
                            session=session,
                            policy_id=policy.id,
                            policy_name=name,
                            operation="delete",
                            operation_data={},
                            actor_id="system",
                            result="success"
                        )

            return success

        except Exception as e:
            logger.error(f"Failed to delete policy {name}: {e}")
            return False

    async def get_policy(self, name: str) -> Optional[Dict[str, Any]]:
        """Get policy details from database and OPA."""
        try:
            if self.session_manager:
                with self.session_manager.get_session() as session:
                    policy = session.query(PolicyDefinition).filter(
                        PolicyDefinition.name == name
                    ).first()

                    if policy:
                        return {
                            "id": policy.id,
                            "name": policy.name,
                            "description": policy.description,
                            "policy_type": policy.policy_type,
                            "status": policy.status,
                            "version": policy.version,
                            "content": policy.rego_content,
                            "dsl_content": policy.dsl_content,
                            "tags": policy.tags,
                            "metadata": policy.metadata,
                            "author": policy.author,
                            "created_at": policy.created_at.isoformat(),
                            "updated_at": policy.updated_at.isoformat(),
                        }
            else:
                # Get from OPA only
                content = await self.opa_client.get_policy(name)
                if content:
                    return {
                        "name": name,
                        "content": content,
                        "source": "opa_only"
                    }

            return None

        except Exception as e:
            logger.error(f"Failed to get policy {name}: {e}")
            return None

    async def list_policies(self) -> List[Dict[str, Any]]:
        """List all policies."""
        try:
            if self.session_manager:
                with self.session_manager.get_session() as session:
                    policies = session.query(PolicyDefinition).filter(
                        PolicyDefinition.status != PolicyStatus.ARCHIVED
                    ).all()

                    return [
                        {
                            "id": policy.id,
                            "name": policy.name,
                            "description": policy.description,
                            "policy_type": policy.policy_type,
                            "status": policy.status,
                            "version": policy.version,
                            "tags": policy.tags,
                            "author": policy.author,
                            "created_at": policy.created_at.isoformat(),
                            "updated_at": policy.updated_at.isoformat(),
                        }
                        for policy in policies
                    ]
            else:
                # Get from OPA only
                policy_names = await self.opa_client.list_policies()
                return [{"name": name, "source": "opa_only"} for name in policy_names]

        except Exception as e:
            logger.error(f"Failed to list policies: {e}")
            return []

    async def evaluate_policy(
        self,
        policy_path: str,
        input_data: Union[PolicyInput, Dict[str, Any]],
        use_cache: bool = True
    ) -> PolicyDecision:
        """Evaluate policy with audit logging."""
        start_time = datetime.now(UTC)

        try:
            # Evaluate policy
            decision = await self.opa_client.evaluate_policy(
                policy_path, input_data, use_cache
            )

            # Log evaluation if database integration is available
            if self.session_manager:
                with self.session_manager.get_session() as session:
                    execution_time = (datetime.now(UTC) - start_time).total_seconds() * 1000

                    # Extract input details
                    if isinstance(input_data, PolicyInput):
                        resource = input_data.resource
                        action = input_data.action
                        subject_id = input_data.subject.get("id", "unknown")
                        subject_type = input_data.subject.get("type", "user")
                    else:
                        input_dict = input_data.get("input", input_data)
                        resource = input_dict.get("resource", "unknown")
                        action = input_dict.get("action", "unknown")
                        subject = input_dict.get("subject", {})
                        subject_id = subject.get("id", "unknown")
                        subject_type = subject.get("type", "user")

                    # Find policy in database
                    policy_name = policy_path.split("/")[-1]
                    policy = session.query(PolicyDefinition).filter(
                        PolicyDefinition.name == policy_name
                    ).first()

                    evaluation = PolicyEvaluation(
                        evaluation_id=str(uuid4()),
                        policy_id=policy.id if policy else None,
                        policy_name=policy_name,
                        policy_version=policy.version if policy else "unknown",
                        resource=resource,
                        action=action,
                        subject_id=subject_id,
                        subject_type=subject_type,
                        result=EvaluationResult.ALLOW if decision.allow else EvaluationResult.DENY,
                        decision_data=decision.to_dict(),
                        reasons=decision.reasons,
                        violations=decision.violations,
                        execution_time_ms=execution_time,
                        cached=decision.cached,
                        context=input_data.context if isinstance(input_data, PolicyInput) else {},
                    )
                    session.add(evaluation)
                    session.commit()

            return decision

        except Exception as e:
            logger.error(f"Failed to evaluate policy {policy_path}: {e}")
            # Return deny decision on error
            return PolicyDecision(
                allow=False,
                decision_id=str(uuid4()),
                result=None,
                reasons=[f"Evaluation error: {str(e)}"]
            )

    async def evaluate_policy_batch(
        self,
        policy_path: str,
        inputs: List[Union[PolicyInput, Dict[str, Any]]],
        use_cache: bool = True
    ) -> List[PolicyDecision]:
        """Evaluate policy against multiple inputs."""
        return await self.opa_client.evaluate_batch(policy_path, inputs, use_cache)

    async def load_data(self, path: str, data: Dict[str, Any]) -> bool:
        """Load data into OPA with database tracking."""
        try:
            success = await self.opa_client.load_data(path, data)

            if success and self.session_manager:
                with self.session_manager.get_session() as session:
                    # Store data metadata
                    import hashlib
                    import json

                    data_json = json.dumps(data, sort_keys=True)
                    checksum = hashlib.sha256(data_json.encode()).hexdigest()

                    policy_data = PolicyData(
                        data_path=path,
                        data_type=path.split("/")[0] if "/" in path else path,
                        data_content=data,
                        checksum=checksum,
                        description=f"Policy data for {path}"
                    )
                    session.merge(policy_data)  # Use merge to handle duplicates
                    session.commit()

            return success

        except Exception as e:
            logger.error(f"Failed to load data to {path}: {e}")
            return False

    async def get_data(self, path: str) -> Optional[Dict[str, Any]]:
        """Get data from OPA or database."""
        try:
            # For now, just query OPA directly
            # Could be enhanced to query database first
            result = await self.opa_client.query(f"data.{path}")
            return result

        except Exception as e:
            logger.error(f"Failed to get data from {path}: {e}")
            return None

    async def execute_query(
        self,
        query: str,
        input_data: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Execute arbitrary Rego query."""
        return await self.opa_client.query(query, input_data)

    async def health_check(self) -> bool:
        """Check OPA health status."""
        return await self.opa_client.health_check()

    async def get_metrics(self) -> Dict[str, Any]:
        """Get policy evaluation metrics."""
        metrics = {
            "opa_healthy": await self.health_check(),
            "total_evaluations": 0,
            "cache_hit_ratio": 0.0,
        }

        if self.session_manager:
            try:
                with self.session_manager.get_session() as session:
                    # Get evaluation statistics
                    total_evals = session.query(PolicyEvaluation).count()
                    cached_evals = session.query(PolicyEvaluation).filter(
                        PolicyEvaluation.cached == True
                    ).count()

                    metrics.update({
                        "total_evaluations": total_evals,
                        "cache_hit_ratio": cached_evals / max(total_evals, 1),
                        "policies_count": session.query(PolicyDefinition).filter(
                            PolicyDefinition.status == PolicyStatus.ACTIVE
                        ).count(),
                    })

            except Exception as e:
                logger.error(f"Failed to get metrics from database: {e}")

        return metrics

    async def _log_audit(
        self,
        session: Session,
        operation: str,
        actor_id: str,
        result: str,
        policy_id: Optional[int] = None,
        policy_name: Optional[str] = None,
        operation_data: Dict[str, Any] = None,
        error_message: Optional[str] = None,
        resource_type: str = "policy",
        resource_id: str = ""
    ) -> None:
        """Log audit event."""
        try:
            audit = PolicyAudit(
                audit_id=str(uuid4()),
                policy_id=policy_id,
                policy_name=policy_name,
                operation=operation,
                operation_data=operation_data or {},
                actor_id=actor_id,
                actor_type="user",  # Could be enhanced to detect actor type
                resource_type=resource_type,
                resource_id=resource_id or policy_name or "",
                result=result,
                error_message=error_message,
            )
            session.add(audit)

        except Exception as e:
            logger.error(f"Failed to log audit event: {e}")