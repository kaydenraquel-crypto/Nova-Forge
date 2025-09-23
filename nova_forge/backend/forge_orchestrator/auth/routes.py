"""
Authentication Routes
FastAPI routes for authentication and user management
"""

import hashlib
import logging
import os
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import APIRouter, HTTPException, status, Depends, Request, Response, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

from .jwt_handler import JWTHandler, JWTConfig, TokenPair, get_jwt_handler
from .models import (
    User,
    UserCreate,
    UserUpdate,
    UserResponse,
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    RegisterRequest,
    RegisterResponse,
    PasswordReset,
    PasswordResetConfirm,
    PasswordChange,
    EmailVerificationRequest,
    RefreshToken,
    APIKey,
    AuditLog,
    LoginAttempt,
    UserSession,
    TwoFactorSetupResponse,
    TwoFactorVerifyRequest,
    UserStatus,
    UserRole
)
from .middleware import (
    get_current_user,
    get_current_active_user,
    require_role,
    require_scopes
)

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/auth", tags=["Authentication"])


# Dependency to get database session
async def get_db():
    """Get database session"""
    # This would be replaced with actual database session
    # from ..db.connection_pool import get_pool
    pass


# Email service (placeholder)
class EmailService:
    @staticmethod
    async def send_verification_email(email: str, token: str):
        """Send email verification"""
        logger.info(f"Sending verification email to {email}")

    @staticmethod
    async def send_password_reset_email(email: str, token: str):
        """Send password reset email"""
        logger.info(f"Sending password reset email to {email}")


# Helper functions
def hash_token(token: str) -> str:
    """Hash a token for storage"""
    return hashlib.sha256(token.encode()).hexdigest()


def create_audit_log(
    user_id: Optional[str],
    action: str,
    status: str,
    request: Request,
    details: Optional[dict] = None
) -> AuditLog:
    """Create an audit log entry"""
    return AuditLog(
        user_id=user_id,
        action=action,
        status=status,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        details=details or {}
    )


