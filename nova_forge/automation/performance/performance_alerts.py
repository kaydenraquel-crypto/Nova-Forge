"""
Performance Alerts System for Nova Forge Regression Detection

This module handles alerting and notification for performance regressions,
integrating with various notification channels and escalation policies.
"""

import logging
import asyncio
import json
import smtplib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart

from .regression_detector import RegressionFinding, RegressionReport, RegressionSeverity


class AlertChannel(Enum):
    """Available alert channels."""
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"
    SMS = "sms"
    PAGERDUTY = "pagerduty"


class AlertStatus(Enum):
    """Status of an alert."""
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


@dataclass
class AlertRule:
    """Configuration for an alert rule."""
    id: str
    name: str
    description: str
    enabled: bool
    severity_threshold: RegressionSeverity
    channels: List[AlertChannel]
    recipients: List[str]
    conditions: Dict[str, Any]
    escalation_delay_minutes: int = 30
    max_escalations: int = 3
    cooldown_minutes: int = 60
    template: Optional[str] = None


@dataclass
class Alert:
    """Represents a performance alert."""
    id: str
    rule_id: str
    severity: RegressionSeverity
    title: str
    message: str
    regression_finding: RegressionFinding
    status: AlertStatus
    created_at: str
    sent_at: Optional[str] = None
    acknowledged_at: Optional[str] = None
    acknowledged_by: Optional[str] = None
    resolved_at: Optional[str] = None
    escalation_level: int = 0
    retry_count: int = 0
    metadata: Dict[str, Any] = None


@dataclass
class AlertDelivery:
    """Represents an alert delivery attempt."""
    alert_id: str
    channel: AlertChannel
    recipient: str
    status: str
    delivered_at: str
    error_message: Optional[str] = None
    retry_count: int = 0


class PerformanceAlertsManager:
    """
    Manages performance alerts and notifications.

    Handles alert rule evaluation, notification delivery across multiple
    channels, escalation policies, and alert lifecycle management.
    """

    def __init__(self, db_path: str, config: Optional[Dict[str, Any]] = None):
        """Initialize the alerts manager."""
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path
        self.config = config or self._get_default_config()

        self.alert_handlers = self._setup_alert_handlers()
        self._init_database()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for alerts."""
        return {
            # Alert processing
            "alert_batch_size": 10,
            "max_retry_attempts": 3,
            "retry_delay_seconds": 300,  # 5 minutes

            # Escalation settings
            "default_escalation_delay_minutes": 30,
            "max_escalation_levels": 3,
            "escalation_multiplier": 2,

            # Rate limiting
            "alert_rate_limit_per_hour": 100,
            "duplicate_alert_suppression_minutes": 60,

            # Channel configurations
            "email": {
                "smtp_server": "localhost",
                "smtp_port": 587,
                "sender_email": "alerts@novaforge.com",
                "sender_name": "Nova Forge Alerts",
                "use_tls": True
            },
            "slack": {
                "webhook_url": None,
                "channel": "#alerts",
                "username": "Nova Forge Bot"
            },
            "webhook": {
                "default_url": None,
                "timeout_seconds": 30,
                "retry_on_failure": True
            },

            # Alert templates
            "templates": {
                "email_subject": "Performance Regression Alert: {metric_name}",
                "email_body": """
Performance regression detected in {metric_name}.

Severity: {severity}
Current Value: {current_value} {unit}
Baseline Value: {baseline_value} {unit}
Degradation: {degradation_percent:.1%}

Description: {description}

Recommendations:
{recommendations}

Timestamp: {timestamp}
Build ID: {build_id}
Commit: {commit_hash}
""",
                "slack_message": """
🚨 *Performance Regression Alert*

*Metric:* {metric_name}
*Severity:* {severity}
*Degradation:* {degradation_percent:.1%}
*Current:* {current_value} {unit}
*Baseline:* {baseline_value} {unit}

