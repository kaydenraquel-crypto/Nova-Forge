"""Policy management API module."""

from .policy_management_routes import router as policy_management_router

__all__ = ["policy_management_router"]