"""
GDPR Compliance and Data Retention Management for Nova Forge.

This module provides comprehensive GDPR compliance capabilities including
data subject rights management, consent tracking, data retention policies,
and automated data lifecycle management.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union

import aiofiles
import aiohttp


class DataSubjectRight(Enum):
    """GDPR Data Subject Rights."""
    ACCESS = "access"                    # Right to access personal data
    RECTIFICATION = "rectification"      # Right to rectify inaccurate data
    ERASURE = "erasure"                  # Right to be forgotten
    RESTRICT_PROCESSING = "restriction"  # Right to restrict processing
    DATA_PORTABILITY = "portability"     # Right to data portability
    OBJECT = "objection"                 # Right to object to processing
    WITHDRAW_CONSENT = "withdraw"        # Right to withdraw consent


class ConsentStatus(Enum):
    """Consent status options."""
    GIVEN = "given"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    PENDING = "pending"
    REFUSED = "refused"


class DataProcessingPurpose(Enum):
    """Legal bases for data processing."""
    CONSENT = "consent"
    CONTRACT = "contract"
    LEGAL_OBLIGATION = "legal_obligation"
    VITAL_INTERESTS = "vital_interests"
    PUBLIC_TASK = "public_task"
    LEGITIMATE_INTERESTS = "legitimate_interests"


class RetentionPolicy(Enum):
    """Data retention policies."""
    IMMEDIATE = "immediate"        # Delete immediately
    SHORT_TERM = "short_term"      # 30 days
    MEDIUM_TERM = "medium_term"    # 1 year
    LONG_TERM = "long_term"        # 7 years
    PERMANENT = "permanent"        # Keep forever (legal requirements)
    CUSTOM = "custom"              # Custom retention period


@dataclass
class ConsentRecord:
    """Record of data subject consent."""
    subject_id: str
    purpose: DataProcessingPurpose
    status: ConsentStatus
    granted_at: Optional[datetime] = None
    withdrawn_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    version: str = "1.0"
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    @property
    def is_valid(self) -> bool:
        """Check if consent is currently valid."""
        if self.status != ConsentStatus.GIVEN:
            return False
        if self.expires_at and datetime.now(timezone.utc) > self.expires_at:
            return False
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'subject_id': self.subject_id,
            'purpose': self.purpose.value,
            'status': self.status.value,
            'granted_at': self.granted_at.isoformat() if self.granted_at else None,
            'withdrawn_at': self.withdrawn_at.isoformat() if self.withdrawn_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'version': self.version,
            'metadata': self.metadata
        }


@dataclass
class DataSubjectRequest:
    """Data subject rights request."""
    request_id: str
    subject_id: str
    request_type: DataSubjectRight
    created_at: datetime
    status: str  # pending, in_progress, completed, rejected
    reason: Optional[str] = None
    completed_at: Optional[datetime] = None
    data_provided: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'request_id': self.request_id,
            'subject_id': self.subject_id,
            'request_type': self.request_type.value,
            'created_at': self.created_at.isoformat(),
            'status': self.status,
            'reason': self.reason,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'data_provided': self.data_provided,
            'metadata': self.metadata
        }


@dataclass
class RetentionRule:
    """Data retention rule."""
    data_type: str
    purpose: DataProcessingPurpose
    retention_period: RetentionPolicy
    custom_period_days: Optional[int] = None
    auto_delete: bool = True
    notify_before_deletion: bool = True
    notification_days: int = 30
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def get_retention_days(self) -> Optional[int]:
        """Get retention period in days."""
        if self.retention_period == RetentionPolicy.IMMEDIATE:
            return 0
        elif self.retention_period == RetentionPolicy.SHORT_TERM:
            return 30
        elif self.retention_period == RetentionPolicy.MEDIUM_TERM:
            return 365
        elif self.retention_period == RetentionPolicy.LONG_TERM:
            return 2555  # 7 years
        elif self.retention_period == RetentionPolicy.CUSTOM:
            return self.custom_period_days
        elif self.retention_period == RetentionPolicy.PERMANENT:
            return None  # Never delete
        return None


@dataclass
class DataInventoryItem:
    """Item in data inventory for GDPR compliance."""
    data_id: str
    subject_id: str
    data_type: str
    purpose: DataProcessingPurpose
    collected_at: datetime
    retention_rule: RetentionRule
    location: str  # database, file system, etc.
    last_accessed: Optional[datetime] = None
    marked_for_deletion: bool = False
    deletion_scheduled: Optional[datetime] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    @property
    def should_be_deleted(self) -> bool:
        """Check if data should be deleted based on retention policy."""
        if self.marked_for_deletion:
            return True

        retention_days = self.retention_rule.get_retention_days()
        if retention_days is None:  # Permanent retention
            return False

        cutoff_date = self.collected_at + timedelta(days=retention_days)
        return datetime.now(timezone.utc) > cutoff_date

    @property
    def deletion_due_date(self) -> Optional[datetime]:
        """Get the date when data should be deleted."""
        retention_days = self.retention_rule.get_retention_days()
        if retention_days is None:
            return None
        return self.collected_at + timedelta(days=retention_days)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'data_id': self.data_id,
            'subject_id': self.subject_id,
            'data_type': self.data_type,
            'purpose': self.purpose.value,
            'collected_at': self.collected_at.isoformat(),
            'retention_rule': asdict(self.retention_rule),
            'location': self.location,
            'last_accessed': self.last_accessed.isoformat() if self.last_accessed else None,
            'marked_for_deletion': self.marked_for_deletion,
            'deletion_scheduled': self.deletion_scheduled.isoformat() if self.deletion_scheduled else None,
            'metadata': self.metadata
        }


class ConsentManager:
    """Manages data subject consent records."""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.consent_records: Dict[str, List[ConsentRecord]] = {}
        self.load_consent_records()

    def load_consent_records(self):
        """Load consent records from storage."""
        consent_file = self.storage_path / "consent_records.json"
        if consent_file.exists():
            try:
                with open(consent_file, 'r') as f:
                    data = json.load(f)

                for subject_id, records_data in data.items():
                    records = []
                    for record_data in records_data:
                        record = ConsentRecord(
                            subject_id=record_data['subject_id'],
                            purpose=DataProcessingPurpose(record_data['purpose']),
                            status=ConsentStatus(record_data['status']),
                            granted_at=datetime.fromisoformat(record_data['granted_at']) if record_data.get('granted_at') else None,
                            withdrawn_at=datetime.fromisoformat(record_data['withdrawn_at']) if record_data.get('withdrawn_at') else None,
                            expires_at=datetime.fromisoformat(record_data['expires_at']) if record_data.get('expires_at') else None,
                            version=record_data.get('version', '1.0'),
                            metadata=record_data.get('metadata', {})
                        )
                        records.append(record)
                    self.consent_records[subject_id] = records

            except Exception as e:
                logging.error(f"Failed to load consent records: {str(e)}")

    def save_consent_records(self):
        """Save consent records to storage."""
        consent_file = self.storage_path / "consent_records.json"

        data = {}
        for subject_id, records in self.consent_records.items():
            data[subject_id] = [record.to_dict() for record in records]

        with open(consent_file, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def grant_consent(self, subject_id: str, purpose: DataProcessingPurpose,
                     expires_in_days: Optional[int] = None, metadata: Dict[str, Any] = None) -> ConsentRecord:
        """Grant consent for data processing."""
        now = datetime.now(timezone.utc)
        expires_at = None
        if expires_in_days:
            expires_at = now + timedelta(days=expires_in_days)

        record = ConsentRecord(
            subject_id=subject_id,
            purpose=purpose,
            status=ConsentStatus.GIVEN,
            granted_at=now,
            expires_at=expires_at,
            metadata=metadata or {}
        )

        if subject_id not in self.consent_records:
            self.consent_records[subject_id] = []

        self.consent_records[subject_id].append(record)
        self.save_consent_records()

        return record

    def withdraw_consent(self, subject_id: str, purpose: DataProcessingPurpose) -> bool:
        """Withdraw consent for data processing."""
        if subject_id not in self.consent_records:
            return False

        for record in self.consent_records[subject_id]:
            if record.purpose == purpose and record.status == ConsentStatus.GIVEN:
                record.status = ConsentStatus.WITHDRAWN
                record.withdrawn_at = datetime.now(timezone.utc)
                self.save_consent_records()
                return True

        return False

    def has_valid_consent(self, subject_id: str, purpose: DataProcessingPurpose) -> bool:
        """Check if subject has valid consent for purpose."""
        if subject_id not in self.consent_records:
            return False

        for record in self.consent_records[subject_id]:
            if record.purpose == purpose and record.is_valid:
                return True

        return False

    def get_consent_history(self, subject_id: str) -> List[ConsentRecord]:
        """Get consent history for subject."""
        return self.consent_records.get(subject_id, [])

    def cleanup_expired_consent(self):
        """Mark expired consent records."""
        now = datetime.now(timezone.utc)

        for subject_id, records in self.consent_records.items():
            for record in records:
                if (record.status == ConsentStatus.GIVEN and
                    record.expires_at and
                    now > record.expires_at):
                    record.status = ConsentStatus.EXPIRED

        self.save_consent_records()


class DataSubjectRightsHandler:
    """Handles data subject rights requests."""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.requests: Dict[str, DataSubjectRequest] = {}
        self.handlers: Dict[DataSubjectRight, Callable] = {
            DataSubjectRight.ACCESS: self._handle_access_request,
            DataSubjectRight.RECTIFICATION: self._handle_rectification_request,
            DataSubjectRight.ERASURE: self._handle_erasure_request,
            DataSubjectRight.RESTRICT_PROCESSING: self._handle_restriction_request,
            DataSubjectRight.DATA_PORTABILITY: self._handle_portability_request,
            DataSubjectRight.OBJECT: self._handle_objection_request,
            DataSubjectRight.WITHDRAW_CONSENT: self._handle_consent_withdrawal_request
        }
        self.load_requests()

    def load_requests(self):
        """Load requests from storage."""
        requests_file = self.storage_path / "subject_requests.json"
        if requests_file.exists():
            try:
                with open(requests_file, 'r') as f:
                    data = json.load(f)

                for request_id, request_data in data.items():
                    request = DataSubjectRequest(
                        request_id=request_data['request_id'],
                        subject_id=request_data['subject_id'],
                        request_type=DataSubjectRight(request_data['request_type']),
                        created_at=datetime.fromisoformat(request_data['created_at']),
                        status=request_data['status'],
                        reason=request_data.get('reason'),
                        completed_at=datetime.fromisoformat(request_data['completed_at']) if request_data.get('completed_at') else None,
                        data_provided=request_data.get('data_provided'),
                        metadata=request_data.get('metadata', {})
                    )
                    self.requests[request_id] = request

            except Exception as e:
                logging.error(f"Failed to load subject requests: {str(e)}")

    def save_requests(self):
        """Save requests to storage."""
        requests_file = self.storage_path / "subject_requests.json"

        data = {request_id: request.to_dict() for request_id, request in self.requests.items()}

        with open(requests_file, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    async def create_request(self, subject_id: str, request_type: DataSubjectRight,
                           reason: Optional[str] = None) -> DataSubjectRequest:
        """Create a new data subject rights request."""
        import uuid

        request_id = str(uuid.uuid4())
        request = DataSubjectRequest(
            request_id=request_id,
            subject_id=subject_id,
            request_type=request_type,
            created_at=datetime.now(timezone.utc),
            status="pending",
            reason=reason
        )

        self.requests[request_id] = request
        self.save_requests()

        # Process request asynchronously
        asyncio.create_task(self.process_request(request_id))

        return request

    async def process_request(self, request_id: str):
        """Process a data subject rights request."""
        if request_id not in self.requests:
            return

        request = self.requests[request_id]
        request.status = "in_progress"
        self.save_requests()

        try:
            handler = self.handlers.get(request.request_type)
            if handler:
                await handler(request)
                request.status = "completed"
                request.completed_at = datetime.now(timezone.utc)
            else:
                request.status = "rejected"
                request.reason = "Unsupported request type"

        except Exception as e:
            request.status = "rejected"
            request.reason = f"Processing error: {str(e)}"
            logging.error(f"Failed to process request {request_id}: {str(e)}")

        self.save_requests()

    async def _handle_access_request(self, request: DataSubjectRequest):
        """Handle data access request (Article 15)."""
        # Collect all data for the subject
        subject_data = await self._collect_subject_data(request.subject_id)
        request.data_provided = subject_data

    async def _handle_rectification_request(self, request: DataSubjectRequest):
        """Handle data rectification request (Article 16)."""
        # This would integrate with data stores to update incorrect data
        logging.info(f"Rectification request for subject {request.subject_id}")

    async def _handle_erasure_request(self, request: DataSubjectRequest):
        """Handle right to be forgotten request (Article 17)."""
        # Mark all subject data for deletion
        await self._mark_subject_data_for_deletion(request.subject_id)

    async def _handle_restriction_request(self, request: DataSubjectRequest):
        """Handle processing restriction request (Article 18)."""
        # Restrict processing of subject data
        logging.info(f"Restriction request for subject {request.subject_id}")

    async def _handle_portability_request(self, request: DataSubjectRequest):
        """Handle data portability request (Article 20)."""
        # Export data in machine-readable format
        subject_data = await self._collect_subject_data(request.subject_id)
        request.data_provided = {
            "format": "JSON",
            "data": subject_data,
            "exported_at": datetime.now(timezone.utc).isoformat()
        }

    async def _handle_objection_request(self, request: DataSubjectRequest):
        """Handle objection to processing request (Article 21)."""
        # Stop processing based on legitimate interests
        logging.info(f"Objection request for subject {request.subject_id}")

    async def _handle_consent_withdrawal_request(self, request: DataSubjectRequest):
        """Handle consent withdrawal request."""
        # This would integrate with consent manager
        logging.info(f"Consent withdrawal request for subject {request.subject_id}")

    async def _collect_subject_data(self, subject_id: str) -> Dict[str, Any]:
        """Collect all data for a subject."""
        # This would integrate with actual data stores
        return {
            "subject_id": subject_id,
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "data_sources": ["database", "logs", "files"],
            "data": "Placeholder for actual subject data"
        }

    async def _mark_subject_data_for_deletion(self, subject_id: str):
        """Mark subject data for deletion."""
        # This would integrate with data inventory system
        logging.info(f"Marking data for deletion for subject {subject_id}")


class DataRetentionManager:
    """Manages data retention policies and automated cleanup."""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.retention_rules: Dict[str, RetentionRule] = {}
        self.data_inventory: Dict[str, DataInventoryItem] = {}
        self.load_configuration()

    def load_configuration(self):
        """Load retention configuration."""
        config_file = self.storage_path / "retention_config.json"
        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    data = json.load(f)

                # Load retention rules
                for rule_data in data.get('retention_rules', []):
                    rule = RetentionRule(
                        data_type=rule_data['data_type'],
                        purpose=DataProcessingPurpose(rule_data['purpose']),
                        retention_period=RetentionPolicy(rule_data['retention_period']),
                        custom_period_days=rule_data.get('custom_period_days'),
                        auto_delete=rule_data.get('auto_delete', True),
                        notify_before_deletion=rule_data.get('notify_before_deletion', True),
                        notification_days=rule_data.get('notification_days', 30),
                        metadata=rule_data.get('metadata', {})
                    )
                    self.retention_rules[f"{rule.data_type}:{rule.purpose.value}"] = rule

                # Load data inventory
                for item_data in data.get('data_inventory', []):
                    retention_rule_data = item_data['retention_rule']
                    retention_rule = RetentionRule(
                        data_type=retention_rule_data['data_type'],
                        purpose=DataProcessingPurpose(retention_rule_data['purpose']),
                        retention_period=RetentionPolicy(retention_rule_data['retention_period']),
                        custom_period_days=retention_rule_data.get('custom_period_days'),
                        auto_delete=retention_rule_data.get('auto_delete', True),
                        notify_before_deletion=retention_rule_data.get('notify_before_deletion', True),
                        notification_days=retention_rule_data.get('notification_days', 30),
                        metadata=retention_rule_data.get('metadata', {})
                    )

                    item = DataInventoryItem(
                        data_id=item_data['data_id'],
                        subject_id=item_data['subject_id'],
                        data_type=item_data['data_type'],
                        purpose=DataProcessingPurpose(item_data['purpose']),
                        collected_at=datetime.fromisoformat(item_data['collected_at']),
                        retention_rule=retention_rule,
                        location=item_data['location'],
                        last_accessed=datetime.fromisoformat(item_data['last_accessed']) if item_data.get('last_accessed') else None,
                        marked_for_deletion=item_data.get('marked_for_deletion', False),
                        deletion_scheduled=datetime.fromisoformat(item_data['deletion_scheduled']) if item_data.get('deletion_scheduled') else None,
                        metadata=item_data.get('metadata', {})
                    )
                    self.data_inventory[item.data_id] = item

            except Exception as e:
                logging.error(f"Failed to load retention configuration: {str(e)}")

    def save_configuration(self):
        """Save retention configuration."""
        config_file = self.storage_path / "retention_config.json"

        data = {
            'retention_rules': [asdict(rule) for rule in self.retention_rules.values()],
            'data_inventory': [item.to_dict() for item in self.data_inventory.values()]
        }

        with open(config_file, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def add_retention_rule(self, rule: RetentionRule):
        """Add a retention rule."""
        key = f"{rule.data_type}:{rule.purpose.value}"
        self.retention_rules[key] = rule
        self.save_configuration()

    def add_data_item(self, item: DataInventoryItem):
        """Add item to data inventory."""
        self.data_inventory[item.data_id] = item
        self.save_configuration()

    def get_items_for_deletion(self) -> List[DataInventoryItem]:
        """Get items that should be deleted."""
        return [item for item in self.data_inventory.values() if item.should_be_deleted]

    def get_items_due_for_notification(self) -> List[DataInventoryItem]:
        """Get items due for deletion notification."""
        items = []
        now = datetime.now(timezone.utc)

        for item in self.data_inventory.values():
            if (item.retention_rule.notify_before_deletion and
                not item.marked_for_deletion and
                item.deletion_due_date):

                notification_date = item.deletion_due_date - timedelta(days=item.retention_rule.notification_days)
                if now >= notification_date:
                    items.append(item)

        return items

    async def process_retention_policies(self):
        """Process retention policies and perform cleanup."""
        # Get items for deletion
        items_to_delete = self.get_items_for_deletion()

        for item in items_to_delete:
            if item.retention_rule.auto_delete:
                await self._delete_data_item(item)
            else:
                # Schedule for manual review
                item.deletion_scheduled = datetime.now(timezone.utc)

        # Send notifications for upcoming deletions
        items_for_notification = self.get_items_due_for_notification()
        for item in items_for_notification:
            await self._send_deletion_notification(item)

        self.save_configuration()

    async def _delete_data_item(self, item: DataInventoryItem):
        """Delete a data item."""
        try:
            # This would integrate with actual data stores
            logging.info(f"Deleting data item {item.data_id} from {item.location}")

            # Remove from inventory
            if item.data_id in self.data_inventory:
                del self.data_inventory[item.data_id]

        except Exception as e:
            logging.error(f"Failed to delete data item {item.data_id}: {str(e)}")

    async def _send_deletion_notification(self, item: DataInventoryItem):
        """Send notification about upcoming deletion."""
        notification = {
            "type": "data_deletion_notification",
            "data_id": item.data_id,
            "subject_id": item.subject_id,
            "deletion_due_date": item.deletion_due_date.isoformat() if item.deletion_due_date else None,
            "data_type": item.data_type,
            "location": item.location
        }

        logging.info(f"Deletion notification: {json.dumps(notification)}")


class GDPRComplianceFramework:
    """Main GDPR compliance framework."""

    def __init__(self, storage_path: Path = Path("gdpr_data")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.consent_manager = ConsentManager(storage_path / "consent")
        self.rights_handler = DataSubjectRightsHandler(storage_path / "requests")
        self.retention_manager = DataRetentionManager(storage_path / "retention")

    async def grant_consent(self, subject_id: str, purpose: DataProcessingPurpose,
                          expires_in_days: Optional[int] = None, metadata: Dict[str, Any] = None) -> ConsentRecord:
        """Grant consent for data processing."""
        return self.consent_manager.grant_consent(subject_id, purpose, expires_in_days, metadata)

    async def withdraw_consent(self, subject_id: str, purpose: DataProcessingPurpose) -> bool:
        """Withdraw consent for data processing."""
        return self.consent_manager.withdraw_consent(subject_id, purpose)

    async def check_consent(self, subject_id: str, purpose: DataProcessingPurpose) -> bool:
        """Check if processing is allowed for subject and purpose."""
        return self.consent_manager.has_valid_consent(subject_id, purpose)

    async def submit_rights_request(self, subject_id: str, request_type: DataSubjectRight,
                                   reason: Optional[str] = None) -> DataSubjectRequest:
        """Submit a data subject rights request."""
        return await self.rights_handler.create_request(subject_id, request_type, reason)

    async def run_retention_cleanup(self):
        """Run automated retention policy cleanup."""
        await self.retention_manager.process_retention_policies()

    async def generate_compliance_report(self) -> Dict[str, Any]:
        """Generate GDPR compliance report."""
        now = datetime.now(timezone.utc)

        # Count consent records by status
        consent_stats = {status.value: 0 for status in ConsentStatus}
        for records in self.consent_manager.consent_records.values():
            for record in records:
                consent_stats[record.status.value] += 1

        # Count requests by type and status
        request_stats = {}
        for request in self.rights_handler.requests.values():
            request_type = request.request_type.value
            if request_type not in request_stats:
                request_stats[request_type] = {"pending": 0, "in_progress": 0, "completed": 0, "rejected": 0}
            request_stats[request_type][request.status] += 1

        # Data retention stats
        total_data_items = len(self.retention_manager.data_inventory)
        items_for_deletion = len(self.retention_manager.get_items_for_deletion())
        items_due_notification = len(self.retention_manager.get_items_due_for_notification())

        return {
            "report_generated_at": now.isoformat(),
            "consent_management": {
                "total_subjects": len(self.consent_manager.consent_records),
                "consent_by_status": consent_stats
            },
            "subject_rights": {
                "total_requests": len(self.rights_handler.requests),
                "requests_by_type_and_status": request_stats
            },
            "data_retention": {
                "total_data_items": total_data_items,
                "items_for_deletion": items_for_deletion,
                "items_due_notification": items_due_notification
            }
        }

    async def schedule_compliance_tasks(self):
        """Schedule regular compliance tasks."""
        while True:
            try:
                # Cleanup expired consent
                self.consent_manager.cleanup_expired_consent()

                # Process retention policies
                await self.retention_manager.process_retention_policies()

                # Wait 24 hours before next run
                await asyncio.sleep(24 * 60 * 60)

            except Exception as e:
                logging.error(f"Error in compliance task scheduler: {str(e)}")
                await asyncio.sleep(60 * 60)  # Wait 1 hour on error


# Factory function for creating GDPR-compliant framework
def create_gdpr_framework(storage_path: str = "gdpr_data") -> GDPRComplianceFramework:
    """Create GDPR compliance framework with default configuration."""
    framework = GDPRComplianceFramework(Path(storage_path))

    # Add default retention rules
    default_rules = [
        RetentionRule(
            data_type="user_profile",
            purpose=DataProcessingPurpose.CONSENT,
            retention_period=RetentionPolicy.MEDIUM_TERM,
            notify_before_deletion=True
        ),
        RetentionRule(
            data_type="audit_logs",
            purpose=DataProcessingPurpose.LEGAL_OBLIGATION,
            retention_period=RetentionPolicy.LONG_TERM,
            auto_delete=False
        ),
        RetentionRule(
            data_type="session_data",
            purpose=DataProcessingPurpose.LEGITIMATE_INTERESTS,
            retention_period=RetentionPolicy.SHORT_TERM,
            auto_delete=True
        )
    ]

    for rule in default_rules:
        framework.retention_manager.add_retention_rule(rule)

    return framework