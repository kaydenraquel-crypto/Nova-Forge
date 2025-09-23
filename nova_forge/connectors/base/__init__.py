"""
Base Connector Package for Nova Forge

This package provides the foundational components for all agent connectors,
including the base connector class, capabilities, and supporting infrastructure.
"""

from .connector import BaseConnector, ConnectorConfig, ConnectorState, HealthStatus, ConnectionMetrics
from .capabilities import get_claude_capabilities, get_codex_capabilities, get_gemini_capabilities, get_cursor_capabilities, get_aider_capabilities
from .connection_pool import ConnectionPool
from .lifecycle import LifecycleManager
from .registry import ConnectorRegistry

__all__ = [
    'BaseConnector',
    'ConnectorConfig',
    'ConnectorState',
    'HealthStatus',
    'ConnectionMetrics',
    'get_claude_capabilities',
    'get_codex_capabilities',
    'get_gemini_capabilities',
    'get_cursor_capabilities',
    'get_aider_capabilities',
    'ConnectionPool',
    'LifecycleManager',
    'ConnectorRegistry'
]