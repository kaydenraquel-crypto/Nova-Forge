"""
Advanced Data Masking and Anonymization with Access Controls for Nova Forge.

This module provides comprehensive data privacy capabilities including
data masking, anonymization, access controls, and audit logging for
GDPR compliance and data protection.
"""

import hashlib
import json
import logging
import re
import secrets
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union, Pattern

import aiofiles
import cryptography.fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import faker
import numpy as np


class MaskingStrategy(Enum):
    """Data masking strategies."""
    REDACTION = "redaction"          # Replace with [REDACTED]
    SUBSTITUTION = "substitution"    # Replace with fake data
    SHUFFLING = "shuffling"          # Shuffle within dataset
    ENCRYPTION = "encryption"        # Encrypt with reversible key
    HASHING = "hashing"             # One-way hash
    PARTIAL_MASKING = "partial"     # Mask part of the value
    FORMAT_PRESERVING = "format"    # Maintain format but change values
    NULLIFICATION = "nullify"       # Replace with NULL
    TOKENIZATION = "tokenization"   # Replace with tokens


class DataClassification(Enum):
    """Data sensitivity classifications."""
    PUBLIC = "public"               # No restrictions
    INTERNAL = "internal"           # Internal use only
    CONFIDENTIAL = "confidential"   # Restricted access
    RESTRICTED = "restricted"       # Highly restricted
    PII = "pii"                    # Personally Identifiable Information
    PHI = "phi"                    # Protected Health Information
    PCI = "pci"                    # Payment Card Industry data
    FINANCIAL = "financial"        # Financial data


class AccessLevel(Enum):
    """Access levels for data."""
    NONE = 0        # No access
    MASKED = 1      # Access to masked data only
    PARTIAL = 2     # Access to partially masked data
    FULL = 3        # Full access to original data


@dataclass
class MaskingRule:
    """Rule for data masking."""
    field_name: str
    classification: DataClassification
    strategy: MaskingStrategy
    access_levels: Dict[str, AccessLevel]  # role -> access level
    pattern: Optional[str] = None
    preserve_format: bool = False
    preserve_length: bool = True
    salt: Optional[str] = None
    encryption_key: Optional[str] = None
    custom_function: Optional[Callable] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class MaskingContext:
    """Context for masking operation."""
    user_role: str
    user_id: str
    operation: str  # read, write, export, etc.
    timestamp: datetime
    audit_required: bool = True
    reason: Optional[str] = None


@dataclass
class AuditEntry:
    """Audit log entry for data access."""
    timestamp: datetime
    user_id: str
    user_role: str
    operation: str
    field_name: str
    data_classification: DataClassification
    access_level: AccessLevel
    masked: bool
    reason: Optional[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'timestamp': self.timestamp.isoformat(),
            'user_id': self.user_id,
            'user_role': self.user_role,
            'operation': self.operation,
            'field_name': self.field_name,
            'data_classification': self.data_classification.value,
            'access_level': self.access_level.value,
            'masked': self.masked,
            'reason': self.reason,
            'metadata': self.metadata
        }


class BaseMasker(ABC):
    """Abstract base class for data maskers."""

    def __init__(self, seed: Optional[int] = None):
        self.seed = seed
        self.fake = faker.Faker()
        if seed:
            faker.Faker.seed(seed)

    @abstractmethod
    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Mask a value according to the rule."""
        pass

    @abstractmethod
    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Unmask a value if possible."""
        pass


class RedactionMasker(BaseMasker):
    """Redaction-based masker."""

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Replace value with redaction marker."""
        if value is None:
            return None

        if isinstance(value, str):
            if rule.preserve_length:
                return "[" + "X" * max(0, len(value) - 2) + "]"
            else:
                return "[REDACTED]"
        else:
            return "[REDACTED]"

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Cannot unmask redacted values."""
        return value


