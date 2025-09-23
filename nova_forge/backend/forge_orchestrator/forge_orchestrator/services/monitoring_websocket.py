"""WebSocket integration for real-time monitoring updates."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Dict, List, Set
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect
from sqlmodel import Session

from .monitoring_service import MonitoringService
from .alert_system import AlertSystem
from .monitoring_logger import monitoring_logger

logger = logging.getLogger(__name__)


class MonitoringWebSocketManager:
    """Manages WebSocket connections for real-time monitoring updates."""

    def __init__(self):
        # Store active connections by connection ID
        self.active_connections: Dict[str, WebSocket] = {}

        # Store subscriptions by type
        self.subscriptions: Dict[str, Set[str]] = {
            "dashboard": set(),
            "alerts": set(),
            "compliance": set(),
            "progress": set(),
            "quality": set(),
            "integration": set(),
            "automation": set(),
        }

        # Store connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}

    async def connect(self, websocket: WebSocket, subscription_types: List[str] = None) -> str:
        """Accept a new WebSocket connection and register subscriptions."""
        await websocket.accept()

        connection_id = str(uuid4())
        self.active_connections[connection_id] = websocket

        # Default to dashboard subscription if none specified
        if subscription_types is None:
            subscription_types = ["dashboard"]

        # Register subscriptions
        for sub_type in subscription_types:
            if sub_type in self.subscriptions:
                self.subscriptions[sub_type].add(connection_id)

        # Store metadata
        self.connection_metadata[connection_id] = {
            "connected_at": datetime.now(UTC).isoformat(),
            "subscriptions": subscription_types,
            "last_ping": datetime.now(UTC).isoformat()
        }

        logger.info(f"WebSocket connection {connection_id} established with subscriptions: {subscription_types}")

        # Send welcome message
        await self.send_to_connection(connection_id, {
            "type": "connection_established",
            "connection_id": connection_id,
            "subscriptions": subscription_types,
            "timestamp": datetime.now(UTC).isoformat()
        })

        return connection_id

    async def disconnect(self, connection_id: str) -> None:
        """Remove a WebSocket connection and clean up subscriptions."""
        if connection_id in self.active_connections:
            # Remove from all subscriptions
            for subscription_set in self.subscriptions.values():
                subscription_set.discard(connection_id)

            # Clean up metadata
            del self.active_connections[connection_id]
            if connection_id in self.connection_metadata:
                del self.connection_metadata[connection_id]

            logger.info(f"WebSocket connection {connection_id} disconnected")

    async def send_to_connection(self, connection_id: str, data: Dict[str, Any]) -> bool:
        """Send data to a specific connection."""
        if connection_id not in self.active_connections:
            return False

        try:
            websocket = self.active_connections[connection_id]
            await websocket.send_text(json.dumps(data))
            return True
        except Exception as e:
            logger.error(f"Error sending to connection {connection_id}: {e}")
            await self.disconnect(connection_id)
            return False

    async def broadcast_to_subscription(self, subscription_type: str, data: Dict[str, Any]) -> int:
        """Broadcast data to all connections subscribed to a specific type."""
        if subscription_type not in self.subscriptions:
            return 0

        sent_count = 0
        failed_connections = []

        for connection_id in self.subscriptions[subscription_type].copy():
            success = await self.send_to_connection(connection_id, data)
            if success:
                sent_count += 1
            else:
                failed_connections.append(connection_id)

        # Clean up failed connections
        for failed_id in failed_connections:
            await self.disconnect(failed_id)

        return sent_count

    async def broadcast_dashboard_update(self, dashboard_data: Dict[str, Any]) -> None:
        """Broadcast dashboard updates to subscribed connections."""
        message = {
            "type": "dashboard_update",
            "data": dashboard_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("dashboard", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "dashboard_update", "recipients": sent_count}
        )

    async def broadcast_alert_update(self, alert_data: Dict[str, Any], action: str) -> None:
        """Broadcast alert updates to subscribed connections."""
        message = {
            "type": "alert_update",
            "action": action,  # "created", "resolved", "updated"
            "data": alert_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("alerts", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "alert_update", "action": action, "recipients": sent_count}
        )

    async def broadcast_compliance_update(self, compliance_data: List[Dict[str, Any]]) -> None:
        """Broadcast compliance scan results to subscribed connections."""
        message = {
            "type": "compliance_update",
            "data": compliance_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("compliance", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "compliance_update", "recipients": sent_count}
        )

    async def broadcast_progress_update(self, progress_data: Dict[str, Any]) -> None:
        """Broadcast progress updates to subscribed connections."""
        message = {
            "type": "progress_update",
            "data": progress_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("progress", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "progress_update", "recipients": sent_count}
        )

    async def broadcast_quality_update(self, quality_data: List[Dict[str, Any]]) -> None:
        """Broadcast quality metrics to subscribed connections."""
        message = {
            "type": "quality_update",
            "data": quality_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("quality", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "quality_update", "recipients": sent_count}
        )

    async def broadcast_integration_update(self, integration_data: List[Dict[str, Any]]) -> None:
        """Broadcast integration health updates to subscribed connections."""
        message = {
            "type": "integration_update",
            "data": integration_data,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("integration", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "integration_update", "recipients": sent_count}
        )

    async def broadcast_automation_update(self, routine_name: str, status: str, details: Dict[str, Any]) -> None:
        """Broadcast automation routine updates to subscribed connections."""
        message = {
            "type": "automation_update",
            "routine_name": routine_name,
            "status": status,
            "details": details,
            "timestamp": datetime.now(UTC).isoformat()
        }

        sent_count = await self.broadcast_to_subscription("automation", message)
        monitoring_logger.log_monitoring_event(
            "websocket_broadcast",
            {"type": "automation_update", "routine": routine_name, "recipients": sent_count}
        )

    async def handle_client_message(self, connection_id: str, message: Dict[str, Any]) -> None:
        """Handle incoming messages from WebSocket clients."""
        message_type = message.get("type")

        if message_type == "ping":
            # Update last ping time and respond with pong
            if connection_id in self.connection_metadata:
                self.connection_metadata[connection_id]["last_ping"] = datetime.now(UTC).isoformat()

            await self.send_to_connection(connection_id, {
                "type": "pong",
                "timestamp": datetime.now(UTC).isoformat()
            })

        elif message_type == "subscribe":
            # Handle subscription changes
            new_subscriptions = message.get("subscriptions", [])
            await self.update_subscriptions(connection_id, new_subscriptions)

        elif message_type == "request_data":
            # Handle data requests
            data_type = message.get("data_type")
            await self.send_requested_data(connection_id, data_type)

    async def update_subscriptions(self, connection_id: str, new_subscriptions: List[str]) -> None:
        """Update subscriptions for a specific connection."""
        # Remove from all current subscriptions
        for subscription_set in self.subscriptions.values():
            subscription_set.discard(connection_id)

        # Add to new subscriptions
        for sub_type in new_subscriptions:
            if sub_type in self.subscriptions:
                self.subscriptions[sub_type].add(connection_id)

        # Update metadata
        if connection_id in self.connection_metadata:
            self.connection_metadata[connection_id]["subscriptions"] = new_subscriptions

        await self.send_to_connection(connection_id, {
            "type": "subscriptions_updated",
            "subscriptions": new_subscriptions,
            "timestamp": datetime.now(UTC).isoformat()
        })

    async def send_requested_data(self, connection_id: str, data_type: str) -> None:
        """Send requested monitoring data to a specific connection."""
        # This would integrate with monitoring services to fetch current data
        # For now, send a placeholder response
        await self.send_to_connection(connection_id, {
            "type": "data_response",
            "data_type": data_type,
            "message": f"Data for {data_type} would be sent here",
            "timestamp": datetime.now(UTC).isoformat()
        })

    async def get_connection_stats(self) -> Dict[str, Any]:
        """Get statistics about current WebSocket connections."""
        total_connections = len(self.active_connections)
        subscription_counts = {
            sub_type: len(connections)
            for sub_type, connections in self.subscriptions.items()
        }

        return {
            "total_connections": total_connections,
            "subscription_counts": subscription_counts,
            "connection_metadata": self.connection_metadata
        }

    async def cleanup_stale_connections(self, timeout_minutes: int = 30) -> int:
        """Clean up connections that haven't pinged recently."""
        cutoff_time = datetime.now(UTC) - timedelta(minutes=timeout_minutes)
        stale_connections = []

        for connection_id, metadata in self.connection_metadata.items():
            last_ping = datetime.fromisoformat(metadata["last_ping"])
            if last_ping < cutoff_time:
                stale_connections.append(connection_id)

        for connection_id in stale_connections:
            await self.disconnect(connection_id)

        return len(stale_connections)


