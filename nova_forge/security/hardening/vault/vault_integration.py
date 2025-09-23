#!/usr/bin/env python3
"""
HashiCorp Vault Integration for Nova Forge
Security Engineering Agent - Critical Security Fixes Phase 3 Prep

Provides secure integration with HashiCorp Vault for secret management,
dynamic credential generation, and encryption services.
"""

import os
import json
import time
import logging
import threading
from typing import Dict, Any, Optional, List, Union, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
from contextlib import contextmanager
import hvac
from hvac.api.vault_api_category import VaultApiCategory
from hvac.exceptions import VaultError, InvalidPath, Unauthorized
import jwt
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
import base64
import secrets

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class VaultConfig:
    """Configuration for Vault client."""
    url: str
    token: Optional[str] = None
    cert_path: Optional[str] = None
    key_path: Optional[str] = None
    ca_cert_path: Optional[str] = None
    namespace: Optional[str] = None
    timeout: int = 30
    max_retries: int = 3
    retry_delay: int = 1
    verify_ssl: bool = True

@dataclass
class SecretMetadata:
    """Metadata for a secret stored in Vault."""
    path: str
    version: int
    created_time: datetime
    deletion_time: Optional[datetime] = None
    destroyed: bool = False
    custom_metadata: Optional[Dict[str, str]] = None

class VaultTokenManager:
    """Manages Vault token lifecycle including renewal and rotation."""

    def __init__(self, client: hvac.Client, token_ttl: int = 3600):
        self.client = client
        self.token_ttl = token_ttl
        self.renewal_thread: Optional[threading.Thread] = None
        self.stop_renewal = threading.Event()

    def start_auto_renewal(self, renewal_margin: int = 300) -> None:
        """Start automatic token renewal."""
        if self.renewal_thread and self.renewal_thread.is_alive():
            logger.warning("Token renewal already running")
            return

        self.stop_renewal.clear()
        self.renewal_thread = threading.Thread(
            target=self._renewal_worker,
            args=(renewal_margin,),
            daemon=True
        )
        self.renewal_thread.start()
        logger.info("Started automatic token renewal")

    def stop_auto_renewal(self) -> None:
        """Stop automatic token renewal."""
        if self.renewal_thread:
            self.stop_renewal.set()
            self.renewal_thread.join(timeout=5)
            logger.info("Stopped automatic token renewal")

    def _renewal_worker(self, renewal_margin: int) -> None:
        """Worker thread for token renewal."""
        while not self.stop_renewal.is_set():
            try:
                # Get current token info
                token_info = self.client.auth.token.lookup_self()
                ttl = token_info['data']['ttl']

                # Calculate sleep time
                sleep_time = max(ttl - renewal_margin, 60)

                if self.stop_renewal.wait(sleep_time):
                    break

                # Renew token
                self.client.auth.token.renew_self(increment=self.token_ttl)
                logger.info("Successfully renewed Vault token")

            except Exception as e:
                logger.error(f"Failed to renew token: {e}")
                # Wait before retrying
                if not self.stop_renewal.wait(60):
                    continue

    def __del__(self):
        """Cleanup when object is destroyed."""
        self.stop_auto_renewal()

class VaultSecretEngine:
    """Base class for Vault secret engines."""

    def __init__(self, client: hvac.Client, mount_point: str):
        self.client = client
        self.mount_point = mount_point

    def is_enabled(self) -> bool:
        """Check if the secret engine is enabled."""
        try:
            secret_engines = self.client.sys.list_auth_methods()
            return self.mount_point in secret_engines['data']
        except Exception:
            return False

    def enable(self, engine_type: str, **kwargs) -> None:
        """Enable the secret engine."""
        try:
            self.client.sys.enable_secrets_engine(
                backend_type=engine_type,
                path=self.mount_point,
                **kwargs
            )
            logger.info(f"Enabled {engine_type} secret engine at {self.mount_point}")
        except Exception as e:
            logger.error(f"Failed to enable secret engine: {e}")
            raise