class SubstitutionMasker(BaseMasker):
    """Substitution-based masker with fake data."""

    def __init__(self, seed: Optional[int] = None):
        super().__init__(seed)
        self.substitution_cache: Dict[str, Any] = {}

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Replace value with fake data."""
        if value is None:
            return None

        # Use salt to ensure consistent substitution for same values
        cache_key = self._get_cache_key(value, rule)
        if cache_key in self.substitution_cache:
            return self.substitution_cache[cache_key]

        masked_value = self._generate_substitute(value, rule)
        self.substitution_cache[cache_key] = masked_value
        return masked_value

    def _get_cache_key(self, value: Any, rule: MaskingRule) -> str:
        """Generate cache key for consistent substitution."""
        salt = rule.salt or "default_salt"
        return hashlib.sha256(f"{salt}:{str(value)}".encode()).hexdigest()

    def _generate_substitute(self, value: Any, rule: MaskingRule) -> Any:
        """Generate substitute value based on field type."""
        if isinstance(value, str):
            if '@' in value and '.' in value:  # Email
                return self.fake.email()
            elif re.match(r'^\+?[\d\s\-\(\)]+$', value):  # Phone number
                return self.fake.phone_number()
            elif len(value) > 20:  # Long text
                return self.fake.text(max_nb_chars=len(value) if rule.preserve_length else 100)
            else:  # Name or short string
                return self.fake.name() if len(value) > 5 else self.fake.word()
        elif isinstance(value, int):
            return self.fake.random_int(min=0, max=999999)
        elif isinstance(value, float):
            return round(self.fake.random.uniform(0, 1000), 2)
        else:
            return str(self.fake.word())

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Cannot unmask substituted values."""
        return value


class EncryptionMasker(BaseMasker):
    """Encryption-based masker with reversible encryption."""

    def __init__(self, seed: Optional[int] = None):
        super().__init__(seed)
        self.encryption_keys: Dict[str, cryptography.fernet.Fernet] = {}

    def _get_or_create_key(self, rule: MaskingRule) -> cryptography.fernet.Fernet:
        """Get or create encryption key for the rule."""
        key_name = rule.encryption_key or "default"

        if key_name not in self.encryption_keys:
            # Generate key from password and salt
            password = (rule.encryption_key or "default_password").encode()
            salt = (rule.salt or "default_salt").encode()

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = kdf.derive(password)
            fernet_key = cryptography.fernet.Fernet.base64.urlsafe_b64encode(key)
            self.encryption_keys[key_name] = cryptography.fernet.Fernet(fernet_key)

        return self.encryption_keys[key_name]

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Encrypt the value."""
        if value is None:
            return None

        try:
            fernet = self._get_or_create_key(rule)
            value_bytes = str(value).encode('utf-8')
            encrypted = fernet.encrypt(value_bytes)
            return encrypted.decode('utf-8')
        except Exception as e:
            logging.error(f"Encryption failed: {str(e)}")
            return "[ENCRYPTION_ERROR]"

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Decrypt the value."""
        if value is None or value == "[ENCRYPTION_ERROR]":
            return value

        try:
            fernet = self._get_or_create_key(rule)
            encrypted_bytes = value.encode('utf-8')
            decrypted = fernet.decrypt(encrypted_bytes)
            return decrypted.decode('utf-8')
        except Exception as e:
            logging.error(f"Decryption failed: {str(e)}")
            return value


class HashingMasker(BaseMasker):
    """Hashing-based masker for one-way anonymization."""

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Hash the value."""
        if value is None:
            return None

        salt = rule.salt or "default_salt"
        value_str = f"{salt}:{str(value)}"

        # Use SHA-256 for hashing
        hash_value = hashlib.sha256(value_str.encode()).hexdigest()

        if rule.preserve_length and isinstance(value, str):
            # Truncate or pad to preserve length
            if len(hash_value) > len(value):
                return hash_value[:len(value)]
            else:
                return hash_value.ljust(len(value), '0')

        return hash_value

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Cannot unmask hashed values."""
        return value


class PartialMasker(BaseMasker):
    """Partial masking that preserves some characters."""

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Partially mask the value."""
        if value is None or not isinstance(value, str):
            return value

        if len(value) <= 4:
            return "*" * len(value)

        # Default partial masking strategy
        if rule.pattern:
            return self._apply_pattern_masking(value, rule.pattern)
        else:
            return self._apply_default_partial_masking(value)

    def _apply_pattern_masking(self, value: str, pattern: str) -> str:
        """Apply pattern-based partial masking."""
        # Pattern format: "keep:2,mask:*,keep:2" - keep first 2, mask middle, keep last 2
        parts = pattern.split(',')
        result = value

        try:
            for part in parts:
                if part.startswith('keep:'):
                    continue  # Handled in overall logic
                elif part.startswith('mask:'):
                    mask_char = part.split(':')[1] if ':' in part else '*'
                    # Apply masking based on pattern
                    if len(value) > 4:
                        result = value[:2] + mask_char * (len(value) - 4) + value[-2:]
                    else:
                        result = mask_char * len(value)
        except Exception:
            result = self._apply_default_partial_masking(value)

        return result

    def _apply_default_partial_masking(self, value: str) -> str:
        """Apply default partial masking strategy."""
        if '@' in value:  # Email
            local, domain = value.split('@', 1)
            if len(local) > 2:
                masked_local = local[0] + '*' * (len(local) - 2) + local[-1]
            else:
                masked_local = '*' * len(local)
            return f"{masked_local}@{domain}"

        elif re.match(r'^\d+$', value):  # Numeric
            if len(value) > 4:
                return value[:2] + '*' * (len(value) - 4) + value[-2:]
            else:
                return '*' * len(value)

        else:  # General string
            if len(value) > 4:
                return value[:2] + '*' * (len(value) - 4) + value[-2:]
            else:
                return '*' * len(value)

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Cannot unmask partially masked values."""
        return value


