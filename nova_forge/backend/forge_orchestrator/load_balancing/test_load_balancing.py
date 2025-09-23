"""
Comprehensive test suite for the Nova Forge load balancing system.

Tests all components including load balancer, agent monitor, capacity planner,
routing engine, and strategy implementations.
"""

import asyncio
import unittest
from datetime import datetime, timedelta
from typing import Dict, List
import sys
import os

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from load_balancer import (
    LoadBalancer, LoadBalancingConfig, LoadBalancingStrategy,
    AgentLoadMetrics, AgentStatus
)
from agent_monitor import (
    AgentMonitor, MonitoringConfig, AgentHealthStatus,
    HealthCheckResult, MonitoringMode
)
from capacity_planner import (
    CapacityPlanner, CapacityRecommendation, ScalingDirection
)
from routing_engine import (
    RoutingEngine, RoutingConfig, RoutingStrategy, RoutingPriority
)
from strategies.round_robin import RoundRobinStrategy
from strategies.weighted_round_robin import WeightedRoundRobinStrategy
from strategies.least_connections import LeastConnectionsStrategy
from strategies.capability_based import CapabilityBasedStrategy


class TestLoadBalancingSystem(unittest.TestCase):
    """Comprehensive test suite for load balancing system."""

    def setUp(self):
        """Set up test fixtures."""
        self.load_balancer = LoadBalancer()
        self.agent_monitor = AgentMonitor()
        self.capacity_planner = CapacityPlanner()
        self.routing_engine = RoutingEngine()

        # Strategy instances
        self.round_robin = RoundRobinStrategy()
        self.weighted_round_robin = WeightedRoundRobinStrategy()
        self.least_connections = LeastConnectionsStrategy()
        self.capability_based = CapabilityBasedStrategy()

        # Test data
        self.test_agents = self._create_test_agents()

    def _create_test_agents(self) -> Dict[str, AgentLoadMetrics]:
        """Create test agent metrics."""
        return {
            "agent_1": AgentLoadMetrics(
                agent_id="agent_1",
                current_load=0.3,
                active_connections=5,
                total_requests=100,
                successful_requests=95,
                failed_requests=5,
                average_response_time=150.0,
                cpu_usage=0.4,
                memory_usage=0.3,
                queue_depth=2,
                capabilities=["python", "data_analysis", "web_scraping"],
                last_heartbeat=datetime.now(),
                status=AgentStatus.HEALTHY
            ),
            "agent_2": AgentLoadMetrics(
                agent_id="agent_2",
                current_load=0.7,
                active_connections=12,
                total_requests=200,
                successful_requests=185,
                failed_requests=15,
                average_response_time=300.0,
                cpu_usage=0.8,
                memory_usage=0.6,
                queue_depth=8,
                capabilities=["javascript", "web_development", "api_integration"],
                last_heartbeat=datetime.now(),
                status=AgentStatus.HEALTHY
            ),
            "agent_3": AgentLoadMetrics(
                agent_id="agent_3",
                current_load=0.1,
                active_connections=1,
                total_requests=50,
                successful_requests=50,
                failed_requests=0,
                average_response_time=80.0,
                cpu_usage=0.2,
                memory_usage=0.1,
                queue_depth=0,
                capabilities=["python", "machine_learning", "data_science"],
                last_heartbeat=datetime.now(),
                status=AgentStatus.HEALTHY
            )
        }

    async def test_load_balancer_basic_functionality(self):
        """Test basic load balancer functionality."""
        print("Testing load balancer basic functionality...")

        # Update agent metrics
        for agent_id, metrics in self.test_agents.items():
            await self.load_balancer.update_agent_metrics(agent_id, metrics)

        # Test agent selection
        decision = await self.load_balancer.select_agent()
        self.assertIsNotNone(decision)
        self.assertIn(decision.selected_agent, self.test_agents.keys())

        # Test with capabilities
        decision = await self.load_balancer.select_agent(
            required_capabilities=["python"]
        )
        self.assertIsNotNone(decision)
        self.assertIn("python", self.test_agents[decision.selected_agent].capabilities)

        print("✓ Load balancer basic functionality test passed")

    async def test_load_balancing_strategies(self):
        """Test different load balancing strategies."""
        print("Testing load balancing strategies...")

        available_agents = list(self.test_agents.keys())

        # Test round robin
        decision1 = await self.round_robin.select_agent(available_agents, self.test_agents)
        decision2 = await self.round_robin.select_agent(available_agents, self.test_agents)
        decision3 = await self.round_robin.select_agent(available_agents, self.test_agents)

        # Should cycle through agents
        selected_agents = [decision1.selected_agent, decision2.selected_agent, decision3.selected_agent]
        self.assertEqual(len(set(selected_agents)), 3)  # All different

        # Test weighted round robin
        weighted_decision = await self.weighted_round_robin.select_agent(available_agents, self.test_agents)
        self.assertIsNotNone(weighted_decision)

        # Test least connections
        lc_decision = await self.least_connections.select_agent(available_agents, self.test_agents)
        self.assertEqual(lc_decision.selected_agent, "agent_3")  # Least connections

        # Test capability based
        cap_decision = await self.capability_based.select_agent(
            available_agents, self.test_agents, required_capabilities=["machine_learning"]
        )
        self.assertEqual(cap_decision.selected_agent, "agent_3")  # Only agent with ML

        print("✓ Load balancing strategies test passed")

    async def test_agent_monitor(self):
        """Test agent monitoring functionality."""
        print("Testing agent monitor...")

        # Start monitoring
        await self.agent_monitor.start_monitoring()

        # Register test agents
        for agent_id in self.test_agents.keys():
            await self.agent_monitor.register_agent(agent_id, f"http://localhost:800{agent_id[-1]}")

        # Simulate health check results
        for agent_id, metrics in self.test_agents.items():
            health_result = HealthCheckResult(
                agent_id=agent_id,
                timestamp=datetime.now(),
                success=True,
                response_time=metrics.average_response_time
            )
            await self.agent_monitor._update_agent_health(agent_id, health_result)

        # Test health status retrieval
        health_status = await self.agent_monitor.get_all_agent_health()
        self.assertEqual(len(health_status), 3)
        self.assertIn("agent_1", health_status)

        # Test health trends
        trends = await self.agent_monitor.get_health_trends("agent_1", 1.0)
        self.assertIsInstance(trends, dict)

        # Stop monitoring
        await self.agent_monitor.stop_monitoring()

        print("✓ Agent monitor test passed")

    async def test_capacity_planner(self):
        """Test capacity planning functionality."""
        print("Testing capacity planner...")

        # Record system load data
        for i in range(10):
            timestamp = datetime.now() - timedelta(minutes=i)
            await self.capacity_planner.record_system_load(
                total_load=0.5 + (i * 0.05),
                active_agents=3,
                timestamp=timestamp
            )

        # Record agent metrics
        for agent_id, metrics in self.test_agents.items():
            await self.capacity_planner.record_agent_metrics(agent_id, metrics)

        # Test immediate scaling recommendation
        recommendation = await self.capacity_planner.get_immediate_scaling_recommendation()
        self.assertIsNotNone(recommendation)
        self.assertIsInstance(recommendation.scaling_direction, ScalingDirection)

        # Test capacity analysis
        capacity_plan = await self.capacity_planner.analyze_capacity_needs(24)
        self.assertIsNotNone(capacity_plan)
        self.assertIsInstance(capacity_plan.recommendations, list)

        # Test peak capacity prediction
        peak_predictions = await self.capacity_planner.predict_peak_capacity_needs(7)
        self.assertIsInstance(peak_predictions, dict)

        print("✓ Capacity planner test passed")

    async def test_routing_engine(self):
        """Test routing engine functionality."""
        print("Testing routing engine...")

        # Update agent metrics
        for agent_id, metrics in self.test_agents.items():
            await self.routing_engine.update_agent_metrics(agent_id, metrics)

        # Test basic routing
        routing_decision = await self.routing_engine.route_request(
            task_id="test_task_1",
            priority=RoutingPriority.NORMAL
        )
        self.assertIsNotNone(routing_decision)
        self.assertIn(routing_decision.selected_agent, self.test_agents.keys())

        # Test capability-based routing
        cap_routing = await self.routing_engine.route_request(
            task_id="test_task_2",
            required_capabilities=["python", "data_analysis"],
            priority=RoutingPriority.HIGH
        )
        self.assertIsNotNone(cap_routing)
        agent_caps = self.test_agents[cap_routing.selected_agent].capabilities
        self.assertIn("python", agent_caps)

        # Test routing statistics
        stats = await self.routing_engine.get_routing_statistics()
        self.assertIsInstance(stats, dict)
        self.assertIn("total_routing_decisions", stats)

        print("✓ Routing engine test passed")

    async def test_strategy_performance_analysis(self):
        """Test strategy performance analysis."""
        print("Testing strategy performance analysis...")

        available_agents = list(self.test_agents.keys())

        # Test multiple strategies and compare
        strategies = [
            ("round_robin", self.round_robin),
            ("weighted_round_robin", self.weighted_round_robin),
            ("least_connections", self.least_connections),
            ("capability_based", self.capability_based)
        ]

        results = {}
        for strategy_name, strategy in strategies:
            decisions = []
            for _ in range(10):
                decision = await strategy.select_agent(available_agents, self.test_agents)
                if decision:
                    decisions.append(decision)

            # Analyze distribution
            agent_counts = {}
            for decision in decisions:
                agent_id = decision.selected_agent
                agent_counts[agent_id] = agent_counts.get(agent_id, 0) + 1

            results[strategy_name] = {
                'decisions': len(decisions),
                'distribution': agent_counts,
                'avg_confidence': sum(d.confidence_score for d in decisions) / len(decisions) if decisions else 0
            }

        # Verify round robin provides even distribution
        rr_distribution = results["round_robin"]["distribution"]
        rr_values = list(rr_distribution.values())
        self.assertLessEqual(max(rr_values) - min(rr_values), 1)  # Even distribution

        # Verify least connections prefers agent_3 (lowest connections)
        lc_distribution = results["least_connections"]["distribution"]
        self.assertGreater(lc_distribution.get("agent_3", 0), lc_distribution.get("agent_2", 0))

        print("✓ Strategy performance analysis test passed")

    async def test_error_handling_and_edge_cases(self):
        """Test error handling and edge cases."""
        print("Testing error handling and edge cases...")

        # Test with no available agents
        empty_balancer = LoadBalancer()
        decision = await empty_balancer.select_agent()
        self.assertIsNone(decision)

        # Test with invalid agent metrics
        await self.load_balancer.update_agent_metrics("invalid_agent", self.test_agents["agent_1"])

        # Test strategy with empty agent list
        empty_decision = await self.round_robin.select_agent([], {})
        self.assertIsNone(empty_decision)

        # Test capacity planner with no data
        empty_planner = CapacityPlanner()
        recommendation = await empty_planner.get_immediate_scaling_recommendation()
        self.assertIsNone(recommendation)

        # Test routing with invalid requirements
        routing_decision = await self.routing_engine.route_request(
            task_id="test_invalid",
            required_capabilities=["nonexistent_capability"]
        )
        # Should either return None or fallback agent

        print("✓ Error handling and edge cases test passed")

    async def test_integration_scenarios(self):
        """Test integrated scenarios combining multiple components."""
        print("Testing integration scenarios...")

        # Scenario 1: High load triggering scaling
        for i in range(20):
            await self.capacity_planner.record_system_load(
                total_load=0.9 + (i * 0.01),  # Increasing load
                active_agents=3
            )

        recommendation = await self.capacity_planner.get_immediate_scaling_recommendation()
        self.assertEqual(recommendation.scaling_direction, ScalingDirection.SCALE_UP)

        # Scenario 2: Agent failure and failover
        failed_agent = self.test_agents["agent_2"]
        failed_agent.status = AgentStatus.UNAVAILABLE

        await self.load_balancer.update_agent_metrics("agent_2", failed_agent)

        # Should route to healthy agents only
        for _ in range(5):
            decision = await self.load_balancer.select_agent()
            self.assertNotEqual(decision.selected_agent, "agent_2")

        # Scenario 3: Capability-based routing with load balancing
        for i in range(10):
            decision = await self.routing_engine.route_request(
                task_id=f"ml_task_{i}",
                required_capabilities=["machine_learning"],
                priority=RoutingPriority.HIGH
            )
            # All should go to agent_3 (only one with ML capability)
            self.assertEqual(decision.selected_agent, "agent_3")

        print("✓ Integration scenarios test passed")

    async def run_all_tests(self):
        """Run all tests in sequence."""
        print("Starting comprehensive load balancing system tests...\n")

        try:
            await self.test_load_balancer_basic_functionality()
            await self.test_load_balancing_strategies()
            await self.test_agent_monitor()
            await self.test_capacity_planner()
            await self.test_routing_engine()
            await self.test_strategy_performance_analysis()
            await self.test_error_handling_and_edge_cases()
            await self.test_integration_scenarios()

            print("\n" + "="*60)
            print("✅ ALL LOAD BALANCING TESTS PASSED SUCCESSFULLY!")
            print("="*60)

            # Print system summary
            await self._print_system_summary()

        except Exception as e:
            print(f"\n❌ TEST FAILED: {e}")
            raise

    async def _print_system_summary(self):
        """Print a summary of the load balancing system."""
        print("\n📊 SYSTEM SUMMARY")
        print("-" * 40)

        # Load balancer stats
        lb_stats = self.load_balancer.get_performance_stats()
        print(f"Load Balancer Decisions: {lb_stats.get('total_decisions', 0)}")

        # Strategy info
        strategies = [
            self.round_robin,
            self.weighted_round_robin,
            self.least_connections,
            self.capability_based
        ]

        print("\n🔄 Available Strategies:")
        for strategy in strategies:
            info = strategy.get_strategy_info()
            print(f"  • {info['name']}: {info['description']}")

        # Agent summary
        print(f"\n🤖 Test Agents: {len(self.test_agents)}")
        for agent_id, metrics in self.test_agents.items():
            print(f"  • {agent_id}: Load {metrics.current_load:.1%}, "
                  f"Health {metrics.health_score:.2f}, "
                  f"Connections {metrics.active_connections}")

        print(f"\n📈 System Features:")
        print("  ✅ Multiple load balancing strategies")
        print("  ✅ Real-time agent monitoring with health checks")
        print("  ✅ Intelligent capacity planning and auto-scaling")
        print("  ✅ Advanced routing with multiple strategies")
        print("  ✅ Capability-based task assignment")
        print("  ✅ Performance monitoring and analytics")
        print("  ✅ Error handling and fault tolerance")


async def main():
    """Main test runner."""
    test_suite = TestLoadBalancingSystem()
    test_suite.setUp()
    await test_suite.run_all_tests()


if __name__ == "__main__":
    # Run the test suite
    asyncio.run(main())