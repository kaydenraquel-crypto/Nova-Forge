"""Policy management API routes for Nova Forge."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from pydantic import BaseModel, Field

from ..opa_integration import OPAClient, PolicyInput, get_opa_client
from ..services.opa_service import OPAService
from ..services.policy_dsl import PolicyDSLService
from ..models.policy_models import PolicyDefinition, PolicyEvaluation

logger = logging.getLogger("nova_forge.policies.api")

router = APIRouter(prefix="/api/v1/policies", tags=["policies", "governance", "opa"])


# Request/Response Models
class PolicyCreateRequest(BaseModel):
    """Request model for creating a policy."""
    name: str = Field(..., description="Policy name")
    description: str = Field(..., description="Policy description")
    content: str = Field(..., description="Rego policy content")
    tags: List[str] = Field(default_factory=list, description="Policy tags")
    enabled: bool = Field(default=True, description="Whether policy is enabled")


class PolicyUpdateRequest(BaseModel):
    """Request model for updating a policy."""
    description: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[List[str]] = None
    enabled: Optional[bool] = None


class PolicyEvaluationRequest(BaseModel):
    """Request model for policy evaluation."""
    policy_path: str = Field(..., description="Policy path to evaluate")
    resource: str = Field(..., description="Resource being accessed")
    action: str = Field(..., description="Action being performed")
    subject: Dict[str, Any] = Field(..., description="Subject performing the action")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="Resource attributes")


class PolicyEvaluationResponse(BaseModel):
    """Response model for policy evaluation."""
    allow: bool
    decision_id: str
    result: Any
    reasons: List[str] = Field(default_factory=list)
    violations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    cached: bool = False


class PolicyDataRequest(BaseModel):
    """Request model for loading policy data."""
    path: str = Field(..., description="Data path")
    data: Dict[str, Any] = Field(..., description="Data to load")


class PolicyQueryRequest(BaseModel):
    """Request model for policy queries."""
    query: str = Field(..., description="Rego query")
    input_data: Optional[Dict[str, Any]] = Field(None, description="Input data for query")


# Dependencies
async def get_opa_service() -> OPAService:
    """Get OPA service instance."""
    opa_client = await get_opa_client()
    return OPAService(opa_client)


async def get_policy_dsl_service() -> PolicyDSLService:
    """Get Policy DSL service instance."""
    return PolicyDSLService()


# Policy CRUD Operations
@router.post("/", status_code=201)
async def create_policy(
    policy_request: PolicyCreateRequest,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Create a new policy."""
    try:
        success = await opa_service.create_policy(
            name=policy_request.name,
            content=policy_request.content,
            description=policy_request.description,
            tags=policy_request.tags,
            enabled=policy_request.enabled
        )

        if success:
            return {
                "status": "created",
                "policy_name": policy_request.name,
                "message": f"Policy '{policy_request.name}' created successfully"
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to create policy")

    except Exception as e:
        logger.error(f"Error creating policy: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating policy: {str(e)}")


@router.get("/", response_model=List[Dict[str, Any]])
async def list_policies(
    tags: Optional[List[str]] = Query(None, description="Filter by tags"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled status"),
    opa_service: OPAService = Depends(get_opa_service)
) -> List[Dict[str, Any]]:
    """List all policies."""
    try:
        policies = await opa_service.list_policies()

        # Apply filters
        if tags:
            policies = [p for p in policies if any(tag in p.get('tags', []) for tag in tags)]

        if enabled is not None:
            policies = [p for p in policies if p.get('enabled') == enabled]

        return policies

    except Exception as e:
        logger.error(f"Error listing policies: {e}")
        raise HTTPException(status_code=500, detail=f"Error listing policies: {str(e)}")


@router.get("/{policy_name}")
async def get_policy(
    policy_name: str,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Get a specific policy."""
    try:
        policy = await opa_service.get_policy(policy_name)

        if not policy:
            raise HTTPException(status_code=404, detail=f"Policy '{policy_name}' not found")

        return policy

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting policy: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting policy: {str(e)}")


@router.put("/{policy_name}")
async def update_policy(
    policy_name: str,
    policy_request: PolicyUpdateRequest,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Update an existing policy."""
    try:
        success = await opa_service.update_policy(
            name=policy_name,
            description=policy_request.description,
            content=policy_request.content,
            tags=policy_request.tags,
            enabled=policy_request.enabled
        )

        if success:
            return {
                "status": "updated",
                "policy_name": policy_name,
                "message": f"Policy '{policy_name}' updated successfully"
            }
        else:
            raise HTTPException(status_code=404, detail=f"Policy '{policy_name}' not found")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating policy: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating policy: {str(e)}")


@router.delete("/{policy_name}")
async def delete_policy(
    policy_name: str,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Delete a policy."""
    try:
        success = await opa_service.delete_policy(policy_name)

        if success:
            return {
                "status": "deleted",
                "policy_name": policy_name,
                "message": f"Policy '{policy_name}' deleted successfully"
            }
        else:
            raise HTTPException(status_code=404, detail=f"Policy '{policy_name}' not found")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting policy: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting policy: {str(e)}")


# Policy Evaluation
@router.post("/evaluate", response_model=PolicyEvaluationResponse)
async def evaluate_policy(
    evaluation_request: PolicyEvaluationRequest,
    use_cache: bool = Query(True, description="Use cached results if available"),
    opa_service: OPAService = Depends(get_opa_service)
) -> PolicyEvaluationResponse:
    """Evaluate a policy against input data."""
    try:
        policy_input = PolicyInput(
            resource=evaluation_request.resource,
            action=evaluation_request.action,
            subject=evaluation_request.subject,
            context=evaluation_request.context,
            attributes=evaluation_request.attributes
        )

        decision = await opa_service.evaluate_policy(
            policy_path=evaluation_request.policy_path,
            input_data=policy_input,
            use_cache=use_cache
        )

        return PolicyEvaluationResponse(
            allow=decision.allow,
            decision_id=decision.decision_id,
            result=decision.result,
            reasons=decision.reasons,
            violations=decision.violations,
            metadata=decision.metadata,
            cached=decision.cached
        )

    except Exception as e:
        logger.error(f"Error evaluating policy: {e}")
        raise HTTPException(status_code=500, detail=f"Error evaluating policy: {str(e)}")


@router.post("/evaluate/batch")
async def evaluate_policy_batch(
    policy_path: str,
    evaluations: List[PolicyEvaluationRequest],
    use_cache: bool = Query(True, description="Use cached results if available"),
    opa_service: OPAService = Depends(get_opa_service)
) -> List[PolicyEvaluationResponse]:
    """Evaluate a policy against multiple inputs."""
    try:
        policy_inputs = [
            PolicyInput(
                resource=req.resource,
                action=req.action,
                subject=req.subject,
                context=req.context,
                attributes=req.attributes
            )
            for req in evaluations
        ]

        decisions = await opa_service.evaluate_policy_batch(
            policy_path=policy_path,
            inputs=policy_inputs,
            use_cache=use_cache
        )

        return [
            PolicyEvaluationResponse(
                allow=decision.allow,
                decision_id=decision.decision_id,
                result=decision.result,
                reasons=decision.reasons,
                violations=decision.violations,
                metadata=decision.metadata,
                cached=decision.cached
            )
            for decision in decisions
        ]

    except Exception as e:
        logger.error(f"Error evaluating policy batch: {e}")
        raise HTTPException(status_code=500, detail=f"Error evaluating policy batch: {str(e)}")


# Data Management
@router.post("/data")
async def load_policy_data(
    data_request: PolicyDataRequest,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Load data into OPA."""
    try:
        success = await opa_service.load_data(
            path=data_request.path,
            data=data_request.data
        )

        if success:
            return {
                "status": "loaded",
                "path": data_request.path,
                "message": f"Data loaded to '{data_request.path}' successfully"
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to load data")

    except Exception as e:
        logger.error(f"Error loading policy data: {e}")
        raise HTTPException(status_code=500, detail=f"Error loading policy data: {str(e)}")


@router.get("/data/{path:path}")
async def get_policy_data(
    path: str,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Get data from OPA."""
    try:
        data = await opa_service.get_data(path)

        return {
            "path": path,
            "data": data,
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Error getting policy data: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting policy data: {str(e)}")


# Query Operations
@router.post("/query")
async def execute_policy_query(
    query_request: PolicyQueryRequest,
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Execute a Rego query."""
    try:
        result = await opa_service.execute_query(
            query=query_request.query,
            input_data=query_request.input_data
        )

        return {
            "query": query_request.query,
            "result": result,
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Error executing query: {e}")
        raise HTTPException(status_code=500, detail=f"Error executing query: {str(e)}")


# Policy Upload/Download
@router.post("/upload")
async def upload_policy_bundle(
    file: UploadFile = File(..., description="Policy bundle file"),
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Upload a policy bundle."""
    try:
        content = await file.read()

        # Process bundle based on file type
        if file.filename.endswith('.rego'):
            # Single Rego file
            policy_name = file.filename.replace('.rego', '')
            success = await opa_service.create_policy(
                name=policy_name,
                content=content.decode('utf-8'),
                description=f"Uploaded policy from {file.filename}"
            )

            if success:
                return {
                    "status": "uploaded",
                    "type": "single_policy",
                    "policy_name": policy_name,
                    "filename": file.filename
                }
        else:
            # Handle other bundle formats (zip, tar.gz, etc.)
            return {
                "status": "error",
                "message": "Unsupported file format. Only .rego files are currently supported."
            }

    except Exception as e:
        logger.error(f"Error uploading policy bundle: {e}")
        raise HTTPException(status_code=500, detail=f"Error uploading policy bundle: {str(e)}")


# DSL Operations
@router.post("/dsl/compile")
async def compile_policy_dsl(
    dsl_content: str,
    dsl_service: PolicyDSLService = Depends(get_policy_dsl_service)
) -> Dict[str, Any]:
    """Compile policy DSL to Rego."""
    try:
        compiled_rego = await dsl_service.compile_to_rego(dsl_content)

        return {
            "status": "compiled",
            "dsl_content": dsl_content,
            "rego_content": compiled_rego,
            "timestamp": "2025-09-22T17:45:00Z"
        }

    except Exception as e:
        logger.error(f"Error compiling DSL: {e}")
        raise HTTPException(status_code=400, detail=f"DSL compilation error: {str(e)}")


@router.post("/dsl/validate")
async def validate_policy_dsl(
    dsl_content: str,
    dsl_service: PolicyDSLService = Depends(get_policy_dsl_service)
) -> Dict[str, Any]:
    """Validate policy DSL syntax."""
    try:
        validation_result = await dsl_service.validate_dsl(dsl_content)

        return {
            "valid": validation_result["valid"],
            "errors": validation_result.get("errors", []),
            "warnings": validation_result.get("warnings", []),
            "suggestions": validation_result.get("suggestions", [])
        }

    except Exception as e:
        logger.error(f"Error validating DSL: {e}")
        raise HTTPException(status_code=500, detail=f"DSL validation error: {str(e)}")


# Health and Status
@router.get("/health")
async def get_policy_engine_health(
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Get policy engine health status."""
    try:
        health_status = await opa_service.health_check()

        return {
            "status": "healthy" if health_status else "unhealthy",
            "opa_connection": health_status,
            "policies_loaded": len(await opa_service.list_policies()),
            "timestamp": "2025-09-22T17:45:00Z"
        }

    except Exception as e:
        logger.error(f"Error checking policy engine health: {e}")
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@router.get("/metrics")
async def get_policy_metrics(
    opa_service: OPAService = Depends(get_opa_service)
) -> Dict[str, Any]:
    """Get policy engine metrics."""
    try:
        metrics = await opa_service.get_metrics()

        return {
            "policy_metrics": metrics,
            "timestamp": "2025-09-22T17:45:00Z"
        }

    except Exception as e:
        logger.error(f"Error getting policy metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting metrics: {str(e)}")


# Include the router in the main app
__all__ = ["router"]