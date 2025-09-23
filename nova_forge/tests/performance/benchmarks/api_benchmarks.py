"""
Advanced API Performance Benchmarks for Nova Forge Phase 3.

This module provides comprehensive API performance benchmarking capabilities
including response time analysis, throughput testing, latency distribution,
and performance regression detection.
"""

import asyncio
import json
import logging
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import concurrent.futures

import aiohttp
import requests
from pydantic import BaseModel


class BenchmarkType(Enum):
    """Types of API benchmarks."""
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    CONCURRENCY = "concurrency"
    STRESS = "stress"
    ENDURANCE = "endurance"
    SPIKE = "spike"


class HttpMethod(Enum):
    """HTTP methods for benchmarking."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


@dataclass
class BenchmarkConfig:
    """Configuration for API benchmarks."""
    name: str
    url: str
    method: HttpMethod = HttpMethod.GET
    headers: Dict[str, str] = None
    body: Optional[Union[str, Dict[str, Any]]] = None
    timeout: float = 30.0
    concurrent_requests: int = 10
    total_requests: int = 100
    duration_seconds: Optional[float] = None
    ramp_up_time: float = 0.0
    think_time: float = 0.0
    benchmark_type: BenchmarkType = BenchmarkType.RESPONSE_TIME
    success_criteria: Dict[str, float] = None

    def __post_init__(self):
        if self.headers is None:
            self.headers = {}
        if self.success_criteria is None:
            self.success_criteria = {
                'max_response_time_ms': 5000,
                'min_success_rate': 0.95,
                'max_error_rate': 0.05
            }


@dataclass
class RequestResult:
    """Result of a single request."""
    request_id: str
    timestamp: datetime
    response_time_ms: float
    status_code: int
    success: bool
    error_message: Optional[str] = None
    response_size_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class BenchmarkResult:
    """Results of an API benchmark."""
    benchmark_name: str
    config: BenchmarkConfig
    start_time: datetime
    end_time: datetime
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_response_time_ms: float
    min_response_time_ms: float
    max_response_time_ms: float
    p50_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float
    requests_per_second: float
    success_rate: float
    error_rate: float
    throughput_mbps: float
    concurrency_achieved: int
    results: List[RequestResult]
    errors: List[str]
    passed_criteria: bool = False

    @property
    def duration_seconds(self) -> float:
        """Calculate total duration."""
        return (self.end_time - self.start_time).total_seconds()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'duration_seconds': self.duration_seconds,
            'config': asdict(self.config),
            'results': [r.to_dict() for r in self.results]
        }


class APIBenchmarkEngine:
    """
    Advanced API benchmark engine for performance testing.

    Provides comprehensive API performance testing capabilities including
    response time analysis, throughput testing, concurrent load testing,
    and performance regression detection.
    """

    def __init__(self, work_dir: Path = Path("api_benchmarks")):
        """
        Initialize API benchmark engine.

        Args:
            work_dir: Working directory for benchmark artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Results storage
        self.benchmark_history: List[BenchmarkResult] = []
        self.performance_baselines: Dict[str, Dict[str, float]] = {}

        # Session management
        self.http_session: Optional[aiohttp.ClientSession] = None

        # Setup logging
        self._setup_logging()

        # Load historical data
        self._load_benchmark_history()

    def _setup_logging(self):
        """Setup benchmark logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"api_benchmarks.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "api_benchmarks.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_benchmark_history(self):
        """Load historical benchmark data."""
        history_file = self.work_dir / "benchmark_history.json"

        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    history_data = json.load(f)

                # Convert back to BenchmarkResult objects (simplified)
                self.benchmark_history = history_data

                self.logger.info(f"Loaded {len(self.benchmark_history)} historical benchmarks")

            except Exception as e:
                self.logger.error(f"Failed to load benchmark history: {str(e)}")

        # Load performance baselines
        baselines_file = self.work_dir / "performance_baselines.json"
        if baselines_file.exists():
            try:
                with open(baselines_file, 'r') as f:
                    self.performance_baselines = json.load(f)

                self.logger.info(f"Loaded baselines for {len(self.performance_baselines)} benchmarks")

            except Exception as e:
                self.logger.error(f"Failed to load performance baselines: {str(e)}")

    async def _get_http_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session."""
        if self.http_session is None or self.http_session.closed:
            connector = aiohttp.TCPConnector(
                limit=100,
                limit_per_host=50,
                ttl_dns_cache=300,
                use_dns_cache=True
            )
            timeout = aiohttp.ClientTimeout(total=60)
            self.http_session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout
            )
        return self.http_session

    async def run_benchmark(self, config: BenchmarkConfig) -> BenchmarkResult:
        """
        Run a single API benchmark.

        Args:
            config: Benchmark configuration

        Returns:
            Benchmark results
        """
        self.logger.info(f"Starting benchmark: {config.name}")

        start_time = datetime.now(timezone.utc)
        results: List[RequestResult] = []
        errors: List[str] = []

        try:
            if config.benchmark_type == BenchmarkType.RESPONSE_TIME:
                results = await self._run_response_time_benchmark(config)
            elif config.benchmark_type == BenchmarkType.THROUGHPUT:
                results = await self._run_throughput_benchmark(config)
            elif config.benchmark_type == BenchmarkType.CONCURRENCY:
                results = await self._run_concurrency_benchmark(config)
            elif config.benchmark_type == BenchmarkType.STRESS:
                results = await self._run_stress_benchmark(config)
            elif config.benchmark_type == BenchmarkType.ENDURANCE:
                results = await self._run_endurance_benchmark(config)
            elif config.benchmark_type == BenchmarkType.SPIKE:
                results = await self._run_spike_benchmark(config)
            else:
                raise ValueError(f"Unknown benchmark type: {config.benchmark_type}")

        except Exception as e:
            error_msg = f"Benchmark execution failed: {str(e)}"
            self.logger.error(error_msg)
            errors.append(error_msg)

        end_time = datetime.now(timezone.utc)

        # Calculate metrics
        benchmark_result = self._calculate_benchmark_metrics(
            config, start_time, end_time, results, errors
        )

        # Check success criteria
        benchmark_result.passed_criteria = self._check_success_criteria(
            benchmark_result, config.success_criteria
        )

        # Store results
        self.benchmark_history.append(benchmark_result)
        await self._save_benchmark_result(benchmark_result)

        self.logger.info(f"Benchmark completed: {config.name} - "
                        f"Success Rate: {benchmark_result.success_rate:.1%}, "
                        f"Avg Response Time: {benchmark_result.avg_response_time_ms:.1f}ms")

        return benchmark_result

    async def _run_response_time_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run response time benchmark."""
        results = []
        session = await self._get_http_session()

        for i in range(config.total_requests):
            request_id = f"{config.name}-{i+1}"
            result = await self._make_single_request(session, config, request_id)
            results.append(result)

            # Think time between requests
            if config.think_time > 0:
                await asyncio.sleep(config.think_time)

        return results

    async def _run_throughput_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run throughput benchmark with concurrent requests."""
        results = []
        session = await self._get_http_session()

        # Calculate requests per batch
        batch_size = config.concurrent_requests
        total_batches = config.total_requests // batch_size

        for batch in range(total_batches):
            # Create batch of concurrent requests
            batch_tasks = []
            for i in range(batch_size):
                request_id = f"{config.name}-batch{batch+1}-req{i+1}"
                task = self._make_single_request(session, config, request_id)
                batch_tasks.append(task)

            # Execute batch concurrently
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

            # Process results
            for result in batch_results:
                if isinstance(result, RequestResult):
                    results.append(result)
                else:
                    # Handle exceptions
                    error_result = RequestResult(
                        request_id=f"{config.name}-batch{batch+1}-error",
                        timestamp=datetime.now(timezone.utc),
                        response_time_ms=0,
                        status_code=0,
                        success=False,
                        error_message=str(result)
                    )
                    results.append(error_result)

            # Ramp-up delay between batches
            if config.ramp_up_time > 0:
                await asyncio.sleep(config.ramp_up_time / total_batches)

        return results

    async def _run_concurrency_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run concurrency benchmark with varying concurrent users."""
        results = []
        session = await self._get_http_session()

        # Test different concurrency levels
        concurrency_levels = [1, 5, 10, 20, 50, config.concurrent_requests]
        requests_per_level = config.total_requests // len(concurrency_levels)

        for concurrency in concurrency_levels:
            self.logger.info(f"Testing concurrency level: {concurrency}")

            # Run requests at this concurrency level
            batch_tasks = []
            for i in range(min(requests_per_level, concurrency)):
                request_id = f"{config.name}-concurrency{concurrency}-req{i+1}"
                task = self._make_single_request(session, config, request_id)
                batch_tasks.append(task)

            level_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

            for result in level_results:
                if isinstance(result, RequestResult):
                    results.append(result)

        return results

    async def _run_stress_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run stress benchmark with gradually increasing load."""
        results = []
        session = await self._get_http_session()

        # Gradually increase load
        max_concurrent = config.concurrent_requests
        duration_per_level = (config.duration_seconds or 60) / max_concurrent

        for concurrent_level in range(1, max_concurrent + 1):
            level_start = time.time()

            while time.time() - level_start < duration_per_level:
                # Create batch at current concurrency level
                batch_tasks = []
                for i in range(concurrent_level):
                    request_id = f"{config.name}-stress{concurrent_level}-{len(results)+i+1}"
                    task = self._make_single_request(session, config, request_id)
                    batch_tasks.append(task)

                batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

                for result in batch_results:
                    if isinstance(result, RequestResult):
                        results.append(result)

                # Short pause between batches
                await asyncio.sleep(0.1)

        return results

    async def _run_endurance_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run endurance benchmark for sustained load."""
        results = []
        session = await self._get_http_session()

        duration = config.duration_seconds or 300  # Default 5 minutes
        start_time = time.time()
        request_counter = 0

        self.logger.info(f"Running endurance test for {duration} seconds")

        while time.time() - start_time < duration:
            # Maintain constant concurrent load
            batch_tasks = []
            for i in range(config.concurrent_requests):
                request_id = f"{config.name}-endurance-{request_counter+i+1}"
                task = self._make_single_request(session, config, request_id)
                batch_tasks.append(task)

            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

            for result in batch_results:
                if isinstance(result, RequestResult):
                    results.append(result)

            request_counter += config.concurrent_requests

            # Maintain steady rate
            await asyncio.sleep(1.0)

        return results

    async def _run_spike_benchmark(self, config: BenchmarkConfig) -> List[RequestResult]:
        """Run spike benchmark with sudden load increases."""
        results = []
        session = await self._get_http_session()

        # Normal load phase
        normal_load = max(1, config.concurrent_requests // 10)
        spike_load = config.concurrent_requests

        phases = [
            (normal_load, 30),  # Normal load for 30 seconds
            (spike_load, 60),   # Spike load for 60 seconds
            (normal_load, 30),  # Back to normal for 30 seconds
        ]

        for phase_load, phase_duration in phases:
            phase_start = time.time()
            self.logger.info(f"Spike test phase: {phase_load} concurrent requests for {phase_duration}s")

            while time.time() - phase_start < phase_duration:
                batch_tasks = []
                for i in range(phase_load):
                    request_id = f"{config.name}-spike{phase_load}-{len(results)+i+1}"
                    task = self._make_single_request(session, config, request_id)
                    batch_tasks.append(task)

                batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

                for result in batch_results:
                    if isinstance(result, RequestResult):
                        results.append(result)

                await asyncio.sleep(0.5)

        return results

    async def _make_single_request(self, session: aiohttp.ClientSession,
                                 config: BenchmarkConfig, request_id: str) -> RequestResult:
        """Make a single HTTP request and record results."""
        start_time = time.time()
        timestamp = datetime.now(timezone.utc)

        try:
            # Prepare request
            method = config.method.value
            url = config.url
            headers = config.headers or {}

            # Prepare body
            json_data = None
            data = None
            if config.body:
                if isinstance(config.body, dict):
                    json_data = config.body
                    headers['Content-Type'] = 'application/json'
                else:
                    data = config.body

            # Make request
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                json=json_data,
                data=data,
                timeout=aiohttp.ClientTimeout(total=config.timeout)
            ) as response:
                response_text = await response.text()
                response_time_ms = (time.time() - start_time) * 1000

                # Determine success
                success = 200 <= response.status < 400

                return RequestResult(
                    request_id=request_id,
                    timestamp=timestamp,
                    response_time_ms=response_time_ms,
                    status_code=response.status,
                    success=success,
                    response_size_bytes=len(response_text.encode('utf-8')),
                    error_message=None if success else f"HTTP {response.status}"
                )

        except Exception as e:
            response_time_ms = (time.time() - start_time) * 1000

            return RequestResult(
                request_id=request_id,
                timestamp=timestamp,
                response_time_ms=response_time_ms,
                status_code=0,
                success=False,
                error_message=str(e)
            )

    def _calculate_benchmark_metrics(self, config: BenchmarkConfig,
                                   start_time: datetime, end_time: datetime,
                                   results: List[RequestResult],
                                   errors: List[str]) -> BenchmarkResult:
        """Calculate comprehensive benchmark metrics."""
        total_requests = len(results)
        successful_requests = len([r for r in results if r.success])
        failed_requests = total_requests - successful_requests

        if not results:
            # No results to analyze
            return BenchmarkResult(
                benchmark_name=config.name,
                config=config,
                start_time=start_time,
                end_time=end_time,
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                avg_response_time_ms=0,
                min_response_time_ms=0,
                max_response_time_ms=0,
                p50_response_time_ms=0,
                p95_response_time_ms=0,
                p99_response_time_ms=0,
                requests_per_second=0,
                success_rate=0,
                error_rate=1.0,
                throughput_mbps=0,
                concurrency_achieved=0,
                results=results,
                errors=errors
            )

        # Response time statistics
        response_times = [r.response_time_ms for r in results if r.success]

        if response_times:
            avg_response_time = statistics.mean(response_times)
            min_response_time = min(response_times)
            max_response_time = max(response_times)
            p50_response_time = statistics.median(response_times)

            # Calculate percentiles
            sorted_times = sorted(response_times)
            p95_index = int(0.95 * len(sorted_times))
            p99_index = int(0.99 * len(sorted_times))
            p95_response_time = sorted_times[min(p95_index, len(sorted_times) - 1)]
            p99_response_time = sorted_times[min(p99_index, len(sorted_times) - 1)]
        else:
            avg_response_time = 0
            min_response_time = 0
            max_response_time = 0
            p50_response_time = 0
            p95_response_time = 0
            p99_response_time = 0

        # Calculate rates
        duration_seconds = (end_time - start_time).total_seconds()
        requests_per_second = total_requests / duration_seconds if duration_seconds > 0 else 0
        success_rate = successful_requests / total_requests if total_requests > 0 else 0
        error_rate = failed_requests / total_requests if total_requests > 0 else 0

        # Calculate throughput
        total_bytes = sum(r.response_size_bytes for r in results if r.success)
        throughput_mbps = (total_bytes * 8) / (duration_seconds * 1_000_000) if duration_seconds > 0 else 0

        # Estimate achieved concurrency
        concurrency_achieved = min(config.concurrent_requests, len(results))

        return BenchmarkResult(
            benchmark_name=config.name,
            config=config,
            start_time=start_time,
            end_time=end_time,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            avg_response_time_ms=avg_response_time,
            min_response_time_ms=min_response_time,
            max_response_time_ms=max_response_time,
            p50_response_time_ms=p50_response_time,
            p95_response_time_ms=p95_response_time,
            p99_response_time_ms=p99_response_time,
            requests_per_second=requests_per_second,
            success_rate=success_rate,
            error_rate=error_rate,
            throughput_mbps=throughput_mbps,
            concurrency_achieved=concurrency_achieved,
            results=results,
            errors=errors
        )

    def _check_success_criteria(self, result: BenchmarkResult,
                              criteria: Dict[str, float]) -> bool:
        """Check if benchmark meets success criteria."""
        for criterion, threshold in criteria.items():
            if criterion == 'max_response_time_ms':
                if result.avg_response_time_ms > threshold:
                    return False
            elif criterion == 'min_success_rate':
                if result.success_rate < threshold:
                    return False
            elif criterion == 'max_error_rate':
                if result.error_rate > threshold:
                    return False
            elif criterion == 'min_requests_per_second':
                if result.requests_per_second < threshold:
                    return False

        return True

    async def _save_benchmark_result(self, result: BenchmarkResult):
        """Save benchmark result to storage."""
        # Save individual result
        results_dir = self.work_dir / "results"
        results_dir.mkdir(exist_ok=True)

        result_file = results_dir / f"{result.benchmark_name}_{result.start_time.strftime('%Y%m%d_%H%M%S')}.json"

        with open(result_file, 'w') as f:
            json.dump(result.to_dict(), f, indent=2, default=str)

        # Update history
        history_file = self.work_dir / "benchmark_history.json"

        # Convert to serializable format
        history_data = [result.to_dict() for result in self.benchmark_history]

        with open(history_file, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)

    async def run_benchmark_suite(self, configs: List[BenchmarkConfig]) -> List[BenchmarkResult]:
        """
        Run a suite of benchmarks.

        Args:
            configs: List of benchmark configurations

        Returns:
            List of benchmark results
        """
        self.logger.info(f"Running benchmark suite with {len(configs)} benchmarks")

        results = []

        for config in configs:
            try:
                result = await self.run_benchmark(config)
                results.append(result)

                # Brief pause between benchmarks
                await asyncio.sleep(1.0)

            except Exception as e:
                self.logger.error(f"Benchmark {config.name} failed: {str(e)}")

        # Generate suite summary
        await self._generate_suite_summary(results)

        self.logger.info(f"Benchmark suite completed: {len(results)} benchmarks")

        return results

    async def _generate_suite_summary(self, results: List[BenchmarkResult]):
        """Generate summary report for benchmark suite."""
        summary = {
            'suite_execution_time': datetime.now(timezone.utc).isoformat(),
            'total_benchmarks': len(results),
            'passed_benchmarks': len([r for r in results if r.passed_criteria]),
            'failed_benchmarks': len([r for r in results if not r.passed_criteria]),
            'benchmarks': []
        }

        for result in results:
            summary['benchmarks'].append({
                'name': result.benchmark_name,
                'success_rate': result.success_rate,
                'avg_response_time_ms': result.avg_response_time_ms,
                'requests_per_second': result.requests_per_second,
                'passed_criteria': result.passed_criteria
            })

        # Save summary
        summary_file = self.work_dir / f"suite_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2, default=str)

    def analyze_performance_trends(self, benchmark_name: str) -> Dict[str, Any]:
        """
        Analyze performance trends for a specific benchmark.

        Args:
            benchmark_name: Name of benchmark to analyze

        Returns:
            Trend analysis results
        """
        # Filter results for this benchmark
        benchmark_results = [
            result for result in self.benchmark_history
            if isinstance(result, dict) and result.get('benchmark_name') == benchmark_name
        ]

        if len(benchmark_results) < 2:
            return {'error': 'Insufficient data for trend analysis'}

        # Extract metrics over time
        times = [result['start_time'] for result in benchmark_results]
        response_times = [result['avg_response_time_ms'] for result in benchmark_results]
        success_rates = [result['success_rate'] for result in benchmark_results]
        throughputs = [result['requests_per_second'] for result in benchmark_results]

        # Calculate trends
        latest_result = benchmark_results[-1]
        previous_result = benchmark_results[-2]

        response_time_trend = latest_result['avg_response_time_ms'] - previous_result['avg_response_time_ms']
        success_rate_trend = latest_result['success_rate'] - previous_result['success_rate']
        throughput_trend = latest_result['requests_per_second'] - previous_result['requests_per_second']

        return {
            'benchmark_name': benchmark_name,
            'data_points': len(benchmark_results),
            'latest_metrics': {
                'avg_response_time_ms': latest_result['avg_response_time_ms'],
                'success_rate': latest_result['success_rate'],
                'requests_per_second': latest_result['requests_per_second']
            },
            'trends': {
                'response_time_change_ms': response_time_trend,
                'success_rate_change': success_rate_trend,
                'throughput_change_rps': throughput_trend
            },
            'performance_status': self._assess_performance_status(
                response_time_trend, success_rate_trend, throughput_trend
            )
        }

    def _assess_performance_status(self, response_time_trend: float,
                                 success_rate_trend: float,
                                 throughput_trend: float) -> str:
        """Assess overall performance status based on trends."""
        if (response_time_trend < 0 and success_rate_trend >= 0 and throughput_trend >= 0):
            return 'improving'
        elif (response_time_trend > 10 or success_rate_trend < -0.05 or throughput_trend < -5):
            return 'degrading'
        else:
            return 'stable'

    def set_performance_baseline(self, benchmark_name: str, metrics: Dict[str, float]):
        """
        Set performance baseline for a benchmark.

        Args:
            benchmark_name: Name of benchmark
            metrics: Baseline metrics
        """
        self.performance_baselines[benchmark_name] = metrics

        # Save baselines
        baselines_file = self.work_dir / "performance_baselines.json"
        with open(baselines_file, 'w') as f:
            json.dump(self.performance_baselines, f, indent=2)

        self.logger.info(f"Set performance baseline for {benchmark_name}")

    def detect_performance_regression(self, result: BenchmarkResult) -> Dict[str, Any]:
        """
        Detect performance regression against baseline.

        Args:
            result: Benchmark result to check

        Returns:
            Regression analysis
        """
        baseline = self.performance_baselines.get(result.benchmark_name)

        if not baseline:
            return {'error': 'No baseline set for this benchmark'}

        regression_detected = False
        regressions = {}

        # Check key metrics against baseline
        metrics_to_check = {
            'avg_response_time_ms': {'threshold': 1.2, 'direction': 'increase'},  # 20% increase
            'success_rate': {'threshold': 0.95, 'direction': 'decrease'},  # 5% decrease
            'requests_per_second': {'threshold': 0.9, 'direction': 'decrease'}  # 10% decrease
        }

        for metric, config in metrics_to_check.items():
            baseline_value = baseline.get(metric, 0)
            current_value = getattr(result, metric, 0)

            if baseline_value > 0:
                ratio = current_value / baseline_value

                if config['direction'] == 'increase' and ratio > config['threshold']:
                    regression_detected = True
                    regressions[metric] = {
                        'baseline': baseline_value,
                        'current': current_value,
                        'ratio': ratio,
                        'regression_type': 'performance_degradation'
                    }
                elif config['direction'] == 'decrease' and ratio < config['threshold']:
                    regression_detected = True
                    regressions[metric] = {
                        'baseline': baseline_value,
                        'current': current_value,
                        'ratio': ratio,
                        'regression_type': 'performance_degradation'
                    }

        return {
            'benchmark_name': result.benchmark_name,
            'regression_detected': regression_detected,
            'regressions': regressions,
            'baseline_date': baseline.get('date'),
            'current_date': result.start_time.isoformat()
        }

    async def cleanup(self):
        """Cleanup benchmark engine resources."""
        self.logger.info("Cleaning up API benchmark engine")

        if self.http_session and not self.http_session.closed:
            await self.http_session.close()


# Predefined benchmark configurations
def create_health_check_benchmark(base_url: str) -> BenchmarkConfig:
    """Create health check benchmark configuration."""
    return BenchmarkConfig(
        name="health_check",
        url=f"{base_url}/api/health",
        method=HttpMethod.GET,
        concurrent_requests=5,
        total_requests=50,
        benchmark_type=BenchmarkType.RESPONSE_TIME,
        success_criteria={
            'max_response_time_ms': 500,
            'min_success_rate': 0.99
        }
    )

def create_api_load_benchmark(base_url: str) -> BenchmarkConfig:
    """Create API load benchmark configuration."""
    return BenchmarkConfig(
        name="api_load_test",
        url=f"{base_url}/api/tasks",
        method=HttpMethod.GET,
        concurrent_requests=20,
        total_requests=200,
        benchmark_type=BenchmarkType.THROUGHPUT,
        success_criteria={
            'max_response_time_ms': 2000,
            'min_success_rate': 0.95,
            'min_requests_per_second': 10
        }
    )

def create_authentication_benchmark(base_url: str) -> BenchmarkConfig:
    """Create authentication benchmark configuration."""
    return BenchmarkConfig(
        name="authentication_test",
        url=f"{base_url}/api/auth/login",
        method=HttpMethod.POST,
        headers={"Content-Type": "application/json"},
        body={"username": "test_user", "password": "test_password"},
        concurrent_requests=10,
        total_requests=100,
        benchmark_type=BenchmarkType.CONCURRENCY,
        success_criteria={
            'max_response_time_ms': 1000,
            'min_success_rate': 0.98
        }
    )


# Factory function
def create_api_benchmark_engine(work_dir: str = "api_benchmarks") -> APIBenchmarkEngine:
    """
    Create API benchmark engine.

    Args:
        work_dir: Working directory for benchmarks

    Returns:
        Configured benchmark engine
    """
    return APIBenchmarkEngine(Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for API benchmarks."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge API Benchmarks")
    parser.add_argument("--base-url", required=True, help="Base URL for API")
    parser.add_argument("--benchmark", choices=["health", "load", "auth", "all"],
                       default="all", help="Benchmark type to run")
    parser.add_argument("--work-dir", default="api_benchmarks", help="Working directory")

    args = parser.parse_args()

    # Create benchmark engine
    engine = create_api_benchmark_engine(args.work_dir)

    try:
        # Create benchmark configurations
        configs = []

        if args.benchmark in ["health", "all"]:
            configs.append(create_health_check_benchmark(args.base_url))

        if args.benchmark in ["load", "all"]:
            configs.append(create_api_load_benchmark(args.base_url))

        if args.benchmark in ["auth", "all"]:
            configs.append(create_authentication_benchmark(args.base_url))

        # Run benchmarks
        results = await engine.run_benchmark_suite(configs)

        # Print summary
        print(f"\nBenchmark Suite Results:")
        print(f"Total Benchmarks: {len(results)}")

        for result in results:
            status = "PASS" if result.passed_criteria else "FAIL"
            print(f"{result.benchmark_name}: {status} - "
                  f"Success Rate: {result.success_rate:.1%}, "
                  f"Avg Response: {result.avg_response_time_ms:.1f}ms, "
                  f"RPS: {result.requests_per_second:.1f}")

    finally:
        await engine.cleanup()


if __name__ == "__main__":
    asyncio.run(main())