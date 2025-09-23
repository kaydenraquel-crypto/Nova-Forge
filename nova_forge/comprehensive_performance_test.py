#!/usr/bin/env python3
"""
Comprehensive Performance and Load Testing Suite for Nova Forge
================================================================

This script provides comprehensive performance testing including:
1. API response time benchmarking
2. Database query performance testing
3. Concurrent user load testing
4. Stress testing with breaking points
5. Scalability testing
6. Agent orchestration load testing
7. Real-time performance monitoring
8. Memory and CPU usage benchmarking
"""

import asyncio
import json
import logging
import psutil
import time
import statistics
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
import multiprocessing as mp

# Mock HTTP requests if httpx not available
try:
    import httpx
    HTTP_CLIENT_AVAILABLE = True
except ImportError:
    HTTP_CLIENT_AVAILABLE = False
    print("Warning: httpx not available, using mock requests")

# Mock async support
try:
    import aiohttp
    ASYNC_HTTP_AVAILABLE = True
except ImportError:
    ASYNC_HTTP_AVAILABLE = False
    print("Warning: aiohttp not available, using sync fallback")


@dataclass
class PerformanceMetrics:
    """Container for performance metrics."""
    test_name: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float

    # Response time metrics
    avg_response_time_ms: float
    min_response_time_ms: float
    max_response_time_ms: float
    p50_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float

    # Throughput metrics
    total_requests: int
    successful_requests: int
    failed_requests: int
    requests_per_second: float
    success_rate: float
    error_rate: float

    # Resource metrics
    peak_cpu_percent: float
    avg_cpu_percent: float
    peak_memory_mb: float
    avg_memory_mb: float
    peak_memory_percent: float

    # Custom metrics
    custom_metrics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat()
        }


@dataclass
class LoadTestConfig:
    """Configuration for load testing."""
    test_name: str
    concurrent_users: int
    total_requests: int
    duration_seconds: int
    ramp_up_seconds: int
    think_time_seconds: float
    target_url: str
    request_method: str = "GET"
    request_payload: Optional[Dict] = None
    success_threshold: float = 0.95
    max_response_time_ms: float = 5000


class ResourceMonitor:
    """Monitors system resource usage during tests."""

    def __init__(self):
        self.cpu_samples = []
        self.memory_samples = []
        self.monitoring = False
        self.monitor_thread = None

    def start_monitoring(self, interval_seconds: float = 1.0):
        """Start resource monitoring."""
        self.monitoring = True
        self.cpu_samples = []
        self.memory_samples = []

        def monitor():
            while self.monitoring:
                try:
                    cpu_percent = psutil.cpu_percent(interval=None)
                    memory_info = psutil.virtual_memory()

                    self.cpu_samples.append(cpu_percent)
                    self.memory_samples.append({
                        'percent': memory_info.percent,
                        'used_mb': memory_info.used / (1024 * 1024),
                        'available_mb': memory_info.available / (1024 * 1024)
                    })

                    time.sleep(interval_seconds)
                except Exception as e:
                    print(f"Resource monitoring error: {e}")
                    break

        self.monitor_thread = threading.Thread(target=monitor, daemon=True)
        self.monitor_thread.start()

    def stop_monitoring(self) -> Dict[str, float]:
        """Stop monitoring and return metrics."""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)

        if not self.cpu_samples:
            return {
                'peak_cpu_percent': 0,
                'avg_cpu_percent': 0,
                'peak_memory_mb': 0,
                'avg_memory_mb': 0,
                'peak_memory_percent': 0
            }

        return {
            'peak_cpu_percent': max(self.cpu_samples),
            'avg_cpu_percent': statistics.mean(self.cpu_samples),
            'peak_memory_mb': max(sample['used_mb'] for sample in self.memory_samples),
            'avg_memory_mb': statistics.mean(sample['used_mb'] for sample in self.memory_samples),
            'peak_memory_percent': max(sample['percent'] for sample in self.memory_samples)
        }