class KVSecretEngine(VaultSecretEngine):
    """Key-Value secret engine wrapper."""

    def __init__(self, client: hvac.Client, mount_point: str = 'nova-forge'):
        super().__init__(client, mount_point)

    def create_or_update_secret(self, path: str, secret: Dict[str, Any],
                              cas: Optional[int] = None) -> Dict[str, Any]:
        """Create or update a secret."""
        try:
            response = self.client.secrets.kv.v2.create_or_update_secret(
                path=path,
                secret=secret,
                cas=cas,
                mount_point=self.mount_point
            )
            logger.info(f"Updated secret at {self.mount_point}/{path}")
            return response
        except Exception as e:
            logger.error(f"Failed to update secret {path}: {e}")
            raise

    def read_secret(self, path: str, version: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Read a secret from Vault."""
        try:
            response = self.client.secrets.kv.v2.read_secret_version(
                path=path,
                version=version,
                mount_point=self.mount_point
            )
            return response['data']['data']
        except InvalidPath:
            logger.warning(f"Secret not found: {self.mount_point}/{path}")
            return None
        except Exception as e:
            logger.error(f"Failed to read secret {path}: {e}")
            raise

    def delete_secret(self, path: str, versions: Optional[List[int]] = None) -> None:
        """Delete specific versions of a secret."""
        try:
            if versions:
                self.client.secrets.kv.v2.delete_secret_versions(
                    path=path,
                    versions=versions,
                    mount_point=self.mount_point
                )
            else:
                self.client.secrets.kv.v2.delete_metadata_and_all_versions(
                    path=path,
                    mount_point=self.mount_point
                )
            logger.info(f"Deleted secret {self.mount_point}/{path}")
        except Exception as e:
            logger.error(f"Failed to delete secret {path}: {e}")
            raise

    def list_secrets(self, path: str = '') -> List[str]:
        """List secrets at a given path."""
        try:
            response = self.client.secrets.kv.v2.list_secrets(
                path=path,
                mount_point=self.mount_point
            )
            return response['data']['keys']
        except Exception as e:
            logger.error(f"Failed to list secrets at {path}: {e}")
            return []

class DatabaseSecretEngine(VaultSecretEngine):
    """Database secret engine wrapper for dynamic credentials."""

    def __init__(self, client: hvac.Client, mount_point: str = 'database'):
        super().__init__(client, mount_point)

    def configure_connection(self, name: str, plugin_name: str,
                           connection_url: str, **kwargs) -> None:
        """Configure a database connection."""
        try:
            self.client.secrets.database.configure(
                name=name,
                plugin_name=plugin_name,
                connection_url=connection_url,
                mount_point=self.mount_point,
                **kwargs
            )
            logger.info(f"Configured database connection: {name}")
        except Exception as e:
            logger.error(f"Failed to configure database connection {name}: {e}")
            raise

    def create_role(self, name: str, db_name: str, creation_statements: List[str],
                   default_ttl: int = 3600, max_ttl: int = 86400) -> None:
        """Create a database role."""
        try:
            self.client.secrets.database.create_role(
                name=name,
                db_name=db_name,
                creation_statements=creation_statements,
                default_ttl=default_ttl,
                max_ttl=max_ttl,
                mount_point=self.mount_point
            )
            logger.info(f"Created database role: {name}")
        except Exception as e:
            logger.error(f"Failed to create database role {name}: {e}")
            raise

    def generate_credentials(self, role_name: str) -> Dict[str, str]:
        """Generate dynamic database credentials."""
        try:
            response = self.client.secrets.database.generate_credentials(
                name=role_name,
                mount_point=self.mount_point
            )
            return response['data']
        except Exception as e:
            logger.error(f"Failed to generate credentials for role {role_name}: {e}")
            raise

class TransitSecretEngine(VaultSecretEngine):
    """Transit secret engine wrapper for encryption services."""

    def __init__(self, client: hvac.Client, mount_point: str = 'transit'):
        super().__init__(client, mount_point)

    def create_key(self, name: str, key_type: str = 'aes256-gcm96',
                  exportable: bool = False, allow_plaintext_backup: bool = False) -> None:
        """Create an encryption key."""
        try:
            self.client.secrets.transit.create_key(
                name=name,
                key_type=key_type,
                exportable=exportable,
                allow_plaintext_backup=allow_plaintext_backup,
                mount_point=self.mount_point
            )
            logger.info(f"Created transit key: {name}")
        except Exception as e:
            logger.error(f"Failed to create transit key {name}: {e}")
            raise

    def encrypt_data(self, name: str, plaintext: Union[str, bytes],
                    context: Optional[str] = None) -> str:
        """Encrypt data using a transit key."""
        try:
            if isinstance(plaintext, str):
                plaintext = plaintext.encode('utf-8')

            encoded_plaintext = base64.b64encode(plaintext).decode('utf-8')

            response = self.client.secrets.transit.encrypt_data(
                name=name,
                plaintext=encoded_plaintext,
                context=context,
                mount_point=self.mount_point
            )
            return response['data']['ciphertext']
        except Exception as e:
            logger.error(f"Failed to encrypt data with key {name}: {e}")
            raise

    def decrypt_data(self, name: str, ciphertext: str,
                    context: Optional[str] = None) -> bytes:
        """Decrypt data using a transit key."""
        try:
            response = self.client.secrets.transit.decrypt_data(
                name=name,
                ciphertext=ciphertext,
                context=context,
                mount_point=self.mount_point
            )

            plaintext_b64 = response['data']['plaintext']
            return base64.b64decode(plaintext_b64)
        except Exception as e:
            logger.error(f"Failed to decrypt data with key {name}: {e}")
            raise

class NovaForgeVaultClient:
    """High-level Vault client for Nova Forge applications."""

    def __init__(self, config: VaultConfig):
        self.config = config
        self.client = self._create_client()
        self.token_manager = VaultTokenManager(self.client)

        # Initialize secret engines
        self.kv = KVSecretEngine(self.client, 'nova-forge')
        self.database = DatabaseSecretEngine(self.client, 'database')
        self.transit = TransitSecretEngine(self.client, 'transit')

        # Cache for frequently accessed secrets
        self._secret_cache: Dict[str, tuple] = {}
        self._cache_lock = threading.RLock()

    def _create_client(self) -> hvac.Client:
        """Create and configure Vault client."""
        client = hvac.Client(
            url=self.config.url,
            token=self.config.token,
            cert=(self.config.cert_path, self.config.key_path) if self.config.cert_path else None,
            verify=self.config.ca_cert_path if self.config.verify_ssl else False,
            timeout=self.config.timeout,
            namespace=self.config.namespace
        )

        # Authenticate if no token provided
        if not self.config.token:
            self._authenticate(client)

        # Verify authentication
        if not client.is_authenticated():
            raise VaultError("Failed to authenticate with Vault")

        logger.info("Successfully connected to Vault")
        return client

    def _authenticate(self, client: hvac.Client) -> None:
        """Authenticate with Vault using available methods."""
        # Try Kubernetes auth if running in cluster
        if self._try_kubernetes_auth(client):
            return

        # Try AWS IAM auth if in AWS environment
        if self._try_aws_auth(client):
            return

        # Try LDAP auth if configured
        if self._try_ldap_auth(client):
            return

        raise VaultError("No suitable authentication method found")

    def _try_kubernetes_auth(self, client: hvac.Client) -> bool:
        """Try Kubernetes authentication."""
        try:
            jwt_path = '/var/run/secrets/kubernetes.io/serviceaccount/token'
            if os.path.exists(jwt_path):
                with open(jwt_path, 'r') as f:
                    jwt_token = f.read().strip()

                role = os.environ.get('VAULT_K8S_ROLE', 'nova-forge-backend')

                response = client.auth.kubernetes.login(
                    role=role,
                    jwt=jwt_token
                )

                client.token = response['auth']['client_token']
                logger.info("Authenticated with Vault using Kubernetes auth")
                return True
        except Exception as e:
            logger.debug(f"Kubernetes auth failed: {e}")

        return False

    def _try_aws_auth(self, client: hvac.Client) -> bool:
        """Try AWS IAM authentication."""
        try:
            role = os.environ.get('VAULT_AWS_ROLE', 'nova-forge-backend')

            response = client.auth.aws.iam_login(
                access_key=os.environ.get('AWS_ACCESS_KEY_ID'),
                secret_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
                session_token=os.environ.get('AWS_SESSION_TOKEN'),
                role=role
            )

            client.token = response['auth']['client_token']
            logger.info("Authenticated with Vault using AWS IAM auth")
            return True
        except Exception as e:
            logger.debug(f"AWS auth failed: {e}")

        return False

    def _try_ldap_auth(self, client: hvac.Client) -> bool:
        """Try LDAP authentication."""
        try:
            username = os.environ.get('VAULT_LDAP_USERNAME')
            password = os.environ.get('VAULT_LDAP_PASSWORD')

            if username and password:
                response = client.auth.ldap.login(
                    username=username,
                    password=password
                )

                client.token = response['auth']['client_token']
                logger.info("Authenticated with Vault using LDAP auth")
                return True
        except Exception as e:
            logger.debug(f"LDAP auth failed: {e}")

        return False

    @contextmanager
    def secret_lease(self, path: str, **kwargs):
        """Context manager for secret leases."""
        secret_data = None
        try:
            secret_data = self.get_secret(path, **kwargs)
            yield secret_data
        finally:
            # Cleanup if needed (e.g., for dynamic secrets)
            pass

    def get_secret(self, path: str, use_cache: bool = True,
                  cache_ttl: int = 300) -> Optional[Dict[str, Any]]:
        """Get a secret with optional caching."""
        cache_key = f"{self.kv.mount_point}/{path}"

        if use_cache:
            with self._cache_lock:
                if cache_key in self._secret_cache:
                    data, timestamp = self._secret_cache[cache_key]
                    if time.time() - timestamp < cache_ttl:
                        return data

        # Fetch from Vault
        data = self.kv.read_secret(path)

        if use_cache and data:
            with self._cache_lock:
                self._secret_cache[cache_key] = (data, time.time())

        return data

    def set_secret(self, path: str, secret: Dict[str, Any]) -> None:
        """Set a secret and invalidate cache."""
        self.kv.create_or_update_secret(path, secret)

        # Invalidate cache
        cache_key = f"{self.kv.mount_point}/{path}"
        with self._cache_lock:
            self._secret_cache.pop(cache_key, None)

    def get_database_credentials(self, role: str) -> Dict[str, str]:
        """Get dynamic database credentials."""
        return self.database.generate_credentials(role)

    def encrypt(self, key_name: str, data: Union[str, bytes]) -> str:
        """Encrypt data using transit engine."""
        return self.transit.encrypt_data(key_name, data)

    def decrypt(self, key_name: str, ciphertext: str) -> bytes:
        """Decrypt data using transit engine."""
        return self.transit.decrypt_data(key_name, ciphertext)

    def start_token_renewal(self) -> None:
        """Start automatic token renewal."""
        self.token_manager.start_auto_renewal()

    def stop_token_renewal(self) -> None:
        """Stop automatic token renewal."""
        self.token_manager.stop_auto_renewal()

    def health_check(self) -> Dict[str, Any]:
        """Perform health check."""
        try:
            health = self.client.sys.read_health_status()
            return {
                'status': 'healthy',
                'initialized': health.get('initialized', False),
                'sealed': health.get('sealed', True),
                'standby': health.get('standby', False),
                'version': health.get('version', 'unknown')
            }
        except Exception as e:
            return {
                'status': 'unhealthy',
                'error': str(e)
            }

    def __enter__(self):
        """Context manager entry."""
        self.start_token_renewal()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop_token_renewal()

def create_vault_client(
    vault_url: Optional[str] = None,
    vault_token: Optional[str] = None,
    **kwargs
) -> NovaForgeVaultClient:
    """Factory function to create a Vault client."""
    config = VaultConfig(
        url=vault_url or os.environ.get('VAULT_ADDR', 'https://vault:8200'),
        token=vault_token or os.environ.get('VAULT_TOKEN'),
        **kwargs
    )

    return NovaForgeVaultClient(config)

# Example usage and integration helpers
class SecretManager:
    """High-level secret management for Nova Forge applications."""

    def __init__(self, vault_client: NovaForgeVaultClient):
        self.vault = vault_client

    def get_database_config(self, environment: str) -> Dict[str, str]:
        """Get database configuration for an environment."""
        # Try to get static config first
        config_path = f"config/{environment}/database"
        static_config = self.vault.get_secret(config_path)

        if static_config:
            return static_config

        # Fallback to dynamic credentials
        role_name = f"nova-forge-{environment}"
        return self.vault.get_database_credentials(role_name)

    def get_api_keys(self, service: str, environment: str) -> Dict[str, str]:
        """Get API keys for a service."""
        path = f"api-keys/{environment}/{service}"
        return self.vault.get_secret(path) or {}

    def get_encryption_key(self, purpose: str) -> str:
        """Get or create an encryption key for a specific purpose."""
        key_name = f"nova-forge-{purpose}"

        try:
            # Try to use existing key
            self.vault.transit.encrypt_data(key_name, b"test")
        except Exception:
            # Create key if it doesn't exist
            self.vault.transit.create_key(key_name)

        return key_name

    def rotate_secret(self, path: str, generator: Callable[[], Dict[str, Any]]) -> None:
        """Rotate a secret using a generator function."""
        new_secret = generator()
        self.vault.set_secret(path, new_secret)
        logger.info(f"Rotated secret at {path}")

if __name__ == '__main__':
    # Example usage
    try:
        with create_vault_client() as vault:
            # Health check
            health = vault.health_check()
            print(f"Vault health: {health}")

            # Create secret manager
            secret_mgr = SecretManager(vault)

            # Get database config
            db_config = secret_mgr.get_database_config('dev')
            print(f"Database config: {db_config}")

            # Encrypt some data
            key_name = secret_mgr.get_encryption_key('user-data')
            encrypted = vault.encrypt(key_name, "sensitive data")
            print(f"Encrypted: {encrypted}")

            # Decrypt the data
            decrypted = vault.decrypt(key_name, encrypted)
            print(f"Decrypted: {decrypted.decode()}")

    except Exception as e:
        logger.error(f"Error: {e}")
        exit(1)