# Routes
@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    req: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Register a new user"""
    jwt_handler = get_jwt_handler()

    # Check if user already exists
    # In production, check database
    # existing_user = db.exec(
    #     select(User).where(
    #         (User.username == request.username) |
    #         (User.email == request.email)
    #     )
    # ).first()

    # if existing_user:
    #     raise HTTPException(
    #         status_code=status.HTTP_409_CONFLICT,
    #         detail="User with this username or email already exists"
    #     )

    # Hash password
    hashed_password = jwt_handler.hash_password(request.password)

    # Create user
    user = User(
        username=request.username,
        email=request.email,
        full_name=request.full_name,
        hashed_password=hashed_password,
        role=request.role,
        status=UserStatus.PENDING if jwt_handler.config.require_email_verification else UserStatus.ACTIVE
    )

    # Save to database (placeholder)
    # db.add(user)
    # db.commit()
    # db.refresh(user)

    # Send verification email
    if jwt_handler.config.require_email_verification:
        verification_token = jwt_handler.create_email_verification_token(
            str(user.id),
            user.email
        )
        background_tasks.add_task(
            EmailService.send_verification_email,
            user.email,
            verification_token
        )

    # Create audit log
    # audit_log = create_audit_log(
    #     str(user.id),
    #     "register",
    #     "success",
    #     req
    # )
    # db.add(audit_log)
    # db.commit()

    return RegisterResponse(
        user=UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            status=user.status,
            provider=user.provider,
            email_verified=user.email_verified,
            created_at=user.created_at,
            updated_at=user.updated_at,
            last_login_at=user.last_login_at
        )
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    req: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """Login with username/password"""
    jwt_handler = get_jwt_handler()

    # Find user (placeholder)
    # user = db.exec(
    #     select(User).where(
    #         (User.username == request.username) |
    #         (User.email == request.username)
    #     )
    # ).first()

    # For demo purposes, create a fake user
    user = User(
        id="123e4567-e89b-12d3-a456-426614174000",
        username=request.username,
        email=f"{request.username}@example.com",
        hashed_password=jwt_handler.hash_password("password"),
        role=UserRole.USER,
        status=UserStatus.ACTIVE
    )

    # Verify password
    if not jwt_handler.verify_password(request.password, user.hashed_password):
        # Log failed attempt
        # login_attempt = LoginAttempt(
        #     username=request.username,
        #     ip_address=req.client.host if req.client else "unknown",
        #     user_agent=req.headers.get("user-agent"),
        #     success=False,
        #     failure_reason="Invalid password"
        # )
        # db.add(login_attempt)
        # db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )

    # Check if account is active
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status.value}"
        )

    # Create token pair
    metadata = {
        "ip_address": req.client.host if req.client else None,
        "user_agent": req.headers.get("user-agent")
    }

    token_pair = jwt_handler.create_token_pair(
        user_id=str(user.id),
        username=user.username,
        email=user.email,
        role=user.role.value,
        metadata=metadata
    )

    # Store refresh token
    # refresh_token = RefreshToken(
    #     token_hash=hash_token(token_pair.refresh_token),
    #     user_id=user.id,
    #     device_info=request.device_info,
    #     ip_address=req.client.host if req.client else None,
    #     expires_at=datetime.now(datetime.timezone.utc) + timedelta(days=jwt_handler.config.refresh_token_expire_days)
    # )
    # db.add(refresh_token)

    # Update last login
    # user.last_login_at = datetime.now(datetime.timezone.utc)
    # user.failed_login_attempts = 0
    # db.add(user)

    # Create session
    # session = UserSession(
    #     session_id=token_pair.session_id,
    #     user_id=user.id,
    #     ip_address=req.client.host if req.client else None,
    #     user_agent=req.headers.get("user-agent"),
    #     device_info=request.device_info or {},
    #     expires_at=datetime.now(datetime.timezone.utc) + timedelta(days=jwt_handler.config.refresh_token_expire_days)
    # )
    # db.add(session)

    # Log successful login
    # audit_log = create_audit_log(
    #     str(user.id),
    #     "login",
    #     "success",
    #     req
    # )
    # db.add(audit_log)
    # db.commit()

    # Set secure cookie for refresh token
    if request.remember_me:
        response.set_cookie(
            key="refresh_token",
            value=token_pair.refresh_token,
            httponly=True,
            secure=True,
            samesite="strict",
            max_age=jwt_handler.config.refresh_token_expire_days * 24 * 60 * 60
        )

    return LoginResponse(
        access_token=token_pair.access_token,
        refresh_token=token_pair.refresh_token,
        token_type="Bearer",
        expires_in=token_pair.expires_in,
        user=UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            status=user.status,
            provider=user.provider,
            email_verified=user.email_verified,
            created_at=user.created_at,
            updated_at=user.updated_at,
            last_login_at=datetime.now(datetime.timezone.utc)
        )
    )


@router.post("/refresh", response_model=RefreshTokenResponse)
async def refresh_tokens(
    request: RefreshTokenRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """Refresh access and refresh tokens"""
    jwt_handler = get_jwt_handler()

    try:
        # Verify and refresh tokens
        token_pair = jwt_handler.refresh_tokens(request.refresh_token)

        # Store new refresh token
        # refresh_token = RefreshToken(
        #     token_hash=hash_token(token_pair.refresh_token),
        #     user_id=jwt_handler.decode_token(request.refresh_token).sub,
        #     ip_address=req.client.host if req.client else None,
        #     expires_at=datetime.now(datetime.timezone.utc) + timedelta(days=jwt_handler.config.refresh_token_expire_days)
        # )
        # db.add(refresh_token)

        # Revoke old refresh token
        # old_token_hash = hash_token(request.refresh_token)
        # old_token = db.exec(
        #     select(RefreshToken).where(RefreshToken.token_hash == old_token_hash)
        # ).first()
        # if old_token:
        #     old_token.revoked = True
        #     old_token.revoked_at = datetime.now(datetime.timezone.utc)
        #     db.add(old_token)

        # db.commit()

        return RefreshTokenResponse(
            access_token=token_pair.access_token,
            refresh_token=token_pair.refresh_token,
            expires_in=token_pair.expires_in
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


@router.post("/logout")
async def logout(
    req: Request,
    response: Response,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Logout and revoke tokens"""
    jwt_handler = get_jwt_handler()

    # Blacklist current token
    if current_user.jti:
        jwt_handler.blacklist_token(current_user.jti)

    # Terminate session
    if current_user.session_id:
        jwt_handler.terminate_session(current_user.session_id)

        # Update database
        # session = db.exec(
        #     select(UserSession).where(UserSession.session_id == current_user.session_id)
        # ).first()
        # if session:
        #     session.terminated = True
        #     session.terminated_at = datetime.now(datetime.timezone.utc)
        #     db.add(session)

    # Clear refresh token cookie
    response.delete_cookie("refresh_token")

    # Log logout
    # audit_log = create_audit_log(
    #     current_user.sub,
    #     "logout",
    #     "success",
    #     req
    # )
    # db.add(audit_log)
    # db.commit()

    return {"message": "Successfully logged out"}


