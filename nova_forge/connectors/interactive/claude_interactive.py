#!/usr/bin/env python3
"""
Nova Forge Interactive Claude CLI Client

This provides a more natural, conversation-based interface to Claude CLI
that avoids the complexity of MCP JSON-RPC protocol.
"""

import subprocess
import threading
import queue
import re
import time
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class ClaudeResponse:
    """Structured response from Claude interactive session"""
    content: str
    task_id: Optional[str] = None
    action: Optional[str] = None
    timestamp: float = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

class ClaudeInteractiveClient:
    """Interactive Claude CLI client for natural language communication"""

    def __init__(self, debug=False, timeout=30):
        self.debug = debug
        self.timeout = timeout
        self.response_queue = queue.Queue()
        self.process = None
        self.reader_thread = None
        self.conversation_history = []
        self.context_window = []
        self._start_claude()

    def _start_claude(self):
        """Start Claude CLI in interactive mode"""
        # Use full Node.js path for Windows compatibility
        cmd = [
            'C:/Program Files/nodejs/node.exe',
            'C:/Users/Nova_/AppData/Roaming/npm/node_modules/@anthropic-ai/claude-code/cli.js'
            # Remove --print to use true interactive mode
        ]

        if self.debug:
            cmd.append('--debug')

        logger.info(f"Starting Claude CLI: {' '.join(cmd)}")

        try:
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                encoding='utf-8'
            )

            # Start reader thread
            self.reader_thread = threading.Thread(target=self._read_output, daemon=True)
            self.reader_thread.start()

            logger.info("Claude CLI interactive session started")

        except Exception as e:
            logger.error(f"Failed to start Claude CLI: {e}")
            raise

    def _read_output(self):
        """Background thread to read Claude's responses"""
        current_response = []

        try:
            for line in iter(self.process.stdout.readline, ''):
                if not line:
                    break

                line = line.rstrip()

                if self.debug:
                    logger.debug(f"Claude output: {line}")

                # Add line to current response
                current_response.append(line)

                # Check if response seems complete (heuristic)
                if self._seems_complete(current_response):
                    full_response = '\n'.join(current_response)
                    self.response_queue.put(('response', full_response))
                    current_response = []

        except Exception as e:
            logger.error(f"Error reading Claude output: {e}")
            self.response_queue.put(('error', str(e)))

    def _seems_complete(self, lines: List[str]) -> bool:
        """Heuristic to detect when Claude has finished responding"""
        if not lines:
            return False

        # Look for natural ending patterns
        last_lines = '\n'.join(lines[-3:]).lower()

        completion_indicators = [
            # Explicit completion markers
            'task completed',
            'analysis complete',
            'done.',
            'finished.',

            # Code block endings
            '```\n',

            # Empty lines (pause in output)
            len(lines) > 5 and lines[-1] == '' and lines[-2] == '',
        ]

        return any(indicator in last_lines for indicator in completion_indicators)

    def send_message(self, message: str, timeout: Optional[int] = None) -> ClaudeResponse:
        """Send a message to Claude and get response"""
        timeout = timeout or self.timeout

        logger.info(f"Sending message to Claude: {message[:100]}...")

        try:
            # Send the message
            self.process.stdin.write(message + '\n')
            self.process.stdin.flush()

            # Wait for response
            start_time = time.time()

            while time.time() - start_time < timeout:
                try:
                    msg_type, content = self.response_queue.get(timeout=1)

                    if msg_type == 'response':
                        response = ClaudeResponse(content=content)
                        self.conversation_history.append({
                            'message': message,
                            'response': response,
                            'timestamp': time.time()
                        })
                        logger.info(f"Received response from Claude: {len(content)} chars")
                        return response

                    elif msg_type == 'error':
                        raise RuntimeError(f"Claude error: {content}")

                except queue.Empty:
                    continue

            raise TimeoutError(f"No response from Claude within {timeout}s")

        except Exception as e:
            logger.error(f"Failed to communicate with Claude: {e}")
            raise

    def execute_nova_forge_task(self, task_id: str, action: str, objective: str,
                              context: Optional[Dict] = None) -> ClaudeResponse:
        """Execute a Nova Forge task via interactive Claude"""

        # Build context-aware prompt
        prompt_parts = [
            f"Nova Forge Task Execution",
            f"========================",
            f"Task ID: {task_id}",
            f"Action: {action}",
            f"Objective: {objective}",
        ]

        if context:
            prompt_parts.append(f"Context: {json.dumps(context, indent=2)}")

        # Add conversation context if available
        if self.conversation_history:
            recent_context = self.conversation_history[-2:]  # Last 2 interactions
            prompt_parts.append("\nRecent Context:")
            for i, hist in enumerate(recent_context, 1):
                prompt_parts.append(f"{i}. Previous task result: {hist['response'].content[:200]}...")

        prompt_parts.extend([
            "",
            "Please execute this task and provide a clear, structured response.",
            "Include any results, status, and next steps if applicable.",
        ])

        prompt = '\n'.join(prompt_parts)

        # Send and get response
        response = self.send_message(prompt)
        response.task_id = task_id
        response.action = action

        return response

    def execute_bash_command(self, command: str, description: str = "") -> ClaudeResponse:
        """Execute a bash command via Claude"""
        prompt = f"""
Execute this bash command using your Bash tool:

Command: {command}
Description: {description}

Please run the command and provide the output and any relevant analysis.
"""
        return self.send_message(prompt)

    def analyze_code(self, code: str, language: str = "python") -> ClaudeResponse:
        """Ask Claude to analyze code"""
        prompt = f"""
Please analyze this {language} code:

```{language}
{code}
```

Provide analysis including:
1. What the code does
2. Any issues or improvements
3. Security considerations
4. Performance notes
"""
        return self.send_message(prompt)

    def debug_issue(self, error_message: str, context: str = "") -> ClaudeResponse:
        """Ask Claude to help debug an issue"""
        prompt = f"""
Help debug this issue:

Error: {error_message}

Context: {context}

Please provide:
1. Likely cause of the error
2. Steps to investigate
3. Potential solutions
4. Prevention strategies
"""
        return self.send_message(prompt)

    def close(self):
        """Close the Claude interactive session"""
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=5)
            except:
                self.process.kill()
            finally:
                self.process = None

        logger.info("Claude interactive session closed")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

