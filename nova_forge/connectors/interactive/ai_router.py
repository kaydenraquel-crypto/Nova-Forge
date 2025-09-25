#!/usr/bin/env python3
"""
Nova Forge AI Router - Unified interface for Claude, Codex, and Gemini.
Routes requests to the appropriate AI agent based on task type and capabilities.
"""

import logging
from typing import Dict, Optional, Any, Union
from enum import Enum

from .claude_simple import ClaudeSimpleClient, ClaudeResponse
from .codex_simple import CodexSimpleClient, CodexResponse
from .gemini_simple import GeminiSimpleClient, GeminiResponse

logger = logging.getLogger(__name__)

class AIAgent(Enum):
    """Available AI agents"""
    CLAUDE = "claude"
    CODEX = "codex"
    GEMINI = "gemini"

class TaskType(Enum):
    """Task types for routing decisions"""
    CODE_GENERATION = "code_generation"
    CODE_REVIEW = "code_review"
    FILE_CREATION = "file_creation"
    SYSTEM_ANALYSIS = "system_analysis"
    SECURITY_AUDIT = "security_audit"
    PLANNING = "planning"
    GENERAL = "general"

# Type alias for any response type
AIResponse = Union[ClaudeResponse, CodexResponse, GeminiResponse]

class NovaForgeAIRouter:
    """
    Smart router that selects the best AI agent for each task.
    Based on each agent's strengths:
    - Claude: General purpose, file operations, natural language
    - Codex: Code generation, programming tasks
    - Gemini: Analysis, security, planning, reviews
    """

    def __init__(self, timeout=30):
        self.timeout = timeout
        self.agents = {}
        self.task_routing = self._define_routing_rules()

        # Initialize available agents
        self._initialize_agents()

    def _initialize_agents(self):
        """Initialize AI agent clients that are available"""

        # Try to initialize Claude
        try:
            self.agents[AIAgent.CLAUDE] = ClaudeSimpleClient(timeout=self.timeout)
            logger.info("Claude agent initialized successfully")
        except Exception as e:
            logger.warning(f"Claude agent not available: {e}")

        # Try to initialize Codex
        try:
            self.agents[AIAgent.CODEX] = CodexSimpleClient(timeout=self.timeout)
            logger.info("Codex agent initialized successfully")
        except Exception as e:
            logger.warning(f"Codex agent not available: {e}")

        # Try to initialize Gemini
        try:
            self.agents[AIAgent.GEMINI] = GeminiSimpleClient(timeout=self.timeout)
            logger.info("Gemini agent initialized successfully")
        except Exception as e:
            logger.warning(f"Gemini agent not available: {e}")

        if not self.agents:
            raise RuntimeError("No AI agents are available")

        logger.info(f"Initialized {len(self.agents)} AI agents: {list(self.agents.keys())}")

    def _define_routing_rules(self) -> Dict[TaskType, list]:
        """Define which agents are preferred for each task type"""
        return {
            TaskType.CODE_GENERATION: [AIAgent.CODEX, AIAgent.CLAUDE],
            TaskType.CODE_REVIEW: [AIAgent.GEMINI, AIAgent.CLAUDE],
            TaskType.FILE_CREATION: [AIAgent.CLAUDE, AIAgent.CODEX],
            TaskType.SYSTEM_ANALYSIS: [AIAgent.GEMINI, AIAgent.CLAUDE],
            TaskType.SECURITY_AUDIT: [AIAgent.GEMINI],
            TaskType.PLANNING: [AIAgent.GEMINI, AIAgent.CLAUDE],
            TaskType.GENERAL: [AIAgent.CLAUDE, AIAgent.GEMINI, AIAgent.CODEX]
        }

    def _select_agent(self, task_type: TaskType, preferred_agent: Optional[AIAgent] = None) -> AIAgent:
        """Select the best available agent for a task"""

        # Use preferred agent if specified and available
        if preferred_agent and preferred_agent in self.agents:
            return preferred_agent

        # Get preferred agents for this task type
        preferred_agents = self.task_routing.get(task_type, [AIAgent.CLAUDE])

        # Return first available preferred agent
        for agent in preferred_agents:
            if agent in self.agents:
                return agent

        # Fallback to any available agent
        return list(self.agents.keys())[0]

    def execute_task(self,
                    task_id: str,
                    action: str,
                    objective: str,
                    task_type: TaskType = TaskType.GENERAL,
                    preferred_agent: Optional[AIAgent] = None,
                    context: Optional[Dict] = None) -> AIResponse:
        """Execute a task using the best available AI agent"""

        agent_type = self._select_agent(task_type, preferred_agent)
        agent = self.agents[agent_type]

        logger.info(f"Routing task {task_id} ({task_type.value}) to {agent_type.value}")

        try:
            response = agent.execute_nova_forge_task(task_id, action, objective, context)
            logger.info(f"Task {task_id} completed by {agent_type.value}")
            return response
        except Exception as e:
            logger.error(f"Task {task_id} failed on {agent_type.value}: {e}")
            raise

    def generate_code(self, description: str, language: str = "python") -> AIResponse:
        """Generate code using the best coding agent"""
        agent_type = self._select_agent(TaskType.CODE_GENERATION)
        agent = self.agents[agent_type]

        if hasattr(agent, 'generate_code'):
            return agent.generate_code(description, language)
        else:
            # Fallback to generic message
            prompt = f"Generate {language} code for: {description}"
            return agent.send_message(prompt)

    def review_code(self, code: str, language: str = "python") -> AIResponse:
        """Review code using the best analysis agent"""
        agent_type = self._select_agent(TaskType.CODE_REVIEW)
        agent = self.agents[agent_type]

        if hasattr(agent, 'review_code'):
            return agent.review_code(code, language)
        elif hasattr(agent, 'analyze_code'):
            return agent.analyze_code(code, language)
        else:
            # Fallback to generic message
            prompt = f"Review this {language} code:\n\n```{language}\n{code}\n```"
            return agent.send_message(prompt)

    def create_file(self, filename: str, description: str, language: str = "python") -> AIResponse:
        """Create a file using the best file creation agent"""
        agent_type = self._select_agent(TaskType.FILE_CREATION)
        agent = self.agents[agent_type]

        if hasattr(agent, 'create_file_with_code'):
            return agent.create_file_with_code(filename, description, language)
        else:
            # Fallback to generic file creation request
            prompt = f"Create a file called '{filename}' with {language} code for: {description}"
            return agent.send_message(prompt)

    def analyze_system(self, description: str) -> AIResponse:
        """Analyze a system using the best analysis agent"""
        agent_type = self._select_agent(TaskType.SYSTEM_ANALYSIS)
        agent = self.agents[agent_type]

        if hasattr(agent, 'analyze_system'):
            return agent.analyze_system(description)
        else:
            # Fallback to generic analysis
            prompt = f"Analyze this system: {description}"
            return agent.send_message(prompt)

    def plan_implementation(self, requirements: str) -> AIResponse:
        """Create implementation plan using the best planning agent"""
        agent_type = self._select_agent(TaskType.PLANNING)
        agent = self.agents[agent_type]

        if hasattr(agent, 'plan_implementation'):
            return agent.plan_implementation(requirements)
        else:
            # Fallback to generic planning
            prompt = f"Create an implementation plan for: {requirements}"
            return agent.send_message(prompt)

    def audit_security(self, system_description: str) -> AIResponse:
        """Perform security audit using the best security agent"""
        agent_type = self._select_agent(TaskType.SECURITY_AUDIT)
        agent = self.agents[agent_type]

        if hasattr(agent, 'audit_security'):
            return agent.audit_security(system_description)
        else:
            # Fallback to generic security analysis
            prompt = f"Perform a security audit of: {system_description}"
            return agent.send_message(prompt)

    def get_available_agents(self) -> list:
        """Get list of available AI agents"""
        return list(self.agents.keys())

    def get_agent_status(self) -> Dict[str, bool]:
        """Get status of all AI agents"""
        return {agent.value: agent in self.agents for agent in AIAgent}