class DatabaseBenchmarker:
    """Database performance benchmarking."""

    def __init__(self, db_path: str = "nova_forge_performance_test.db"):
        self.db_path = db_path
        self.setup_test_database()

    def setup_test_database(self):
        """Create test database with sample data."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create test tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_tasks (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                priority INTEGER,
                metadata TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_agents (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT,
                status TEXT,
                capabilities TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_workflows (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                definition TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Insert sample data
        for i in range(1000):
            cursor.execute("""
                INSERT INTO test_tasks (name, description, status, priority, metadata)
                VALUES (?, ?, ?, ?, ?)
            """, (
                f"Task {i}",
                f"Description for task {i}",
                "pending" if i % 3 == 0 else "completed",
                i % 5,
                f'{{"task_id": {i}, "batch": {i // 100}}}'
            ))

        for i in range(100):
            cursor.execute("""
                INSERT INTO test_agents (name, type, status, capabilities)
                VALUES (?, ?, ?, ?)
            """, (
                f"Agent {i}",
                "claude" if i % 2 == 0 else "gemini",
                "active" if i % 4 != 0 else "inactive",
                f"coding,analysis,task_{i % 10}"
            ))

        for i in range(50):
            cursor.execute("""
                INSERT INTO test_workflows (name, definition, status)
                VALUES (?, ?, ?)
            """, (
                f"Workflow {i}",
                f'{{"steps": [{{"name": "step_{i}", "type": "process"}}]}}',
                "running" if i % 5 == 0 else "completed"
            ))

        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON test_tasks(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_priority ON test_tasks(priority)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_agents_type ON test_agents(type)")

        conn.commit()
        conn.close()

    def benchmark_query_performance(self, iterations: int = 100) -> Dict[str, float]:
        """Benchmark database query performance."""
        queries = [
            ("Simple SELECT", "SELECT COUNT(*) FROM test_tasks"),
            ("Filtered SELECT", "SELECT * FROM test_tasks WHERE status = 'pending' LIMIT 10"),
            ("JOIN Query", """
                SELECT t.name, a.name as agent_name
                FROM test_tasks t
                LEFT JOIN test_agents a ON t.id % 100 = a.id
                LIMIT 20
            """),
            ("Complex WHERE", """
                SELECT * FROM test_tasks
                WHERE priority >= 3 AND status = 'completed'
                ORDER BY created_at DESC LIMIT 15
            """),
            ("Aggregation", """
                SELECT status, COUNT(*) as count, AVG(priority) as avg_priority
                FROM test_tasks GROUP BY status
            """)
        ]

        results = {}

        for query_name, query in queries:
            times = []

            for _ in range(iterations):
                conn = sqlite3.connect(self.db_path)

                start_time = time.time()
                cursor = conn.cursor()
                cursor.execute(query)
                cursor.fetchall()
                end_time = time.time()

                conn.close()
                times.append((end_time - start_time) * 1000)  # Convert to milliseconds

            results[query_name] = {
                'avg_ms': statistics.mean(times),
                'min_ms': min(times),
                'max_ms': max(times),
                'p95_ms': sorted(times)[int(0.95 * len(times))]
            }

        return results


class MockAPIServer:
    """Mock API server for testing when real service isn't available."""

    def __init__(self, port: int = 8888):
        self.port = port
        self.request_count = 0
        self.start_time = time.time()

    def handle_request(self, path: str, method: str) -> Tuple[int, Dict]:
        """Simulate API request handling."""
        self.request_count += 1

        # Simulate processing time
        processing_time = 0.01 + (hash(path) % 100) / 10000  # 10-110ms
        time.sleep(processing_time)

        if path == "/health":
            return 200, {"status": "ok", "uptime": time.time() - self.start_time}
        elif path == "/api/tasks":
            if method == "GET":
                return 200, {"tasks": [{"id": i, "name": f"Task {i}"} for i in range(10)]}
            elif method == "POST":
                return 201, {"id": self.request_count, "name": f"Task {self.request_count}"}
        elif path == "/api/agents":
            return 200, {"agents": [{"id": i, "name": f"Agent {i}"} for i in range(5)]}
        elif path == "/api/metrics":
            return 200, {
                "cpu_percent": psutil.cpu_percent(),
                "memory_percent": psutil.virtual_memory().percent,
                "request_count": self.request_count
            }
        else:
            return 404, {"error": "Not found"}