class NovaForgeClaudeRouter:
    """
    Smart router that can use both MCP and Interactive approaches
    based on the task requirements.
    """

    def __init__(self, prefer_interactive=True):
        self.prefer_interactive = prefer_interactive
        self.interactive_client = None
        self.mcp_client = None

    def get_interactive_client(self) -> ClaudeInteractiveClient:
        """Get or create interactive client"""
        if not self.interactive_client:
            self.interactive_client = ClaudeInteractiveClient(debug=True)
        return self.interactive_client

    def route_request(self, task_type: str, **kwargs) -> ClaudeResponse:
        """Route request to appropriate Claude interface"""

        # Tasks that work better with interactive mode
        interactive_tasks = {
            'analyze', 'debug', 'explain', 'review', 'discuss',
            'brainstorm', 'design', 'troubleshoot'
        }

        # Tasks that might work better with MCP (if available)
        mcp_tasks = {
            'execute', 'run', 'file_operation', 'bash'
        }

        if task_type in interactive_tasks or self.prefer_interactive:
            client = self.get_interactive_client()

            if task_type == 'execute_task':
                return client.execute_nova_forge_task(**kwargs)
            elif task_type == 'bash':
                return client.execute_bash_command(**kwargs)
            elif task_type == 'analyze':
                return client.analyze_code(**kwargs)
            elif task_type == 'debug':
                return client.debug_issue(**kwargs)
            else:
                # Generic message
                return client.send_message(kwargs.get('message', ''))

        else:
            # For now, fall back to interactive since MCP has issues
            return self.get_interactive_client().send_message(
                f"Execute {task_type} task: {kwargs}"
            )

    def close_all(self):
        """Close all client connections"""
        if self.interactive_client:
            self.interactive_client.close()
        if self.mcp_client:
            # Close MCP client if implemented
            pass