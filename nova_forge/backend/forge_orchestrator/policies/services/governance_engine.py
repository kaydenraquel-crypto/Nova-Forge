"""Governance engine with resource quota management and approval workflows."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from ..models.policy_models import (
    GovernancePolicy,
    ResourceQuota,
    QuotaUsageLog,
    ApprovalWorkflow,
    ApprovalRequest,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.policies.governance")


class QuotaExceededException(Exception):
    """Exception raised when resource quota is exceeded."""

    def __init__(self, quota_name: str, current: float, limit: float, unit: str):
        self.quota_name = quota_name
        self.current = current
        self.limit = limit
        self.unit = unit
        super().__init__(f"Quota '{quota_name}' exceeded: {current}{unit} > {limit}{unit}")


class ResourceQuotaManager:
    """Manages resource quotas and usage tracking."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager

    async def create_quota(
        self,
        name: str,
        description: str,
        scope: str,
        scope_id: str,
        resource_type: str,
        limit_value: float,
        limit_unit: str,
        enforcement_policy: str = "warn"
    ) -> ResourceQuota:
        """Create a new resource quota."""
        with self.session_manager.get_session() as session:
            quota = ResourceQuota(
                name=name,
                description=description,
                scope=scope,
                scope_id=scope_id,
                resource_type=resource_type,
                limit_value=limit_value,
                limit_unit=limit_unit,
                enforcement_policy=enforcement_policy,
            )
            session.add(quota)
            session.commit()
            session.refresh(quota)

            logger.info(f"Created quota: {name} ({limit_value} {limit_unit})")
            return quota

    async def update_quota_usage(
        self,
        quota_id: int,
        usage_amount: float,
        operation_id: str,
        operation_type: str,
        actor_id: str,
        actor_type: str = "user",
        usage_type: str = "increment"
    ) -> Tuple[float, bool]:
        """Update quota usage and return new usage and whether limit was exceeded."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuota).filter(ResourceQuota.id == quota_id).first()

            if not quota:
                raise ValueError(f"Quota {quota_id} not found")

            if not quota.enabled:
                return quota.current_usage, False

            previous_usage = quota.current_usage

            # Calculate new usage
            if usage_type == "increment":
                new_usage = previous_usage + usage_amount
            elif usage_type == "decrement":
                new_usage = max(0, previous_usage - usage_amount)
            elif usage_type == "set":
                new_usage = usage_amount
            else:
                new_usage = previous_usage

            # Check if limit would be exceeded
            limit_exceeded = new_usage > quota.limit_value

            # Apply enforcement policy
            if limit_exceeded:
                if quota.enforcement_policy == "block":
                    raise QuotaExceededException(
                        quota.name, new_usage, quota.limit_value, quota.limit_unit
                    )
                elif quota.enforcement_policy == "throttle":
                    # Implement throttling logic here
                    logger.warning(f"Quota {quota.name} limit exceeded, throttling applied")
                else:  # warn
                    logger.warning(f"Quota {quota.name} limit exceeded: {new_usage} > {quota.limit_value}")

            # Update quota usage
            quota.current_usage = new_usage
            quota.last_usage_update = datetime.now(UTC)

            # Log usage
            usage_log = QuotaUsageLog(
                quota_id=quota_id,
                usage_amount=usage_amount,
                usage_type=usage_type,
                operation_id=operation_id,
                operation_type=operation_type,
                actor_id=actor_id,
                actor_type=actor_type,
                previous_usage=previous_usage,
                new_usage=new_usage,
            )
            session.add(usage_log)
            session.commit()

            # Check alert thresholds
            await self._check_alert_thresholds(session, quota)

            return new_usage, limit_exceeded

    async def check_quota_availability(
        self,
        quota_id: int,
        requested_amount: float
    ) -> Dict[str, Any]:
        """Check if requested amount is available within quota."""
        with self.session_manager.get_session() as session:
            quota = session.query(ResourceQuota).filter(ResourceQuota.id == quota_id).first()

            if not quota:
                return {"available": False, "reason": "Quota not found"}

            if not quota.enabled:
                return {"available": True, "reason": "Quota disabled"}

            potential_usage = quota.current_usage + requested_amount
            available = potential_usage <= quota.limit_value

            return {
                "available": available,
                "current_usage": quota.current_usage,
                "limit": quota.limit_value,
                "requested": requested_amount,
                "potential_usage": potential_usage,
                "remaining": max(0, quota.limit_value - quota.current_usage),
                "unit": quota.limit_unit,
                "enforcement_policy": quota.enforcement_policy,
            }

    async def get_quota_usage_summary(
        self,
        scope: Optional[str] = None,
        scope_id: Optional[str] = None,
        resource_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get quota usage summary."""
        with self.session_manager.get_session() as session:
            query = session.query(ResourceQuota)

            if scope:
                query = query.filter(ResourceQuota.scope == scope)
            if scope_id:
                query = query.filter(ResourceQuota.scope_id == scope_id)
            if resource_type:
                query = query.filter(ResourceQuota.resource_type == resource_type)

            quotas = query.all()

            return [
                {
                    "id": quota.id,
                    "name": quota.name,
                    "scope": quota.scope,
                    "scope_id": quota.scope_id,
                    "resource_type": quota.resource_type,
                    "current_usage": quota.current_usage,
                    "limit": quota.limit_value,
                    "unit": quota.limit_unit,
                    "utilization": quota.current_usage / quota.limit_value if quota.limit_value > 0 else 0,
                    "enforcement_policy": quota.enforcement_policy,
                    "enabled": quota.enabled,
                    "last_updated": quota.last_usage_update.isoformat() if quota.last_usage_update else None,
                }
                for quota in quotas
            ]

    async def reset_quota(self, quota_id: int, reset_value: float = 0.0) -> bool:
        """Reset quota usage to specified value."""
        try:
            await self.update_quota_usage(
                quota_id=quota_id,
                usage_amount=reset_value,
                operation_id=str(uuid4()),
                operation_type="reset",
                actor_id="system",
                actor_type="system",
                usage_type="set"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to reset quota {quota_id}: {e}")
            return False

    async def _check_alert_thresholds(self, session: Session, quota: ResourceQuota):
        """Check if quota usage has crossed alert thresholds."""
        if not quota.alerts_enabled or not quota.alert_thresholds:
            return

        utilization = quota.current_usage / quota.limit_value if quota.limit_value > 0 else 0

        for threshold in quota.alert_thresholds:
            if utilization >= threshold:
                # Emit alert (would integrate with alerting system)
                logger.warning(
                    f"Quota alert: {quota.name} is at {utilization:.1%} "
                    f"({quota.current_usage} {quota.limit_unit}), threshold: {threshold:.1%}"
                )


class ApprovalWorkflowManager:
    """Manages approval workflows for governance policies."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager

    async def create_workflow(
        self,
        name: str,
        description: str,
        workflow_type: str,
        trigger_conditions: Dict[str, Any],
        approval_steps: List[Dict[str, Any]],
        auto_approval_rules: Dict[str, Any] = None,
        timeout_hours: int = 72
    ) -> ApprovalWorkflow:
        """Create a new approval workflow."""
        with self.session_manager.get_session() as session:
            workflow = ApprovalWorkflow(
                workflow_id=str(uuid4()),
                name=name,
                description=description,
                workflow_type=workflow_type,
                trigger_conditions=trigger_conditions,
                approval_steps=approval_steps,
                auto_approval_rules=auto_approval_rules or {},
                timeout_hours=timeout_hours,
            )
            session.add(workflow)
            session.commit()
            session.refresh(workflow)

            logger.info(f"Created approval workflow: {name}")
            return workflow

    async def submit_approval_request(
        self,
        workflow_id: str,
        requester_id: str,
        requester_type: str,
        request_type: str,
        request_data: Dict[str, Any]
    ) -> ApprovalRequest:
        """Submit a new approval request."""
        with self.session_manager.get_session() as session:
            workflow = session.query(ApprovalWorkflow).filter(
                ApprovalWorkflow.workflow_id == workflow_id
            ).first()

            if not workflow:
                raise ValueError(f"Workflow {workflow_id} not found")

            # Check if auto-approval applies
            auto_approved = await self._check_auto_approval(workflow, request_data)

            request = ApprovalRequest(
                request_id=str(uuid4()),
                workflow_id=workflow_id,
                requester_id=requester_id,
                requester_type=requester_type,
                request_type=request_type,
                request_data=request_data,
                status="approved" if auto_approved else "pending",
                expires_at=datetime.now(UTC) + timedelta(hours=workflow.timeout_hours),
                completed_at=datetime.now(UTC) if auto_approved else None,
            )
            session.add(request)
            session.commit()
            session.refresh(request)

            logger.info(f"Submitted approval request: {request.request_id}")

            if auto_approved:
                logger.info(f"Request {request.request_id} auto-approved")

            return request

    async def approve_request(
        self,
        request_id: str,
        approver_id: str,
        approver_type: str,
        comments: str = ""
    ) -> bool:
        """Approve an approval request."""
        with self.session_manager.get_session() as session:
            request = session.query(ApprovalRequest).filter(
                ApprovalRequest.request_id == request_id
            ).first()

            if not request:
                return False

            if request.status != "pending":
                return False

            # Add approval
            approval = {
                "approver_id": approver_id,
                "approver_type": approver_type,
                "approved_at": datetime.now(UTC).isoformat(),
                "comments": comments,
                "step": request.current_step,
            }
            request.approvals.append(approval)

            # Check if all required approvals are received
            workflow = session.query(ApprovalWorkflow).filter(
                ApprovalWorkflow.workflow_id == request.workflow_id
            ).first()

            if await self._is_fully_approved(request, workflow):
                request.status = "approved"
                request.completed_at = datetime.now(UTC)
                logger.info(f"Request {request_id} fully approved")
            else:
                request.current_step += 1

            session.commit()
            return True

    async def reject_request(
        self,
        request_id: str,
        rejector_id: str,
        rejector_type: str,
        reason: str = ""
    ) -> bool:
        """Reject an approval request."""
        with self.session_manager.get_session() as session:
            request = session.query(ApprovalRequest).filter(
                ApprovalRequest.request_id == request_id
            ).first()

            if not request:
                return False

            if request.status != "pending":
                return False

            # Add rejection
            rejection = {
                "rejector_id": rejector_id,
                "rejector_type": rejector_type,
                "rejected_at": datetime.now(UTC).isoformat(),
                "reason": reason,
                "step": request.current_step,
            }
            request.rejections.append(rejection)
            request.status = "rejected"
            request.completed_at = datetime.now(UTC)

            session.commit()
            logger.info(f"Request {request_id} rejected by {rejector_id}")
            return True

    async def get_pending_requests(
        self,
        approver_id: Optional[str] = None,
        workflow_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get pending approval requests."""
        with self.session_manager.get_session() as session:
            query = session.query(ApprovalRequest).filter(
                ApprovalRequest.status == "pending",
                ApprovalRequest.expires_at > datetime.now(UTC)
            )

            if workflow_type:
                query = query.join(ApprovalWorkflow).filter(
                    ApprovalWorkflow.workflow_type == workflow_type
                )

            requests = query.order_by(ApprovalRequest.created_at).all()

            # Filter by approver if specified
            if approver_id:
                filtered_requests = []
                for request in requests:
                    workflow = session.query(ApprovalWorkflow).filter(
                        ApprovalWorkflow.workflow_id == request.workflow_id
                    ).first()

                    if await self._can_approve(request, workflow, approver_id):
                        filtered_requests.append(request)
                requests = filtered_requests

            return [
                {
                    "request_id": request.request_id,
                    "workflow_id": request.workflow_id,
                    "requester_id": request.requester_id,
                    "request_type": request.request_type,
                    "request_data": request.request_data,
                    "current_step": request.current_step,
                    "created_at": request.created_at.isoformat(),
                    "expires_at": request.expires_at.isoformat(),
                    "approvals_count": len(request.approvals),
                    "rejections_count": len(request.rejections),
                }
                for request in requests
            ]

    async def _check_auto_approval(
        self,
        workflow: ApprovalWorkflow,
        request_data: Dict[str, Any]
    ) -> bool:
        """Check if request qualifies for auto-approval."""
        auto_rules = workflow.auto_approval_rules

        if not auto_rules:
            return False

        # Implement auto-approval logic based on rules
        # This is a simplified example
        if "max_amount" in auto_rules:
            amount = request_data.get("amount", 0)
            if amount <= auto_rules["max_amount"]:
                return True

        if "trusted_requesters" in auto_rules:
            requester = request_data.get("requester_id")
            if requester in auto_rules["trusted_requesters"]:
                return True

        return False

    async def _is_fully_approved(
        self,
        request: ApprovalRequest,
        workflow: ApprovalWorkflow
    ) -> bool:
        """Check if request has all required approvals."""
        required_steps = len(workflow.approval_steps)
        return len(request.approvals) >= required_steps

    async def _can_approve(
        self,
        request: ApprovalRequest,
        workflow: ApprovalWorkflow,
        approver_id: str
    ) -> bool:
        """Check if approver can approve current step."""
        if request.current_step >= len(workflow.approval_steps):
            return False

        current_step = workflow.approval_steps[request.current_step]
        eligible_approvers = current_step.get("approvers", [])

        return approver_id in eligible_approvers or not eligible_approvers


class GovernanceEngine:
    """Main governance engine coordinating policies, quotas, and workflows."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.quota_manager = ResourceQuotaManager(session_manager)
        self.workflow_manager = ApprovalWorkflowManager(session_manager)

    async def create_governance_policy(
        self,
        name: str,
        description: str,
        governance_type: str,
        scope: str,
        target_resources: List[str],
        rules: Dict[str, Any],
        thresholds: Dict[str, Any] = None,
        enforcement_level: str = "warn"
    ) -> GovernancePolicy:
        """Create a new governance policy."""
        with self.session_manager.get_session() as session:
            policy = GovernancePolicy(
                name=name,
                description=description,
                governance_type=governance_type,
                scope=scope,
                target_resources=target_resources,
                rules=rules,
                thresholds=thresholds or {},
                enforcement_level=enforcement_level,
            )
            session.add(policy)
            session.commit()
            session.refresh(policy)

            logger.info(f"Created governance policy: {name}")
            return policy

    async def evaluate_governance_policy(
        self,
        policy_id: int,
        resource_id: str,
        operation: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Evaluate a governance policy against a resource operation."""
        with self.session_manager.get_session() as session:
            policy = session.query(GovernancePolicy).filter(
                GovernancePolicy.id == policy_id
            ).first()

            if not policy or not policy.enabled:
                return {"allow": True, "reason": "Policy not found or disabled"}

            # Evaluate policy rules
            evaluation_result = await self._evaluate_policy_rules(
                policy, resource_id, operation, context
            )

            # Apply enforcement level
            if not evaluation_result["compliant"]:
                if policy.enforcement_level == "block":
                    return {
                        "allow": False,
                        "reason": "Governance policy violation",
                        "violations": evaluation_result["violations"],
                        "enforcement_level": policy.enforcement_level,
                    }
                elif policy.enforcement_level == "warn":
                    logger.warning(
                        f"Governance policy {policy.name} violation: {evaluation_result['violations']}"
                    )
                    return {
                        "allow": True,
                        "warnings": evaluation_result["violations"],
                        "enforcement_level": policy.enforcement_level,
                    }

            return {"allow": True, "compliant": True}

    async def enforce_resource_quotas(
        self,
        operation: str,
        resource_type: str,
        amount: float,
        actor_id: str,
        scope: str = "user",
        scope_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enforce resource quotas for an operation."""
        if scope_id is None:
            scope_id = actor_id

        # Find applicable quotas
        with self.session_manager.get_session() as session:
            quotas = session.query(ResourceQuota).filter(
                and_(
                    ResourceQuota.scope == scope,
                    ResourceQuota.scope_id == scope_id,
                    ResourceQuota.resource_type == resource_type,
                    ResourceQuota.enabled == True
                )
            ).all()

            results = []

            for quota in quotas:
                try:
                    # Check availability first
                    availability = await self.quota_manager.check_quota_availability(
                        quota.id, amount
                    )

                    if not availability["available"]:
                        if quota.enforcement_policy == "block":
                            return {
                                "allowed": False,
                                "reason": f"Quota exceeded: {quota.name}",
                                "quota_details": availability,
                            }

                    # Update usage
                    new_usage, exceeded = await self.quota_manager.update_quota_usage(
                        quota_id=quota.id,
                        usage_amount=amount,
                        operation_id=str(uuid4()),
                        operation_type=operation,
                        actor_id=actor_id,
                    )

                    results.append({
                        "quota_name": quota.name,
                        "previous_usage": availability["current_usage"],
                        "new_usage": new_usage,
                        "limit": quota.limit_value,
                        "exceeded": exceeded,
                        "enforcement_policy": quota.enforcement_policy,
                    })

                except QuotaExceededException as e:
                    return {
                        "allowed": False,
                        "reason": str(e),
                        "quota_name": e.quota_name,
                    }

            return {"allowed": True, "quota_updates": results}

    async def get_governance_dashboard(self) -> Dict[str, Any]:
        """Get governance dashboard data."""
        with self.session_manager.get_session() as session:
            # Policy statistics
            total_policies = session.query(GovernancePolicy).count()
            active_policies = session.query(GovernancePolicy).filter(
                GovernancePolicy.enabled == True
            ).count()

            # Quota statistics
            total_quotas = session.query(ResourceQuota).count()
            quota_utilization = session.query(
                func.avg(ResourceQuota.current_usage / ResourceQuota.limit_value)
            ).filter(ResourceQuota.limit_value > 0).scalar() or 0

            # Approval statistics
            pending_approvals = session.query(ApprovalRequest).filter(
                ApprovalRequest.status == "pending"
            ).count()

            return {
                "policies": {
                    "total": total_policies,
                    "active": active_policies,
                    "disabled": total_policies - active_policies,
                },
                "quotas": {
                    "total": total_quotas,
                    "average_utilization": float(quota_utilization),
                },
                "approvals": {
                    "pending": pending_approvals,
                },
                "timestamp": datetime.now(UTC).isoformat(),
            }

    async def _evaluate_policy_rules(
        self,
        policy: GovernancePolicy,
        resource_id: str,
        operation: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Evaluate policy rules against resource operation."""
        violations = []
        compliant = True

        rules = policy.rules
        thresholds = policy.thresholds

        # Example rule evaluation (would be extended based on rule types)
        if "max_file_size" in rules:
            file_size = context.get("file_size", 0)
            max_size = rules["max_file_size"]
            if file_size > max_size:
                violations.append(f"File size {file_size} exceeds limit {max_size}")
                compliant = False

        if "allowed_operations" in rules:
            allowed_ops = rules["allowed_operations"]
            if operation not in allowed_ops:
                violations.append(f"Operation {operation} not allowed")
                compliant = False

        if "resource_tags" in rules:
            required_tags = rules["resource_tags"]
            resource_tags = context.get("tags", [])
            missing_tags = set(required_tags) - set(resource_tags)
            if missing_tags:
                violations.append(f"Missing required tags: {missing_tags}")
                compliant = False

        return {
            "compliant": compliant,
            "violations": violations,
            "evaluated_rules": list(rules.keys()),
        }