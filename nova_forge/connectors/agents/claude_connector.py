"""
Claude Agent Connector for Nova Forge

Specialized connector for Claude AI with optimizations for complex reasoning,
long context handling, and architectural design tasks.
"""

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

from connectors.base.connector import BaseConnector, ConnectorConfig, Message, MessageType
from connectors.base.capabilities import get_claude_capabilities

logger = logging.getLogger(__name__)


class ClaudeConnector(BaseConnector):
    """
    Claude-specific connector implementation.

    Optimized for:
    - Complex reasoning and analysis
    - Long context processing (200k tokens)
    - Architectural design and planning
    - Code review and documentation
    """

    def __init__(self, config: Optional[ConnectorConfig] = None):
        """Initialize Claude connector with default configuration"""
        if config is None:
            config = ConnectorConfig(
                name="claude_connector",
                agent_type="claude",
                mcp_endpoint="http://localhost:3000/claude",
                max_connections=5,
                min_connections=2,
                connection_timeout=45.0,  # Longer timeout for complex reasoning
                heartbeat_interval=30.0,
                reconnect_attempts=5,
                message_queue_size=500,
                enable_compression=True,
                enable_encryption=True,
                custom_headers={
                    "X-Agent-Type": "claude",
                    "X-Agent-Version": "3.5"
                }
            )

        super().__init__(config)

        # Claude-specific attributes
        self.capabilities = get_claude_capabilities()
        self.context_window = 200000  # 200k tokens
        self.max_output_tokens = 4096
        self.temperature_default = 0.7

        # Performance optimizations
        self._context_cache = {}
        self._reasoning_cache = {}
        self._last_context_refresh = datetime.now()

        logger.info(f"Initialized Claude connector: {self.connector_id}")

    async def authenticate(self) -> bool:
        """
        Authenticate with Claude agent.

        Returns:
            True if authentication successful
        """
        try:
            # Send authentication request
            auth_message = Message(
                type=MessageType.REQUEST,
                content={
                    "action": "authenticate",
                    "agent_type": "claude",
                    "capabilities": self.capabilities.to_dict(),
                    "context_window": self.context_window,
                    "version": "3.5"
                },
                metadata={
                    "timestamp": datetime.now().isoformat(),
                    "connector_id": self.connector_id
                }
            )

            response = await self.send_message(auth_message, timeout=10.0, wait_response=True)

            if response and response.content.get("status") == "authenticated":
                logger.info("Claude connector authenticated successfully")

                # Store session token if provided
                if "session_token" in response.content:
                    self.config.custom_headers["X-Session-Token"] = response.content["session_token"]

                return True

            logger.error("Claude authentication failed")
            return False

        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False

    async def get_capabilities(self) -> Dict[str, Any]:
        """
        Get Claude-specific capabilities.

        Returns:
            Dictionary of capabilities
        """
        return {
            "agent_type": "claude",
            "capabilities": self.capabilities.to_dict(),
            "context_window": self.context_window,
            "max_output_tokens": self.max_output_tokens,
            "specialized_tasks": [
                "architecture_design",
                "complex_reasoning",
                "code_review",
                "documentation",
                "api_design",
                "system_integration"
            ],
            "performance": {
                "avg_response_time": self.metrics.average_latency,
                "throughput": self.metrics.messages_sent / max(1, (datetime.now() - self.metrics.last_activity).seconds) if self.metrics.last_activity else 0
            }
        }

    async def validate_message(self, message: Message) -> bool:
        """
        Validate Claude-specific message format.

        Args:
            message: Message to validate

        Returns:
            True if message is valid
        """
        # Basic validation from parent
        if not message or not message.content:
            return False

        # Claude-specific validation
        if message.type == MessageType.REQUEST:
            # Check for required fields based on action
            action = message.content.get("action")

            if action == "analyze":
                return "context" in message.content and "query" in message.content
            elif action == "design":
                return "requirements" in message.content
            elif action == "review":
                return "code" in message.content or "document" in message.content
            elif action == "reason":
                return "problem" in message.content and "constraints" in message.content

        return True

    # Claude-specific methods

    async def analyze_architecture(
        self,
        context: Dict[str, Any],
        requirements: List[str],
        constraints: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Analyze system architecture with Claude's reasoning capabilities.

        Args:
            context: System context
            requirements: List of requirements
            constraints: Optional constraints

        Returns:
            Architecture analysis result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "analyze",
                "context": context,
                "query": {
                    "type": "architecture_analysis",
                    "requirements": requirements,
                    "constraints": constraints or []
                }
            },
            metadata={
                "reasoning_depth": "deep",
                "output_format": "structured"
            }
        )

        response = await self.send_message(message, timeout=60.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def design_system(
        self,
        requirements: Dict[str, Any],
        technology_stack: List[str],
        patterns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Design a system based on requirements.

        Args:
            requirements: System requirements
            technology_stack: Technology choices
            patterns: Design patterns to consider

        Returns:
            System design specification
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "design",
                "requirements": requirements,
                "technology_stack": technology_stack,
                "patterns": patterns or ["microservices", "event-driven", "saga"],
                "output": {
                    "format": "detailed",
                    "include": ["architecture", "components", "interfaces", "data_flow"]
                }
            }
        )

        response = await self.send_message(message, timeout=90.0, wait_response=True)

        if response:
            # Cache the design for future reference
            design_id = f"design_{datetime.now().timestamp()}"
            self._context_cache[design_id] = response.content
            response.content["design_id"] = design_id
            return response.content
        return {}

    async def review_code(
        self,
        code: str,
        language: str,
        review_type: str = "comprehensive",
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform code review with Claude's expertise.

        Args:
            code: Code to review
            language: Programming language
            review_type: Type of review (comprehensive, security, performance, style)
            context: Additional context

        Returns:
            Code review results
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "review",
                "code": code,
                "language": language,
                "review_type": review_type,
                "context": context or {},
                "analysis": {
                    "check_security": review_type in ["comprehensive", "security"],
                    "check_performance": review_type in ["comprehensive", "performance"],
                    "check_style": review_type in ["comprehensive", "style"],
                    "suggest_improvements": True
                }
            }
        )

        response = await self.send_message(message, timeout=45.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def complex_reasoning(
        self,
        problem: str,
        context: Dict[str, Any],
        constraints: List[str],
        reasoning_steps: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Perform complex multi-step reasoning.

        Args:
            problem: Problem statement
            context: Problem context
            constraints: Constraints to consider
            reasoning_steps: Optional guided reasoning steps

        Returns:
            Reasoning result with steps and conclusion
        """
        # Check reasoning cache
        cache_key = f"{problem}_{json.dumps(constraints, sort_keys=True)}"
        if cache_key in self._reasoning_cache:
            cached = self._reasoning_cache[cache_key]
            if (datetime.now() - cached["timestamp"]).seconds < 3600:  # 1 hour cache
                logger.debug("Using cached reasoning result")
                return cached["result"]

        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "reason",
                "problem": problem,
                "context": context,
                "constraints": constraints,
                "reasoning": {
                    "steps": reasoning_steps,
                    "depth": "thorough",
                    "show_work": True,
                    "consider_alternatives": True
                }
            },
            metadata={
                "max_thinking_time": 120,  # 2 minutes for complex reasoning
                "temperature": 0.5  # Lower temperature for reasoning
            }
        )

        response = await self.send_message(message, timeout=120.0, wait_response=True)

        if response:
            # Cache the result
            self._reasoning_cache[cache_key] = {
                "result": response.content,
                "timestamp": datetime.now()
            }
            return response.content
        return {}

    async def generate_documentation(
        self,
        code_or_system: Dict[str, Any],
        doc_type: str = "technical",
        audience: str = "developers"
    ) -> Dict[str, Any]:
        """
        Generate comprehensive documentation.

        Args:
            code_or_system: Code or system to document
            doc_type: Type of documentation (technical, api, user, architecture)
            audience: Target audience

        Returns:
            Generated documentation
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "document",
                "subject": code_or_system,
                "documentation": {
                    "type": doc_type,
                    "audience": audience,
                    "sections": self._get_doc_sections(doc_type),
                    "format": "markdown",
                    "include_examples": True
                }
            }
        )

        response = await self.send_message(message, timeout=60.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def optimize_context(self) -> None:
        """Optimize context usage for long conversations"""
        # Clear old cache entries
        current_time = datetime.now()

        # Clean context cache
        for key in list(self._context_cache.keys()):
            if key.startswith("design_"):
                timestamp = float(key.split("_")[1])
                if (current_time.timestamp() - timestamp) > 3600:  # 1 hour
                    del self._context_cache[key]

        # Clean reasoning cache
        for key, value in list(self._reasoning_cache.items()):
            if (current_time - value["timestamp"]).seconds > 3600:
                del self._reasoning_cache[key]

        logger.info(f"Context optimized: {len(self._context_cache)} designs, {len(self._reasoning_cache)} reasonings cached")

    def _get_doc_sections(self, doc_type: str) -> List[str]:
        """Get documentation sections based on type"""
        sections_map = {
            "technical": ["overview", "architecture", "components", "interfaces", "data_models", "deployment"],
            "api": ["endpoints", "authentication", "request_formats", "response_formats", "errors", "examples"],
            "user": ["introduction", "getting_started", "features", "tutorials", "troubleshooting", "faq"],
            "architecture": ["system_overview", "components", "data_flow", "integrations", "security", "scalability"]
        }
        return sections_map.get(doc_type, ["overview", "details", "examples"])

    async def handle_long_context(
        self,
        messages: List[Message],
        max_tokens: Optional[int] = None
    ) -> List[Message]:
        """
        Handle long context by intelligent summarization.

        Args:
            messages: List of messages
            max_tokens: Maximum tokens to use

        Returns:
            Optimized message list
        """
        if not max_tokens:
            max_tokens = self.context_window * 0.8  # Use 80% of context window

        # Estimate tokens (rough approximation)
        total_tokens = sum(len(json.dumps(m.to_dict())) // 4 for m in messages)

        if total_tokens <= max_tokens:
            return messages

        # Intelligent summarization
        important_messages = []
        regular_messages = []

        for msg in messages:
            # Keep important messages
            if msg.metadata.get("important") or msg.type == MessageType.ERROR:
                important_messages.append(msg)
            else:
                regular_messages.append(msg)

        # Summarize regular messages if needed
        if len(regular_messages) > 10:
            summary_message = Message(
                type=MessageType.REQUEST,
                content={
                    "action": "summarize",
                    "messages": [m.to_dict() for m in regular_messages[:-5]],  # Keep last 5
                    "focus": "key_decisions_and_outcomes"
                }
            )

            response = await self.send_message(summary_message, timeout=30.0, wait_response=True)

            if response:
                summary = Message(
                    type=MessageType.RESPONSE,
                    content={"summary": response.content},
                    metadata={"summarized_count": len(regular_messages) - 5}
                )
                return important_messages + [summary] + regular_messages[-5:]

        return important_messages + regular_messages[-10:]  # Keep last 10 regular messages

    def __repr__(self) -> str:
        """String representation"""
        return f"ClaudeConnector(id={self.connector_id}, state={self.state.value})"