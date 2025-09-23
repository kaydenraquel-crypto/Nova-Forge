"""
Aider Agent Connector for Nova Forge

Specialized connector for Aider AI with focus on file operations,
Git integration, and incremental code changes.
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import json
import hashlib

from connectors.base.connector import BaseConnector, ConnectorConfig, Message, MessageType
from connectors.base.capabilities import get_aider_capabilities

logger = logging.getLogger(__name__)


class AiderConnector(BaseConnector):
    """
    Aider-specific connector implementation.

    Optimized for:
    - File operations and management
    - Git integration
    - Incremental code changes
    - Interactive pair programming
    - Code scaffolding and structure
    """

    def __init__(self, config: Optional[ConnectorConfig] = None):
        """Initialize Aider connector with file-operation optimized configuration"""
        if config is None:
            config = ConnectorConfig(
                name="aider_connector",
                agent_type="aider",
                mcp_endpoint="http://localhost:3000/aider",
                max_connections=6,
                min_connections=2,
                connection_timeout=25.0,
                heartbeat_interval=20.0,
                reconnect_attempts=5,
                message_queue_size=400,
                enable_compression=True,
                enable_encryption=True,
                custom_headers={
                    "X-Agent-Type": "aider",
                    "X-Agent-Version": "1.0",
                    "X-Git-Enabled": "true",
                    "X-File-Operations": "enabled"
                }
            )

        super().__init__(config)

        # Aider-specific attributes
        self.capabilities = get_aider_capabilities()
        self.git_enabled = True
        self.auto_commit = False

        # File and Git tracking
        self._tracked_files = {}
        self._git_history = []
        self._change_sets = []
        self._file_watcher = None

        logger.info(f"Initialized Aider connector: {self.connector_id}")

    async def authenticate(self) -> bool:
        """Authenticate with Aider agent"""
        try:
            auth_message = Message(
                type=MessageType.REQUEST,
                content={
                    "action": "authenticate",
                    "agent_type": "aider",
                    "capabilities": self.capabilities.to_dict(),
                    "git_support": self.git_enabled,
                    "features": {
                        "file_operations": True,
                        "incremental_changes": True,
                        "git_integration": True,
                        "interactive_mode": True
                    }
                },
                metadata={
                    "timestamp": datetime.now().isoformat(),
                    "connector_id": self.connector_id
                }
            )

            response = await self.send_message(auth_message, timeout=10.0, wait_response=True)

            if response and response.content.get("status") == "authenticated":
                logger.info("Aider connector authenticated successfully")

                # Initialize file watcher if available
                if response.content.get("file_watch_enabled"):
                    self._file_watcher = asyncio.create_task(self._file_watch_loop())

                return True

            return False

        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False

    async def get_capabilities(self) -> Dict[str, Any]:
        """Get Aider-specific capabilities"""
        return {
            "agent_type": "aider",
            "capabilities": self.capabilities.to_dict(),
            "git_enabled": self.git_enabled,
            "specialized_tasks": [
                "file_operations",
                "git_management",
                "incremental_changes",
                "code_scaffolding",
                "pair_programming",
                "repository_analysis"
            ],
            "file_operations": {
                "create": True,
                "edit": True,
                "delete": True,
                "move": True,
                "bulk_operations": True,
                "watch": self._file_watcher is not None
            },
            "git_features": {
                "commit": True,
                "branch": True,
                "merge": True,
                "diff": True,
                "history": True,
                "stash": True
            }
        }

    async def validate_message(self, message: Message) -> bool:
        """Validate Aider-specific message format"""
        if not message or not message.content:
            return False

        if message.type == MessageType.REQUEST:
            action = message.content.get("action")

            if action == "file_operation":
                return "operation" in message.content and "files" in message.content
            elif action == "git_operation":
                return "operation" in message.content
            elif action == "change":
                return "file" in message.content and "changes" in message.content
            elif action == "scaffold":
                return "structure" in message.content

        return True

    # File operation methods

    async def create_file(
        self,
        file_path: str,
        content: str,
        commit: bool = False,
        commit_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new file.

        Args:
            file_path: Path for new file
            content: File content
            commit: Auto-commit to Git
            commit_message: Git commit message

        Returns:
            Creation result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "file_operation",
                "operation": "create",
                "files": [{
                    "path": file_path,
                    "content": content
                }],
                "git": {
                    "commit": commit or self.auto_commit,
                    "message": commit_message or f"Create {file_path}"
                }
            }
        )

        response = await self.send_message(message, timeout=10.0, wait_response=True)

        if response:
            # Track the file
            self._tracked_files[file_path] = {
                "created": datetime.now(),
                "modified": datetime.now(),
                "size": len(content)
            }
            return response.content

        return {}

    async def edit_file(
        self,
        file_path: str,
        changes: List[Dict[str, Any]],
        backup: bool = True,
        commit: bool = False
    ) -> Dict[str, Any]:
        """
        Edit existing file with incremental changes.

        Args:
            file_path: File to edit
            changes: List of changes to apply
            backup: Create backup before editing
            commit: Auto-commit changes

        Returns:
            Edit result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "change",
                "file": file_path,
                "changes": changes,
                "options": {
                    "backup": backup,
                    "validate": True,
                    "format": True,
                    "incremental": True
                },
                "git": {
                    "commit": commit or self.auto_commit,
                    "message": f"Update {file_path}"
                }
            }
        )

        response = await self.send_message(message, timeout=15.0, wait_response=True)

        if response:
            # Update tracking
            if file_path in self._tracked_files:
                self._tracked_files[file_path]["modified"] = datetime.now()

            # Track change set
            self._change_sets.append({
                "file": file_path,
                "changes": changes,
                "timestamp": datetime.now(),
                "result": response.content
            })

            return response.content

        return {}

    async def delete_file(
        self,
        file_path: str,
        commit: bool = False
    ) -> Dict[str, Any]:
        """
        Delete a file.

        Args:
            file_path: File to delete
            commit: Auto-commit deletion

        Returns:
            Deletion result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "file_operation",
                "operation": "delete",
                "files": [{"path": file_path}],
                "git": {
                    "commit": commit or self.auto_commit,
                    "message": f"Delete {file_path}"
                }
            }
        )

        response = await self.send_message(message, timeout=10.0, wait_response=True)

        if response:
            # Remove from tracking
            self._tracked_files.pop(file_path, None)
            return response.content

        return {}

    async def bulk_file_operations(
        self,
        operations: List[Dict[str, Any]],
        atomic: bool = True,
        commit: bool = False
    ) -> Dict[str, Any]:
        """
        Perform multiple file operations atomically.

        Args:
            operations: List of file operations
            atomic: All or nothing execution
            commit: Auto-commit all changes

        Returns:
            Bulk operation results
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "file_operation",
                "operation": "bulk",
                "operations": operations,
                "options": {
                    "atomic": atomic,
                    "validate": True,
                    "rollback_on_error": atomic
                },
                "git": {
                    "commit": commit or self.auto_commit,
                    "message": f"Bulk file operations ({len(operations)} files)"
                }
            }
        )

        response = await self.send_message(message, timeout=30.0, wait_response=True)

        if response:
            return response.content
        return {}

    # Git operation methods

    async def git_commit(
        self,
        message: str,
        files: Optional[List[str]] = None,
        amend: bool = False
    ) -> Dict[str, Any]:
        """
        Create Git commit.

        Args:
            message: Commit message
            files: Specific files to commit (None for all)
            amend: Amend previous commit

        Returns:
            Commit result
        """
        git_message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "git_operation",
                "operation": "commit",
                "message": message,
                "files": files,
                "options": {
                    "amend": amend,
                    "sign": False,
                    "verify": True
                }
            }
        )

        response = await self.send_message(git_message, timeout=10.0, wait_response=True)

        if response:
            # Track in history
            self._git_history.append({
                "operation": "commit",
                "message": message,
                "timestamp": datetime.now(),
                "result": response.content
            })
            return response.content

        return {}

    async def git_diff(
        self,
        files: Optional[List[str]] = None,
        staged: bool = False,
        context_lines: int = 3
    ) -> Dict[str, Any]:
        """
        Get Git diff.

        Args:
            files: Specific files to diff
            staged: Show staged changes
            context_lines: Number of context lines

        Returns:
            Diff result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "git_operation",
                "operation": "diff",
                "files": files,
                "options": {
                    "staged": staged,
                    "context_lines": context_lines,
                    "color": False,
                    "unified": True
                }
            }
        )

        response = await self.send_message(message, timeout=10.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def git_branch(
        self,
        operation: str,
        branch_name: Optional[str] = None,
        from_branch: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Git branch operations.

        Args:
            operation: Branch operation (create, delete, checkout, list)
            branch_name: Branch name
            from_branch: Source branch for creation

        Returns:
            Branch operation result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "git_operation",
                "operation": "branch",
                "sub_operation": operation,
                "branch": branch_name,
                "from_branch": from_branch,
                "options": {
                    "track": True,
                    "force": False
                }
            }
        )

        response = await self.send_message(message, timeout=10.0, wait_response=True)

        if response:
            self._git_history.append({
                "operation": f"branch_{operation}",
                "branch": branch_name,
                "timestamp": datetime.now()
            })
            return response.content

        return {}

    async def git_history(
        self,
        limit: int = 10,
        files: Optional[List[str]] = None,
        author: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get Git history.

        Args:
            limit: Number of commits to retrieve
            files: Filter by files
            author: Filter by author

        Returns:
            Git history
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "git_operation",
                "operation": "history",
                "options": {
                    "limit": limit,
                    "files": files,
                    "author": author,
                    "format": "full",
                    "stats": True
                }
            }
        )

        response = await self.send_message(message, timeout=15.0, wait_response=True)

        if response:
            return response.content
        return {}

    # Code scaffolding methods

    async def scaffold_project(
        self,
        structure: Dict[str, Any],
        template: Optional[str] = None,
        initialize_git: bool = True
    ) -> Dict[str, Any]:
        """
        Scaffold a project structure.

        Args:
            structure: Project structure specification
            template: Template to use
            initialize_git: Initialize Git repository

        Returns:
            Scaffolding result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "scaffold",
                "structure": structure,
                "template": template,
                "options": {
                    "initialize_git": initialize_git,
                    "add_readme": True,
                    "add_gitignore": True,
                    "add_license": structure.get("license"),
                    "install_dependencies": True
                }
            }
        )

        response = await self.send_message(message, timeout=60.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def analyze_repository(
        self,
        repo_path: str,
        analysis_type: str = "comprehensive"
    ) -> Dict[str, Any]:
        """
        Analyze repository structure and code.

        Args:
            repo_path: Repository path
            analysis_type: Type of analysis

        Returns:
            Repository analysis
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "analyze",
                "path": repo_path,
                "analysis_type": analysis_type,
                "metrics": {
                    "file_count": True,
                    "line_count": True,
                    "language_distribution": True,
                    "complexity": True,
                    "dependencies": True,
                    "test_coverage": True
                }
            }
        )

        response = await self.send_message(message, timeout=45.0, wait_response=True)

        if response:
            return response.content
        return {}

    async def incremental_change(
        self,
        file_path: str,
        description: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Make incremental code change based on description.

        Args:
            file_path: File to change
            description: Change description
            context: Additional context

        Returns:
            Change result
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "incremental_change",
                "file": file_path,
                "description": description,
                "context": context or {},
                "options": {
                    "preview": True,
                    "test": True,
                    "format": True,
                    "lint": True
                }
            }
        )

        response = await self.send_message(message, timeout=30.0, wait_response=True)

        if response:
            # Track change
            self._change_sets.append({
                "file": file_path,
                "description": description,
                "timestamp": datetime.now(),
                "result": response.content
            })
            return response.content

        return {}

    async def pair_program(
        self,
        session_name: str,
        files: List[str],
        objective: str
    ) -> Dict[str, Any]:
        """
        Start pair programming session.

        Args:
            session_name: Session name
            files: Files to work on
            objective: Programming objective

        Returns:
            Session information
        """
        message = Message(
            type=MessageType.REQUEST,
            content={
                "action": "pair_program",
                "session": session_name,
                "files": files,
                "objective": objective,
                "features": {
                    "suggestions": True,
                    "auto_complete": True,
                    "error_detection": True,
                    "refactoring": True
                }
            }
        )

        response = await self.send_message(message, timeout=10.0, wait_response=True)

        if response:
            return response.content
        return {}

    # File watching

    async def _file_watch_loop(self) -> None:
        """Background task for file watching"""
        while self._running:
            try:
                # Check for file changes
                if self._tracked_files:
                    watch_message = Message(
                        type=MessageType.REQUEST,
                        content={
                            "action": "watch",
                            "files": list(self._tracked_files.keys()),
                            "events": ["modify", "create", "delete", "move"]
                        }
                    )

                    response = await self.send_message(watch_message, timeout=5.0, wait_response=True)

                    if response and "changes" in response.content:
                        for change in response.content["changes"]:
                            file_path = change["file"]
                            event = change["event"]

                            # Update tracking
                            if event == "delete" and file_path in self._tracked_files:
                                del self._tracked_files[file_path]
                            elif event in ["modify", "create"]:
                                self._tracked_files[file_path] = {
                                    "modified": datetime.now(),
                                    "event": event
                                }

                await asyncio.sleep(2.0)  # Check every 2 seconds

            except Exception as e:
                logger.error(f"File watch error: {e}")
                await asyncio.sleep(5.0)

    # Utility methods

    def get_tracked_files(self) -> Dict[str, Any]:
        """Get currently tracked files"""
        return self._tracked_files.copy()

    def get_change_history(self, file_path: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Get change history"""
        history = self._change_sets
        if file_path:
            history = [h for h in history if h.get("file") == file_path]
        return history[-limit:]

    def get_git_history_cache(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get cached Git operation history"""
        return self._git_history[-limit:]

    def enable_auto_commit(self, enabled: bool = True) -> None:
        """Enable/disable auto-commit"""
        self.auto_commit = enabled
        logger.info(f"Auto-commit {'enabled' if enabled else 'disabled'}")

    def __repr__(self) -> str:
        """String representation"""
        return f"AiderConnector(id={self.connector_id}, git={self.git_enabled})"