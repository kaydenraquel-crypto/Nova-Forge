#!/usr/bin/env python3
"""
Simple Codex CLI client using --yolo mode for reliable communication.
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
class CodexResponse:
    """Response from Codex CLI"""
    content: str
    task_id: Optional[str] = None
    action: Optional[str] = None
    timestamp: float = None
    success: bool = True
    error: Optional[str] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

class CodexSimpleClient:
    """Simple Codex CLI client using --yolo mode for each request"""

    def __init__(self, debug=False, timeout=30):
        self.debug = debug
        self.timeout = timeout
        self.conversation_history = []

        # Test Codex CLI availability
        self._test_availability()

    def _test_availability(self):
        """Test that Codex CLI is available and working"""
        try:
            result = subprocess.run([
                'codex', '--version'
            ], capture_output=True, text=True, timeout=10)

            if result.returncode == 0:
                logger.info(f"Codex CLI available: {result.stdout.strip()}")
            else:
                # Try with --help if --version doesn't work
                result = subprocess.run([
                    'codex', '--help'
                ], capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info("Codex CLI available (no version info)")
                else:
                    raise RuntimeError(f"Codex CLI test failed: {result.stderr}")

        except FileNotFoundError:
            logger.error("Codex CLI not found in PATH")
            raise RuntimeError("Codex CLI not installed or not in PATH")
        except Exception as e:
            logger.error(f"Codex CLI not available: {e}")
            raise

    def send_message(self, message: str, timeout: Optional[int] = None) -> CodexResponse:
        """Send a message to Codex using --yolo mode"""
        timeout = timeout or self.timeout

        cmd = [
            'codex',
            '--yolo',  # Skip permissions like Claude's --dangerously-skip-permissions
            message  # The prompt
        ]

        logger.info(f"Sending message to Codex: {message[:100]}...")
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
                response = CodexResponse(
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

                logger.info(f"Codex responded successfully in {elapsed:.2f}s")
                return response

            else:
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                logger.error(f"Codex CLI error: {error_msg}")

                return CodexResponse(
                    content="",
                    success=False,
                    error=error_msg
                )

        except subprocess.TimeoutExpired:
            logger.error(f"Codex CLI timeout after {timeout}s")
            return CodexResponse(
                content="",
                success=False,
                error=f"Timeout after {timeout}s"
            )
        except Exception as e:
            logger.error(f"Codex CLI execution failed: {e}")
            return CodexResponse(
                content="",
                success=False,
                error=str(e)
            )

    def execute_nova_forge_task(self, task_id: str, action: str, objective: str,
                              context: Optional[Dict] = None) -> CodexResponse:
        """Execute a Nova Forge task"""

        # Build structured prompt for Codex
        prompt_parts = [
            f"Nova Forge Coding Task: {task_id}",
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
            "Please complete this coding task and provide working code.",
            "If file operations are needed, create the files directly.",
        ])

        prompt = '\n'.join(prompt_parts)

        response = self.send_message(prompt)
        response.task_id = task_id
        response.action = action

        return response

    def generate_code(self, description: str, language: str = "python") -> CodexResponse:
        """Ask Codex to generate code"""
        prompt = f"""Generate {language} code for: {description}

Please provide clean, working code with proper structure and comments."""

        return self.send_message(prompt)

    def analyze_and_fix_code(self, code: str, language: str = "python") -> CodexResponse:
        """Ask Codex to analyze and fix code"""
        prompt = f"""Analyze this {language} code and fix any issues:

```{language}
{code}
```

Please provide the corrected code with explanations of changes made."""

        return self.send_message(prompt)

    def create_file_with_code(self, filename: str, description: str, language: str = "python") -> CodexResponse:
        """Ask Codex to create a file with specific code"""
        prompt = f"""Create a file called '{filename}' with {language} code for: {description}

Write the complete file with proper structure, imports, and functionality."""

        return self.send_message(prompt)

    def get_conversation_summary(self) -> str:
        """Get summary of conversation history"""
        if not self.conversation_history:
            return "No conversation history"

        summary_parts = [
            f"Codex Conversation History ({len(self.conversation_history)} messages):",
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
CodexInteractiveClient = CodexSimpleClient