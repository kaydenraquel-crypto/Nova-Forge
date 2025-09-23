"""
Authentication Middleware
FastAPI middleware for JWT authentication and authorization
"""

import time
import logging
from typing import Optional, List, Callable, Any
from functools import wraps

from fastapi import HTTPException, Request, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .jwt_handler import JWTHandler, TokenData, get_jwt_handler
from .models import User, UserRole

logger = logging.getLogger(__name__)

# Security scheme for Swagger UI
security = HTTPBearer()


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """
    Middleware for handling authentication across all requests
    """

    def __init__(
        self,
        app,
        jwt_handler: Optional[JWTHandler] = None,
        exclude_paths: Optional[List[str]] = None
    ):
        super().__init__(app)
        self.jwt_handler = jwt_handler or get_jwt_handler()
        self.exclude_paths = exclude_paths or [
            "/docs",
            "/redoc",
            "/openapi.json",
            "/health",
            "/auth/login",
            "/auth/register",
            "/auth/refresh",
            "/auth/forgot-password",
            "/auth/verify-email"
        ]

    async def dispatch(self, request: Request, call_next):
        """Process each request through authentication"""
        start_time = time.time()

        # Skip authentication for excluded paths
        if self._should_skip_auth(request.url.path):
            response = await call_next(request)
            return response

        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")

        if not auth_header:
            # Check for API key in header
            api_key = request.headers.get("X-API-Key")
            if api_key:
                try:
                    token_data = self.jwt_handler.verify_api_key(api_key)
                    request.state.user = token_data
                    request.state.auth_type = "api_key"
                except ValueError as e:
                    logger.warning(f"Invalid API key: {e}")
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={"detail": "Invalid API key"}
                    )
            else:
                # No authentication provided for protected route
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": "Authentication required"}
                )
        else:
            # Validate Bearer token
            try:
                scheme, token = auth_header.split()
                if scheme.lower() != "bearer":
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={"detail": "Invalid authentication scheme"}
                    )

                token_data = self.jwt_handler.verify_token(token)
                request.state.user = token_data
                request.state.auth_type = "bearer"

            except ValueError as e:
                logger.warning(f"Token validation failed: {e}")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": str(e)}
                )
            except Exception as e:
                logger.error(f"Unexpected auth error: {e}")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": "Authentication failed"}
                )

        # Add request metadata
        request.state.request_id = request.headers.get("X-Request-ID", "")
        request.state.client_ip = request.client.host if request.client else None

        # Process request
        response = await call_next(request)

        # Add response headers
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        response.headers["X-Request-ID"] = request.state.request_id

        return response

    def _should_skip_auth(self, path: str) -> bool:
        """Check if path should skip authentication"""
        for exclude_path in self.exclude_paths:
            if path.startswith(exclude_path):
                return True
        return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware
    """

    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        requests_per_hour: int = 1000
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour

        # In-memory storage (use Redis in production)
        self.request_counts = {}

    async def dispatch(self, request: Request, call_next):
        """Apply rate limiting"""
        # Get client identifier
        client_id = self._get_client_id(request)

        # Check rate limits
        if not self._check_rate_limit(client_id):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after": 60
                },
                headers={"Retry-After": "60"}
            )

        # Process request
        response = await call_next(request)
        return response

    def _get_client_id(self, request: Request) -> str:
        """Get client identifier for rate limiting"""
        # Use user ID if authenticated
        if hasattr(request.state, "user") and request.state.user:
            return f"user:{request.state.user.sub}"

        # Use IP address as fallback
        if request.client:
            return f"ip:{request.client.host}"

        return "unknown"

    def _check_rate_limit(self, client_id: str) -> bool:
        """Check if client has exceeded rate limit"""
        current_time = time.time()
        current_minute = int(current_time / 60)
        current_hour = int(current_time / 3600)

        if client_id not in self.request_counts:
            self.request_counts[client_id] = {
                "minute": current_minute,
                "minute_count": 0,
                "hour": current_hour,
                "hour_count": 0
            }

        client_counts = self.request_counts[client_id]

        # Reset minute counter if needed
        if client_counts["minute"] != current_minute:
            client_counts["minute"] = current_minute
            client_counts["minute_count"] = 0

        # Reset hour counter if needed
        if client_counts["hour"] != current_hour:
            client_counts["hour"] = current_hour
            client_counts["hour_count"] = 0

        # Check limits
        if client_counts["minute_count"] >= self.requests_per_minute:
            return False

        if client_counts["hour_count"] >= self.requests_per_hour:
            return False

        # Increment counters
        client_counts["minute_count"] += 1
        client_counts["hour_count"] += 1

        return True


# Dependency for extracting current user from request
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TokenData:
    """Extract and validate current user from JWT token"""
    jwt_handler = get_jwt_handler()

    try:
        token_data = jwt_handler.verify_token(credentials.credentials)
        return token_data
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )


async def get_current_active_user(
    current_user: TokenData = Depends(get_current_user)
) -> TokenData:
    """Ensure current user is active"""
    # In production, check database for user status
    # For now, just return the token data
    return current_user


# Role-based access control dependencies
def require_role(required_roles: List[str]):
    """Dependency to require specific user roles"""
    async def role_checker(
        current_user: TokenData = Depends(get_current_active_user)
    ) -> TokenData:
        user_role = current_user.role

        if user_role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {required_roles}, current role: {user_role}"
            )

        return current_user

    return role_checker


def require_scopes(required_scopes: List[str]):
    """Dependency to require specific scopes"""
    async def scope_checker(
        current_user: TokenData = Depends(get_current_active_user)
    ) -> TokenData:
        user_scopes = set(current_user.scopes)
        required = set(required_scopes)

        if not required.issubset(user_scopes):
            missing = required - user_scopes
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required scopes: {missing}"
            )

        return current_user

    return scope_checker


# Decorator for protecting routes
def auth_required(
    roles: Optional[List[str]] = None,
    scopes: Optional[List[str]] = None
):
    """Decorator to protect routes with authentication"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # This is primarily for documentation
            # Actual protection happens via FastAPI dependencies
            return await func(*args, **kwargs)

        # Add metadata for documentation
        wrapper._auth_required = True
        wrapper._required_roles = roles
        wrapper._required_scopes = scopes

        return wrapper
    return decorator


