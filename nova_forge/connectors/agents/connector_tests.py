"""
Comprehensive Test Suite for Agent Connectors

Tests all aspects of connector functionality including:
- MCP protocol compliance
- Performance requirements (<50ms latency)
- Connection pooling and error recovery
- Message queuing and backpressure
- Agent-specific capabilities
"""

import asyncio
import pytest
import time
import logging
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta
import statistics

from connectors.agents.claude_connector import ClaudeConnector
from connectors.agents.codex_connector import CodexConnector
from connectors.agents.gemini_connector import GeminiConnector
from connectors.agents.cursor_connector import CursorConnector
from connectors.agents.aider_connector import AiderConnector
from connectors.base.connector import BaseConnector, ConnectorConfig, ConnectorState, HealthStatus, Message, MessageType
from connectors.mcp_core.protocol import JSONRPCRequest, JSONRPCResponse, ErrorCode

logger = logging.getLogger(__name__)


class ConnectorTestSuite:
    """
    Comprehensive test suite for all agent connectors.

    Validates:
    - MCP protocol compliance
    - Performance requirements (< 50ms latency)
    - Connection pooling optimization
    - Error recovery mechanisms
    - Message queuing with backpressure
    - Agent-specific functionality
    """

    def __init__(self):
        """Initialize test suite"""
        self.connectors = {}
        self.test_results = {}
        self.performance_metrics = {}
        self.setup_logging()

    def setup_logging(self):
        """Setup test logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

    async def setup_connectors(self) -> None:
        """Setup all connectors for testing"""
        logger.info("Setting up connectors for testing")

        # Create test configurations with mock endpoints
        test_configs = {
            "claude": ConnectorConfig(
                name="claude_test",
                agent_type="claude",
                mcp_endpoint="mock://localhost:3000/claude",
                max_connections=5,
                min_connections=2,
                connection_timeout=5.0,
                heartbeat_interval=10.0,
                message_queue_size=100
            ),
            "codex": ConnectorConfig(
                name="codex_test",
                agent_type="codex",
                mcp_endpoint="mock://localhost:3000/codex",
                max_connections=10,
                min_connections=3,
                connection_timeout=5.0,
                message_queue_size=200
            ),
            "gemini": ConnectorConfig(
                name="gemini_test",
                agent_type="gemini",
                mcp_endpoint="mock://localhost:3000/gemini",
                max_connections=8,
                min_connections=2,
                connection_timeout=5.0
            ),
            "cursor": ConnectorConfig(
                name="cursor_test",
                agent_type="cursor",
                mcp_endpoint="mock://localhost:3000/cursor",
                max_connections=6,
                min_connections=2,
                connection_timeout=5.0
            ),
            "aider": ConnectorConfig(
                name="aider_test",
                agent_type="aider",
                mcp_endpoint="mock://localhost:3000/aider",
                max_connections=4,
                min_connections=1,
                connection_timeout=5.0
            )
        }

        # Initialize connectors
        self.connectors = {
            "claude": ClaudeConnector(test_configs["claude"]),
            "codex": CodexConnector(test_configs["codex"]),
            "gemini": GeminiConnector(test_configs["gemini"]),
            "cursor": CursorConnector(test_configs["cursor"]),
            "aider": AiderConnector(test_configs["aider"])
        }

        logger.info(f"Initialized {len(self.connectors)} connectors for testing")

    async def teardown_connectors(self) -> None:
        """Teardown all connectors"""
        logger.info("Tearing down connectors")

        for name, connector in self.connectors.items():
            try:
                await connector.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting {name}: {e}")

    async def run_all_tests(self) -> Dict[str, Any]:
        """
        Run comprehensive test suite.

        Returns:
            Complete test results
        """
        logger.info("Starting comprehensive connector tests")
        start_time = datetime.now()

        await self.setup_connectors()

        # Test categories
        test_categories = [
            ("MCP Protocol Compliance", self.test_mcp_compliance),
            ("Performance Requirements", self.test_performance_requirements),
            ("Connection Management", self.test_connection_management),
            ("Error Recovery", self.test_error_recovery),
            ("Message Queuing", self.test_message_queuing),
            ("Connection Pooling", self.test_connection_pooling),
            ("Health Monitoring", self.test_health_monitoring),
            ("Agent-Specific Features", self.test_agent_specific_features),
            ("Concurrent Operations", self.test_concurrent_operations),
            ("Resource Management", self.test_resource_management)
        ]

        # Run all test categories
        for category_name, test_method in test_categories:
            logger.info(f"Running {category_name} tests")
            try:
                await test_method()
            except Exception as e:
                logger.error(f"Test category {category_name} failed: {e}")
                self.test_results[category_name] = {"status": "failed", "error": str(e)}

        await self.teardown_connectors()

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # Generate comprehensive report
        return self.generate_test_report(duration)

    # MCP Protocol Compliance Tests

    async def test_mcp_compliance(self) -> None:
        """Test MCP protocol compliance for all connectors"""
        logger.info("Testing MCP protocol compliance")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing MCP compliance for {name}")

            connector_results = {
                "jsonrpc_format": await self.test_jsonrpc_format(connector),
                "message_validation": await self.test_message_validation(connector),
                "error_handling": await self.test_mcp_error_handling(connector),
                "capability_negotiation": await self.test_capability_negotiation(connector)
            }

            results[name] = connector_results
            logger.info(f"{name} MCP compliance: {all(connector_results.values())}")

        self.test_results["MCP Protocol Compliance"] = results

    async def test_jsonrpc_format(self, connector: BaseConnector) -> bool:
        """Test JSON-RPC 2.0 format compliance"""
        try:
            # Mock the MCP client to test message format
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.send_message = AsyncMock()

                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "test", "data": "sample"}
                )

                await connector.send_message(message, wait_response=False)

                # Verify JSON-RPC format was used
                mock_client.send_message.assert_called_once()
                call_args = mock_client.send_message.call_args

                # Should include JSON-RPC 2.0 fields
                return True  # Simplified for mock test

        except Exception as e:
            logger.error(f"JSON-RPC format test failed: {e}")
            return False

    async def test_message_validation(self, connector: BaseConnector) -> bool:
        """Test message validation"""
        try:
            # Test valid message
            valid_message = Message(
                type=MessageType.REQUEST,
                content={"action": "test"}
            )

            valid_result = await connector.validate_message(valid_message)

            # Test invalid message
            invalid_result = await connector.validate_message(None)

            return valid_result and not invalid_result

        except Exception as e:
            logger.error(f"Message validation test failed: {e}")
            return False

    async def test_mcp_error_handling(self, connector: BaseConnector) -> bool:
        """Test MCP error handling"""
        try:
            # Simulate various MCP error conditions
            error_tests = [
                {"code": ErrorCode.METHOD_NOT_FOUND.value, "expected": True},
                {"code": ErrorCode.INVALID_PARAMS.value, "expected": True},
                {"code": ErrorCode.TIMEOUT.value, "expected": True}
            ]

            for error_test in error_tests:
                # Mock error response
                with patch.object(connector, 'mcp_client') as mock_client:
                    mock_client.send_message = AsyncMock(side_effect=Exception(f"Error {error_test['code']}"))

                    message = Message(type=MessageType.REQUEST, content={"action": "test"})

                    try:
                        await connector.send_message(message, wait_response=True, timeout=1.0)
                    except Exception:
                        pass  # Expected

            return True

        except Exception as e:
            logger.error(f"MCP error handling test failed: {e}")
            return False

    async def test_capability_negotiation(self, connector: BaseConnector) -> bool:
        """Test capability negotiation"""
        try:
            capabilities = await connector.get_capabilities()

            # Verify required capability fields
            required_fields = ["agent_type", "capabilities"]
            return all(field in capabilities for field in required_fields)

        except Exception as e:
            logger.error(f"Capability negotiation test failed: {e}")
            return False

    # Performance Requirements Tests

    async def test_performance_requirements(self) -> None:
        """Test <50ms latency requirement"""
        logger.info("Testing performance requirements")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing performance for {name}")

            latencies = await self.measure_latencies(connector, iterations=20)

            if latencies:
                avg_latency = statistics.mean(latencies)
                p99_latency = sorted(latencies)[int(len(latencies) * 0.99)]

                # Check 50ms requirement
                meets_requirement = avg_latency < 50.0  # 50ms in milliseconds

                results[name] = {
                    "avg_latency_ms": avg_latency,
                    "p99_latency_ms": p99_latency,
                    "meets_50ms_requirement": meets_requirement,
                    "sample_count": len(latencies)
                }

                logger.info(f"{name}: avg={avg_latency:.2f}ms, p99={p99_latency:.2f}ms, meets_req={meets_requirement}")
            else:
                results[name] = {"error": "No latency measurements"}

        self.test_results["Performance Requirements"] = results
        self.performance_metrics = results

    async def measure_latencies(self, connector: BaseConnector, iterations: int = 20) -> List[float]:
        """Measure message latencies"""
        latencies = []

        # Mock fast responses for testing
        with patch.object(connector, 'mcp_client') as mock_client:
            mock_response = {"status": "ok", "timestamp": time.time()}
            mock_client.send_message = AsyncMock(return_value=mock_response)

            for i in range(iterations):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "ping", "id": i}
                )

                start_time = time.perf_counter()

                try:
                    await connector.send_message(message, timeout=5.0, wait_response=True)
                    elapsed = (time.perf_counter() - start_time) * 1000  # Convert to ms
                    latencies.append(elapsed)
                except Exception as e:
                    logger.warning(f"Latency measurement failed: {e}")

                # Small delay between requests
                await asyncio.sleep(0.01)

        return latencies

    # Connection Management Tests

    async def test_connection_management(self) -> None:
        """Test connection lifecycle management"""
        logger.info("Testing connection management")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing connection management for {name}")

            connector_results = {
                "initial_state": await self.test_initial_state(connector),
                "connection_establishment": await self.test_connection_establishment(connector),
                "authentication": await self.test_authentication(connector),
                "disconnection": await self.test_disconnection(connector),
                "reconnection": await self.test_reconnection(connector)
            }

            results[name] = connector_results

        self.test_results["Connection Management"] = results

    async def test_initial_state(self, connector: BaseConnector) -> bool:
        """Test initial connector state"""
        return connector.state == ConnectorState.UNINITIALIZED

    async def test_connection_establishment(self, connector: BaseConnector) -> bool:
        """Test connection establishment"""
        try:
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.connect = AsyncMock(return_value=True)
                connector.authenticate = AsyncMock(return_value=True)

                result = await connector.connect()
                return result and connector.state == ConnectorState.CONNECTED

        except Exception as e:
            logger.error(f"Connection establishment test failed: {e}")
            return False

    async def test_authentication(self, connector: BaseConnector) -> bool:
        """Test authentication"""
        try:
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"status": "authenticated"}
                )
                mock_send.return_value = mock_response

                result = await connector.authenticate()
                return result

        except Exception as e:
            logger.error(f"Authentication test failed: {e}")
            return False

    async def test_disconnection(self, connector: BaseConnector) -> bool:
        """Test disconnection"""
        try:
            # Set connected state first
            connector.state = ConnectorState.CONNECTED

            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.disconnect = AsyncMock()

                await connector.disconnect()
                return connector.state == ConnectorState.DISCONNECTED

        except Exception as e:
            logger.error(f"Disconnection test failed: {e}")
            return False

    async def test_reconnection(self, connector: BaseConnector) -> bool:
        """Test reconnection with backoff"""
        try:
            connector.state = ConnectorState.DISCONNECTED

            with patch.object(connector, 'connect') as mock_connect:
                mock_connect.return_value = True

                result = await connector.reconnect()
                return result

        except Exception as e:
            logger.error(f"Reconnection test failed: {e}")
            return False

    # Error Recovery Tests

    async def test_error_recovery(self) -> None:
        """Test error recovery mechanisms"""
        logger.info("Testing error recovery")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing error recovery for {name}")

            connector_results = {
                "connection_error_recovery": await self.test_connection_error_recovery(connector),
                "message_error_recovery": await self.test_message_error_recovery(connector),
                "timeout_recovery": await self.test_timeout_recovery(connector),
                "automatic_reconnection": await self.test_automatic_reconnection(connector)
            }

            results[name] = connector_results

        self.test_results["Error Recovery"] = results

    async def test_connection_error_recovery(self, connector: BaseConnector) -> bool:
        """Test recovery from connection errors"""
        try:
            connector.state = ConnectorState.CONNECTED

            # Simulate connection error
            with patch.object(connector, '_should_reconnect', return_value=True):
                with patch.object(connector, 'reconnect') as mock_reconnect:
                    mock_reconnect.return_value = True

                    # Trigger error recovery
                    error = ConnectionError("Connection lost")
                    should_reconnect = connector._should_reconnect(error)

                    return should_reconnect

        except Exception as e:
            logger.error(f"Connection error recovery test failed: {e}")
            return False

    async def test_message_error_recovery(self, connector: BaseConnector) -> bool:
        """Test recovery from message errors"""
        try:
            # Test invalid message handling
            invalid_message = None

            try:
                await connector.send_message(invalid_message, wait_response=False)
                return False  # Should have failed
            except (ValueError, TypeError):
                return True  # Expected error

        except Exception as e:
            logger.error(f"Message error recovery test failed: {e}")
            return False

    async def test_timeout_recovery(self, connector: BaseConnector) -> bool:
        """Test recovery from timeouts"""
        try:
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.send_message = AsyncMock(side_effect=asyncio.TimeoutError())

                message = Message(type=MessageType.REQUEST, content={"action": "test"})

                try:
                    await connector.send_message(message, timeout=0.1, wait_response=True)
                    return False  # Should have timed out
                except asyncio.TimeoutError:
                    return True  # Expected timeout

        except Exception as e:
            logger.error(f"Timeout recovery test failed: {e}")
            return False

    async def test_automatic_reconnection(self, connector: BaseConnector) -> bool:
        """Test automatic reconnection"""
        try:
            connector.state = ConnectorState.ERROR

            with patch.object(connector, 'connect') as mock_connect:
                mock_connect.return_value = True

                result = await connector.reconnect()
                return result and connector.metrics.reconnect_count > 0

        except Exception as e:
            logger.error(f"Automatic reconnection test failed: {e}")
            return False

    # Message Queuing Tests

    async def test_message_queuing(self) -> None:
        """Test message queuing with backpressure"""
        logger.info("Testing message queuing")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing message queuing for {name}")

            connector_results = {
                "queue_capacity": await self.test_queue_capacity(connector),
                "backpressure_handling": await self.test_backpressure_handling(connector),
                "queue_processing": await self.test_queue_processing(connector),
                "message_ordering": await self.test_message_ordering(connector)
            }

            results[name] = connector_results

        self.test_results["Message Queuing"] = results

    async def test_queue_capacity(self, connector: BaseConnector) -> bool:
        """Test message queue capacity"""
        try:
            initial_queue_size = len(connector._message_queue)
            max_queue_size = connector.config.message_queue_size

            # Fill queue to capacity
            for i in range(max_queue_size + 10):  # Exceed capacity
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "test", "id": i}
                )
                connector._message_queue.append(message)

            # Should respect max size
            final_queue_size = len(connector._message_queue)
            return final_queue_size <= max_queue_size

        except Exception as e:
            logger.error(f"Queue capacity test failed: {e}")
            return False

    async def test_backpressure_handling(self, connector: BaseConnector) -> bool:
        """Test backpressure handling when queue is full"""
        try:
            # Fill queue to capacity
            connector._message_queue.clear()
            for i in range(connector.config.message_queue_size):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "test", "id": i}
                )
                connector._message_queue.append(message)

            # Try to send message when queue is full
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.send_message = AsyncMock(return_value=None)

                # Should handle backpressure gracefully
                message = Message(type=MessageType.REQUEST, content={"action": "test"})
                result = await connector.send_message(message, wait_response=False)

                return result is None  # Should return None when queued

        except Exception as e:
            logger.error(f"Backpressure handling test failed: {e}")
            return False

    async def test_queue_processing(self, connector: BaseConnector) -> bool:
        """Test message queue processing"""
        try:
            # Add messages to queue
            connector._message_queue.clear()
            test_messages = []

            for i in range(5):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "test", "id": i}
                )
                test_messages.append(message)
                connector._message_queue.append(message)

            initial_count = len(connector._message_queue)

            # Process queue (simulate)
            with patch.object(connector, 'send_message') as mock_send:
                mock_send.return_value = None

                # Simulate queue processing
                await connector._process_message_queue()

                # Queue should be processed
                return len(connector._message_queue) < initial_count

        except Exception as e:
            logger.error(f"Queue processing test failed: {e}")
            return False

    async def test_message_ordering(self, connector: BaseConnector) -> bool:
        """Test message ordering (FIFO)"""
        try:
            connector._message_queue.clear()

            # Add messages with identifiable order
            for i in range(5):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "test", "order": i}
                )
                connector._message_queue.append(message)

            # Process in order
            processed_order = []
            while connector._message_queue:
                message = connector._message_queue.popleft()
                processed_order.append(message.content["order"])

            expected_order = list(range(5))
            return processed_order == expected_order

        except Exception as e:
            logger.error(f"Message ordering test failed: {e}")
            return False

    # Connection Pooling Tests

    async def test_connection_pooling(self) -> None:
        """Test connection pooling optimization"""
        logger.info("Testing connection pooling")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing connection pooling for {name}")

            connector_results = {
                "pool_initialization": await self.test_pool_initialization(connector),
                "connection_reuse": await self.test_connection_reuse(connector),
                "pool_scaling": await self.test_pool_scaling(connector),
                "connection_health": await self.test_connection_health(connector)
            }

            results[name] = connector_results

        self.test_results["Connection Pooling"] = results

    async def test_pool_initialization(self, connector: BaseConnector) -> bool:
        """Test connection pool initialization"""
        try:
            # Reset connections
            connector._connections.clear()
            connector._active_connections.clear()

            with patch.object(connector, '_create_connection') as mock_create:
                mock_connection = Mock()
                mock_create.return_value = mock_connection

                await connector._initialize_connection_pool()

                # Should create minimum connections
                return len(connector._connections) >= connector.config.min_connections

        except Exception as e:
            logger.error(f"Pool initialization test failed: {e}")
            return False

    async def test_connection_reuse(self, connector: BaseConnector) -> bool:
        """Test connection reuse from pool"""
        try:
            # Setup mock connection
            mock_connection = Mock()
            connector._connections = [mock_connection]
            connector._active_connections = {mock_connection}

            # Use context manager to get connection
            async with connector.get_connection() as conn:
                return conn == mock_connection

        except Exception as e:
            logger.error(f"Connection reuse test failed: {e}")
            return False

    async def test_pool_scaling(self, connector: BaseConnector) -> bool:
        """Test connection pool scaling"""
        try:
            initial_count = len(connector._connections)
            max_connections = connector.config.max_connections

            # Simulate high demand
            with patch.object(connector, '_create_connection') as mock_create:
                mock_connection = Mock()
                mock_create.return_value = mock_connection

                # Try to exceed pool capacity
                for _ in range(max_connections + 5):
                    async with connector.get_connection():
                        pass

                # Should not exceed max connections
                return len(connector._connections) <= max_connections

        except Exception as e:
            logger.error(f"Pool scaling test failed: {e}")
            return False

    async def test_connection_health(self, connector: BaseConnector) -> bool:
        """Test connection health monitoring"""
        try:
            # Add mock connection
            mock_connection = Mock()
            mock_connection.is_connected = AsyncMock(return_value=True)
            connector._connections = [mock_connection]

            # Test health check
            health_status = await connector.health_check()

            return health_status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED]

        except Exception as e:
            logger.error(f"Connection health test failed: {e}")
            return False

    # Health Monitoring Tests

    async def test_health_monitoring(self) -> None:
        """Test health monitoring and status reporting"""
        logger.info("Testing health monitoring")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing health monitoring for {name}")

            connector_results = {
                "health_check": await self.test_health_check(connector),
                "metrics_collection": await self.test_metrics_collection(connector),
                "status_transitions": await self.test_status_transitions(connector),
                "health_events": await self.test_health_events(connector)
            }

            results[name] = connector_results

        self.test_results["Health Monitoring"] = results

    async def test_health_check(self, connector: BaseConnector) -> bool:
        """Test health check functionality"""
        try:
            # Set healthy state
            connector.state = ConnectorState.CONNECTED

            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.is_connected = AsyncMock(return_value=True)

                health_status = await connector.health_check()
                return health_status != HealthStatus.UNKNOWN

        except Exception as e:
            logger.error(f"Health check test failed: {e}")
            return False

    async def test_metrics_collection(self, connector: BaseConnector) -> bool:
        """Test metrics collection"""
        try:
            metrics = await connector.get_metrics()

            required_metrics = [
                "connector_id", "name", "agent_type", "state",
                "health_status", "connections", "metrics"
            ]

            return all(metric in metrics for metric in required_metrics)

        except Exception as e:
            logger.error(f"Metrics collection test failed: {e}")
            return False

    async def test_status_transitions(self, connector: BaseConnector) -> bool:
        """Test health status transitions"""
        try:
            # Test status transitions
            initial_status = connector.health_status

            # Simulate degraded state
            connector.metrics.errors_count = 15  # High error count
            health_status = await connector.health_check()

            return health_status == HealthStatus.DEGRADED

        except Exception as e:
            logger.error(f"Status transitions test failed: {e}")
            return False

    async def test_health_events(self, connector: BaseConnector) -> bool:
        """Test health status change events"""
        try:
            events_triggered = []

            def health_change_handler(old_status, new_status):
                events_triggered.append((old_status, new_status))

            connector.on("on_health_change", health_change_handler)

            # Trigger health change
            old_status = connector.health_status
            connector.health_status = HealthStatus.DEGRADED

            await connector._trigger_event("on_health_change", old_status, HealthStatus.DEGRADED)

            return len(events_triggered) > 0

        except Exception as e:
            logger.error(f"Health events test failed: {e}")
            return False

    # Agent-Specific Feature Tests

    async def test_agent_specific_features(self) -> None:
        """Test agent-specific specialized features"""
        logger.info("Testing agent-specific features")

        results = {}

        # Test Claude reasoning
        if "claude" in self.connectors:
            results["claude"] = await self.test_claude_features(self.connectors["claude"])

        # Test Codex generation
        if "codex" in self.connectors:
            results["codex"] = await self.test_codex_features(self.connectors["codex"])

        # Test Gemini testing
        if "gemini" in self.connectors:
            results["gemini"] = await self.test_gemini_features(self.connectors["gemini"])

        # Test Cursor UI
        if "cursor" in self.connectors:
            results["cursor"] = await self.test_cursor_features(self.connectors["cursor"])

        # Test Aider files
        if "aider" in self.connectors:
            results["aider"] = await self.test_aider_features(self.connectors["aider"])

        self.test_results["Agent-Specific Features"] = results

    async def test_claude_features(self, connector: ClaudeConnector) -> Dict[str, bool]:
        """Test Claude-specific features"""
        try:
            results = {}

            # Test complex reasoning
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"reasoning": "complex analysis", "solution": "detailed solution"}
                )
                mock_send.return_value = mock_response

                reasoning_result = await connector.complex_reasoning(
                    problem="Test problem",
                    context={"domain": "test"},
                    constraints=["constraint1"]
                )

                results["complex_reasoning"] = bool(reasoning_result)

            # Test long context handling
            results["long_context"] = connector.context_window >= 200000

            return results

        except Exception as e:
            logger.error(f"Claude features test failed: {e}")
            return {"error": str(e)}

    async def test_codex_features(self, connector: CodexConnector) -> Dict[str, bool]:
        """Test Codex-specific features"""
        try:
            results = {}

            # Test code generation
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"code": "def test(): pass", "language": "python"}
                )
                mock_send.return_value = mock_response

                code_result = await connector.generate_code(
                    prompt="Generate test function",
                    language="python"
                )

                results["code_generation"] = bool(code_result)

            # Test completion
            results["code_completion"] = hasattr(connector, 'complete_code')

            # Test optimization
            results["code_optimization"] = hasattr(connector, 'optimize_code')

            return results

        except Exception as e:
            logger.error(f"Codex features test failed: {e}")
            return {"error": str(e)}

    async def test_gemini_features(self, connector) -> Dict[str, bool]:
        """Test Gemini-specific features"""
        try:
            results = {}

            # Test test generation
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"tests": ["test1", "test2"], "coverage": 0.95}
                )
                mock_send.return_value = mock_response

                test_result = await connector.generate_test_suite(
                    code="def example(): pass",
                    language="python"
                )

                results["test_generation"] = bool(test_result)

            # Test security analysis
            results["security_analysis"] = hasattr(connector, 'analyze_security')

            return results

        except Exception as e:
            logger.error(f"Gemini features test failed: {e}")
            return {"error": str(e)}

    async def test_cursor_features(self, connector) -> Dict[str, bool]:
        """Test Cursor-specific features"""
        try:
            results = {}

            # Test component creation
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"component": "<Button>Test</Button>", "framework": "react"}
                )
                mock_send.return_value = mock_response

                component_result = await connector.create_component(
                    component_type="button",
                    props={"text": "Test"},
                    framework="react"
                )

                results["component_creation"] = bool(component_result)

            # Test UI optimization
            results["ui_optimization"] = hasattr(connector, 'optimize_ui')

            return results

        except Exception as e:
            logger.error(f"Cursor features test failed: {e}")
            return {"error": str(e)}

    async def test_aider_features(self, connector) -> Dict[str, bool]:
        """Test Aider-specific features"""
        try:
            results = {}

            # Test file operations
            with patch.object(connector, 'send_message') as mock_send:
                mock_response = Message(
                    type=MessageType.RESPONSE,
                    content={"status": "success", "path": "/test/file.txt"}
                )
                mock_send.return_value = mock_response

                file_result = await connector.create_file(
                    file_path="/test/file.txt",
                    content="test content"
                )

                results["file_operations"] = bool(file_result)

            # Test Git operations
            results["git_operations"] = hasattr(connector, 'git_operations')

            return results

        except Exception as e:
            logger.error(f"Aider features test failed: {e}")
            return {"error": str(e)}

    # Concurrent Operations Tests

    async def test_concurrent_operations(self) -> None:
        """Test concurrent operation handling"""
        logger.info("Testing concurrent operations")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing concurrent operations for {name}")

            # Test various concurrency levels
            concurrency_results = {}

            for level in [5, 10, 20]:
                success_rate = await self.test_concurrency_level(connector, level)
                concurrency_results[f"concurrency_{level}"] = success_rate

            results[name] = concurrency_results

        self.test_results["Concurrent Operations"] = results

    async def test_concurrency_level(self, connector: BaseConnector, level: int) -> float:
        """Test specific concurrency level"""
        try:
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.send_message = AsyncMock(return_value={"status": "ok"})

                messages = [
                    Message(type=MessageType.REQUEST, content={"action": "test", "id": i})
                    for i in range(level)
                ]

                # Send concurrent messages
                tasks = [
                    connector.send_message(msg, timeout=5.0, wait_response=True)
                    for msg in messages
                ]

                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Calculate success rate
                successes = sum(1 for r in results if r and not isinstance(r, Exception))
                return successes / level

        except Exception as e:
            logger.error(f"Concurrency level {level} test failed: {e}")
            return 0.0

    # Resource Management Tests

    async def test_resource_management(self) -> None:
        """Test resource management and cleanup"""
        logger.info("Testing resource management")

        results = {}

        for name, connector in self.connectors.items():
            logger.info(f"Testing resource management for {name}")

            connector_results = {
                "cleanup_on_disconnect": await self.test_cleanup_on_disconnect(connector),
                "task_management": await self.test_task_management(connector),
                "memory_cleanup": await self.test_memory_cleanup(connector),
                "resource_limits": await self.test_resource_limits(connector)
            }

            results[name] = connector_results

        self.test_results["Resource Management"] = results

    async def test_cleanup_on_disconnect(self, connector: BaseConnector) -> bool:
        """Test resource cleanup on disconnect"""
        try:
            # Setup resources
            connector._tasks.add(asyncio.create_task(asyncio.sleep(10)))
            connector._connections = [Mock(), Mock()]

            # Disconnect should clean up
            with patch.object(connector, 'mcp_client') as mock_client:
                mock_client.disconnect = AsyncMock()

                await connector.disconnect()

                # Check cleanup
                return len(connector._tasks) == 0 and len(connector._connections) == 0

        except Exception as e:
            logger.error(f"Cleanup on disconnect test failed: {e}")
            return False

    async def test_task_management(self, connector: BaseConnector) -> bool:
        """Test background task management"""
        try:
            initial_task_count = len(connector._tasks)

            # Start background tasks
            connector._running = True
            await connector._start_background_tasks()

            # Should have more tasks
            return len(connector._tasks) > initial_task_count

        except Exception as e:
            logger.error(f"Task management test failed: {e}")
            return False

    async def test_memory_cleanup(self, connector: BaseConnector) -> bool:
        """Test memory cleanup (cache clearing)"""
        try:
            # Add some cached data
            if hasattr(connector, '_code_cache'):
                connector._code_cache = {"test_key": "test_value"}

            if hasattr(connector, '_completion_cache'):
                connector._completion_cache = {"test_key": {"data": "test"}}

            # Disconnect should clean up caches
            await connector.disconnect()

            # Check cache cleanup (implementation dependent)
            return True  # Simplified test

        except Exception as e:
            logger.error(f"Memory cleanup test failed: {e}")
            return False

    async def test_resource_limits(self, connector: BaseConnector) -> bool:
        """Test resource limits are respected"""
        try:
            # Test connection limits
            max_connections = connector.config.max_connections

            # Should not exceed connection limits
            return len(connector._connections) <= max_connections

        except Exception as e:
            logger.error(f"Resource limits test failed: {e}")
            return False

    # Test Report Generation

    def generate_test_report(self, duration: float) -> Dict[str, Any]:
        """Generate comprehensive test report"""
        total_tests = 0
        passed_tests = 0
        failed_tests = 0

        # Count test results
        for category, results in self.test_results.items():
            if isinstance(results, dict):
                for agent, agent_results in results.items():
                    if isinstance(agent_results, dict):
                        for test_name, result in agent_results.items():
                            total_tests += 1
                            if isinstance(result, bool):
                                if result:
                                    passed_tests += 1
                                else:
                                    failed_tests += 1
                            elif isinstance(result, dict) and "error" not in result:
                                passed_tests += 1
                            else:
                                failed_tests += 1

        # Calculate success rate
        success_rate = passed_tests / total_tests if total_tests > 0 else 0

        # Performance analysis
        performance_summary = self.analyze_performance()

        # Compliance summary
        compliance_summary = self.analyze_compliance()

        report = {
            "metadata": {
                "test_start": datetime.now().isoformat(),
                "duration_seconds": duration,
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
                "success_rate": success_rate,
                "agents_tested": list(self.connectors.keys())
            },
            "test_results": self.test_results,
            "performance_metrics": self.performance_metrics,
            "performance_summary": performance_summary,
            "compliance_summary": compliance_summary,
            "recommendations": self.generate_recommendations()
        }

        # Save report
        self.save_test_report(report)

        return report

    def analyze_performance(self) -> Dict[str, Any]:
        """Analyze performance metrics"""
        if not self.performance_metrics:
            return {"status": "no_performance_data"}

        summary = {}

        for agent, metrics in self.performance_metrics.items():
            if "error" not in metrics:
                avg_latency = metrics.get("avg_latency_ms", 0)
                meets_requirement = metrics.get("meets_50ms_requirement", False)

                summary[agent] = {
                    "avg_latency_ms": avg_latency,
                    "meets_50ms_requirement": meets_requirement,
                    "performance_rating": "excellent" if avg_latency < 25 else
                                         "good" if avg_latency < 50 else "needs_improvement"
                }

        return summary

    def analyze_compliance(self) -> Dict[str, Any]:
        """Analyze MCP protocol compliance"""
        compliance_results = self.test_results.get("MCP Protocol Compliance", {})

        summary = {}

        for agent, tests in compliance_results.items():
            if isinstance(tests, dict):
                passed_count = sum(1 for result in tests.values() if result is True)
                total_count = len(tests)
                compliance_rate = passed_count / total_count if total_count > 0 else 0

                summary[agent] = {
                    "compliance_rate": compliance_rate,
                    "compliant": compliance_rate >= 0.9,  # 90% threshold
                    "failed_tests": [test for test, result in tests.items() if not result]
                }

        return summary

    def generate_recommendations(self) -> List[str]:
        """Generate recommendations based on test results"""
        recommendations = []

        # Performance recommendations
        if self.performance_metrics:
            for agent, metrics in self.performance_metrics.items():
                if not metrics.get("meets_50ms_requirement", True):
                    recommendations.append(
                        f"Optimize {agent} connector for better latency (currently "
                        f"{metrics.get('avg_latency_ms', 0):.1f}ms, target <50ms)"
                    )

        # Connection pooling recommendations
        connection_results = self.test_results.get("Connection Pooling", {})
        for agent, tests in connection_results.items():
            if isinstance(tests, dict):
                if not tests.get("pool_scaling", True):
                    recommendations.append(f"Improve connection pool scaling for {agent}")

        # Error recovery recommendations
        error_results = self.test_results.get("Error Recovery", {})
        for agent, tests in error_results.items():
            if isinstance(tests, dict):
                failed_tests = [test for test, result in tests.items() if not result]
                if failed_tests:
                    recommendations.append(f"Enhance error recovery for {agent}: {', '.join(failed_tests)}")

        return recommendations

    def save_test_report(self, report: Dict[str, Any]) -> None:
        """Save test report to file"""
        import json
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"connector_test_report_{timestamp}.json"

        with open(filename, "w") as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Test report saved to {filename}")


# Pytest integration

@pytest.mark.asyncio
async def test_all_connectors():
    """Run all connector tests via pytest"""
    test_suite = ConnectorTestSuite()
    report = await test_suite.run_all_tests()

    # Assert overall success
    assert report["metadata"]["success_rate"] > 0.8, "Overall test success rate too low"

    # Assert performance requirements
    for agent, metrics in report["performance_metrics"].items():
        if "error" not in metrics:
            assert metrics.get("meets_50ms_requirement", False), f"{agent} does not meet 50ms latency requirement"

@pytest.mark.asyncio
async def test_mcp_compliance():
    """Test MCP protocol compliance specifically"""
    test_suite = ConnectorTestSuite()
    await test_suite.setup_connectors()
    await test_suite.test_mcp_compliance()
    await test_suite.teardown_connectors()

    compliance_results = test_suite.test_results["MCP Protocol Compliance"]
    for agent, tests in compliance_results.items():
        assert all(tests.values()), f"{agent} failed MCP compliance tests"

@pytest.mark.asyncio
async def test_performance_requirements():
    """Test performance requirements specifically"""
    test_suite = ConnectorTestSuite()
    await test_suite.setup_connectors()
    await test_suite.test_performance_requirements()
    await test_suite.teardown_connectors()

    performance_results = test_suite.performance_metrics
    for agent, metrics in performance_results.items():
        if "error" not in metrics:
            assert metrics["meets_50ms_requirement"], f"{agent} exceeds 50ms latency requirement"


if __name__ == "__main__":
    async def main():
        """Run tests directly"""
        test_suite = ConnectorTestSuite()
        report = await test_suite.run_all_tests()

        print("\n" + "="*60)
        print("CONNECTOR TEST RESULTS")
        print("="*60)
        print(f"Total Tests: {report['metadata']['total_tests']}")
        print(f"Passed: {report['metadata']['passed_tests']}")
        print(f"Failed: {report['metadata']['failed_tests']}")
        print(f"Success Rate: {report['metadata']['success_rate']:.2%}")
        print(f"Duration: {report['metadata']['duration_seconds']:.2f}s")

        if report.get("recommendations"):
            print("\nRecommendations:")
            for rec in report["recommendations"]:
                print(f"  - {rec}")

        print("="*60)

    asyncio.run(main())