class TokenizationMasker(BaseMasker):
    """Tokenization-based masker with reversible tokens."""

    def __init__(self, seed: Optional[int] = None):
        super().__init__(seed)
        self.token_vault: Dict[str, str] = {}  # token -> original value
        self.value_tokens: Dict[str, str] = {}  # original value -> token

    def mask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Replace value with a token."""
        if value is None:
            return None

        value_str = str(value)

        # Check if we already have a token for this value
        if value_str in self.value_tokens:
            return self.value_tokens[value_str]

        # Generate new token
        if rule.preserve_format and isinstance(value, str):
            token = self._generate_format_preserving_token(value)
        else:
            token = f"TOKEN_{uuid.uuid4().hex[:8].upper()}"

        # Store in vault
        self.token_vault[token] = value_str
        self.value_tokens[value_str] = token

        return token

    def _generate_format_preserving_token(self, value: str) -> str:
        """Generate token that preserves the format of the original value."""
        if re.match(r'^\d+$', value):  # Numeric
            return ''.join([str(secrets.randbelow(10)) for _ in range(len(value))])
        elif re.match(r'^[A-Z]+$', value):  # Uppercase letters
            return ''.join([secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(len(value))])
        elif re.match(r'^[a-z]+$', value):  # Lowercase letters
            return ''.join([secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(len(value))])
        elif '@' in value and '.' in value:  # Email format
            local_part = ''.join([secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(8)])
            domain_part = ''.join([secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(6)])
            return f"{local_part}@{domain_part}.com"
        else:
            # Mixed format - preserve character types
            result = []
            for char in value:
                if char.isdigit():
                    result.append(str(secrets.randbelow(10)))
                elif char.isupper():
                    result.append(secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
                elif char.islower():
                    result.append(secrets.choice('abcdefghijklmnopqrstuvwxyz'))
                else:
                    result.append(char)  # Preserve special characters
            return ''.join(result)

    def unmask(self, value: Any, rule: MaskingRule, context: MaskingContext) -> Any:
        """Retrieve original value from token."""
        if value is None:
            return None

        value_str = str(value)
        return self.token_vault.get(value_str, value)


class AccessControlManager:
    """Manages access controls for data masking."""

    def __init__(self):
        self.role_permissions: Dict[str, Set[str]] = {}
        self.user_roles: Dict[str, str] = {}

    def add_role(self, role: str, permissions: Set[str]):
        """Add role with permissions."""
        self.role_permissions[role] = permissions

    def assign_user_role(self, user_id: str, role: str):
        """Assign role to user."""
        self.user_roles[user_id] = role

    def get_access_level(self, user_id: str, field_name: str, rule: MaskingRule) -> AccessLevel:
        """Determine access level for user to specific field."""
        user_role = self.user_roles.get(user_id, "guest")
        return rule.access_levels.get(user_role, AccessLevel.NONE)

    def can_access_field(self, user_id: str, field_name: str, operation: str) -> bool:
        """Check if user can access field for operation."""
        user_role = self.user_roles.get(user_id, "guest")
        permissions = self.role_permissions.get(user_role, set())

        required_permission = f"{operation}:{field_name}"
        wildcard_permission = f"{operation}:*"

        return required_permission in permissions or wildcard_permission in permissions


class AuditLogger:
    """Audit logger for data access and masking operations."""

    def __init__(self, log_file: Path):
        self.log_file = log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    async def log_access(self, entry: AuditEntry):
        """Log data access event."""
        log_line = json.dumps(entry.to_dict()) + "\n"

        async with aiofiles.open(self.log_file, 'a') as f:
            await f.write(log_line)

    async def get_audit_logs(self,
                           start_time: Optional[datetime] = None,
                           end_time: Optional[datetime] = None,
                           user_id: Optional[str] = None,
                           field_name: Optional[str] = None) -> List[AuditEntry]:
        """Retrieve audit logs with filtering."""
        entries = []

        if not self.log_file.exists():
            return entries

        async with aiofiles.open(self.log_file, 'r') as f:
            async for line in f:
                try:
                    data = json.loads(line.strip())
                    entry_time = datetime.fromisoformat(data['timestamp'])

                    # Apply filters
                    if start_time and entry_time < start_time:
                        continue
                    if end_time and entry_time > end_time:
                        continue
                    if user_id and data.get('user_id') != user_id:
                        continue
                    if field_name and data.get('field_name') != field_name:
                        continue

                    # Reconstruct AuditEntry
                    entry = AuditEntry(
                        timestamp=entry_time,
                        user_id=data['user_id'],
                        user_role=data['user_role'],
                        operation=data['operation'],
                        field_name=data['field_name'],
                        data_classification=DataClassification(data['data_classification']),
                        access_level=AccessLevel(data['access_level']),
                        masked=data['masked'],
                        reason=data.get('reason'),
                        metadata=data.get('metadata', {})
                    )
                    entries.append(entry)

                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    logging.error(f"Failed to parse audit log line: {str(e)}")
                    continue

        return entries


class DataMaskingFramework:
    """Main data masking and anonymization framework."""

    def __init__(self, config_file: Optional[Path] = None, audit_log_file: Optional[Path] = None):
        self.masking_rules: Dict[str, MaskingRule] = {}
        self.maskers: Dict[MaskingStrategy, BaseMasker] = {
            MaskingStrategy.REDACTION: RedactionMasker(),
            MaskingStrategy.SUBSTITUTION: SubstitutionMasker(),
            MaskingStrategy.ENCRYPTION: EncryptionMasker(),
            MaskingStrategy.HASHING: HashingMasker(),
            MaskingStrategy.PARTIAL_MASKING: PartialMasker(),
            MaskingStrategy.TOKENIZATION: TokenizationMasker()
        }

        self.access_control = AccessControlManager()
        self.audit_logger = AuditLogger(audit_log_file or Path("audit.log"))

        if config_file and config_file.exists():
            self.load_config(config_file)

    def add_masking_rule(self, rule: MaskingRule):
        """Add masking rule."""
        self.masking_rules[rule.field_name] = rule

    def remove_masking_rule(self, field_name: str):
        """Remove masking rule."""
        if field_name in self.masking_rules:
            del self.masking_rules[field_name]

    async def mask_data(self, data: Dict[str, Any], context: MaskingContext) -> Dict[str, Any]:
        """Mask data according to rules and access controls."""
        masked_data = {}

        for field_name, value in data.items():
            rule = self.masking_rules.get(field_name)

            if rule:
                # Check access level
                access_level = self.access_control.get_access_level(
                    context.user_id, field_name, rule
                )

                if access_level == AccessLevel.NONE:
                    # No access - exclude field
                    continue
                elif access_level == AccessLevel.FULL:
                    # Full access - no masking
                    masked_data[field_name] = value
                    masked = False
                else:
                    # Apply masking
                    masker = self.maskers.get(rule.strategy)
                    if masker:
                        masked_data[field_name] = masker.mask(value, rule, context)
                        masked = True
                    else:
                        # Fallback to redaction
                        masked_data[field_name] = "[UNSUPPORTED_STRATEGY]"
                        masked = True

                # Log access
                if context.audit_required:
                    audit_entry = AuditEntry(
                        timestamp=context.timestamp,
                        user_id=context.user_id,
                        user_role=context.user_role,
                        operation=context.operation,
                        field_name=field_name,
                        data_classification=rule.classification,
                        access_level=access_level,
                        masked=masked,
                        reason=context.reason
                    )
                    await self.audit_logger.log_access(audit_entry)
            else:
                # No rule - include as-is
                masked_data[field_name] = value

        return masked_data

    async def unmask_data(self, data: Dict[str, Any], context: MaskingContext) -> Dict[str, Any]:
        """Unmask data if possible and permitted."""
        unmasked_data = {}

        for field_name, value in data.items():
            rule = self.masking_rules.get(field_name)

            if rule:
                # Check access level for unmasking
                access_level = self.access_control.get_access_level(
                    context.user_id, field_name, rule
                )

                if access_level == AccessLevel.FULL:
                    # Try to unmask
                    masker = self.maskers.get(rule.strategy)
                    if masker:
                        unmasked_data[field_name] = masker.unmask(value, rule, context)
                    else:
                        unmasked_data[field_name] = value
                else:
                    # Not permitted to unmask
                    unmasked_data[field_name] = value
            else:
                # No rule - include as-is
                unmasked_data[field_name] = value

        return unmasked_data

    def load_config(self, config_file: Path):
        """Load configuration from file."""
        with open(config_file, 'r') as f:
            config = json.load(f)

        # Load masking rules
        for rule_data in config.get('masking_rules', []):
            rule = MaskingRule(
                field_name=rule_data['field_name'],
                classification=DataClassification(rule_data['classification']),
                strategy=MaskingStrategy(rule_data['strategy']),
                access_levels={
                    role: AccessLevel(level)
                    for role, level in rule_data['access_levels'].items()
                },
                pattern=rule_data.get('pattern'),
                preserve_format=rule_data.get('preserve_format', False),
                preserve_length=rule_data.get('preserve_length', True),
                salt=rule_data.get('salt'),
                encryption_key=rule_data.get('encryption_key'),
                metadata=rule_data.get('metadata', {})
            )
            self.add_masking_rule(rule)

        # Load role permissions
        for role, permissions in config.get('role_permissions', {}).items():
            self.access_control.add_role(role, set(permissions))

        # Load user roles
        for user_id, role in config.get('user_roles', {}).items():
            self.access_control.assign_user_role(user_id, role)

    def save_config(self, config_file: Path):
        """Save configuration to file."""
        config = {
            'masking_rules': [
                {
                    'field_name': rule.field_name,
                    'classification': rule.classification.value,
                    'strategy': rule.strategy.value,
                    'access_levels': {
                        role: level.value for role, level in rule.access_levels.items()
                    },
                    'pattern': rule.pattern,
                    'preserve_format': rule.preserve_format,
                    'preserve_length': rule.preserve_length,
                    'salt': rule.salt,
                    'encryption_key': rule.encryption_key,
                    'metadata': rule.metadata
                }
                for rule in self.masking_rules.values()
            ],
            'role_permissions': {
                role: list(permissions)
                for role, permissions in self.access_control.role_permissions.items()
            },
            'user_roles': self.access_control.user_roles
        }

        config_file.parent.mkdir(parents=True, exist_ok=True)
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=2)


# Factory function for creating common masking configurations
def create_gdpr_compliant_framework() -> DataMaskingFramework:
    """Create GDPR-compliant data masking framework."""
    framework = DataMaskingFramework()

    # Common PII fields with GDPR-compliant masking
    pii_rules = [
        MaskingRule(
            field_name="email",
            classification=DataClassification.PII,
            strategy=MaskingStrategy.PARTIAL_MASKING,
            access_levels={
                "admin": AccessLevel.FULL,
                "manager": AccessLevel.PARTIAL,
                "user": AccessLevel.MASKED,
                "guest": AccessLevel.NONE
            }
        ),
        MaskingRule(
            field_name="phone",
            classification=DataClassification.PII,
            strategy=MaskingStrategy.PARTIAL_MASKING,
            access_levels={
                "admin": AccessLevel.FULL,
                "manager": AccessLevel.PARTIAL,
                "user": AccessLevel.MASKED,
                "guest": AccessLevel.NONE
            }
        ),
        MaskingRule(
            field_name="ssn",
            classification=DataClassification.RESTRICTED,
            strategy=MaskingStrategy.ENCRYPTION,
            access_levels={
                "admin": AccessLevel.FULL,
                "manager": AccessLevel.NONE,
                "user": AccessLevel.NONE,
                "guest": AccessLevel.NONE
            },
            encryption_key="gdpr_ssn_key",
            salt="gdpr_salt"
        ),
        MaskingRule(
            field_name="credit_card",
            classification=DataClassification.PCI,
            strategy=MaskingStrategy.TOKENIZATION,
            access_levels={
                "admin": AccessLevel.FULL,
                "finance": AccessLevel.PARTIAL,
                "user": AccessLevel.NONE,
                "guest": AccessLevel.NONE
            },
            preserve_format=True
        )
    ]

    for rule in pii_rules:
        framework.add_masking_rule(rule)

    # Set up role permissions
    framework.access_control.add_role("admin", {"read:*", "write:*", "export:*"})
    framework.access_control.add_role("manager", {"read:*", "export:email", "export:phone"})
    framework.access_control.add_role("user", {"read:email", "read:phone"})
    framework.access_control.add_role("guest", set())

    return framework