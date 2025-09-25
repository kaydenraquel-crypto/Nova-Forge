#!/usr/bin/env python3
"""
Simple Claude CLI client using --print mode for reliable communication.
Each message is a separate subprocess call, avoiding session complexity.
"""

import subprocess
import time
import json
import logging
from typing import Dict, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ClaudeResponse:
    """Response from Claude CLI"""
    content: str
    task_id: Optional[str] = None
    action: Optional[str] = None
    timestamp: float = None
    success: bool = True
    error: Optional[str] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

class ClaudeSimpleClient:
    """Simple Claude CLI client using --print mode for each request"""

    def __init__(self, debug=False, timeout=30):
        self.debug = debug
        self.timeout = timeout
        self.conversation_history = []

        # Test Claude CLI availability
        self._test_availability()

    def _test_availability(self):
        """Test that Claude CLI is available and working"""
        try:
            result = subprocess.run([
                'C:/Program Files/nodejs/node.exe',
                'C:/Users/Nova_/AppData/Roaming/npm/node_modules/@anthropic-ai/claude-code/cli.js',
                '--version'
            ], capture_output=True, text=True, timeout=10)

            if result.returncode == 0:
                logger.info(f"Claude CLI available: {result.stdout.strip()}")
            else:
                raise RuntimeError(f"Claude CLI test failed: {result.stderr}")

        except Exception as e:
            logger.error(f"Claude CLI not available: {e}")
            raise

    def send_message(self, message: str, timeout: Optional[int] = None) -> ClaudeResponse:
        """Send a message to Claude using --print mode"""
        timeout = timeout or self.timeout

        cmd = [
            'C:/Program Files/nodejs/node.exe',
            'C:/Users/Nova_/AppData/Roaming/npm/node_modules/@anthropic-ai/claude-code/cli.js',
            '--print',
            '--dangerously-skip-permissions'  # Allow file operations without permission prompts
        ]

        # NOTE: --debug conflicts with --print mode, so we skip it
        # Debug info will be available through our own logging

        cmd.append(message)  # The prompt must be the last argument

        logger.info(f"Sending message to Claude: {message[:100]}...")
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
                response = ClaudeResponse(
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

                logger.info(f"Claude responded successfully in {elapsed:.2f}s")
                return response

            else:
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                logger.error(f"Claude CLI error: {error_msg}")

                return ClaudeResponse(
                    content="",
                    success=False,
                    error=error_msg
                )

        except subprocess.TimeoutExpired:
            logger.error(f"Claude CLI timeout after {timeout}s")
            return ClaudeResponse(
                content="",
                success=False,
                error=f"Timeout after {timeout}s"
            )
        except Exception as e:
            logger.error(f"Claude CLI execution failed: {e}")
            return ClaudeResponse(
                content="",
                success=False,
                error=str(e)
            )

    def execute_nova_forge_task(self, task_id: str, action: str, objective: str,
                              context: Optional[Dict] = None) -> ClaudeResponse:
        """Execute a Nova Forge task"""

        # Build structured prompt
        prompt_parts = [
            f"Nova Forge Task: {task_id}",
            f"Action: {action}",
            f"Objective: {objective}",
        ]

        if context:
            prompt_parts.append(f"Context: {json.dumps(context, indent=2)}")

        # Add conversation context
        if self.conversation_history:
            recent = self.conversation_history[-1]  # Last interaction
            prompt_parts.append(f"Previous result: {recent['response'].content[:200]}...")

        prompt_parts.extend([
            "",
            "Please execute this task and provide a clear, actionable response.",
            "Include results, status, and any next steps."
        ])

        prompt = '\n'.join(prompt_parts)

        response = self.send_message(prompt)
        response.task_id = task_id
        response.action = action

        return response

    def execute_bash_command(self, command: str, description: str = "") -> ClaudeResponse:
        """Execute a bash command via Claude"""
        prompt = f"""Execute this bash command:

Command: {command}
Description: {description}

Please use your Bash tool to run this command and provide the output with any relevant analysis."""

        return self.send_message(prompt)

    def analyze_code(self, code: str, language: str = "python") -> ClaudeResponse:
        """Ask Claude to analyze code"""
        prompt = f"""Analyze this {language} code:

```{language}
{code}
```

Please provide:
1. What the code does
2. Any issues or improvements
3. Security considerations if applicable
4. Performance notes if relevant"""

        return self.send_message(prompt)

    def debug_issue(self, error_message: str, context: str = "") -> ClaudeResponse:
        """Ask Claude to help debug an issue"""
        prompt = f"""Help debug this issue:

Error: {error_message}
Context: {context}

Please provide:
1. Likely cause
2. Investigation steps
3. Potential solutions
4. Prevention strategies"""

        return self.send_message(prompt)

    def get_conversation_summary(self) -> str:
        """Get summary of conversation history"""
        if not self.conversation_history:
            return "No conversation history"

        summary_parts = [
            f"Conversation History ({len(self.conversation_history)} messages):",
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
ClaudeInteractiveClient = ClaudeSimpleClient