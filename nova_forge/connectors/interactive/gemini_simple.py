#!/usr/bin/env python3
"""
Simple Gemini CLI client using --yolo mode for reliable communication.
Based on the successful Claude interactive pattern.
"""

import subprocess
import time
import json
import logging
from typing import Dict, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class GeminiResponse:
    """Response from Gemini CLI"""
    content: str
    task_id: Optional[str] = None
    action: Optional[str] = None
    timestamp: float = None
    success: bool = True
    error: Optional[str] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

class GeminiSimpleClient:
    """Simple Gemini CLI client using --yolo mode for each request"""

    def __init__(self, debug=False, timeout=30):
        self.debug = debug
        self.timeout = timeout
        self.conversation_history = []

        # Test Gemini CLI availability
        self._test_availability()

    def _test_availability(self):
        """Test that Gemini CLI is available and working"""
        try:
            result = subprocess.run([
                'gemini', '--version'
            ], capture_output=True, text=True, timeout=10)

            if result.returncode == 0:
                logger.info(f"Gemini CLI available: {result.stdout.strip()}")
            else:
                # Try with --help if --version doesn't work
                result = subprocess.run([
                    'gemini', '--help'
                ], capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info("Gemini CLI available (no version info)")
                else:
                    raise RuntimeError(f"Gemini CLI test failed: {result.stderr}")

        except FileNotFoundError:
            logger.error("Gemini CLI not found in PATH")
            raise RuntimeError("Gemini CLI not installed or not in PATH")
        except Exception as e:
            logger.error(f"Gemini CLI not available: {e}")
            raise

    def send_message(self, message: str, timeout: Optional[int] = None) -> GeminiResponse:
        """Send a message to Gemini using --yolo mode"""
        timeout = timeout or self.timeout

        cmd = [
            'gemini',
            '--yolo',  # Skip permissions like Claude's --dangerously-skip-permissions
            message  # The prompt
        ]

        logger.info(f"Sending message to Gemini: {message[:100]}...")
        logger.info(f"Command: {' '.join(repr(arg) for arg in cmd)}")

        try:
            start_time = time.time()

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8'
            )

            elapsed = time.time() - start_time

            if result.returncode == 0:
                response = GeminiResponse(
                    content=result.stdout.strip(),
                    success=True,
                    timestamp=time.time()
                )

                # Track conversation
                self.conversation_history.append({
                    'message': message,
                    'response': response,
                    'elapsed': elapsed
                })

                logger.info(f"Gemini responded successfully in {elapsed:.2f}s")
                return response

            else:
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                logger.error(f"Gemini CLI error: {error_msg}")

                return GeminiResponse(
                    content="",
                    success=False,
                    error=error_msg
                )

        except subprocess.TimeoutExpired:
            logger.error(f"Gemini CLI timeout after {timeout}s")
            return GeminiResponse(
                content="",
                success=False,
                error=f"Timeout after {timeout}s"
            )
        except Exception as e:
            logger.error(f"Gemini CLI execution failed: {e}")
            return GeminiResponse(
                content="",
                success=False,
                error=str(e)
            )

    def execute_nova_forge_task(self, task_id: str, action: str, objective: str,
                              context: Optional[Dict] = None) -> GeminiResponse:
        """Execute a Nova Forge task"""

        # Build structured prompt for Gemini
        prompt_parts = [
            f"Nova Forge Analysis Task: {task_id}",
            f"Action: {action}",
            f"Objective: {objective}",
        ]

        if context:
            prompt_parts.append(f"Context: {json.dumps(context, indent=2)}")

        # Add conversation context
        if self.conversation_history:
            recent = self.conversation_history[-1]  # Last interaction
            prompt_parts.append(f"Previous analysis: {recent['response'].content[:200]}...")

        prompt_parts.extend([
            "",
            "Please analyze this task and provide comprehensive insights.",
            "Include recommendations, potential issues, and next steps.",
        ])

        prompt = '\n'.join(prompt_parts)

        response = self.send_message(prompt)
        response.task_id = task_id
        response.action = action

        return response

    def analyze_system(self, description: str) -> GeminiResponse:
        """Ask Gemini to analyze a system or architecture"""
        prompt = f"""Analyze this system: {description}

Please provide:
1. Architecture assessment
2. Potential improvements
3. Security considerations
4. Performance implications
5. Recommendations"""

        return self.send_message(prompt)

    def review_code(self, code: str, language: str = "python") -> GeminiResponse:
        """Ask Gemini to review code"""
        prompt = f"""Review this {language} code:

```{language}
{code}
```

Please provide:
1. Code quality assessment
2. Security analysis
3. Performance considerations
4. Best practices recommendations
5. Potential bugs or issues"""

        return self.send_message(prompt)

    def plan_implementation(self, requirements: str) -> GeminiResponse:
        """Ask Gemini to create implementation plan"""
        prompt = f"""Create an implementation plan for: {requirements}

Please provide:
1. High-level architecture
2. Step-by-step implementation plan
3. Technology recommendations
4. Potential challenges
5. Testing strategy"""

        return self.send_message(prompt)

    def audit_security(self, system_description: str) -> GeminiResponse:
        """Ask Gemini to perform security audit"""
        prompt = f"""Perform a security audit of: {system_description}

Please analyze:
1. Authentication mechanisms
2. Authorization controls
3. Data encryption
4. Input validation
5. Potential vulnerabilities
6. Mitigation strategies"""

        return self.send_message(prompt)

    def get_conversation_summary(self) -> str:
        """Get summary of conversation history"""
        if not self.conversation_history:
            return "No conversation history"

        summary_parts = [
            f"Gemini Conversation History ({len(self.conversation_history)} messages):",
            "=" * 50
        ]

        for i, entry in enumerate(self.conversation_history[-5:], 1):  # Last 5
            summary_parts.extend([
                f"{i}. Message: {entry['message'][:100]}...",
                f"   Response: {entry['response'].content[:100]}...",
                f"   Time: {entry['elapsed']:.2f}s",
                ""
            ])

        return '\n'.join(summary_parts)

# Alias for compatibility
GeminiInteractiveClient = GeminiSimpleClient