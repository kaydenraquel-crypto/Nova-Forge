"""
Interactive Claude CLI connector for Nova Forge

This module provides natural language communication with Claude CLI,
avoiding the complexity of MCP JSON-RPC protocol.
"""

from .claude_simple import (
    ClaudeSimpleClient,
    ClaudeInteractiveClient,  # Alias for compatibility
    ClaudeResponse
)
from .codex_simple import (
    CodexSimpleClient,
    CodexInteractiveClient,  # Alias for compatibility
    CodexResponse
)
from .gemini_simple import (
    GeminiSimpleClient,
    GeminiInteractiveClient,  # Alias for compatibility
    GeminiResponse
)
from .claude_interactive import (
    NovaForgeClaudeRouter
)

__all__ = [
    'ClaudeInteractiveClient',
    'ClaudeSimpleClient',
    'ClaudeResponse',
    'CodexInteractiveClient',
    'CodexSimpleClient',
    'CodexResponse',
    'GeminiInteractiveClient',
    'GeminiSimpleClient',
    'GeminiResponse',
    'NovaForgeClaudeRouter'
]