@router.post("/forgot-password")
async def forgot_password(
    request: PasswordReset,
    req: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Request password reset"""
    jwt_handler = get_jwt_handler()

    # Find user
    # user = db.exec(
    #     select(User).where(User.email == request.email)
    # ).first()

    # Always return success to prevent user enumeration
    # if user:
    #     reset_token = jwt_handler.create_password_reset_token(
    #         str(user.id),
    #         user.email
    #     )
    #     background_tasks.add_task(
    #         EmailService.send_password_reset_email,
    #         user.email,
    #         reset_token
    #     )

    #     audit_log = create_audit_log(
    #         str(user.id),
    #         "password_reset_request",
    #         "success",
    #         req
    #     )
    #     db.add(audit_log)
    #     db.commit()

    return {"message": "If the email exists, a password reset link has been sent"}


@router.post("/reset-password")
async def reset_password(
    request: PasswordResetConfirm,
    req: Request,
    db: Session = Depends(get_db)
):
    """Reset password with token"""
    jwt_handler = get_jwt_handler()

    try:
        # Verify token and get user info
        user_id, email = jwt_handler.verify_password_reset_token(request.token)

        # Get user
        # user = db.get(User, user_id)
        # if not user:
        #     raise HTTPException(
        #         status_code=status.HTTP_404_NOT_FOUND,
        #         detail="User not found"
        #     )

        # Update password
        # user.hashed_password = jwt_handler.hash_password(request.new_password)
        # user.password_changed_at = datetime.now(datetime.timezone.utc)
        # db.add(user)

        # Revoke all refresh tokens
        # jwt_handler.revoke_all_user_tokens(user_id)

        # Log password reset
        # audit_log = create_audit_log(
        #     user_id,
        #     "password_reset",
        #     "success",
        #     req
        #)
        # db.add(audit_log)
        # db.commit()

        return {"message": "Password successfully reset"}

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/change-password")
async def change_password(
    request: PasswordChange,
    req: Request,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Change password for authenticated user"""
    jwt_handler = get_jwt_handler()

    # Get user
    # user = db.get(User, current_user.sub)
    # if not user:
    #     raise HTTPException(
    #         status_code=status.HTTP_404_NOT_FOUND,
    #         detail="User not found"
    #     )

    # For demo purposes
    user = User(
        id=current_user.sub,
        hashed_password=jwt_handler.hash_password("oldpassword")
    )

    # Verify current password
    if not jwt_handler.verify_password(request.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current password"
        )

    # Update password
    # user.hashed_password = jwt_handler.hash_password(request.new_password)
    # user.password_changed_at = datetime.now(datetime.timezone.utc)
    # db.add(user)

    # Log password change
    # audit_log = create_audit_log(
    #     current_user.sub,
    #     "password_change",
    #     "success",
    #     req
    # )
    # db.add(audit_log)
    # db.commit()

    return {"message": "Password successfully changed"}


@router.post("/verify-email")
async def verify_email(
    request: EmailVerificationRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """Verify email with token"""
    jwt_handler = get_jwt_handler()

    try:
        # Verify token
        user_id, email = jwt_handler.verify_email_verification_token(request.token)

        # Update user
        # user = db.get(User, user_id)
        # if not user:
        #     raise HTTPException(
        #         status_code=status.HTTP_404_NOT_FOUND,
        #         detail="User not found"
        #     )

        # user.email_verified = True
        # user.email_verified_at = datetime.now(datetime.timezone.utc)
        # if user.status == UserStatus.PENDING:
        #     user.status = UserStatus.ACTIVE
        # db.add(user)

        # Log verification
        # audit_log = create_audit_log(
        #     user_id,
        #     "email_verification",
        #     "success",
        #     req
        # )
        # db.add(audit_log)
        # db.commit()

        return {"message": "Email successfully verified"}

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user information"""
    # user = db.get(User, current_user.sub)
    # if not user:
    #     raise HTTPException(
    #         status_code=status.HTTP_404_NOT_FOUND,
    #         detail="User not found"
    #     )

    # For demo purposes
    return UserResponse(
        id=current_user.sub,
        username=current_user.username,
        email=current_user.email,
        full_name=current_user.username,
        role=current_user.role,
        status=UserStatus.ACTIVE,
        provider="local",
        email_verified=True,
        created_at=datetime.now(datetime.timezone.utc),
        updated_at=datetime.now(datetime.timezone.utc),
        last_login_at=datetime.now(datetime.timezone.utc)
    )


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    request: UserUpdate,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update current user information"""
    # user = db.get(User, current_user.sub)
    # if not user:
    #     raise HTTPException(
    #         status_code=status.HTTP_404_NOT_FOUND,
    #         detail="User not found"
    #     )

    # Update user fields
    # for field, value in request.dict(exclude_unset=True).items():
    #     setattr(user, field, value)
    # user.updated_at = datetime.now(datetime.timezone.utc)
    # db.add(user)
    # db.commit()
    # db.refresh(user)

    # For demo purposes
    return UserResponse(
        id=current_user.sub,
        username=current_user.username,
        email=current_user.email,
        full_name=request.full_name or current_user.username,
        role=current_user.role,
        status=UserStatus.ACTIVE,
        provider="local",
        email_verified=True,
        created_at=datetime.now(datetime.timezone.utc),
        updated_at=datetime.now(datetime.timezone.utc),
        last_login_at=datetime.now(datetime.timezone.utc)
    )


@router.get("/sessions", response_model=List[dict])
async def get_user_sessions(
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all active sessions for current user"""
    jwt_handler = get_jwt_handler()
    return jwt_handler.get_active_sessions(current_user.sub)


@router.delete("/sessions/{session_id}")
async def terminate_session(
    session_id: str,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Terminate a specific session"""
    jwt_handler = get_jwt_handler()

    # Verify session belongs to user
    sessions = jwt_handler.get_active_sessions(current_user.sub)
    if not any(s["session_id"] == session_id for s in sessions):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot terminate this session"
        )

    jwt_handler.terminate_session(session_id)

    # Update database
    # session = db.exec(
    #     select(UserSession).where(UserSession.session_id == session_id)
    # ).first()
    # if session:
    #     session.terminated = True
    #     session.terminated_at = datetime.now(datetime.timezone.utc)
    #     db.add(session)
    #     db.commit()

    return {"message": "Session terminated"}


@router.post("/2fa/setup", response_model=TwoFactorSetupResponse)
async def setup_two_factor(
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Setup two-factor authentication"""
    import pyotp
    import qrcode
    import io
    import base64

    # Generate secret
    secret = pyotp.random_base32()

    # Generate QR code
    totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=current_user.email,
        issuer_name="Nova Forge"
    )

    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(totp_uri)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf)
    buf.seek(0)

    qr_code_b64 = base64.b64encode(buf.read()).decode()

    # Generate backup codes
    backup_codes = [secrets.token_hex(4) for _ in range(10)]

    # Store secret (encrypted in production)
    # user = db.get(User, current_user.sub)
    # user.two_factor_secret = secret
    # user.recovery_codes = backup_codes
    # db.add(user)
    # db.commit()

    return TwoFactorSetupResponse(
        secret=secret,
        qr_code=f"data:image/png;base64,{qr_code_b64}",
        backup_codes=backup_codes
    )


@router.post("/2fa/verify")
async def verify_two_factor(
    request: TwoFactorVerifyRequest,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Verify two-factor authentication code"""
    import pyotp

    # Get user's secret
    # user = db.get(User, current_user.sub)
    # if not user.two_factor_secret:
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail="Two-factor authentication not set up"
    #     )

    # Fetch TOTP secret from environment variable
    secret = os.environ.get("TOTP_SECRET")
    if not secret:
        raise ValueError("TOTP_SECRET environment variable must be set")

    # Verify code
    totp = pyotp.TOTP(secret)
    if totp.verify(request.code):
        # Enable 2FA
        # user.two_factor_enabled = True
        # db.add(user)
        # db.commit()
        return {"message": "Two-factor authentication enabled"}
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid code"
        )


# Admin routes
@router.get(
    "/users",
    response_model=List[UserResponse],
    dependencies=[Depends(require_role(["admin", "super_admin"]))]
)
async def list_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """List all users (admin only)"""
    # users = db.exec(select(User).offset(skip).limit(limit)).all()
    # return users
    return []


@router.delete(
    "/users/{user_id}",
    dependencies=[Depends(require_role(["admin", "super_admin"]))]
)
async def delete_user(
    user_id: str,
    req: Request,
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete a user (admin only)"""
    # user = db.get(User, user_id)
    # if not user:
    #     raise HTTPException(
    #         status_code=status.HTTP_404_NOT_FOUND,
    #         detail="User not found"
    #     )

    # Soft delete
    # user.status = UserStatus.DELETED
    # db.add(user)

    # Log deletion
    # audit_log = create_audit_log(
    #     current_user.sub,
    #     "user_deletion",
    #     "success",
    #     req,
    #     {"deleted_user_id": user_id}
    # )
    # db.add(audit_log)
    # db.commit()

    return {"message": "User deleted"}