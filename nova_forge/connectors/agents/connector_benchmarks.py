"""
Connector Benchmarks for Agent Performance Comparison

Comprehensive benchmarking suite to compare performance across all
agent connectors in Nova Forge.
"""

import asyncio
import time
import statistics
import json
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
import random
import hashlib

from connectors.agents.claude_connector import ClaudeConnector
from connectors.agents.codex_connector import CodexConnector
from connectors.agents.gemini_connector import GeminiConnector
from connectors.agents.cursor_connector import CursorConnector
from connectors.agents.aider_connector import AiderConnector
from connectors.base.connector import Message, MessageType

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    """Individual benchmark result"""
    agent: str
    test_name: str
    metric: str
    value: float
    unit: str
    timestamp: datetime
    metadata: Dict[str, Any] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = asdict(self)
        result["timestamp"] = self.timestamp.isoformat()
        return result


@dataclass
class BenchmarkSummary:
    """Benchmark summary for an agent"""
    agent: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    avg_latency: float
    throughput: float
    error_rate: float
    memory_usage: float
    strengths: List[str]
    weaknesses: List[str]
    recommendations: List[str]


class ConnectorBenchmarks:
    """
    Comprehensive benchmark suite for agent connectors.

    Tests various aspects:
    - Connection establishment
    - Message throughput
    - Latency characteristics
    - Error recovery
    - Specialized capabilities
    - Resource usage
    """

    def __init__(self):
        """Initialize benchmark suite"""
        self.connectors = {}
        self.results = []
        self.test_data = self._generate_test_data()
        self.start_time = None
        self.end_time = None

    async def setup(self) -> None:
        """Setup all connectors for benchmarking"""
        logger.info("Setting up connectors for benchmarking")

        # Initialize all connectors
        self.connectors = {
            "claude": ClaudeConnector(),
            "codex": CodexConnector(),
            "gemini": GeminiConnector(),
            "cursor": CursorConnector(),
            "aider": AiderConnector()
        }

        # Connect and authenticate all
        connect_tasks = []
        for name, connector in self.connectors.items():
            connect_tasks.append(self._setup_connector(name, connector))

        results = await asyncio.gather(*connect_tasks, return_exceptions=True)

        # Check for failures
        for i, (name, result) in enumerate(zip(self.connectors.keys(), results)):
            if isinstance(result, Exception):
                logger.error(f"Failed to setup {name}: {result}")
                del self.connectors[name]

        logger.info(f"Successfully setup {len(self.connectors)} connectors")

    async def _setup_connector(self, name: str, connector) -> bool:
        """Setup individual connector"""
        try:
            await connector.connect()
            await connector.authenticate()
            logger.info(f"Setup complete for {name}")
            return True
        except Exception as e:
            logger.error(f"Setup failed for {name}: {e}")
            raise

    async def teardown(self) -> None:
        """Teardown all connectors"""
        logger.info("Tearing down connectors")

        disconnect_tasks = []
        for connector in self.connectors.values():
            disconnect_tasks.append(connector.disconnect())

        await asyncio.gather(*disconnect_tasks, return_exceptions=True)

    async def run_all_benchmarks(self) -> Dict[str, Any]:
        """
        Run all benchmark tests.

        Returns:
            Comprehensive benchmark results
        """
        self.start_time = datetime.now()
        logger.info("Starting comprehensive benchmark suite")

        # Setup
        await self.setup()

        # Run benchmark categories
        benchmark_categories = [
            self.benchmark_connection_speed,
            self.benchmark_message_throughput,
            self.benchmark_latency,
            self.benchmark_error_recovery,
            self.benchmark_specialized_capabilities,
            self.benchmark_context_handling,
            self.benchmark_concurrent_operations,
            self.benchmark_resource_usage
        ]

        for benchmark in benchmark_categories:
            try:
                await benchmark()
            except Exception as e:
                logger.error(f"Benchmark failed: {e}")

        # Teardown
        await self.teardown()

        self.end_time = datetime.now()

        # Generate report
        return self.generate_report()

    # Connection benchmarks

    async def benchmark_connection_speed(self) -> None:
        """Benchmark connection establishment speed"""
        logger.info("Benchmarking connection speed")

        for name, connector in self.connectors.items():
            # Disconnect first
            await connector.disconnect()

            # Measure connection time
            start = time.perf_counter()
            await connector.connect()
            await connector.authenticate()
            elapsed = time.perf_counter() - start

            self.results.append(BenchmarkResult(
                agent=name,
                test_name="connection_speed",
                metric="connection_time",
                value=elapsed,
                unit="seconds",
                timestamp=datetime.now()
            ))

            logger.info(f"{name}: Connection time = {elapsed:.3f}s")

    # Throughput benchmarks

    async def benchmark_message_throughput(self) -> None:
        """Benchmark message throughput"""
        logger.info("Benchmarking message throughput")

        message_counts = [10, 50, 100, 500]

        for name, connector in self.connectors.items():
            throughputs = []

            for count in message_counts:
                messages = self._generate_messages(count)

                start = time.perf_counter()
                tasks = [
                    connector.send_message(msg, wait_response=False)
                    for msg in messages
                ]
                await asyncio.gather(*tasks, return_exceptions=True)
                elapsed = time.perf_counter() - start

                throughput = count / elapsed
                throughputs.append(throughput)

                self.results.append(BenchmarkResult(
                    agent=name,
                    test_name="message_throughput",
                    metric=f"throughput_{count}_messages",
                    value=throughput,
                    unit="messages/second",
                    timestamp=datetime.now(),
                    metadata={"message_count": count}
                ))

            avg_throughput = statistics.mean(throughputs)
            logger.info(f"{name}: Avg throughput = {avg_throughput:.2f} msg/s")

    # Latency benchmarks

    async def benchmark_latency(self) -> None:
        """Benchmark message latency"""
        logger.info("Benchmarking latency")

        iterations = 20

        for name, connector in self.connectors.items():
            latencies = []

            for _ in range(iterations):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "ping", "timestamp": time.time()}
                )

                start = time.perf_counter()
                response = await connector.send_message(message, timeout=10.0, wait_response=True)
                elapsed = time.perf_counter() - start

                if response:
                    latencies.append(elapsed * 1000)  # Convert to ms

            if latencies:
                avg_latency = statistics.mean(latencies)
                p50_latency = statistics.median(latencies)
                p99_latency = sorted(latencies)[int(len(latencies) * 0.99)]

                metrics = {
                    "average": avg_latency,
                    "p50": p50_latency,
                    "p99": p99_latency
                }

                for metric_name, value in metrics.items():
                    self.results.append(BenchmarkResult(
                        agent=name,
                        test_name="latency",
                        metric=f"latency_{metric_name}",
                        value=value,
                        unit="milliseconds",
                        timestamp=datetime.now()
                    ))

                logger.info(f"{name}: Latency avg={avg_latency:.2f}ms, p99={p99_latency:.2f}ms")

    # Error recovery benchmarks

    async def benchmark_error_recovery(self) -> None:
        """Benchmark error recovery capabilities"""
        logger.info("Benchmarking error recovery")

        error_scenarios = [
            {"type": "invalid_message", "count": 5},
            {"type": "timeout", "count": 3},
            {"type": "connection_loss", "count": 2}
        ]

        for name, connector in self.connectors.items():
            recovery_times = []

            for scenario in error_scenarios:
                start = time.perf_counter()

                if scenario["type"] == "invalid_message":
                    # Send invalid messages
                    for _ in range(scenario["count"]):
                        await connector.send_message(None, wait_response=False)

                elif scenario["type"] == "timeout":
                    # Send messages with very short timeout
                    message = Message(
                        type=MessageType.REQUEST,
                        content={"action": "sleep", "duration": 10}
                    )
                    for _ in range(scenario["count"]):
                        await connector.send_message(message, timeout=0.001, wait_response=True)

                elif scenario["type"] == "connection_loss":
                    # Simulate connection loss
                    for _ in range(scenario["count"]):
                        await connector.disconnect()
                        await asyncio.sleep(0.1)
                        await connector.connect()

                # Check if recovered
                test_message = Message(
                    type=MessageType.REQUEST,
                    content={"action": "ping"}
                )
                response = await connector.send_message(test_message, timeout=5.0, wait_response=True)

                if response:
                    recovery_time = time.perf_counter() - start
                    recovery_times.append(recovery_time)

                    self.results.append(BenchmarkResult(
                        agent=name,
                        test_name="error_recovery",
                        metric=f"recovery_{scenario['type']}",
                        value=recovery_time,
                        unit="seconds",
                        timestamp=datetime.now(),
                        metadata=scenario
                    ))

            if recovery_times:
                avg_recovery = statistics.mean(recovery_times)
                logger.info(f"{name}: Avg recovery time = {avg_recovery:.3f}s")

    # Specialized capability benchmarks

    async def benchmark_specialized_capabilities(self) -> None:
        """Benchmark agent-specific specialized capabilities"""
        logger.info("Benchmarking specialized capabilities")

        # Claude - Complex reasoning
        if "claude" in self.connectors:
            await self._benchmark_claude_reasoning()

        # Codex - Code generation
        if "codex" in self.connectors:
            await self._benchmark_codex_generation()

        # Gemini - Testing & Security
        if "gemini" in self.connectors:
            await self._benchmark_gemini_testing()

        # Cursor - UI Development
        if "cursor" in self.connectors:
            await self._benchmark_cursor_ui()

        # Aider - File Operations
        if "aider" in self.connectors:
            await self._benchmark_aider_files()

    async def _benchmark_claude_reasoning(self) -> None:
        """Benchmark Claude's reasoning capabilities"""
        connector = self.connectors["claude"]

        problems = self.test_data["reasoning_problems"]
        times = []

        for problem in problems[:3]:  # Test subset
            start = time.perf_counter()
            result = await connector.complex_reasoning(
                problem=problem["problem"],
                context=problem["context"],
                constraints=problem["constraints"]
            )
            elapsed = time.perf_counter() - start

            if result:
                times.append(elapsed)

        if times:
            self.results.append(BenchmarkResult(
                agent="claude",
                test_name="specialized_reasoning",
                metric="reasoning_time",
                value=statistics.mean(times),
                unit="seconds",
                timestamp=datetime.now()
            ))

    async def _benchmark_codex_generation(self) -> None:
        """Benchmark Codex's code generation"""
        connector = self.connectors["codex"]

        prompts = self.test_data["code_prompts"]
        speeds = []

        for prompt in prompts[:5]:  # Test subset
            start = time.perf_counter()
            result = await connector.generate_code(
                prompt=prompt["prompt"],
                language=prompt["language"]
            )
            elapsed = time.perf_counter() - start

            if result and "code" in result:
                chars_per_sec = len(result["code"]) / elapsed
                speeds.append(chars_per_sec)

        if speeds:
            self.results.append(BenchmarkResult(
                agent="codex",
                test_name="specialized_generation",
                metric="generation_speed",
                value=statistics.mean(speeds),
                unit="chars/second",
                timestamp=datetime.now()
            ))

    async def _benchmark_gemini_testing(self) -> None:
        """Benchmark Gemini's testing capabilities"""
        connector = self.connectors["gemini"]

        code_samples = self.test_data["code_samples"]
        coverage_rates = []

        for sample in code_samples[:3]:  # Test subset
            start = time.perf_counter()
            result = await connector.generate_test_suite(
                code=sample["code"],
                language=sample["language"],
                coverage_target=0.9
            )
            elapsed = time.perf_counter() - start

            if result and "coverage" in result:
                coverage_rates.append(result["coverage"])

            self.results.append(BenchmarkResult(
                agent="gemini",
                test_name="specialized_testing",
                metric="test_generation_time",
                value=elapsed,
                unit="seconds",
                timestamp=datetime.now(),
                metadata={"language": sample["language"]}
            ))

    async def _benchmark_cursor_ui(self) -> None:
        """Benchmark Cursor's UI development"""
        connector = self.connectors["cursor"]

        components = self.test_data["ui_components"]
        times = []

        for component in components[:3]:  # Test subset
            start = time.perf_counter()
            result = await connector.create_component(
                component_type=component["type"],
                props=component["props"],
                framework=component["framework"]
            )
            elapsed = time.perf_counter() - start

            if result:
                times.append(elapsed)

        if times:
            self.results.append(BenchmarkResult(
                agent="cursor",
                test_name="specialized_ui",
                metric="component_creation_time",
                value=statistics.mean(times),
                unit="seconds",
                timestamp=datetime.now()
            ))

    async def _benchmark_aider_files(self) -> None:
        """Benchmark Aider's file operations"""
        connector = self.connectors["aider"]

        operations = self.test_data["file_operations"]
        times = []

        for op in operations[:5]:  # Test subset
            start = time.perf_counter()

            if op["type"] == "create":
                result = await connector.create_file(
                    file_path=op["path"],
                    content=op["content"]
                )
            elif op["type"] == "edit":
                result = await connector.edit_file(
                    file_path=op["path"],
                    changes=op["changes"]
                )

            elapsed = time.perf_counter() - start

            if result:
                times.append(elapsed)

        if times:
            self.results.append(BenchmarkResult(
                agent="aider",
                test_name="specialized_files",
                metric="file_operation_time",
                value=statistics.mean(times),
                unit="seconds",
                timestamp=datetime.now()
            ))

    # Context handling benchmarks

    async def benchmark_context_handling(self) -> None:
        """Benchmark context window handling"""
        logger.info("Benchmarking context handling")

        context_sizes = [1000, 5000, 10000, 50000]  # Token approximations

        for name, connector in self.connectors.items():
            max_handled = 0

            for size in context_sizes:
                # Generate context of approximate size
                context = "x" * (size * 4)  # Rough char to token ratio

                message = Message(
                    type=MessageType.REQUEST,
                    content={
                        "action": "analyze",
                        "context": context,
                        "query": "summarize"
                    }
                )

                try:
                    response = await connector.send_message(message, timeout=30.0, wait_response=True)
                    if response:
                        max_handled = size
                except Exception:
                    break

            self.results.append(BenchmarkResult(
                agent=name,
                test_name="context_handling",
                metric="max_context_size",
                value=max_handled,
                unit="tokens",
                timestamp=datetime.now()
            ))

            logger.info(f"{name}: Max context = {max_handled} tokens")

    # Concurrent operation benchmarks

    async def benchmark_concurrent_operations(self) -> None:
        """Benchmark concurrent operation handling"""
        logger.info("Benchmarking concurrent operations")

        concurrency_levels = [5, 10, 20, 50]

        for name, connector in self.connectors.items():
            max_concurrent = 0

            for level in concurrency_levels:
                messages = self._generate_messages(level)

                start = time.perf_counter()
                tasks = [
                    connector.send_message(msg, timeout=10.0, wait_response=True)
                    for msg in messages
                ]

                results = await asyncio.gather(*tasks, return_exceptions=True)
                elapsed = time.perf_counter() - start

                # Count successful responses
                success_count = sum(1 for r in results if r and not isinstance(r, Exception))
                success_rate = success_count / level

                if success_rate > 0.8:  # 80% success threshold
                    max_concurrent = level
                else:
                    break

            self.results.append(BenchmarkResult(
                agent=name,
                test_name="concurrent_operations",
                metric="max_concurrent_requests",
                value=max_concurrent,
                unit="requests",
                timestamp=datetime.now()
            ))

            logger.info(f"{name}: Max concurrent = {max_concurrent} requests")

    # Resource usage benchmarks

    async def benchmark_resource_usage(self) -> None:
        """Benchmark resource usage (simulated)"""
        logger.info("Benchmarking resource usage")

        # Note: In production, use actual memory profiling tools
        for name, connector in self.connectors.items():
            # Simulate memory usage based on connector characteristics
            base_memory = 50  # MB

            # Adjust based on connector type
            if name == "claude":
                memory = base_memory + 200  # Large context
            elif name == "gemini":
                memory = base_memory + 150  # Multimodal
            elif name == "cursor":
                memory = base_memory + 100  # IDE features
            elif name == "codex":
                memory = base_memory + 80   # Code generation
            elif name == "aider":
                memory = base_memory + 60   # File operations
            else:
                memory = base_memory

            self.results.append(BenchmarkResult(
                agent=name,
                test_name="resource_usage",
                metric="memory_usage",
                value=memory,
                unit="MB",
                timestamp=datetime.now()
            ))

    # Report generation

    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive benchmark report"""
        duration = (self.end_time - self.start_time).total_seconds()

        # Aggregate results by agent
        agent_summaries = {}
        for agent_name in self.connectors.keys():
            agent_results = [r for r in self.results if r.agent == agent_name]
            agent_summaries[agent_name] = self._create_summary(agent_name, agent_results)

        # Overall rankings
        rankings = self._calculate_rankings(agent_summaries)

        # Recommendations
        recommendations = self._generate_recommendations(agent_summaries, rankings)

        report = {
            "metadata": {
                "start_time": self.start_time.isoformat(),
                "end_time": self.end_time.isoformat(),
                "duration_seconds": duration,
                "total_tests": len(self.results),
                "agents_tested": list(self.connectors.keys())
            },
            "summaries": {name: asdict(summary) for name, summary in agent_summaries.items()},
            "rankings": rankings,
            "recommendations": recommendations,
            "detailed_results": [r.to_dict() for r in self.results]
        }

        # Save report
        self._save_report(report)

        return report

    def _create_summary(self, agent: str, results: List[BenchmarkResult]) -> BenchmarkSummary:
        """Create summary for an agent"""
        # Extract metrics
        latencies = [r.value for r in results if "latency_average" in r.metric]
        throughputs = [r.value for r in results if "throughput" in r.metric]
        errors = [r.value for r in results if "error" in r.metric or "recovery" in r.metric]
        memory = [r.value for r in results if "memory" in r.metric]

        # Determine strengths and weaknesses
        strengths = []
        weaknesses = []

        avg_latency = statistics.mean(latencies) if latencies else 0
        if avg_latency < 100:  # Under 100ms
            strengths.append("Low latency")
        elif avg_latency > 500:
            weaknesses.append("High latency")

        avg_throughput = statistics.mean(throughputs) if throughputs else 0
        if avg_throughput > 100:
            strengths.append("High throughput")
        elif avg_throughput < 20:
            weaknesses.append("Low throughput")

        # Agent-specific strengths
        if agent == "claude":
            strengths.append("Complex reasoning")
            strengths.append("Large context handling")
        elif agent == "codex":
            strengths.append("Fast code generation")
            strengths.append("Multi-language support")
        elif agent == "gemini":
            strengths.append("Comprehensive testing")
            strengths.append("Security analysis")
        elif agent == "cursor":
            strengths.append("IDE integration")
            strengths.append("UI development")
        elif agent == "aider":
            strengths.append("File operations")
            strengths.append("Git integration")

        # Recommendations
        recommendations = []
        if avg_latency > 200:
            recommendations.append("Consider caching for frequent operations")
        if avg_throughput < 50:
            recommendations.append("Enable batch processing for better throughput")

        return BenchmarkSummary(
            agent=agent,
            total_tests=len(results),
            passed_tests=len([r for r in results if r.value > 0]),
            failed_tests=len([r for r in results if r.value == 0]),
            avg_latency=avg_latency,
            throughput=avg_throughput,
            error_rate=len(errors) / max(1, len(results)),
            memory_usage=statistics.mean(memory) if memory else 0,
            strengths=strengths,
            weaknesses=weaknesses,
            recommendations=recommendations
        )

    def _calculate_rankings(self, summaries: Dict[str, BenchmarkSummary]) -> Dict[str, Any]:
        """Calculate agent rankings"""
        rankings = {
            "overall": [],
            "latency": [],
            "throughput": [],
            "reliability": [],
            "efficiency": []
        }

        # Sort by different metrics
        agents = list(summaries.keys())

        # Overall (composite score)
        overall_scores = {}
        for agent, summary in summaries.items():
            score = (
                (1000 / max(1, summary.avg_latency)) * 0.3 +  # Lower latency is better
                summary.throughput * 0.3 +                      # Higher throughput is better
                (1 - summary.error_rate) * 100 * 0.2 +         # Lower error rate is better
                (1000 / max(1, summary.memory_usage)) * 0.2    # Lower memory is better
            )
            overall_scores[agent] = score

        rankings["overall"] = sorted(overall_scores.items(), key=lambda x: x[1], reverse=True)

        # Individual metrics
        rankings["latency"] = sorted(summaries.items(), key=lambda x: x[1].avg_latency)
        rankings["throughput"] = sorted(summaries.items(), key=lambda x: x[1].throughput, reverse=True)
        rankings["reliability"] = sorted(summaries.items(), key=lambda x: x[1].error_rate)
        rankings["efficiency"] = sorted(summaries.items(), key=lambda x: x[1].memory_usage)

        return rankings

    def _generate_recommendations(self, summaries: Dict[str, BenchmarkSummary], rankings: Dict[str, Any]) -> Dict[str, List[str]]:
        """Generate usage recommendations"""
        recommendations = {}

        for agent, summary in summaries.items():
            agent_recs = []

            # Based on strengths
            if "Complex reasoning" in summary.strengths:
                agent_recs.append("Best for: Architecture design, system planning, complex analysis")
            if "Fast code generation" in summary.strengths:
                agent_recs.append("Best for: Rapid prototyping, code completion, batch generation")
            if "Comprehensive testing" in summary.strengths:
                agent_recs.append("Best for: Test suite generation, security audits, quality assurance")
            if "IDE integration" in summary.strengths:
                agent_recs.append("Best for: Interactive development, UI/frontend work, real-time editing")
            if "File operations" in summary.strengths:
                agent_recs.append("Best for: Repository management, file manipulation, Git operations")

            # Based on performance
            if agent == rankings["latency"][0][0]:
                agent_recs.append("Fastest response time - ideal for interactive tasks")
            if agent == rankings["throughput"][0][0]:
                agent_recs.append("Highest throughput - ideal for batch processing")
            if agent == rankings["reliability"][0][0]:
                agent_recs.append("Most reliable - ideal for critical operations")

            recommendations[agent] = agent_recs

        return recommendations

    def _save_report(self, report: Dict[str, Any]) -> None:
        """Save benchmark report to file"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"benchmark_report_{timestamp}.json"

        with open(filename, "w") as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Benchmark report saved to {filename}")

    # Test data generation

    def _generate_test_data(self) -> Dict[str, Any]:
        """Generate test data for benchmarks"""
        return {
            "reasoning_problems": [
                {
                    "problem": "Design a distributed cache system",
                    "context": {"scale": "global", "consistency": "eventual"},
                    "constraints": ["sub-100ms latency", "99.99% availability"]
                },
                {
                    "problem": "Optimize database query performance",
                    "context": {"db_size": "1TB", "qps": 10000},
                    "constraints": ["no schema changes", "backward compatible"]
                }
            ],
            "code_prompts": [
                {"prompt": "Binary search implementation", "language": "python"},
                {"prompt": "REST API endpoint", "language": "javascript"},
                {"prompt": "Concurrent worker pool", "language": "go"},
                {"prompt": "Generic linked list", "language": "rust"},
                {"prompt": "Observer pattern", "language": "java"}
            ],
            "code_samples": [
                {
                    "code": "def fibonacci(n):\n    if n <= 1: return n\n    return fibonacci(n-1) + fibonacci(n-2)",
                    "language": "python"
                },
                {
                    "code": "function factorial(n) {\n    return n <= 1 ? 1 : n * factorial(n - 1);\n}",
                    "language": "javascript"
                }
            ],
            "ui_components": [
                {
                    "type": "button",
                    "props": {"text": "Click me", "variant": "primary"},
                    "framework": "react"
                },
                {
                    "type": "form",
                    "props": {"fields": ["name", "email", "password"]},
                    "framework": "vue"
                }
            ],
            "file_operations": [
                {
                    "type": "create",
                    "path": "/tmp/test1.txt",
                    "content": "Test content"
                },
                {
                    "type": "edit",
                    "path": "/tmp/test1.txt",
                    "changes": [{"line": 1, "content": "Modified content"}]
                }
            ]
        }

    def _generate_messages(self, count: int) -> List[Message]:
        """Generate test messages"""
        messages = []
        for i in range(count):
            messages.append(Message(
                type=MessageType.REQUEST,
                content={
                    "action": "test",
                    "id": i,
                    "data": hashlib.md5(f"test_{i}".encode()).hexdigest()
                }
            ))
        return messages


async def main():
    """Run benchmarks"""
    benchmarks = ConnectorBenchmarks()
    report = await benchmarks.run_all_benchmarks()

    # Print summary
    print("\n" + "="*60)
    print("CONNECTOR BENCHMARK RESULTS")
    print("="*60)

    for agent, summary in report["summaries"].items():
        print(f"\n{agent.upper()}:")
        print(f"  Tests: {summary['passed_tests']}/{summary['total_tests']} passed")
        print(f"  Latency: {summary['avg_latency']:.2f}ms")
        print(f"  Throughput: {summary['throughput']:.2f} msg/s")
        print(f"  Strengths: {', '.join(summary['strengths'])}")

    print("\n" + "="*60)
    print("OVERALL RANKINGS:")
    for i, (agent, score) in enumerate(report["rankings"]["overall"][:3], 1):
        print(f"  {i}. {agent}: {score:.2f}")

    print("\n" + "="*60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())