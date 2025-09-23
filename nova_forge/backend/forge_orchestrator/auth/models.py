"""
Authentication Models
SQLModel models for users, roles, and authentication
"""

from datetime import datetime
from typing import Optional, List
from enum import Enum
import uuid

from sqlmodel import SQLModel, Field, Relationship, Column, JSON
from pydantic import EmailStr, validator


class UserRole(str, Enum):
    """User role enumeration"""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    OPERATOR = "operator"
    DEVELOPER = "developer"
    VIEWER = "viewer"
    USER = "user"


class UserStatus(str, Enum):
    """User account status"""
    PENDING = "pending"       # Email not verified
    ACTIVE = "active"         # Active account
    INACTIVE = "inactive"     # Deactivated by admin
    SUSPENDED = "suspended"   # Temporarily suspended
    DELETED = "deleted"       # Soft deleted


class AuthProvider(str, Enum):
    """Authentication provider"""
    LOCAL = "local"          # Username/password
    GOOGLE = "google"        # Google OAuth
    GITHUB = "github"        # GitHub OAuth
    MICROSOFT = "microsoft"  # Microsoft OAuth
    LDAP = "ldap"           # LDAP/AD


# Many-to-many relationship table for user roles
class UserRoleLink(SQLModel, table=True):
    """Link table for user-role many-to-many relationship"""
    __tablename__ = "user_role_links"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True)
    role_id: uuid.UUID = Field(foreign_key="roles.id", primary_key=True)
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    granted_by: Optional[uuid.UUID] = Field(default=None)


# Many-to-many relationship table for user permissions
class UserPermissionLink(SQLModel, table=True):
    """Link table for user-permission many-to-many relationship"""
    __tablename__ = "user_permission_links"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True)
    permission_id: uuid.UUID = Field(foreign_key="permissions.id", primary_key=True)
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    granted_by: Optional[uuid.UUID] = Field(default=None)


class UserBase(SQLModel):
    """Base user model"""
    username: str = Field(unique=True, index=True, min_length=3, max_length=50)
    email: EmailStr = Field(unique=True, index=True)
    full_name: Optional[str] = Field(default=None, max_length=100)
    role: UserRole = Field(default=UserRole.USER)
    status: UserStatus = Field(default=UserStatus.PENDING)
    provider: AuthProvider = Field(default=AuthProvider.LOCAL)

    # Profile
    avatar_url: Optional[str] = None
    bio: Optional[str] = Field(default=None, max_length=500)
    organization: Optional[str] = Field(default=None, max_length=100)
    location: Optional[str] = Field(default=None, max_length=100)

    # Settings
    email_verified: bool = Field(default=False)
    two_factor_enabled: bool = Field(default=False)
    notification_preferences: dict = Field(default_factory=dict, sa_column=Column(JSON))

    @validator("username")
    def validate_username(cls, v):
        """Validate username format"""
        if not v.isalnum() and "_" not in v:
            raise ValueError("Username must be alphanumeric (underscores allowed)")
        return v.lower()


class User(UserBase, table=True):
    """User database model"""
    __tablename__ = "users"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )

    # Authentication
    hashed_password: Optional[str] = Field(default=None)  # None for OAuth users
    password_changed_at: Optional[datetime] = None

    # OAuth info
    provider_user_id: Optional[str] = None  # External provider's user ID
    provider_data: dict = Field(default_factory=dict, sa_column=Column(JSON))

    # Security
    two_factor_secret: Optional[str] = None
    recovery_codes: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    failed_login_attempts: int = Field(default=0)
    locked_until: Optional[datetime] = None

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login_at: Optional[datetime] = None
    email_verified_at: Optional[datetime] = None

    # Relationships
    refresh_tokens: List["RefreshToken"] = Relationship(back_populates="user")
    api_keys: List["APIKey"] = Relationship(back_populates="user")
    audit_logs: List["AuditLog"] = Relationship(back_populates="user")
    sessions: List["UserSession"] = Relationship(back_populates="user")

    class Config:
        schema_extra = {
            "example": {
                "username": "john_doe",
                "email": "john@example.com",
                "full_name": "John Doe",
                "role": "user",
                "status": "active"
            }
        }


class UserCreate(UserBase):
    """User creation model"""
    password: str = Field(min_length=8, max_length=100)
    confirm_password: str

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        """Ensure passwords match"""
        if "password" in values and v != values["password"]:
            raise ValueError("Passwords do not match")
        return v


class UserUpdate(SQLModel):
    """User update model"""
    full_name: Optional[str] = None
    bio: Optional[str] = None
    organization: Optional[str] = None
    location: Optional[str] = None
    avatar_url: Optional[str] = None
    notification_preferences: Optional[dict] = None


class UserResponse(UserBase):
    """User response model (excludes sensitive data)"""
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime]


class PasswordReset(SQLModel):
    """Password reset request model"""
    email: EmailStr