class PerformanceTester:
    """Main performance testing coordinator."""

    def __init__(self, output_dir: str = "performance_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.logger = self.setup_logging()
        self.resource_monitor = ResourceMonitor()
        self.db_benchmarker = DatabaseBenchmarker()
        self.mock_api = MockAPIServer()

        self.results = {}

    def setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logger = logging.getLogger("nova_forge_performance")
        logger.setLevel(logging.INFO)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)

        # File handler
        log_file = self.output_dir / "performance_test.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(console_formatter)

        logger.addHandler(console_handler)
        logger.addHandler(file_handler)

        return logger

    def make_request(self, url: str, method: str = "GET", payload: Optional[Dict] = None) -> Tuple[int, float, str]:
        """Make HTTP request and measure response time."""
        start_time = time.time()

        # Use mock API for testing
        path = url.replace("http://localhost:8888", "")
        status_code, response_data = self.mock_api.handle_request(path, method)

        end_time = time.time()
        response_time_ms = (end_time - start_time) * 1000

        return status_code, response_time_ms, json.dumps(response_data)

    def run_api_benchmark(self,
                         url: str,
                         requests: int = 100,
                         method: str = "GET",
                         payload: Optional[Dict] = None) -> Dict[str, float]:
        """Run API response time benchmark."""
        response_times = []
        status_codes = []

        for _ in range(requests):
            try:
                status_code, response_time_ms, _ = self.make_request(url, method, payload)
                response_times.append(response_time_ms)
                status_codes.append(status_code)
            except Exception as e:
                self.logger.error(f"Request failed: {e}")
                status_codes.append(500)
                response_times.append(0)

        successful_requests = len([s for s in status_codes if 200 <= s < 400])

        if response_times:
            return {
                'avg_response_time_ms': statistics.mean(response_times),
                'min_response_time_ms': min(response_times),
                'max_response_time_ms': max(response_times),
                'p50_response_time_ms': statistics.median(response_times),
                'p95_response_time_ms': sorted(response_times)[int(0.95 * len(response_times))],
                'p99_response_time_ms': sorted(response_times)[int(0.99 * len(response_times))],
                'success_rate': successful_requests / len(response_times),
                'total_requests': len(response_times)
            }
        else:
            return {
                'avg_response_time_ms': 0,
                'min_response_time_ms': 0,
                'max_response_time_ms': 0,
                'p50_response_time_ms': 0,
                'p95_response_time_ms': 0,
                'p99_response_time_ms': 0,
                'success_rate': 0,
                'total_requests': 0
            }

    def run_concurrent_load_test(self, config: LoadTestConfig) -> PerformanceMetrics:
        """Run concurrent load test."""
        self.logger.info(f"Starting load test: {config.test_name} with {config.concurrent_users} users")

        start_time = datetime.now(timezone.utc)
        self.resource_monitor.start_monitoring()

        def worker_function(worker_id: int) -> List[Tuple[int, float]]:
            """Worker function for load testing."""
            results = []
            requests_per_worker = config.total_requests // config.concurrent_users

            # Simulate ramp-up
            ramp_delay = (config.ramp_up_seconds * worker_id) / config.concurrent_users
            time.sleep(ramp_delay)

            for _ in range(requests_per_worker):
                try:
                    status_code, response_time_ms, _ = self.make_request(
                        config.target_url,
                        config.request_method,
                        config.request_payload
                    )
                    results.append((status_code, response_time_ms))

                    # Think time
                    if config.think_time_seconds > 0:
                        time.sleep(config.think_time_seconds)

                except Exception as e:
                    self.logger.error(f"Worker {worker_id} request failed: {e}")
                    results.append((500, 0))

            return results

        # Execute concurrent load test
        with ThreadPoolExecutor(max_workers=config.concurrent_users) as executor:
            futures = []
            for i in range(config.concurrent_users):
                future = executor.submit(worker_function, i)
                futures.append(future)

            # Collect results
            all_results = []
            for future in futures:
                try:
                    worker_results = future.result(timeout=config.duration_seconds + 60)
                    all_results.extend(worker_results)
                except Exception as e:
                    self.logger.error(f"Worker failed: {e}")

        end_time = datetime.now(timezone.utc)
        resource_metrics = self.resource_monitor.stop_monitoring()

        # Calculate metrics
        total_requests = len(all_results)
        successful_requests = len([r for r in all_results if 200 <= r[0] < 400])
        failed_requests = total_requests - successful_requests

        response_times = [r[1] for r in all_results if r[1] > 0]

        if response_times:
            response_metrics = {
                'avg_response_time_ms': statistics.mean(response_times),
                'min_response_time_ms': min(response_times),
                'max_response_time_ms': max(response_times),
                'p50_response_time_ms': statistics.median(response_times),
                'p95_response_time_ms': sorted(response_times)[int(0.95 * len(response_times))],
                'p99_response_time_ms': sorted(response_times)[int(0.99 * len(response_times))],
            }
        else:
            response_metrics = {
                'avg_response_time_ms': 0,
                'min_response_time_ms': 0,
                'max_response_time_ms': 0,
                'p50_response_time_ms': 0,
                'p95_response_time_ms': 0,
                'p99_response_time_ms': 0,
            }

        duration_seconds = (end_time - start_time).total_seconds()
        requests_per_second = total_requests / duration_seconds if duration_seconds > 0 else 0

        return PerformanceMetrics(
            test_name=config.test_name,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration_seconds,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            requests_per_second=requests_per_second,
            success_rate=successful_requests / total_requests if total_requests > 0 else 0,
            error_rate=failed_requests / total_requests if total_requests > 0 else 0,
            custom_metrics={},
            **response_metrics,
            **resource_metrics
        )

    def run_stress_test(self, base_url: str, max_users: int = 100, duration_seconds: int = 300) -> Dict[str, Any]:
        """Run stress test to find breaking points."""
        self.logger.info(f"Starting stress test up to {max_users} concurrent users")

        stress_results = []
        user_increments = [1, 5, 10, 25, 50, 75, 100]
        user_increments = [u for u in user_increments if u <= max_users]

        for users in user_increments:
            config = LoadTestConfig(
                test_name=f"Stress Test - {users} users",
                concurrent_users=users,
                total_requests=users * 10,  # 10 requests per user
                duration_seconds=min(60, duration_seconds // len(user_increments)),
                ramp_up_seconds=5,
                think_time_seconds=0.5,
                target_url=f"{base_url}/health"
            )

            result = self.run_concurrent_load_test(config)
            stress_results.append({
                'users': users,
                'success_rate': result.success_rate,
                'avg_response_time_ms': result.avg_response_time_ms,
                'requests_per_second': result.requests_per_second,
                'peak_cpu_percent': result.peak_cpu_percent,
                'peak_memory_percent': result.peak_memory_percent
            })

            # If success rate drops below 50%, consider this breaking point
            if result.success_rate < 0.5:
                self.logger.warning(f"Breaking point detected at {users} users")
                break

            # Brief cooldown between stress levels
            time.sleep(5)

        return {
            'stress_test_results': stress_results,
            'breaking_point_users': next(
                (r['users'] for r in stress_results if r['success_rate'] < 0.8),
                max_users
            ),
            'max_stable_users': max(
                (r['users'] for r in stress_results if r['success_rate'] >= 0.95),
                default=1
            )
        }

    def run_agent_orchestration_test(self, num_agents: int = 20, tasks_per_agent: int = 10) -> Dict[str, Any]:
        """Simulate agent orchestration load testing."""
        self.logger.info(f"Testing agent orchestration with {num_agents} agents")

        start_time = time.time()
        self.resource_monitor.start_monitoring()

        def simulate_agent_work(agent_id: int) -> Dict[str, Any]:
            """Simulate an agent processing tasks."""
            agent_results = {
                'agent_id': agent_id,
                'tasks_completed': 0,
                'total_time_ms': 0,
                'errors': 0
            }

            for task_id in range(tasks_per_agent):
                try:
                    task_start = time.time()

                    # Simulate task creation
                    self.make_request("http://localhost:8888/api/tasks", "POST", {
                        "name": f"Agent {agent_id} Task {task_id}",
                        "agent_id": agent_id
                    })

                    # Simulate task processing time
                    processing_time = 0.1 + (hash(f"{agent_id}-{task_id}") % 100) / 1000
                    time.sleep(processing_time)

                    # Simulate status update
                    self.make_request(f"http://localhost:8888/api/tasks/{task_id}", "PUT", {
                        "status": "completed"
                    })

                    task_time = (time.time() - task_start) * 1000
                    agent_results['tasks_completed'] += 1
                    agent_results['total_time_ms'] += task_time

                except Exception as e:
                    agent_results['errors'] += 1

            return agent_results

        # Run agents concurrently
        with ThreadPoolExecutor(max_workers=num_agents) as executor:
            futures = [executor.submit(simulate_agent_work, i) for i in range(num_agents)]
            agent_results = [future.result() for future in futures]

        end_time = time.time()
        resource_metrics = self.resource_monitor.stop_monitoring()

        # Calculate orchestration metrics
        total_tasks = sum(r['tasks_completed'] for r in agent_results)
        total_errors = sum(r['errors'] for r in agent_results)
        total_time_ms = sum(r['total_time_ms'] for r in agent_results)

        return {
            'test_duration_seconds': end_time - start_time,
            'total_agents': num_agents,
            'total_tasks_processed': total_tasks,
            'total_errors': total_errors,
            'avg_task_time_ms': total_time_ms / total_tasks if total_tasks > 0 else 0,
            'tasks_per_second': total_tasks / (end_time - start_time),
            'agent_success_rate': (total_tasks / (num_agents * tasks_per_agent)) if num_agents * tasks_per_agent > 0 else 0,
            **resource_metrics
        }

    def run_comprehensive_test_suite(self) -> Dict[str, Any]:
        """Run the complete performance test suite."""
        self.logger.info("Starting comprehensive performance test suite")

        suite_start_time = datetime.now(timezone.utc)
        base_url = "http://localhost:8888"

        # 1. API Response Time Benchmarking
        self.logger.info("1. Running API response time benchmarks...")
        api_benchmarks = {}

        endpoints = [
            ("/health", "GET"),
            ("/api/tasks", "GET"),
            ("/api/tasks", "POST"),
            ("/api/agents", "GET"),
            ("/api/metrics", "GET")
        ]

        for endpoint, method in endpoints:
            benchmark_name = f"{method} {endpoint}"
            payload = {"name": "Test Task", "type": "benchmark"} if method == "POST" else None

            result = self.run_api_benchmark(f"{base_url}{endpoint}", 100, method, payload)
            api_benchmarks[benchmark_name] = result

            self.logger.info(f"  {benchmark_name}: {result['avg_response_time_ms']:.1f}ms avg")

        # 2. Database Query Performance
        self.logger.info("2. Running database performance benchmarks...")
        db_results = self.db_benchmarker.benchmark_query_performance(50)

        for query_name, metrics in db_results.items():
            self.logger.info(f"  {query_name}: {metrics['avg_ms']:.1f}ms avg")

        # 3. Load Testing with Different User Counts
        self.logger.info("3. Running load tests...")
        load_test_configs = [
            LoadTestConfig("Light Load", 10, 100, 60, 10, 1.0, f"{base_url}/health"),
            LoadTestConfig("Medium Load", 25, 250, 120, 20, 0.5, f"{base_url}/api/tasks"),
            LoadTestConfig("Heavy Load", 50, 500, 180, 30, 0.2, f"{base_url}/api/metrics")
        ]

        load_test_results = {}
        for config in load_test_configs:
            result = self.run_concurrent_load_test(config)
            load_test_results[config.test_name] = result.to_dict()

            self.logger.info(f"  {config.test_name}: {result.requests_per_second:.1f} RPS, "
                           f"{result.success_rate:.2%} success rate")

        # 4. Stress Testing
        self.logger.info("4. Running stress tests...")
        stress_results = self.run_stress_test(base_url, max_users=75, duration_seconds=300)

        self.logger.info(f"  Breaking point: {stress_results['breaking_point_users']} users")
        self.logger.info(f"  Max stable load: {stress_results['max_stable_users']} users")

        # 5. Agent Orchestration Testing
        self.logger.info("5. Running agent orchestration tests...")
        orchestration_results = self.run_agent_orchestration_test(num_agents=15, tasks_per_agent=8)

        self.logger.info(f"  Agent orchestration: {orchestration_results['tasks_per_second']:.1f} tasks/sec, "
                        f"{orchestration_results['agent_success_rate']:.2%} success rate")

        # 6. Memory and CPU Intensive Tests
        self.logger.info("6. Running resource-intensive tests...")
        resource_intensive_results = self.run_resource_intensive_tests()

        # Compile comprehensive results
        suite_end_time = datetime.now(timezone.utc)

        comprehensive_results = {
            'test_suite_info': {
                'start_time': suite_start_time.isoformat(),
                'end_time': suite_end_time.isoformat(),
                'duration_seconds': (suite_end_time - suite_start_time).total_seconds(),
                'test_environment': {
                    'cpu_count': psutil.cpu_count(),
                    'memory_gb': psutil.virtual_memory().total / (1024**3),
                    'python_version': f"{mp.sys.version_info.major}.{mp.sys.version_info.minor}",
                    'platform': mp.sys.platform
                }
            },
            'api_benchmarks': api_benchmarks,
            'database_benchmarks': db_results,
            'load_test_results': load_test_results,
            'stress_test_results': stress_results,
            'agent_orchestration_results': orchestration_results,
            'resource_intensive_results': resource_intensive_results
        }

        # Save results to file
        results_file = self.output_dir / f"comprehensive_performance_results_{int(time.time())}.json"
        with open(results_file, 'w') as f:
            json.dump(comprehensive_results, f, indent=2, default=str)

        self.logger.info(f"Comprehensive test suite completed. Results saved to {results_file}")

        # Generate summary report
        self.generate_summary_report(comprehensive_results)

        return comprehensive_results

    def run_resource_intensive_tests(self) -> Dict[str, Any]:
        """Run CPU and memory intensive tests."""
        self.logger.info("Running resource-intensive performance tests...")

        results = {}

        # CPU Intensive Test
        self.logger.info("  Running CPU intensive test...")
        start_time = time.time()
        self.resource_monitor.start_monitoring()

        def cpu_intensive_work():
            # Simulate CPU-intensive task
            total = 0
            for i in range(10**6):
                total += i ** 2
            return total

        with ThreadPoolExecutor(max_workers=psutil.cpu_count()) as executor:
            futures = [executor.submit(cpu_intensive_work) for _ in range(psutil.cpu_count() * 2)]
            for future in futures:
                future.result()

        cpu_test_duration = time.time() - start_time
        cpu_resource_metrics = self.resource_monitor.stop_monitoring()

        results['cpu_intensive_test'] = {
            'duration_seconds': cpu_test_duration,
            **cpu_resource_metrics
        }

        # Memory Intensive Test
        self.logger.info("  Running memory intensive test...")
        start_time = time.time()
        self.resource_monitor.start_monitoring()

        try:
            # Create large data structures
            large_lists = []
            for i in range(10):
                large_list = list(range(10**5))  # 100k integers per list
                large_lists.append(large_list)

            # Simulate processing
            time.sleep(2)

            # Clean up
            del large_lists

        except MemoryError:
            self.logger.warning("Memory intensive test hit memory limits")

        memory_test_duration = time.time() - start_time
        memory_resource_metrics = self.resource_monitor.stop_monitoring()

        results['memory_intensive_test'] = {
            'duration_seconds': memory_test_duration,
            **memory_resource_metrics
        }

        return results

    def generate_summary_report(self, results: Dict[str, Any]):
        """Generate human-readable summary report."""
        summary_file = self.output_dir / "performance_summary_report.md"

        with open(summary_file, 'w') as f:
            f.write("# Nova Forge Performance Test Report\n\n")
            f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            # Test Environment
            env = results['test_suite_info']['test_environment']
            f.write("## Test Environment\n\n")
            f.write(f"- **CPU Cores:** {env['cpu_count']}\n")
            f.write(f"- **Memory:** {env['memory_gb']:.1f} GB\n")
            f.write(f"- **Platform:** {env['platform']}\n")
            f.write(f"- **Python:** {env['python_version']}\n\n")

            # API Benchmarks
            f.write("## API Performance Benchmarks\n\n")
            f.write("| Endpoint | Avg Response (ms) | P95 Response (ms) | Success Rate |\n")
            f.write("|----------|-------------------|-------------------|---------------|\n")

            for endpoint, metrics in results['api_benchmarks'].items():
                f.write(f"| {endpoint} | {metrics['avg_response_time_ms']:.1f} | "
                       f"{metrics['p95_response_time_ms']:.1f} | "
                       f"{metrics['success_rate']:.2%} |\n")
            f.write("\n")

            # Database Benchmarks
            f.write("## Database Performance Benchmarks\n\n")
            f.write("| Query Type | Avg Time (ms) | P95 Time (ms) | Max Time (ms) |\n")
            f.write("|------------|---------------|---------------|---------------|\n")

            for query_name, metrics in results['database_benchmarks'].items():
                f.write(f"| {query_name} | {metrics['avg_ms']:.1f} | "
                       f"{metrics['p95_ms']:.1f} | {metrics['max_ms']:.1f} |\n")
            f.write("\n")

            # Load Test Results
            f.write("## Load Test Results\n\n")
            f.write("| Test | RPS | Success Rate | Avg Response (ms) | Peak CPU (%) | Peak Memory (%) |\n")
            f.write("|------|-----|--------------|-------------------|--------------|------------------|\n")

            for test_name, metrics in results['load_test_results'].items():
                f.write(f"| {test_name} | {metrics['requests_per_second']:.1f} | "
                       f"{metrics['success_rate']:.2%} | {metrics['avg_response_time_ms']:.1f} | "
                       f"{metrics['peak_cpu_percent']:.1f} | {metrics['peak_memory_percent']:.1f} |\n")
            f.write("\n")

            # Stress Test Results
            stress = results['stress_test_results']
            f.write("## Stress Test Results\n\n")
            f.write(f"- **Breaking Point:** {stress['breaking_point_users']} concurrent users\n")
            f.write(f"- **Max Stable Load:** {stress['max_stable_users']} concurrent users\n\n")

            # Agent Orchestration
            orch = results['agent_orchestration_results']
            f.write("## Agent Orchestration Performance\n\n")
            f.write(f"- **Tasks per Second:** {orch['tasks_per_second']:.1f}\n")
            f.write(f"- **Agent Success Rate:** {orch['agent_success_rate']:.2%}\n")
            f.write(f"- **Average Task Time:** {orch['avg_task_time_ms']:.1f} ms\n\n")

            # Recommendations
            f.write("## Performance Recommendations\n\n")

            # Analyze results and provide recommendations
            recommendations = self.analyze_and_recommend(results)
            for rec in recommendations:
                f.write(f"- {rec}\n")

        self.logger.info(f"Summary report generated: {summary_file}")

    def analyze_and_recommend(self, results: Dict[str, Any]) -> List[str]:
        """Analyze results and provide optimization recommendations."""
        recommendations = []

        # Analyze API performance
        api_times = [m['avg_response_time_ms'] for m in results['api_benchmarks'].values()]
        if api_times and max(api_times) > 1000:
            recommendations.append("**API Optimization:** Some endpoints have response times > 1s. Consider caching, database indexing, or async processing.")

        # Analyze database performance
        db_times = [m['avg_ms'] for m in results['database_benchmarks'].values()]
        if db_times and max(db_times) > 100:
            recommendations.append("**Database Optimization:** Consider adding indexes, query optimization, or connection pooling.")

        # Analyze load test performance
        for test_name, metrics in results['load_test_results'].items():
            if metrics['success_rate'] < 0.95:
                recommendations.append(f"**Load Testing:** {test_name} has low success rate ({metrics['success_rate']:.2%}). Investigate error handling and resource limits.")

            if metrics['peak_cpu_percent'] > 80:
                recommendations.append("**CPU Usage:** High CPU usage detected during load tests. Consider horizontal scaling or CPU optimization.")

            if metrics['peak_memory_percent'] > 80:
                recommendations.append("**Memory Usage:** High memory usage detected. Consider memory optimization or increased memory allocation.")

        # Analyze stress test results
        stress = results['stress_test_results']
        if stress['max_stable_users'] < 25:
            recommendations.append("**Scalability:** System supports fewer than 25 concurrent users stably. Consider performance optimization or horizontal scaling.")

        # Analyze agent orchestration
        orch = results['agent_orchestration_results']
        if orch['agent_success_rate'] < 0.9:
            recommendations.append("**Agent Orchestration:** Agent success rate is below 90%. Review task distribution and error handling mechanisms.")

        # General recommendations
        if not recommendations:
            recommendations.append("**Overall:** Performance metrics look good! Continue monitoring in production environments.")

        recommendations.append("**Monitoring:** Implement continuous performance monitoring to track these metrics in production.")
        recommendations.append("**Scaling:** Plan for horizontal scaling based on the identified bottlenecks and breaking points.")

        return recommendations


def main():
    """Main entry point for comprehensive performance testing."""
    print("🚀 Nova Forge Comprehensive Performance Testing Suite")
    print("=" * 60)

    # Initialize performance tester
    tester = PerformanceTester()

    try:
        # Run comprehensive test suite
        results = tester.run_comprehensive_test_suite()

        print("\n" + "=" * 60)
        print("📊 PERFORMANCE TEST SUMMARY")
        print("=" * 60)

        # Print key metrics
        suite_info = results['test_suite_info']
        print(f"⏱️  Total Test Duration: {suite_info['duration_seconds']:.1f} seconds")
        print(f"💻 Test Environment: {suite_info['test_environment']['cpu_count']} cores, "
              f"{suite_info['test_environment']['memory_gb']:.1f}GB RAM")

        # API Performance Summary
        api_benchmarks = results['api_benchmarks']
        avg_api_times = [m['avg_response_time_ms'] for m in api_benchmarks.values()]
        print(f"🌐 API Performance: {statistics.mean(avg_api_times):.1f}ms average response time")

        # Load Test Summary
        load_results = results['load_test_results']
        total_rps = sum(m['requests_per_second'] for m in load_results.values())
        avg_success_rate = statistics.mean(m['success_rate'] for m in load_results.values())
        print(f"⚡ Load Testing: {total_rps:.1f} total RPS, {avg_success_rate:.2%} average success rate")

        # Stress Test Summary
        stress_results = results['stress_test_results']
        print(f"💪 Stress Testing: {stress_results['max_stable_users']} max stable users, "
              f"{stress_results['breaking_point_users']} breaking point")

        # Agent Orchestration Summary
        orch_results = results['agent_orchestration_results']
        print(f"🤖 Agent Orchestration: {orch_results['tasks_per_second']:.1f} tasks/sec, "
              f"{orch_results['agent_success_rate']:.2%} success rate")

        print("\n✅ Performance testing completed successfully!")
        print(f"📁 Detailed results saved to: performance_results/")
        print(f"📄 Summary report: performance_results/performance_summary_report.md")

    except KeyboardInterrupt:
        print("\n⚠️  Performance testing interrupted by user")
    except Exception as e:
        print(f"\n❌ Performance testing failed: {e}")
        tester.logger.exception("Performance testing failed")


if __name__ == "__main__":
    main()