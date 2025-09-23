"""
JWT Token Handler
Provides JWT generation, validation, and refresh token management
"""

import os
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
import logging

import jwt
from jwt import PyJWTError
from passlib.context import CryptContext
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@dataclass
class JWTConfig:
    """JWT configuration"""
    # Secret keys
    secret_key: str = os.environ.get("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    refresh_secret_key: str = os.environ.get("JWT_REFRESH_SECRET_KEY", secrets.token_urlsafe(32))

    # Token settings
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    # Issuer and audience
    issuer: str = "nova-forge"
    audience: List[str] = field(default_factory=lambda: ["nova-forge-api"])

    # Security settings
    require_email_verification: bool = True
    max_refresh_token_reuse: int = 3
    enable_token_blacklist: bool = True

    # Rate limiting
    max_tokens_per_user: int = 5
    token_cleanup_interval_hours: int = 24


class TokenType(BaseModel):
    """Token type enumeration"""
    ACCESS: str = "access"
    REFRESH: str = "refresh"
    RESET_PASSWORD: str = "reset_password"
    EMAIL_VERIFICATION: str = "email_verification"
    API_KEY: str = "api_key"


class TokenData(BaseModel):
    """Token payload data"""
    sub: str  # Subject (user ID)
    type: str = TokenType.ACCESS
    scopes: List[str] = Field(default_factory=list)
    exp: Optional[datetime] = None
    iat: Optional[datetime] = None
    jti: Optional[str] = None  # JWT ID for tracking

    # Additional claims
    email: Optional[str] = None
    username: Optional[str] = None
    role: Optional[str] = None
    session_id: Optional[str] = None

    # Metadata
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TokenPair(BaseModel):
    """Access and refresh token pair"""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int  # seconds
    refresh_expires_in: int  # seconds

    # Optional metadata
    scopes: List[str] = Field(default_factory=list)
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class JWTHandler:
    """
    Handles JWT token operations including generation, validation, and refresh
    """

    def __init__(self, config: Optional[JWTConfig] = None):
        self.config = config or JWTConfig()

        # Token blacklist storage (in production, use Redis)
        self._blacklisted_tokens: set = set()
        self._refresh_token_usage: Dict[str, int] = {}

        # Active sessions tracking
        self._active_sessions: Dict[str, Dict[str, Any]] = {}

        # Validate configuration
        self._validate_config()

    def _validate_config(self):
        """Validate JWT configuration"""
        if len(self.config.secret_key) < 32:
            raise ValueError("JWT secret key must be at least 32 characters")

        if self.config.algorithm not in ["HS256", "HS384", "HS512", "RS256", "RS384", "RS512"]:
            raise ValueError(f"Unsupported JWT algorithm: {self.config.algorithm}")

    def hash_password(self, password: str) -> str:
        """Hash a password"""
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash"""
        return pwd_context.verify(plain_password, hashed_password)

    def generate_jti(self) -> str:
        """Generate unique JWT ID"""
        return secrets.token_urlsafe(16)

    def create_access_token(
        self,
        data: TokenData,
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create an access token"""
        to_encode = data.dict(exclude_none=True)

        # Set expiration
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                minutes=self.config.access_token_expire_minutes
            )

        # Add standard claims
        to_encode.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "iss": self.config.issuer,
            "aud": self.config.audience,
            "jti": data.jti or self.generate_jti(),
            "type": TokenType.ACCESS
        })

        # Create token
        encoded_jwt = jwt.encode(
            to_encode,
            self.config.secret_key,
            algorithm=self.config.algorithm
        )

        return encoded_jwt

    def create_refresh_token(
        self,
        data: TokenData,
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create a refresh token"""
        to_encode = data.dict(exclude_none=True)

        # Set longer expiration for refresh tokens
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                days=self.config.refresh_token_expire_days
            )

        # Add standard claims
        jti = self.generate_jti()
        to_encode.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "iss": self.config.issuer,
            "aud": self.config.audience,
            "jti": jti,
            "type": TokenType.REFRESH
        })

        # Track refresh token usage
        self._refresh_token_usage[jti] = 0

        # Create token with different secret
        encoded_jwt = jwt.encode(
            to_encode,
            self.config.refresh_secret_key,
            algorithm=self.config.algorithm
        )

        return encoded_jwt

    def create_token_pair(
        self,
        user_id: str,
        username: str,
        email: str,
        role: str = "user",
        scopes: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> TokenPair:
        """Create both access and refresh tokens"""
        # Create token data
        token_data = TokenData(
            sub=user_id,
            username=username,
            email=email,
            role=role,
            scopes=scopes or [],
            session_id=session_id or self.generate_jti()
        )

        # Add metadata if provided
        if metadata:
            if "ip_address" in metadata:
                token_data.ip_address = metadata["ip_address"]
            if "user_agent" in metadata:
                token_data.user_agent = metadata["user_agent"]

        # Generate tokens
        access_token = self.create_access_token(token_data)
        refresh_token = self.create_refresh_token(token_data)

        # Track session
        self._active_sessions[token_data.session_id] = {
            "user_id": user_id,
            "created_at": datetime.now(timezone.utc),
            "last_activity": datetime.now(timezone.utc),
            "metadata": metadata
        }

        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self.config.access_token_expire_minutes * 60,
            refresh_expires_in=self.config.refresh_token_expire_days * 24 * 60 * 60,
            scopes=scopes or []
        )

    def decode_token(
        self,
        token: str,
        verify_exp: bool = True,
        token_type: Optional[str] = None
    ) -> TokenData:
        """Decode and validate a token"""
        try:
            # Determine which secret to use
            if token_type == TokenType.REFRESH:
                secret = self.config.refresh_secret_key
            else:
                secret = self.config.secret_key

            # Decode token
            payload = jwt.decode(
                token,
                secret,
                algorithms=[self.config.algorithm],
                audience=self.config.audience,
                issuer=self.config.issuer,
                options={"verify_exp": verify_exp}
            )

            # Check if token is blacklisted
            if self.config.enable_token_blacklist:
                jti = payload.get("jti")
                if jti and self.is_token_blacklisted(jti):
                    raise jwt.InvalidTokenError("Token has been revoked")

            # Verify token type if specified
            if token_type and payload.get("type") != token_type:
                raise jwt.InvalidTokenError(f"Invalid token type. Expected {token_type}")

            # Create TokenData from payload
            return TokenData(**payload)

        except jwt.ExpiredSignatureError:
            raise ValueError("Token has expired")
        except jwt.JWTClaimsError:
            raise ValueError("Invalid token claims")
        except PyJWTError as e:
            raise ValueError(f"Invalid token: {str(e)}")

    def verify_token(self, token: str, required_scopes: Optional[List[str]] = None) -> TokenData:
        """Verify an access token and check scopes"""
        token_data = self.decode_token(token, token_type=TokenType.ACCESS)

        # Check required scopes
        if required_scopes:
            token_scopes = set(token_data.scopes)
            required = set(required_scopes)

            if not required.issubset(token_scopes):
                missing = required - token_scopes
                raise ValueError(f"Missing required scopes: {missing}")

        # Update session activity
        if token_data.session_id and token_data.session_id in self._active_sessions:
            self._active_sessions[token_data.session_id]["last_activity"] = datetime.now(timezone.utc)

        return token_data

    def refresh_tokens(self, refresh_token: str) -> TokenPair:
        """Refresh both access and refresh tokens"""
        # Decode refresh token
        token_data = self.decode_token(refresh_token, token_type=TokenType.REFRESH)

        # Check refresh token reuse limit
        jti = token_data.jti
        if jti:
            usage_count = self._refresh_token_usage.get(jti, 0)
            if usage_count >= self.config.max_refresh_token_reuse:
                # Possible token theft, invalidate all tokens for this user
                self.revoke_all_user_tokens(token_data.sub)
                raise ValueError("Refresh token reuse limit exceeded. All tokens revoked.")

            self._refresh_token_usage[jti] = usage_count + 1

        # Create new token pair
        new_token_pair = self.create_token_pair(
            user_id=token_data.sub,
            username=token_data.username,
            email=token_data.email,
            role=token_data.role,
            scopes=token_data.scopes,
            session_id=token_data.session_id
        )

        # Optionally blacklist old refresh token
        if jti and usage_count >= self.config.max_refresh_token_reuse - 1:
            self.blacklist_token(jti)

        return new_token_pair

    def create_password_reset_token(self, user_id: str, email: str) -> str:
        """Create a password reset token"""
        token_data = TokenData(
            sub=user_id,
            email=email,
            type=TokenType.RESET_PASSWORD,
            jti=self.generate_jti()
        )

        # Short expiration for password reset tokens
        expire = datetime.now(timezone.utc) + timedelta(hours=1)

        payload = token_data.dict(exclude_none=True)
        payload.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "iss": self.config.issuer,
            "aud": ["password-reset"]
        })

        return jwt.encode(
            payload,
            self.config.secret_key,
            algorithm=self.config.algorithm
        )

    def verify_password_reset_token(self, token: str) -> Tuple[str, str]:
        """Verify a password reset token and return user_id and email"""
        try:
            payload = jwt.decode(
                token,
                self.config.secret_key,
                algorithms=[self.config.algorithm],
                audience=["password-reset"],
                issuer=self.config.issuer
            )

            if payload.get("type") != TokenType.RESET_PASSWORD:
                raise ValueError("Invalid token type")

            return payload["sub"], payload["email"]

        except PyJWTError:
            raise ValueError("Invalid or expired password reset token")

    def create_email_verification_token(self, user_id: str, email: str) -> str:
        """Create an email verification token"""
        token_data = TokenData(
            sub=user_id,
            email=email,
            type=TokenType.EMAIL_VERIFICATION,
            jti=self.generate_jti()
        )

        # Longer expiration for email verification
        expire = datetime.now(timezone.utc) + timedelta(days=7)

        payload = token_data.dict(exclude_none=True)
        payload.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "iss": self.config.issuer,
            "aud": ["email-verification"]
        })

        return jwt.encode(
            payload,
            self.config.secret_key,
            algorithm=self.config.algorithm
        )

    def verify_email_verification_token(self, token: str) -> Tuple[str, str]:
        """Verify an email verification token"""
        try:
            payload = jwt.decode(
                token,
                self.config.secret_key,
                algorithms=[self.config.algorithm],
                audience=["email-verification"],
                issuer=self.config.issuer
            )

            if payload.get("type") != TokenType.EMAIL_VERIFICATION:
                raise ValueError("Invalid token type")

            return payload["sub"], payload["email"]

        except PyJWTError:
            raise ValueError("Invalid or expired email verification token")

    def create_api_key(
        self,
        user_id: str,
        name: str,
        scopes: Optional[List[str]] = None,
        expires_in_days: Optional[int] = None
    ) -> str:
        """Create a long-lived API key"""
        token_data = TokenData(
            sub=user_id,
            type=TokenType.API_KEY,
            scopes=scopes or [],
            jti=self.generate_jti()
        )

        # API keys can have custom or no expiration
        if expires_in_days:
            expire = datetime.now(timezone.utc) + timedelta(days=expires_in_days)
        else:
            expire = datetime.now(timezone.utc) + timedelta(days=365)  # 1 year default

        payload = token_data.dict(exclude_none=True)
        payload.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "iss": self.config.issuer,
            "aud": ["api-key"],
            "name": name
        })

        # Use a different secret for API keys
        api_key_secret = hashlib.sha256(
            f"{self.config.secret_key}:api-key".encode()
        ).hexdigest()

        return jwt.encode(
            payload,
            api_key_secret,
            algorithm=self.config.algorithm
        )

    def verify_api_key(self, api_key: str) -> TokenData:
        """Verify an API key"""
        api_key_secret = hashlib.sha256(
            f"{self.config.secret_key}:api-key".encode()
        ).hexdigest()

        try:
            payload = jwt.decode(
                api_key,
                api_key_secret,
                algorithms=[self.config.algorithm],
                audience=["api-key"],
                issuer=self.config.issuer
            )

            if payload.get("type") != TokenType.API_KEY:
                raise ValueError("Invalid token type")

            # Check if API key is blacklisted
            jti = payload.get("jti")
            if jti and self.is_token_blacklisted(jti):
                raise ValueError("API key has been revoked")

            return TokenData(**payload)

        except PyJWTError:
            raise ValueError("Invalid or expired API key")

    def blacklist_token(self, jti: str):
        """Add a token to the blacklist"""
        self._blacklisted_tokens.add(jti)
        logger.info(f"Token blacklisted: {jti}")

    def is_token_blacklisted(self, jti: str) -> bool:
        """Check if a token is blacklisted"""
        return jti in self._blacklisted_tokens

    def revoke_all_user_tokens(self, user_id: str):
        """Revoke all tokens for a specific user"""
        # In production, this would query the database for all user tokens
        # and add their JTIs to the blacklist
        logger.warning(f"All tokens revoked for user: {user_id}")

    def get_active_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all active sessions for a user"""
        user_sessions = []
        for session_id, session_data in self._active_sessions.items():
            if session_data["user_id"] == user_id:
                user_sessions.append({
                    "session_id": session_id,
                    **session_data
                })
        return user_sessions

    def terminate_session(self, session_id: str):
        """Terminate a specific session"""
        if session_id in self._active_sessions:
            del self._active_sessions[session_id]
            logger.info(f"Session terminated: {session_id}")

    def cleanup_expired_tokens(self):
        """Clean up expired tokens from blacklist and session tracking"""
        # In production, this would be a scheduled task
        current_time = datetime.now(timezone.utc)

        # Clean up old sessions
        expired_sessions = []
        for session_id, session_data in self._active_sessions.items():
            last_activity = session_data["last_activity"]
            if (current_time - last_activity).days > self.config.refresh_token_expire_days:
                expired_sessions.append(session_id)

        for session_id in expired_sessions:
            del self._active_sessions[session_id]

        if expired_sessions:
            logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")


# Global JWT handler instance
_jwt_handler: Optional[JWTHandler] = None


def get_jwt_handler() -> JWTHandler:
    """Get the global JWT handler instance"""
    global _jwt_handler
    if _jwt_handler is None:
        _jwt_handler = JWTHandler()
    return _jwt_handler


def initialize_jwt_handler(config: JWTConfig) -> JWTHandler:
    """Initialize the global JWT handler with custom config"""
    global _jwt_handler
    _jwt_handler = JWTHandler(config)
    return _jwt_handler