class MonitoringWebSocketHandler:
    """Handler for monitoring-specific WebSocket endpoints."""

    def __init__(self, session: Session):
        self.session = session
        self.monitoring_service = MonitoringService(session)
        self.alert_system = AlertSystem(session)
        self.manager = MonitoringWebSocketManager()

    async def handle_connection(self, websocket: WebSocket, subscription_types: List[str] = None) -> None:
        """Handle a new WebSocket connection for monitoring."""
        connection_id = await self.manager.connect(websocket, subscription_types)

        try:
            # Send initial data
            await self.send_initial_data(connection_id)

            # Listen for messages
            while True:
                try:
                    data = await websocket.receive_text()
                    message = json.loads(data)
                    await self.manager.handle_client_message(connection_id, message)
                except WebSocketDisconnect:
                    break
                except json.JSONDecodeError:
                    await self.manager.send_to_connection(connection_id, {
                        "type": "error",
                        "message": "Invalid JSON received",
                        "timestamp": datetime.now(UTC).isoformat()
                    })
                except Exception as e:
                    logger.error(f"Error handling WebSocket message: {e}")
                    await self.manager.send_to_connection(connection_id, {
                        "type": "error",
                        "message": "Internal server error",
                        "timestamp": datetime.now(UTC).isoformat()
                    })

        except WebSocketDisconnect:
            pass
        finally:
            await self.manager.disconnect(connection_id)

    async def send_initial_data(self, connection_id: str) -> None:
        """Send initial monitoring data to a new connection."""
        try:
            # Get current dashboard data
            dashboard_data = await self.monitoring_service.run_full_monitoring_cycle()

            await self.manager.send_to_connection(connection_id, {
                "type": "initial_data",
                "dashboard": dashboard_data.model_dump(),
                "timestamp": datetime.now(UTC).isoformat()
            })

        except Exception as e:
            logger.error(f"Error sending initial data: {e}")
            await self.manager.send_to_connection(connection_id, {
                "type": "error",
                "message": "Failed to load initial data",
                "timestamp": datetime.now(UTC).isoformat()
            })

    async def start_real_time_updates(self) -> None:
        """Start background task for real-time updates."""
        asyncio.create_task(self._real_time_update_loop())

    async def _real_time_update_loop(self) -> None:
        """Background loop for sending real-time updates."""
        while True:
            try:
                # Send dashboard updates every 30 seconds
                dashboard_data = await self.monitoring_service.run_full_monitoring_cycle()
                await self.manager.broadcast_dashboard_update(dashboard_data.model_dump())

                # Check for new alerts every 15 seconds
                await asyncio.sleep(15)
                new_alerts = await self.alert_system.run_alert_checks()

                for alert in new_alerts:
                    await self.manager.broadcast_alert_update(alert.model_dump(), "created")

                # Wait before next cycle
                await asyncio.sleep(15)  # Total 30 seconds per cycle

            except Exception as e:
                logger.error(f"Error in real-time update loop: {e}")
                await asyncio.sleep(30)  # Wait before retrying


# Global WebSocket manager instance
websocket_manager = MonitoringWebSocketManager()