{description}
"""
            }
        }

    def _setup_alert_handlers(self) -> Dict[AlertChannel, Callable]:
        """Setup handlers for different alert channels."""
        return {
            AlertChannel.EMAIL: self._send_email_alert,
            AlertChannel.SLACK: self._send_slack_alert,
            AlertChannel.WEBHOOK: self._send_webhook_alert,
            AlertChannel.SMS: self._send_sms_alert,
            AlertChannel.PAGERDUTY: self._send_pagerduty_alert
        }

    def _init_database(self) -> None:
        """Initialize database tables for alerts."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Alert rules table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alert_rules (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    enabled BOOLEAN DEFAULT TRUE,
                    severity_threshold TEXT NOT NULL,
                    channels TEXT NOT NULL,
                    recipients TEXT NOT NULL,
                    conditions TEXT,
                    escalation_delay_minutes INTEGER DEFAULT 30,
                    max_escalations INTEGER DEFAULT 3,
                    cooldown_minutes INTEGER DEFAULT 60,
                    template TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Alerts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    rule_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    regression_data TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    sent_at TEXT,
                    acknowledged_at TEXT,
                    acknowledged_by TEXT,
                    resolved_at TEXT,
                    escalation_level INTEGER DEFAULT 0,
                    retry_count INTEGER DEFAULT 0,
                    metadata TEXT,
                    FOREIGN KEY (rule_id) REFERENCES alert_rules (id)
                )
            """)

            # Alert deliveries table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alert_deliveries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    status TEXT NOT NULL,
                    delivered_at TEXT NOT NULL,
                    error_message TEXT,
                    retry_count INTEGER DEFAULT 0,
                    FOREIGN KEY (alert_id) REFERENCES alerts (id)
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_created_at ON alerts(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_deliveries_alert_id ON alert_deliveries(alert_id)")

            conn.commit()
            conn.close()

            self.logger.info("Alert database initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize alert database: {e}")
            raise

    async def process_regression_report(self, report: RegressionReport) -> List[Alert]:
        """Process a regression report and generate alerts based on rules."""
        self.logger.info(f"Processing regression report {report.id} for alerts")

        alerts_created = []

        try:
            # Get applicable alert rules
            alert_rules = await self._get_alert_rules()

            for regression in report.regressions_found:
                for rule in alert_rules:
                    if await self._should_create_alert(rule, regression, report):
                        alert = await self._create_alert(rule, regression, report)
                        if alert:
                            alerts_created.append(alert)

            self.logger.info(f"Created {len(alerts_created)} alerts for report {report.id}")

            # Process alerts (send notifications)
            await self._process_pending_alerts(alerts_created)

            return alerts_created

        except Exception as e:
            self.logger.error(f"Error processing regression report for alerts: {e}")
            return []

    async def _should_create_alert(
        self,
        rule: AlertRule,
        regression: RegressionFinding,
        report: RegressionReport
    ) -> bool:
        """Determine if an alert should be created based on rule conditions."""
        try:
            # Check if rule is enabled
            if not rule.enabled:
                return False

            # Check severity threshold
            severity_levels = {
                RegressionSeverity.INFO: 0,
                RegressionSeverity.LOW: 1,
                RegressionSeverity.MEDIUM: 2,
                RegressionSeverity.HIGH: 3,
                RegressionSeverity.CRITICAL: 4
            }

            if severity_levels[regression.severity] < severity_levels[rule.severity_threshold]:
                return False

            # Check additional conditions
            conditions = rule.conditions or {}

            # Metric name filter
            if "metric_patterns" in conditions:
                patterns = conditions["metric_patterns"]
                if not any(pattern in regression.metric_name for pattern in patterns):
                    return False

            # Degradation threshold
            if "min_degradation_percent" in conditions:
                min_degradation = conditions["min_degradation_percent"]
                if abs(regression.degradation_percent) < min_degradation:
                    return False

            # Check for duplicate alerts (cooldown period)
            if await self._is_in_cooldown(rule, regression):
                return False

            return True

        except Exception as e:
            self.logger.error(f"Error checking alert conditions: {e}")
            return False

    async def _create_alert(
        self,
        rule: AlertRule,
        regression: RegressionFinding,
        report: RegressionReport
    ) -> Optional[Alert]:
        """Create a new alert."""
        try:
            alert_id = f"alert_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{regression.id}"

            # Generate alert content
            title = f"Performance Regression: {regression.metric_name}"
            message = self._format_alert_message(regression, report, rule.template)

            alert = Alert(
                id=alert_id,
                rule_id=rule.id,
                severity=regression.severity,
                title=title,
                message=message,
                regression_finding=regression,
                status=AlertStatus.PENDING,
                created_at=datetime.utcnow().isoformat(),
                metadata={
                    "report_id": report.id,
                    "build_id": report.build_id,
                    "commit_hash": report.commit_hash,
                    "branch": report.branch
                }
            )

            # Store alert in database
            await self._store_alert(alert)

            self.logger.info(f"Created alert {alert_id} for regression {regression.id}")
            return alert

        except Exception as e:
            self.logger.error(f"Error creating alert: {e}")
            return None

    async def _process_pending_alerts(self, alerts: List[Alert]) -> None:
        """Process pending alerts and send notifications."""
        for alert in alerts:
            if alert.status == AlertStatus.PENDING:
                await self._send_alert_notifications(alert)

    async def _send_alert_notifications(self, alert: Alert) -> None:
        """Send alert notifications across all configured channels."""
        try:
            # Get alert rule
            rule = await self._get_alert_rule(alert.rule_id)
            if not rule:
                self.logger.error(f"Alert rule {alert.rule_id} not found")
                return

            success_count = 0
            total_attempts = 0

            # Send to each channel
            for channel in rule.channels:
                for recipient in rule.recipients:
                    total_attempts += 1

                    try:
                        handler = self.alert_handlers.get(channel)
                        if handler:
                            success = await handler(alert, recipient, rule)
                            if success:
                                success_count += 1

                            # Record delivery attempt
                            await self._record_delivery_attempt(
                                alert.id, channel, recipient, "sent" if success else "failed"
                            )

                    except Exception as e:
                        self.logger.error(f"Error sending alert via {channel}: {e}")
                        await self._record_delivery_attempt(
                            alert.id, channel, recipient, "failed", str(e)
                        )

            # Update alert status
            if success_count > 0:
                alert.status = AlertStatus.SENT
                alert.sent_at = datetime.utcnow().isoformat()
            else:
                alert.status = AlertStatus.FAILED
                alert.retry_count += 1

            await self._update_alert_status(alert)

            self.logger.info(
                f"Alert {alert.id} processed: {success_count}/{total_attempts} successful deliveries"
            )

        except Exception as e:
            self.logger.error(f"Error processing alert notifications: {e}")

    async def _send_email_alert(self, alert: Alert, recipient: str, rule: AlertRule) -> bool:
        """Send alert via email."""
        try:
            config = self.config["email"]

            # Create message
            msg = MimeMultipart()
            msg['From'] = f"{config['sender_name']} <{config['sender_email']}>"
            msg['To'] = recipient
            msg['Subject'] = self._format_template(
                self.config["templates"]["email_subject"],
                alert.regression_finding,
                alert.metadata
            )

            # Email body
            body = self._format_template(
                rule.template or self.config["templates"]["email_body"],
                alert.regression_finding,
                alert.metadata
            )

            msg.attach(MimeText(body, 'plain'))

            # Send email
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            if config.get('use_tls'):
                server.starttls()

            # Add authentication if configured
            if config.get('username') and config.get('password'):
                server.login(config['username'], config['password'])

            server.send_message(msg)
            server.quit()

            return True

        except Exception as e:
            self.logger.error(f"Error sending email alert: {e}")
            return False

    async def _send_slack_alert(self, alert: Alert, recipient: str, rule: AlertRule) -> bool:
        """Send alert via Slack webhook."""
        try:
            import aiohttp

            config = self.config["slack"]
            webhook_url = config.get("webhook_url") or recipient

            if not webhook_url:
                self.logger.error("No Slack webhook URL configured")
                return False

            # Format message
            message = self._format_template(
                self.config["templates"]["slack_message"],
                alert.regression_finding,
                alert.metadata
            )

            payload = {
                "channel": config.get("channel", "#alerts"),
                "username": config.get("username", "Nova Forge Bot"),
                "text": message,
                "icon_emoji": ":warning:"
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    return response.status == 200

        except Exception as e:
            self.logger.error(f"Error sending Slack alert: {e}")
            return False

    async def _send_webhook_alert(self, alert: Alert, recipient: str, rule: AlertRule) -> bool:
        """Send alert via webhook."""
        try:
            import aiohttp

            config = self.config["webhook"]
            webhook_url = recipient

            payload = {
                "alert_id": alert.id,
                "rule_id": alert.rule_id,
                "severity": alert.severity.value,
                "title": alert.title,
                "message": alert.message,
                "regression": asdict(alert.regression_finding),
                "metadata": alert.metadata,
                "created_at": alert.created_at
            }

            timeout = aiohttp.ClientTimeout(total=config.get("timeout_seconds", 30))

            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(webhook_url, json=payload) as response:
                    return response.status < 400

        except Exception as e:
            self.logger.error(f"Error sending webhook alert: {e}")
            return False

    async def _send_sms_alert(self, alert: Alert, recipient: str, rule: AlertRule) -> bool:
        """Send alert via SMS (placeholder implementation)."""
        # This would integrate with SMS services like Twilio, AWS SNS, etc.
        self.logger.info(f"SMS alert would be sent to {recipient}: {alert.title}")
        return True

    async def _send_pagerduty_alert(self, alert: Alert, recipient: str, rule: AlertRule) -> bool:
        """Send alert via PagerDuty (placeholder implementation)."""
        # This would integrate with PagerDuty API
        self.logger.info(f"PagerDuty alert would be sent: {alert.title}")
        return True

    def _format_alert_message(
        self,
        regression: RegressionFinding,
        report: RegressionReport,
        template: Optional[str]
    ) -> str:
        """Format alert message using template."""
        template_str = template or self.config["templates"]["email_body"]
        return self._format_template(template_str, regression, report.__dict__)

    def _format_template(
        self,
        template: str,
        regression: RegressionFinding,
        metadata: Dict[str, Any]
    ) -> str:
        """Format template with regression data."""
        try:
            # Prepare template variables
            variables = {
                "metric_name": regression.metric_name,
                "severity": regression.severity.value.upper(),
                "current_value": regression.current_value,
                "baseline_value": regression.baseline_value,
                "degradation_percent": regression.degradation_percent,
                "description": regression.description,
                "timestamp": regression.timestamp,
                "unit": "units",  # Could be enhanced with actual units
                "recommendations": "\n".join(f"- {rec}" for rec in regression.recommendations),
                **metadata
            }

            return template.format(**variables)

        except Exception as e:
            self.logger.error(f"Error formatting template: {e}")
            return f"Performance regression detected in {regression.metric_name}"

    async def _get_alert_rules(self) -> List[AlertRule]:
        """Get all active alert rules."""
        # This would typically load from database
        # For now, return default rules
        return [
            AlertRule(
                id="default_critical",
                name="Critical Performance Regressions",
                description="Alert on all critical performance regressions",
                enabled=True,
                severity_threshold=RegressionSeverity.CRITICAL,
                channels=[AlertChannel.EMAIL, AlertChannel.SLACK],
                recipients=["alerts@novaforge.com", "#performance"],
                conditions={}
            ),
            AlertRule(
                id="default_high",
                name="High Performance Regressions",
                description="Alert on high severity performance regressions",
                enabled=True,
                severity_threshold=RegressionSeverity.HIGH,
                channels=[AlertChannel.EMAIL],
                recipients=["performance-team@novaforge.com"],
                conditions={"min_degradation_percent": 0.15}
            )
        ]

    async def _get_alert_rule(self, rule_id: str) -> Optional[AlertRule]:
        """Get specific alert rule by ID."""
        rules = await self._get_alert_rules()
        return next((rule for rule in rules if rule.id == rule_id), None)

    async def _is_in_cooldown(self, rule: AlertRule, regression: RegressionFinding) -> bool:
        """Check if alert is in cooldown period."""
        # Implementation would check database for recent alerts
        # for the same metric within cooldown period
        return False

    async def _store_alert(self, alert: Alert) -> None:
        """Store alert in database."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO alerts
                (id, rule_id, severity, title, message, regression_data, status,
                 created_at, escalation_level, retry_count, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                alert.id,
                alert.rule_id,
                alert.severity.value,
                alert.title,
                alert.message,
                json.dumps(asdict(alert.regression_finding), default=str),
                alert.status.value,
                alert.created_at,
                alert.escalation_level,
                alert.retry_count,
                json.dumps(alert.metadata) if alert.metadata else None
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing alert: {e}")

    async def _update_alert_status(self, alert: Alert) -> None:
        """Update alert status in database."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE alerts SET
                    status = ?,
                    sent_at = ?,
                    acknowledged_at = ?,
                    acknowledged_by = ?,
                    resolved_at = ?,
                    escalation_level = ?,
                    retry_count = ?
                WHERE id = ?
            """, (
                alert.status.value,
                alert.sent_at,
                alert.acknowledged_at,
                alert.acknowledged_by,
                alert.resolved_at,
                alert.escalation_level,
                alert.retry_count,
                alert.id
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error updating alert status: {e}")

    async def _record_delivery_attempt(
        self,
        alert_id: str,
        channel: AlertChannel,
        recipient: str,
        status: str,
        error_message: Optional[str] = None
    ) -> None:
        """Record alert delivery attempt."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO alert_deliveries
                (alert_id, channel, recipient, status, delivered_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                alert_id,
                channel.value,
                recipient,
                status,
                datetime.utcnow().isoformat(),
                error_message
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error recording delivery attempt: {e}")

    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge an alert."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE alerts SET
                    status = 'acknowledged',
                    acknowledged_at = ?,
                    acknowledged_by = ?
                WHERE id = ? AND status != 'resolved'
            """, (
                datetime.utcnow().isoformat(),
                acknowledged_by,
                alert_id
            ))

            success = cursor.rowcount > 0
            conn.commit()
            conn.close()

            if success:
                self.logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")

            return success

        except Exception as e:
            self.logger.error(f"Error acknowledging alert: {e}")
            return False

    async def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE alerts SET
                    status = 'resolved',
                    resolved_at = ?
                WHERE id = ? AND status != 'resolved'
            """, (
                datetime.utcnow().isoformat(),
                alert_id
            ))

            success = cursor.rowcount > 0
            conn.commit()
            conn.close()

            if success:
                self.logger.info(f"Alert {alert_id} resolved")

            return success

        except Exception as e:
            self.logger.error(f"Error resolving alert: {e}")
            return False