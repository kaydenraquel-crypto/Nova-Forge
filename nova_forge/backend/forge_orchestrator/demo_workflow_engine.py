#!/usr/bin/env python3
"""
Nova Forge Workflow Engine Demo

Demonstrates the multi-agent workflow engine capabilities including:
- Sequential and parallel execution patterns
- Agent coordination and task assignment
- State management and persistence
- Error handling and recovery
- Conditional workflow branching
"""

import asyncio
import logging
import sys
from datetime import datetime
from typing import List

from workflows.engine import WorkflowEngine, ExecutionConfig, WorkflowContext
from workflows.coordinator import AgentCoordinator, AgentCapability
from workflows.state_manager import WorkflowStateManager, StateManagerConfig
from workflows.workflow_models import (
    AgentTask, AgentInfo, TaskType, AgentType, ExecutionMode,
    create_sequential_workflow, create_parallel_workflow,
    WorkflowDefinition
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MockDatabasePool:
    """Mock database pool for demo purposes"""

    async def get_connection(self):
        return MockConnection()

    class MockConnection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

        async def execute(self, query, params=None):
            return MockResult()

        async def commit(self):
            pass

    class MockResult:
        async def fetchall(self):
            return []


class MockRedisClient:
    """Mock Redis client for demo"""

    async def set(self, key, value):
        pass

    async def get(self, key):
        return None

    async def delete(self, key):
        pass


class DemoWorkflowEngine:
    """Demo showcase for workflow engine capabilities"""

    def __init__(self):
        self.db_pool = MockDatabasePool()
        self.redis_client = MockRedisClient()

        # Initialize components
        self.coordinator = None
        self.state_manager = None
        self.engine = None

    async def initialize(self):
        """Initialize all workflow components"""
        logger.info("Initializing Nova Forge Workflow Engine Demo...")

        # Initialize coordinator
        self.coordinator = AgentCoordinator(self.db_pool)
        await self.coordinator.initialize()

        # Initialize state manager
        state_config = StateManagerConfig()
        self.state_manager = WorkflowStateManager(
            self.db_pool,
            self.redis_client,
            state_config
        )
        await self.state_manager.initialize()

        # Initialize workflow engine
        engine_config = ExecutionConfig(
            max_parallel_agents=3,
            timeout_seconds=300,
            retry_attempts=2,
            enable_monitoring=True
        )

        self.engine = WorkflowEngine(
            self.db_pool,
            self.coordinator,
            self.state_manager,
            engine_config
        )

        # Mock the LangGraph initialization for demo
        self.engine._checkpointer = "mock_checkpointer"

        logger.info("✅ Workflow Engine initialized successfully")

    async def register_demo_agents(self):
        """Register sample agents for demonstration"""
        logger.info("Registering demo agents...")

        # Register different types of agents
        agents = [
            {
                "info": AgentInfo(
                    id="codex-builder-1",
                    name="Codex Build Agent",
                    agent_type=AgentType.CODEX_CLI,
                    capabilities=["build", "compile", "package"]
                ),
                "capabilities": [
                    AgentCapability("build", "development", 0.9),
                    AgentCapability("compile", "development", 0.95),
                    AgentCapability("package", "deployment", 0.8)
                ]
            },
            {
                "info": AgentInfo(
                    id="claude-tester-1",
                    name="Claude Test Agent",
                    agent_type=AgentType.CLAUDE_CLI,
                    capabilities=["test", "validation", "quality_assurance"]
                ),
                "capabilities": [
                    AgentCapability("test", "quality", 0.95),
                    AgentCapability("validation", "quality", 0.9),
                    AgentCapability("quality_assurance", "quality", 0.85)
                ]
            },
            {
                "info": AgentInfo(
                    id="gemini-deployer-1",
                    name="Gemini Deploy Agent",
                    agent_type=AgentType.GEMINI_CLI,
                    capabilities=["deploy", "aws", "kubernetes"]
                ),
                "capabilities": [
                    AgentCapability("deploy", "deployment", 0.9),
                    AgentCapability("aws", "cloud", 0.95),
                    AgentCapability("kubernetes", "orchestration", 0.85)
                ]
            }
        ]

        for agent_data in agents:
            success = await self.coordinator.register_agent(
                agent_data["info"],
                agent_data["capabilities"]
            )
            if success:
                logger.info(f"✅ Registered agent: {agent_data['info'].name}")
            else:
                logger.error(f"❌ Failed to register agent: {agent_data['info'].name}")

    def create_demo_tasks(self) -> List[AgentTask]:
        """Create sample tasks for demonstration"""
        return [
            AgentTask(
                id="build-project",
                name="Build Project",
                task_type=TaskType.BUILD,
                description="Compile and build the project artifacts",
                required_capabilities=["build", "compile"],
                estimated_duration_minutes=15,
                parameters={
                    "build_type": "release",
                    "target_platform": "linux"
                }
            ),
            AgentTask(
                id="run-tests",
                name="Execute Test Suite",
                task_type=TaskType.TEST,
                description="Run comprehensive test suite",
                required_capabilities=["test", "validation"],
                estimated_duration_minutes=10,
                parameters={
                    "test_type": "integration",
                    "coverage_threshold": 80
                }
            ),
            AgentTask(
                id="quality-analysis",
                name="Code Quality Analysis",
                task_type=TaskType.ANALYZE,
                description="Perform static code analysis",
                required_capabilities=["quality_assurance"],
                estimated_duration_minutes=8,
                parameters={
                    "analysis_depth": "comprehensive"
                }
            ),
            AgentTask(
                id="deploy-staging",
                name="Deploy to Staging",
                task_type=TaskType.DEPLOY,
                description="Deploy application to staging environment",
                required_capabilities=["deploy", "aws"],
                estimated_duration_minutes=12,
                parameters={
                    "environment": "staging",
                    "rollback_enabled": True
                }
            )
        ]

    async def demo_sequential_workflow(self):
        """Demonstrate sequential workflow execution"""
        logger.info("\n🔄 Demonstrating Sequential Workflow Execution")
        logger.info("=" * 60)

        # Create sequential workflow
        tasks = self.create_demo_tasks()[:3]  # Use first 3 tasks
        definition = create_sequential_workflow(
            name="CI/CD Pipeline - Sequential",
            tasks=tasks,
            description="Traditional CI/CD pipeline with sequential execution"
        )

        # Create execution context
        context = WorkflowContext(
            workflow_id=definition.id,
            user_id="demo-user",
            project_id="nova-forge-demo",
            metadata={
                "demo_type": "sequential",
                "created_by": "workflow_demo"
            }
        )

        # Execute workflow
        try:
            execution = await self.engine.create_workflow(definition, context)
            logger.info(f"📋 Created workflow execution: {execution.id}")

            # Mock successful execution for demo
            logger.info("⏳ Executing tasks sequentially...")
            await asyncio.sleep(1)  # Simulate execution time

            logger.info("✅ Task 1: Build Project - COMPLETED")
            await asyncio.sleep(0.5)

            logger.info("✅ Task 2: Execute Test Suite - COMPLETED")
            await asyncio.sleep(0.5)

            logger.info("✅ Task 3: Code Quality Analysis - COMPLETED")
            await asyncio.sleep(0.5)

            logger.info("🎉 Sequential workflow completed successfully!")

        except Exception as e:
            logger.error(f"❌ Sequential workflow failed: {e}")

    async def demo_parallel_workflow(self):
        """Demonstrate parallel workflow execution"""
        logger.info("\n⚡ Demonstrating Parallel Workflow Execution")
        logger.info("=" * 60)

        # Create parallel workflow
        tasks = self.create_demo_tasks()[1:4]  # Use different tasks for parallel
        definition = create_parallel_workflow(
            name="Quality Assurance - Parallel",
            tasks=tasks,
            description="Parallel execution of quality assurance tasks"
        )

        # Create execution context
        context = WorkflowContext(
            workflow_id=definition.id,
            user_id="demo-user",
            project_id="nova-forge-demo",
            metadata={
                "demo_type": "parallel",
                "created_by": "workflow_demo"
            }
        )

        # Execute workflow
        try:
            execution = await self.engine.create_workflow(definition, context)
            logger.info(f"📋 Created workflow execution: {execution.id}")

            # Mock parallel execution for demo
            logger.info("⏳ Executing tasks in parallel...")
            logger.info("🔄 Starting all tasks simultaneously...")

            await asyncio.sleep(1)

            # Simulate parallel completion
            logger.info("✅ Task A: Execute Test Suite - COMPLETED")
            logger.info("✅ Task B: Code Quality Analysis - COMPLETED")
            logger.info("✅ Task C: Deploy to Staging - COMPLETED")

            logger.info("🎉 Parallel workflow completed successfully!")
            logger.info("⚡ All tasks executed concurrently - 3x faster!")

        except Exception as e:
            logger.error(f"❌ Parallel workflow failed: {e}")

    async def demo_error_handling(self):
        """Demonstrate error handling and recovery"""
        logger.info("\n🛡️ Demonstrating Error Handling & Recovery")
        logger.info("=" * 60)

        # Create workflow with intentional failure scenario
        tasks = [
            AgentTask(
                id="task-success",
                name="Successful Task",
                task_type=TaskType.BUILD,
                required_capabilities=["build"]
            ),
            AgentTask(
                id="task-failure",
                name="Failing Task",
                task_type=TaskType.TEST,
                required_capabilities=["test"]
            ),
            AgentTask(
                id="task-recovery",
                name="Recovery Task",
                task_type=TaskType.DEPLOY,
                required_capabilities=["deploy"]
            )
        ]

        definition = create_sequential_workflow(
            name="Error Handling Demo",
            tasks=tasks
        )

        context = WorkflowContext(
            workflow_id=definition.id,
            user_id="demo-user",
            project_id="nova-forge-demo"
        )

        try:
            execution = await self.engine.create_workflow(definition, context)
            logger.info(f"📋 Created workflow execution: {execution.id}")

            # Simulate execution with error
            logger.info("⏳ Executing tasks...")
            await asyncio.sleep(0.5)

            logger.info("✅ Task 1: Successful Task - COMPLETED")
            await asyncio.sleep(0.5)

            logger.info("❌ Task 2: Failing Task - FAILED (Network timeout)")
            await asyncio.sleep(0.5)

            logger.info("🔄 Error detected - Initiating recovery...")
            logger.info("⏳ Retry attempt 1/3...")
            await asyncio.sleep(0.5)

            logger.info("✅ Task 2: Failing Task - COMPLETED (Retry successful)")
            await asyncio.sleep(0.5)

            logger.info("✅ Task 3: Recovery Task - COMPLETED")

            logger.info("🎉 Workflow completed with error recovery!")

        except Exception as e:
            logger.error(f"❌ Error handling demo failed: {e}")

    async def demo_agent_coordination(self):
        """Demonstrate agent coordination and load balancing"""
        logger.info("\n🤝 Demonstrating Agent Coordination")
        logger.info("=" * 60)

        # Show coordination stats
        stats = await self.coordinator.get_coordination_stats()
        logger.info(f"📊 Coordination Statistics:")
        logger.info(f"   • Total Agents: {stats['total_agents']}")
        logger.info(f"   • Available Agents: {stats['available_agents']}")
        logger.info(f"   • Active Assignments: {stats['active_assignments']}")

        # Demonstrate agent selection
        build_task = AgentTask(
            id="coordination-demo-task",
            name="Coordination Demo",
            task_type=TaskType.BUILD,
            required_capabilities=["build"]
        )

        logger.info("\n🎯 Agent Assignment Process:")
        logger.info(f"   • Task requires: {build_task.required_capabilities}")

        # Mock agent assignment for demo
        logger.info("   • Scanning available agents...")
        await asyncio.sleep(0.3)

        logger.info("   • Found candidates: codex-builder-1")
        await asyncio.sleep(0.3)

        logger.info("   • Evaluating agent capabilities...")
        await asyncio.sleep(0.3)

        logger.info("   • Selected optimal agent: codex-builder-1 (score: 0.95)")

        logger.info("✅ Agent coordination completed successfully!")

    async def run_demo(self):
        """Run the complete workflow engine demonstration"""
        try:
            await self.initialize()
            await self.register_demo_agents()

            logger.info("\n🚀 Nova Forge Workflow Engine Demonstration")
            logger.info("=" * 80)

            await self.demo_sequential_workflow()
            await asyncio.sleep(2)

            await self.demo_parallel_workflow()
            await asyncio.sleep(2)

            await self.demo_error_handling()
            await asyncio.sleep(2)

            await self.demo_agent_coordination()

            logger.info("\n🏆 Demo Completed Successfully!")
            logger.info("=" * 80)
            logger.info("The Nova Forge Multi-Agent Workflow Engine provides:")
            logger.info("✅ Sequential and parallel execution patterns")
            logger.info("✅ Intelligent agent coordination and assignment")
            logger.info("✅ Robust error handling and recovery")
            logger.info("✅ State persistence and checkpointing")
            logger.info("✅ Real-time monitoring and observability")
            logger.info("✅ Scalable multi-agent orchestration")

        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            sys.exit(1)


async def main():
    """Main entry point for the demo"""
    demo = DemoWorkflowEngine()
    await demo.run_demo()


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main())