class PasswordResetConfirm(SQLModel):
    """Password reset confirmation model"""
    token: str
    new_password: str = Field(min_length=8, max_length=100)
    confirm_password: str

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        """Ensure passwords match"""
        if "new_password" in values and v != values["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class PasswordChange(SQLModel):
    """Password change model"""
    current_password: str
    new_password: str = Field(min_length=8, max_length=100)
    confirm_password: str

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        """Ensure passwords match"""
        if "new_password" in values and v != values["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class RefreshToken(SQLModel, table=True):
    """Refresh token storage"""
    __tablename__ = "refresh_tokens"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    token_hash: str = Field(unique=True, index=True)  # Store hash, not plain token
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    device_info: Optional[str] = None
    ip_address: Optional[str] = None
    expires_at: datetime
    revoked: bool = Field(default=False)
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: User = Relationship(back_populates="refresh_tokens")


class APIKey(SQLModel, table=True):
    """API key storage"""
    __tablename__ = "api_keys"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    name: str = Field(max_length=100)
    key_hash: str = Field(unique=True, index=True)  # Store hash, not plain key
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    scopes: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    revoked: bool = Field(default=False)
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: User = Relationship(back_populates="api_keys")


class Role(SQLModel, table=True):
    """Role model for RBAC"""
    __tablename__ = "roles"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    name: str = Field(unique=True, index=True)
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    is_system: bool = Field(default=False)  # System roles can't be deleted
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Permission(SQLModel, table=True):
    """Permission model for fine-grained access control"""
    __tablename__ = "permissions"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    name: str = Field(unique=True, index=True)
    resource: str  # e.g., "user", "task", "agent"
    action: str    # e.g., "create", "read", "update", "delete"
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserSession(SQLModel, table=True):
    """User session tracking"""
    __tablename__ = "user_sessions"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    session_id: str = Field(unique=True, index=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    location: Optional[str] = None
    device_info: dict = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime
    terminated: bool = Field(default=False)
    terminated_at: Optional[datetime] = None

    # Relationships
    user: User = Relationship(back_populates="sessions")


class AuditLog(SQLModel, table=True):
    """Audit log for security events"""
    __tablename__ = "audit_logs"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    user_id: Optional[uuid.UUID] = Field(foreign_key="users.id", index=True)
    action: str  # e.g., "login", "logout", "password_change"
    resource: Optional[str] = None  # Resource affected
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    status: str  # "success" or "failure"
    details: dict = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)

    # Relationships
    user: Optional[User] = Relationship(back_populates="audit_logs")


class LoginAttempt(SQLModel, table=True):
    """Track login attempts for security"""
    __tablename__ = "login_attempts"

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        primary_key=True,
        index=True
    )
    username: str = Field(index=True)
    ip_address: str
    user_agent: Optional[str] = None
    success: bool
    failure_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)


# Request/Response models
class LoginRequest(SQLModel):
    """Login request model"""
    username: str  # Can be username or email
    password: str
    remember_me: bool = False
    device_info: Optional[dict] = None


class LoginResponse(SQLModel):
    """Login response model"""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserResponse


class RefreshTokenRequest(SQLModel):
    """Refresh token request model"""
    refresh_token: str


class RefreshTokenResponse(SQLModel):
    """Refresh token response model"""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class RegisterRequest(UserCreate):
    """User registration request"""
    agree_to_terms: bool

    @validator("agree_to_terms")
    def must_agree_to_terms(cls, v):
        """Ensure user agrees to terms"""
        if not v:
            raise ValueError("You must agree to the terms and conditions")
        return v


class RegisterResponse(SQLModel):
    """Registration response model"""
    user: UserResponse
    message: str = "Registration successful. Please check your email for verification."


class EmailVerificationRequest(SQLModel):
    """Email verification request"""
    token: str


class TwoFactorSetupResponse(SQLModel):
    """Two-factor authentication setup response"""
    secret: str
    qr_code: str  # Base64 encoded QR code image
    backup_codes: List[str]


class TwoFactorVerifyRequest(SQLModel):
    """Two-factor verification request"""
    code: str


# OAuth models
class OAuthState(SQLModel, table=True):
    """OAuth state storage for CSRF protection"""
    __tablename__ = "oauth_states"

    state: str = Field(primary_key=True, index=True)
    provider: AuthProvider
    redirect_uri: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime


class OAuthCallback(SQLModel):
    """OAuth callback data"""
    code: str
    state: str


# Default roles and permissions
DEFAULT_ROLES = [
    {
        "name": "super_admin",
        "description": "Full system access",
        "permissions": ["*"],
        "is_system": True
    },
    {
        "name": "admin",
        "description": "Administrative access",
        "permissions": ["user:*", "task:*", "agent:*"],
        "is_system": True
    },
    {
        "name": "operator",
        "description": "Operate tasks and agents",
        "permissions": ["task:create", "task:read", "task:update", "agent:read", "agent:execute"],
        "is_system": True
    },
    {
        "name": "developer",
        "description": "Development access",
        "permissions": ["task:read", "agent:read", "workspace:*"],
        "is_system": True
    },
    {
        "name": "viewer",
        "description": "Read-only access",
        "permissions": ["*:read"],
        "is_system": True
    }
]