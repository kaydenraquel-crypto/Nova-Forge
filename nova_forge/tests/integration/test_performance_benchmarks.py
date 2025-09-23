"""
Performance benchmark tests for API endpoints.

Tests response times, throughput, and resource usage under load.
"""

import asyncio
import time
import uuid
from typing import AsyncGenerator, List
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, create_engine

from forge_orchestrator.app import app
from forge_orchestrator.persistence import ForgeSessionManager, TaskRepository, init_db


@pytest.fixture(scope="session")
def test_engine() -> Engine:
    """Create test database engine."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
async def test_client(test_engine: Engine) -> AsyncGenerator[AsyncClient, None]:
    """Create test client with clean database state."""
    # Set up test database
    session_manager = ForgeSessionManager(test_engine)
    app.state.session_manager = session_manager
    app.state.task_service.repository = TaskRepository(session_manager)

    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


class TestEndpointResponseTimes:
    """Test individual endpoint response times."""

    @pytest.mark.asyncio
    async def test_health_endpoint_response_time(self, test_client: AsyncClient):
        """Test health endpoint response time."""
        response_times = []

        for _ in range(10):
            start_time = time.time()
            response = await test_client.get("/health")
            end_time = time.time()

            assert response.status_code == 200
            response_times.append(end_time - start_time)

        # Calculate metrics
        avg_response_time = sum(response_times) / len(response_times)
        max_response_time = max(response_times)

        # Health endpoint should be very fast
        assert avg_response_time < 0.1  # 100ms average
        assert max_response_time < 0.5  # 500ms max

    @pytest.mark.asyncio
    async def test_task_creation_response_time(self, test_client: AsyncClient):
        """Test task creation endpoint response time."""
        response_times = []

        for i in range(10):
            task_data = {
                "task_id": f"perf-test-{i}-{uuid.uuid4()}",
                "description": f"Performance test task {i}",
                "required_capabilities": ["planning"],
                "metadata": {"test": "performance", "index": i}
            }

            start_time = time.time()
            response = await test_client.post("/tasks", json=task_data)
            end_time = time.time()

            assert response.status_code == 201
            response_times.append(end_time - start_time)

        avg_response_time = sum(response_times) / len(response_times)
        max_response_time = max(response_times)

        # Task creation should be reasonably fast
        assert avg_response_time < 0.5  # 500ms average
        assert max_response_time < 1.0  # 1s max

    @pytest.mark.asyncio
    async def test_task_listing_response_time(self, test_client: AsyncClient):
        """Test task listing endpoint response time with various data sizes."""
        # Create different numbers of tasks to test scaling
        task_counts = [10, 50, 100]

        for count in task_counts:
            # Create tasks
            for i in range(count):
                task_data = {
                    "task_id": f"list-test-{count}-{i}-{uuid.uuid4()}",
                    "description": f"List test task {i} for count {count}",
                    "required_capabilities": ["planning"],
                    "metadata": {"batch": count, "index": i}
                }
                response = await test_client.post("/tasks", json=task_data)
                assert response.status_code == 201

            # Measure listing performance
            start_time = time.time()
            response = await test_client.get("/tasks")
            end_time = time.time()

            assert response.status_code == 200
            tasks = response.json()
            response_time = end_time - start_time

            # Response time should scale reasonably with data size
            if count <= 10:
                assert response_time < 0.2  # 200ms for small datasets
            elif count <= 50:
                assert response_time < 0.5  # 500ms for medium datasets
            else:
                assert response_time < 1.0  # 1s for larger datasets

    @pytest.mark.asyncio
    async def test_connector_execution_response_time(self, test_client: AsyncClient):
        """Test connector execution endpoint response time."""
        task_id = f"connector-perf-{uuid.uuid4()}"

        with patch.object(app.state.connector_service, 'execute') as mock_execute:
            # Mock quick connector response
            mock_result = type('MockResult', (), {
                "status": "completed",
                "summary": "Quick mock execution",
                "artifacts": [],
                "log": ["Quick execution"]
            })()
            mock_execute.return_value = mock_result

            response_times = []

            for i in range(5):
                connector_data = {
                    "task_id": f"{task_id}-{i}",
                    "action": "BUILD",
                    "objective": f"Performance test execution {i}",
                    "stage": "test"
                }

                start_time = time.time()
                response = await test_client.post("/connectors/codex/execute", json=connector_data)
                end_time = time.time()

                assert response.status_code == 200
                response_times.append(end_time - start_time)

            avg_response_time = sum(response_times) / len(response_times)

            # Connector execution (mocked) should be fast
            assert avg_response_time < 0.3  # 300ms average


class TestConcurrentLoad:
    """Test system performance under concurrent load."""

    @pytest.mark.asyncio
    async def test_concurrent_health_checks(self, test_client: AsyncClient):
        """Test multiple concurrent health check requests."""
        async def health_check():
            response = await test_client.get("/health")
            return response.status_code, time.time()

        # Run multiple concurrent requests
        start_time = time.time()
        results = await asyncio.gather(*[health_check() for _ in range(20)])
        end_time = time.time()

        # All requests should succeed
        for status_code, _ in results:
            assert status_code == 200

        total_time = end_time - start_time
        # 20 concurrent requests should complete within reasonable time
        assert total_time < 2.0  # 2 seconds

    @pytest.mark.asyncio
    async def test_concurrent_task_creation(self, test_client: AsyncClient):
        """Test concurrent task creation performance."""
        async def create_task(index: int):
            task_data = {
                "task_id": f"concurrent-{index}-{uuid.uuid4()}",
                "description": f"Concurrent task {index}",
                "required_capabilities": ["planning"],
                "metadata": {"concurrent_test": True, "index": index}
            }
            start_time = time.time()
            response = await test_client.post("/tasks", json=task_data)
            end_time = time.time()
            return response.status_code, end_time - start_time

        # Create tasks concurrently
        start_time = time.time()
        results = await asyncio.gather(*[create_task(i) for i in range(10)])
        total_time = time.time() - start_time

        # All requests should succeed
        response_times = []
        for status_code, response_time in results:
            assert status_code == 201
            response_times.append(response_time)

        # Concurrent execution should be efficient
        avg_response_time = sum(response_times) / len(response_times)
        assert avg_response_time < 1.0  # Average response time under 1s
        assert total_time < 5.0  # Total time for all requests under 5s

    @pytest.mark.asyncio
    async def test_mixed_concurrent_operations(self, test_client: AsyncClient):
        """Test mixed concurrent operations (reads and writes)."""
        async def mixed_operation(index: int):
            operations = []

            # Health check
            health_start = time.time()
            health_response = await test_client.get("/health")
            health_time = time.time() - health_start
            operations.append(("health", health_response.status_code, health_time))

            # Task creation
            task_data = {
                "task_id": f"mixed-{index}-{uuid.uuid4()}",
                "description": f"Mixed operation task {index}",
                "required_capabilities": ["planning"],
                "metadata": {"mixed_test": True}
            }
            task_start = time.time()
            task_response = await test_client.post("/tasks", json=task_data)
            task_time = time.time() - task_start
            operations.append(("create_task", task_response.status_code, task_time))

            # Task listing
            list_start = time.time()
            list_response = await test_client.get("/tasks")
            list_time = time.time() - list_start
            operations.append(("list_tasks", list_response.status_code, list_time))

            return operations

        # Run mixed operations concurrently
        start_time = time.time()
        results = await asyncio.gather(*[mixed_operation(i) for i in range(5)])
        total_time = time.time() - start_time

        # Analyze results
        all_operations = []
        for result in results:
            all_operations.extend(result)

        # All operations should succeed
        for operation_type, status_code, response_time in all_operations:
            assert status_code in [200, 201]

        # Total time should be reasonable
        assert total_time < 10.0  # 10 seconds for all mixed operations


class TestThroughputBenchmarks:
    """Test system throughput under sustained load."""

    @pytest.mark.asyncio
    async def test_task_creation_throughput(self, test_client: AsyncClient):
        """Test sustained task creation throughput."""
        num_tasks = 50
        batch_size = 10

        total_start_time = time.time()

        # Create tasks in batches
        for batch in range(0, num_tasks, batch_size):
            async def create_batch_task(i):
                task_data = {
                    "task_id": f"throughput-{batch}-{i}-{uuid.uuid4()}",
                    "description": f"Throughput test task {i}",
                    "required_capabilities": ["planning"],
                    "metadata": {"batch": batch, "throughput_test": True}
                }
                response = await test_client.post("/tasks", json=task_data)
                return response.status_code

            batch_tasks = range(batch, min(batch + batch_size, num_tasks))
            batch_results = await asyncio.gather(*[create_batch_task(i) for i in batch_tasks])

            # All tasks in batch should succeed
            for status_code in batch_results:
                assert status_code == 201

        total_time = time.time() - total_start_time
        throughput = num_tasks / total_time

        # Should achieve reasonable throughput
        assert throughput > 5  # At least 5 tasks/second

    @pytest.mark.asyncio
    async def test_read_operation_throughput(self, test_client: AsyncClient):
        """Test read operation throughput."""
        # First, create some tasks for reading
        for i in range(20):
            task_data = {
                "task_id": f"read-test-{i}-{uuid.uuid4()}",
                "description": f"Read test task {i}",
                "required_capabilities": ["planning"],
                "metadata": {"read_test": True}
            }
            response = await test_client.post("/tasks", json=task_data)
            assert response.status_code == 201

        # Now test read throughput
        num_reads = 100
        start_time = time.time()

        async def read_operation():
            response = await test_client.get("/tasks")
            return response.status_code

        results = await asyncio.gather(*[read_operation() for _ in range(num_reads)])

        total_time = time.time() - start_time
        throughput = num_reads / total_time

        # All reads should succeed
        for status_code in results:
            assert status_code == 200

        # Should achieve high read throughput
        assert throughput > 20  # At least 20 reads/second


class TestResourceUsage:
    """Test resource usage patterns under load."""

    @pytest.mark.asyncio
    async def test_memory_usage_stability(self, test_client: AsyncClient):
        """Test that memory usage remains stable under load."""
        import psutil
        import os

        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss

        # Perform many operations
        for batch in range(5):  # 5 batches
            tasks = []
            for i in range(20):  # 20 tasks per batch
                task_data = {
                    "task_id": f"memory-test-{batch}-{i}-{uuid.uuid4()}",
                    "description": f"Memory test task {batch}-{i}",
                    "required_capabilities": ["planning"],
                    "metadata": {"memory_test": True, "batch": batch}
                }
                tasks.append(test_client.post("/tasks", json=task_data))

            # Execute batch
            results = await asyncio.gather(*tasks)
            for response in results:
                assert response.status_code == 201

            # Check memory usage
            current_memory = process.memory_info().rss
            memory_increase = current_memory - initial_memory

            # Memory increase should be reasonable (less than 100MB)
            assert memory_increase < 100 * 1024 * 1024

    @pytest.mark.asyncio
    async def test_response_time_consistency(self, test_client: AsyncClient):
        """Test that response times remain consistent under load."""
        response_times = []

        # Measure response times over multiple requests
        for i in range(50):
            start_time = time.time()
            response = await test_client.get("/health")
            end_time = time.time()

            assert response.status_code == 200
            response_times.append(end_time - start_time)

        # Calculate statistics
        avg_time = sum(response_times) / len(response_times)
        max_time = max(response_times)
        min_time = min(response_times)

        # Response times should be consistent
        assert max_time - min_time < 0.5  # Variation should be less than 500ms
        assert avg_time < 0.1  # Average should be fast

    @pytest.mark.asyncio
    async def test_database_connection_efficiency(self, test_client: AsyncClient):
        """Test database connection efficiency under load."""
        # Perform operations that require database access
        operations = []

        for i in range(30):
            # Mix of read and write operations
            if i % 2 == 0:
                # Create task
                task_data = {
                    "task_id": f"db-test-{i}-{uuid.uuid4()}",
                    "description": f"DB efficiency test {i}",
                    "required_capabilities": ["planning"],
                    "metadata": {"db_test": True}
                }
                operations.append(test_client.post("/tasks", json=task_data))
            else:
                # List tasks
                operations.append(test_client.get("/tasks"))

        start_time = time.time()
        results = await asyncio.gather(*operations)
        total_time = time.time() - start_time

        # All operations should succeed
        for response in results:
            assert response.status_code in [200, 201]

        # Should complete efficiently
        avg_time_per_operation = total_time / len(operations)
        assert avg_time_per_operation < 0.5  # Less than 500ms per operation


class TestScalabilityBenchmarks:
    """Test system scalability characteristics."""

    @pytest.mark.asyncio
    async def test_linear_scaling_characteristics(self, test_client: AsyncClient):
        """Test how response times scale with load."""
        load_levels = [1, 5, 10, 20]
        scaling_results = {}

        for load in load_levels:
            async def load_operation():
                response = await test_client.get("/health")
                return response.status_code

            start_time = time.time()
            results = await asyncio.gather(*[load_operation() for _ in range(load)])
            end_time = time.time()

            # All requests should succeed
            for status_code in results:
                assert status_code == 200

            avg_response_time = (end_time - start_time) / load
            scaling_results[load] = avg_response_time

        # Response time should scale reasonably (not exponentially)
        # Allow for some degradation but not excessive
        for load in load_levels[1:]:
            previous_load = load_levels[load_levels.index(load) - 1]
            scaling_factor = scaling_results[load] / scaling_results[previous_load]

            # Scaling factor should be reasonable (less than 3x degradation)
            assert scaling_factor < 3.0

    @pytest.mark.asyncio
    async def test_sustained_load_performance(self, test_client: AsyncClient):
        """Test performance under sustained load over time."""
        duration_seconds = 10
        operations_per_second = 5

        start_time = time.time()
        all_response_times = []

        while time.time() - start_time < duration_seconds:
            batch_start = time.time()

            # Perform operations
            async def sustained_operation():
                op_start = time.time()
                response = await test_client.get("/health")
                op_end = time.time()
                return response.status_code, op_end - op_start

            batch_results = await asyncio.gather(*[
                sustained_operation() for _ in range(operations_per_second)
            ])

            for status_code, response_time in batch_results:
                assert status_code == 200
                all_response_times.append(response_time)

            # Wait to maintain target rate
            batch_duration = time.time() - batch_start
            if batch_duration < 1.0:
                await asyncio.sleep(1.0 - batch_duration)

        # Analyze sustained performance
        avg_response_time = sum(all_response_times) / len(all_response_times)
        max_response_time = max(all_response_times)

        # Performance should remain stable over time
        assert avg_response_time < 0.2  # 200ms average
        assert max_response_time < 1.0  # 1s max even under sustained load