class CORSMiddleware(BaseHTTPMiddleware):
    """
    CORS (Cross-Origin Resource Sharing) middleware
    """

    def __init__(
        self,
        app,
        allow_origins: List[str] = ["http://localhost:3000", "http://localhost:3001", "https://localhost:3000", "https://localhost:3001"],
        allow_methods: List[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers: List[str] = ["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"],
        allow_credentials: bool = True,
        max_age: int = 3600
    ):
        super().__init__(app)
        self.allow_origins = allow_origins
        self.allow_methods = allow_methods
        self.allow_headers = allow_headers
        self.allow_credentials = allow_credentials
        self.max_age = max_age

    async def dispatch(self, request: Request, call_next):
        """Handle CORS headers"""
        # Handle preflight requests
        if request.method == "OPTIONS":
            return self._preflight_response(request)

        # Process request
        response = await call_next(request)

        # Add CORS headers
        origin = request.headers.get("origin")
        if origin:
            if self._is_allowed_origin(origin):
                response.headers["Access-Control-Allow-Origin"] = origin
                if self.allow_credentials:
                    response.headers["Access-Control-Allow-Credentials"] = "true"

        return response

    def _is_allowed_origin(self, origin: str) -> bool:
        """Check if origin is allowed"""
        return origin in self.allow_origins

    def _preflight_response(self, request: Request) -> JSONResponse:
        """Create preflight response"""
        headers = {}

        origin = request.headers.get("origin")
        if origin and self._is_allowed_origin(origin):
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Methods"] = ", ".join(self.allow_methods)
            headers["Access-Control-Allow-Headers"] = ", ".join(self.allow_headers)
            headers["Access-Control-Max-Age"] = str(self.max_age)

            if self.allow_credentials:
                headers["Access-Control-Allow-Credentials"] = "true"

        return JSONResponse(
            content={},
            status_code=status.HTTP_200_OK,
            headers=headers
        )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers
    """

    async def dispatch(self, request: Request, call_next):
        """Add security headers to response"""
        response = await call_next(request)

        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for request/response logging
    """

    async def dispatch(self, request: Request, call_next):
        """Log request and response details"""
        # Log request
        logger.info(
            f"Request: {request.method} {request.url.path}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "query": str(request.query_params),
                "client": request.client.host if request.client else None,
                "user": getattr(request.state, "user", None)
            }
        )

        # Process request
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time

        # Log response
        logger.info(
            f"Response: {response.status_code} ({process_time:.3f}s)",
            extra={
                "status_code": response.status_code,
                "process_time": process_time,
                "path": request.url.path
            }
        )

        return response


# Utility functions for auth context
def get_auth_context(request: Request) -> Optional[TokenData]:
    """Get authentication context from request"""
    if hasattr(request.state, "user"):
        return request.state.user
    return None


def is_authenticated(request: Request) -> bool:
    """Check if request is authenticated"""
    return get_auth_context(request) is not None


def has_role(request: Request, role: str) -> bool:
    """Check if user has specific role"""
    auth_context = get_auth_context(request)
    if auth_context:
        return auth_context.role == role
    return False


def has_scope(request: Request, scope: str) -> bool:
    """Check if user has specific scope"""
    auth_context = get_auth_context(request)
    if auth_context:
        return scope in auth_context.scopes
    return False