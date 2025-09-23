"""
Codex Agent Connector for Nova Forge

High-performance connector for Codex AI, optimized for rapid code generation,
completion, and optimization tasks.
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import hashlib

from connectors.base.connector import BaseConnector, ConnectorConfig, Message, MessageType
from connectors.base.capabilities import get_codex_capabilities

logger = logging.getLogger(__name__)


class CodexConnector(BaseConnector):
    """
    Codex-specific connector implementation.

    Optimized for:
    - Rapid code generation
    - Code completion and suggestions
    - Performance optimization
    - Multi-language support
    - Parallel code generation
    """

    def __init__(self, config: Optional[ConnectorConfig] = None):
        """Initialize Codex connector with optimized configuration"""
        if config is None:
            config = ConnectorConfig(
                name="codex_connector",
                agent_type="codex",
                mcp_endpoint="http://localhost:3000/codex",
                max_connections=10,  # More connections for parallel generation
                min_connections=3,
                connection_timeout=20.0,  # Faster timeout for rapid generation
                heartbeat_interval=20.0,
                reconnect_attempts=3,
                message_queue_size=1000,  # Larger queue for batch processing
                enable_compression=True,
                enable_encryption=False,  # Skip encryption for speed
                custom_headers={
                    "X-Agent-Type": "codex",
                    "X-Agent-Version": "1.0",
                    "X-Optimization-Level": "maximum"
                }
            )

        super().__init__(config)

        # Codex-specific attributes
        self.capabilities = get_codex_capabilities()
        self.max_tokens = 8000
        self.temperature_default = 0.3  # Lower for more deterministic code

        # Performance optimizations
        self._code_cache = {}  # Cache for generated code
        self._completion_cache = {}  # Cache for completions
        self._optimization_patterns = self._load_optimization_patterns()
        self._batch_processor = None

        logger.info(f"Initialized Codex connector: {self.connector_id}")

    async def authenticate(self) -> bool:
        """
        Authenticate with Codex agent.

        Returns:
            True if authentication successful
        """
        try:
            auth_message = Message(
                type=MessageType.REQUEST,
                content={
                    "action": "authenticate",
                    "agent_type": "codex",
                    "capabilities": self.capabilities.to_dict(),
                    "optimization_level": "maximum",
                    "batch_support": True,
                    "streaming": True
                },
                metadata={
                    "timestamp": datetime.now().isoformat(),
                    "connector_id": self.connector_id
                }
            )

            response = await self.send_message(auth_message, timeout=5.0, wait_response=True)

            if response and response.content.get("status") == "authenticated":
                logger.info("Codex connector authenticated successfully")

                # Enable batch processing if supported
                if response.content.get("batch_enabled"):
                    self._batch_processor = asyncio.create_task(self._batch_process_loop())

                return True

            return False

        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False

    async def get_capabilities(self) -> Dict[str, Any]:
        """Get Codex-specific capabilities"""
        return {
            "agent_type": "codex",
            "capabilities": self.capabilities.to_dict(),
            "max_tokens": self.max_tokens,
            "specialized_tasks": [
                "code_generation",
                "code_completion",
                "optimization",
                "refactoring",
                "multi_file_generation",
                "parallel_processing"
            ],
            "supported_languages": [
                "python", "javascript", "typescript", "go",
                "rust", "java", "c++", "c#", "ruby", "swift"
            ],
            "performance": {
                "generation_speed": "high",
                "batch_processing": True,
                "streaming": True,
                "cache_hit_rate": len(self._code_cache) / max(1, self.metrics.messages_sent)
            }
        }

    async def validate_message(self, message: Message) -> bool:
        """Validate Codex-specific message format"""
        if not message or not message.content:
            return False

        if message.type == MessageType.REQUEST:
            action = message.content.get("action")

            if action == "generate":
                return "prompt" in message.content and "language" in message.content
            elif action == "complete":
                return "code" in message.content and "cursor_position" in message.content
            elif action == "optimize":
                return "code" in message.content and "optimization_goals" in message.content
            elif action == "refactor":
                return "code" in message.content and "refactoring_type" in message.content

        return True

    # Codex-specific methods

    async def generate_code(
        self,
        prompt: str,
        language: str,
        context: Optional[Dict[str, Any]] = None,
        streaming: bool = False
    ) -> Dict[str, Any]:
        """
        Generate code from prompt with Codex.

        Args:
            prompt: Code generation prompt
            language: Programming language
            context: Additional context
            streaming: Enable streaming generation

        Returns:
            Generated code and metadata
        """
        # Check cache
        cache_key = self._generate_cache_key(prompt, language)
        if cache_key in self._code_cache:
            logger.debug("Using cached code generation")
            return self._code_cache[cache_key]

        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "generate",
                "prompt": prompt,
                "language": language,
                "context": context or {},
                "options": {
                    "temperature": self.temperature_default,
                    "max_tokens": self.max_tokens,
                    "streaming": streaming,
                    "stop_sequences": self._get_stop_sequences(language)
                }
            }
        )

        if streaming:
            return await self._stream_generation(message)
        else:
            response = await self.send_message(message, timeout=30.0, wait_response=True)

            if response:
                result = response.content
                # Cache the result
                self._code_cache[cache_key] = result
                return result

        return {}

    async def complete_code(
        self,
        code: str,
        cursor_position: int,
        language: str,
        max_suggestions: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get code completions at cursor position.

        Args:
            code: Current code
            cursor_position: Cursor position in code
            language: Programming language
            max_suggestions: Maximum number of suggestions

        Returns:
            List of completion suggestions
        """
        # Quick cache check for recent completions
        cache_key = f"{code[:cursor_position]}_{language}"
        if cache_key in self._completion_cache:
            cached = self._completion_cache[cache_key]
            if (datetime.now() - cached["timestamp"]).seconds < 5:  # 5 second cache
                return cached["completions"]

        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "complete",
                "code": code,
                "cursor_position": cursor_position,
                "language": language,
                "options": {
                    "max_suggestions": max_suggestions,
                    "include_documentation": True,
                    "smart_completion": True
                }
            }
        )

        response = await self.send_message(message, timeout=5.0, wait_response=True)

        if response and "completions" in response.content:
            completions = response.content["completions"]

            # Cache completions
            self._completion_cache[cache_key] = {
                "completions": completions,
                "timestamp": datetime.now()
            }

            return completions

        return []

    async def optimize_code(
        self,
        code: str,
        language: str,
        optimization_goals: List[str],
        benchmarks: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Optimize code for specific goals.

        Args:
            code: Code to optimize
            language: Programming language
            optimization_goals: Goals (performance, memory, readability, etc.)
            benchmarks: Optional benchmark data

        Returns:
            Optimized code with improvements
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "optimize",
                "code": code,
                "language": language,
                "optimization_goals": optimization_goals,
                "benchmarks": benchmarks or {},
                "analysis": {
                    "profile": "performance" in optimization_goals,
                    "memory_analysis": "memory" in optimization_goals,
                    "complexity_analysis": True
                }
            }
        )

        response = await self.send_message(message, timeout=45.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def refactor_code(
        self,
        code: str,
        language: str,
        refactoring_type: str,
        patterns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Refactor code using specified patterns.

        Args:
            code: Code to refactor
            language: Programming language
            refactoring_type: Type of refactoring
            patterns: Design patterns to apply

        Returns:
            Refactored code with explanations
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "refactor",
                "code": code,
                "language": language,
                "refactoring_type": refactoring_type,
                "patterns": patterns or [],
                "options": {
                    "preserve_functionality": True,
                    "improve_testability": True,
                    "add_type_hints": language == "python",
                    "modernize": True
                }
            }
        )

        response = await self.send_message(message, timeout=30.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def generate_tests(
        self,
        code: str,
        language: str,
        test_framework: Optional[str] = None,
        coverage_target: float = 0.8
    ) -> Dict[str, Any]:
        """
        Generate tests for code.

        Args:
            code: Code to test
            language: Programming language
            test_framework: Testing framework to use
            coverage_target: Target coverage percentage

        Returns:
            Generated tests
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "generate_tests",
                "code": code,
                "language": language,
                "framework": test_framework or self._get_default_test_framework(language),
                "requirements": {
                    "coverage_target": coverage_target,
                    "include_edge_cases": True,
                    "include_mocks": True,
                    "include_fixtures": True
                }
            }
        )

        response = await self.send_message(message, timeout=30.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def batch_generate(
        self,
        prompts: List[Dict[str, Any]],
        parallel: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Generate multiple code pieces in batch.

        Args:
            prompts: List of generation prompts
            parallel: Process in parallel

        Returns:
            List of generated code results
        """
        if parallel:
            tasks = [
                self.generate_code(
                    prompt["prompt"],
                    prompt["language"],
                    prompt.get("context")
                )
                for prompt in prompts
            ]
            return await asyncio.gather(*tasks)
        else:
            results = []
            for prompt in prompts:
                result = await self.generate_code(
                    prompt["prompt"],
                    prompt["language"],
                    prompt.get("context")
                )
                results.append(result)
            return results

    async def _stream_generation(self, message: Message) -> Dict[str, Any]:
        """Handle streaming code generation"""
        chunks = []
        metadata = {}

        try:
            # Send initial message
            await self.send_message(message)

            # Receive chunks
            while True:
                chunk = await self.receive_message()
                if not chunk:
                    break

                if chunk.type == MessageType.STREAM:
                    chunks.append(chunk.content.get("chunk", ""))
                elif chunk.type == MessageType.STREAM_END:
                    metadata = chunk.content.get("metadata", {})
                    break

            return {
                "code": "".join(chunks),
                "metadata": metadata,
                "streamed": True
            }

        except Exception as e:
            logger.error(f"Streaming generation failed: {e}")
            return {}

    async def _batch_process_loop(self) -> None:
        """Background task for batch processing"""
        batch = []
        batch_size = 5
        batch_timeout = 0.1  # 100ms

        while self._running:
            try:
                # Collect messages for batch
                start_time = asyncio.get_event_loop().time()

                while len(batch) < batch_size:
                    remaining_time = batch_timeout - (asyncio.get_event_loop().time() - start_time)
                    if remaining_time <= 0:
                        break

                    try:
                        # Get message from queue with timeout
                        if self._message_queue:
                            batch.append(self._message_queue.popleft())
                    except:
                        await asyncio.sleep(0.01)

                if batch:
                    # Process batch
                    await self._process_batch(batch)
                    batch.clear()
                else:
                    await asyncio.sleep(0.1)

            except Exception as e:
                logger.error(f"Batch processing error: {e}")
                batch.clear()

    async def _process_batch(self, messages: List[Message]) -> None:
        """Process a batch of messages"""
        # Group by action type for efficient processing
        grouped = {}
        for msg in messages:
            action = msg.content.get("action", "unknown")
            if action not in grouped:
                grouped[action] = []
            grouped[action].append(msg)

        # Process each group
        for action, group_messages in grouped.items():
            if action == "generate":
                # Batch code generation
                prompts = [
                    {
                        "prompt": msg.content["prompt"],
                        "language": msg.content["language"],
                        "context": msg.content.get("context")
                    }
                    for msg in group_messages
                ]
                await self.batch_generate(prompts, parallel=True)

    def _generate_cache_key(self, prompt: str, language: str) -> str:
        """Generate cache key for code generation"""
        content = f"{prompt}_{language}_{self.temperature_default}"
        return hashlib.md5(content.encode()).hexdigest()

    def _get_stop_sequences(self, language: str) -> List[str]:
        """Get language-specific stop sequences"""
        sequences = {
            "python": ["def ", "class ", "\n\n\n"],
            "javascript": ["function ", "const ", "class ", "\n\n\n"],
            "go": ["func ", "type ", "package ", "\n\n\n"],
            "rust": ["fn ", "impl ", "struct ", "\n\n\n"],
        }
        return sequences.get(language, ["\n\n\n"])

    def _get_default_test_framework(self, language: str) -> str:
        """Get default test framework for language"""
        frameworks = {
            "python": "pytest",
            "javascript": "jest",
            "typescript": "jest",
            "go": "testing",
            "rust": "cargo test",
            "java": "junit",
            "c#": "xunit"
        }
        return frameworks.get(language, "unittest")

    def _load_optimization_patterns(self) -> Dict[str, Any]:
        """Load optimization patterns for different languages"""
        return {
            "python": {
                "list_comprehension": True,
                "generator_expressions": True,
                "cache_decorators": True,
                "numpy_vectorization": True
            },
            "javascript": {
                "async_await": True,
                "arrow_functions": True,
                "destructuring": True,
                "optional_chaining": True
            },
            "go": {
                "goroutines": True,
                "channels": True,
                "defer_statements": True,
                "interface_design": True
            }
        }

    def __repr__(self) -> str:
        """String representation"""
        return f"CodexConnector(id={self.connector_id}, state={self.state.value})"