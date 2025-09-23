#!/usr/bin/env python3
"""
API Security Headers Implementation for Nova Forge
Security Engineering Agent - Critical Security Fixes Phase 3 Prep

Implements comprehensive security headers and middleware for API endpoints
to protect against common web vulnerabilities and attacks.
"""

import time
import uuid
import logging
from typing import Dict, List, Optional, Callable, Any
from functools import wraps
from datetime import datetime, timedelta
import hashlib
import secrets
from dataclasses import dataclass
from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.middleware.base import BaseHTTPMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
import jwt

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class SecurityConfig:
    """Configuration for security headers and policies."""
    # HSTS configuration
    hsts_max_age: int = 31536000  # 1 year
    hsts_include_subdomains: bool = True
    hsts_preload: bool = True

    # CSP configuration
    csp_default_src: List[str] = None
    csp_script_src: List[str] = None
    csp_style_src: List[str] = None
    csp_img_src: List[str] = None
    csp_connect_src: List[str] = None
    csp_font_src: List[str] = None
    csp_object_src: List[str] = None
    csp_media_src: List[str] = None
    csp_frame_src: List[str] = None
    csp_report_uri: Optional[str] = None

    # Rate limiting
    rate_limit_requests_per_minute: int = 100
    rate_limit_burst: int = 200

    # CORS configuration
    cors_allow_origins: List[str] = None
    cors_allow_methods: List[str] = None
    cors_allow_headers: List[str] = None
    cors_expose_headers: List[str] = None
    cors_allow_credentials: bool = False
    cors_max_age: int = 86400

    # Trusted hosts
    trusted_hosts: List[str] = None

    # Feature policy
    feature_policy_camera: str = "'none'"
    feature_policy_microphone: str = "'none'"
    feature_policy_geolocation: str = "'none'"
    feature_policy_payment: str = "'none'"

    def __post_init__(self):
        """Set default values for list fields."""
        if self.csp_default_src is None:
            self.csp_default_src = ["'self'"]
        if self.csp_script_src is None:
            self.csp_script_src = ["'self'", "'unsafe-inline'"]
        if self.csp_style_src is None:
            self.csp_style_src = ["'self'", "'unsafe-inline'"]
        if self.csp_img_src is None:
            self.csp_img_src = ["'self'", "data:", "https:"]
        if self.csp_connect_src is None:
            self.csp_connect_src = ["'self'"]
        if self.csp_font_src is None:
            self.csp_font_src = ["'self'", "https:", "data:"]
        if self.csp_object_src is None:
            self.csp_object_src = ["'none'"]
        if self.csp_media_src is None:
            self.csp_media_src = ["'self'"]
        if self.csp_frame_src is None:
            self.csp_frame_src = ["'none'"]

        if self.cors_allow_origins is None:
            self.cors_allow_origins = []
        if self.cors_allow_methods is None:
            self.cors_allow_methods = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
        if self.cors_allow_headers is None:
            self.cors_allow_headers = ["*"]
        if self.cors_expose_headers is None:
            self.cors_expose_headers = []

        if self.trusted_hosts is None:
            self.trusted_hosts = ["localhost", "127.0.0.1", "*.nova-forge.com"]

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware for adding security headers to all responses."""

    def __init__(self, app, config: SecurityConfig):
        super().__init__(app)
        self.config = config

    async def dispatch(self, request: Request, call_next):
        """Add security headers to response."""
        response = await call_next(request)

        # Security headers
        self._add_security_headers(response)

        # Request ID for tracing
        request_id = str(uuid.uuid4())
        response.headers["X-Request-ID"] = request_id

        # Server information (obscured)
        response.headers["Server"] = "Nova-Forge"

        return response

    def _add_security_headers(self, response: Response) -> None:
        """Add all security headers to the response."""

        # Strict Transport Security
        if self.config.hsts_max_age > 0:
            hsts_value = f"max-age={self.config.hsts_max_age}"
            if self.config.hsts_include_subdomains:
                hsts_value += "; includeSubDomains"
            if self.config.hsts_preload:
                hsts_value += "; preload"
            response.headers["Strict-Transport-Security"] = hsts_value

        # Content Security Policy
        csp_directives = []
        csp_directives.append(f"default-src {' '.join(self.config.csp_default_src)}")
        csp_directives.append(f"script-src {' '.join(self.config.csp_script_src)}")
        csp_directives.append(f"style-src {' '.join(self.config.csp_style_src)}")
        csp_directives.append(f"img-src {' '.join(self.config.csp_img_src)}")
        csp_directives.append(f"connect-src {' '.join(self.config.csp_connect_src)}")
        csp_directives.append(f"font-src {' '.join(self.config.csp_font_src)}")
        csp_directives.append(f"object-src {' '.join(self.config.csp_object_src)}")
        csp_directives.append(f"media-src {' '.join(self.config.csp_media_src)}")
        csp_directives.append(f"frame-src {' '.join(self.config.csp_frame_src)}")

        if self.config.csp_report_uri:
            csp_directives.append(f"report-uri {self.config.csp_report_uri}")

        response.headers["Content-Security-Policy"] = "; ".join(csp_directives)

        # X-Frame-Options
        response.headers["X-Frame-Options"] = "DENY"

        # X-Content-Type-Options
        response.headers["X-Content-Type-Options"] = "nosniff"

        # X-XSS-Protection
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer Policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Feature Policy / Permissions Policy
        feature_policies = [
            f"camera={self.config.feature_policy_camera}",
            f"microphone={self.config.feature_policy_microphone}",
            f"geolocation={self.config.feature_policy_geolocation}",
            f"payment={self.config.feature_policy_payment}",
        ]
        response.headers["Permissions-Policy"] = ", ".join(feature_policies)

        # Cross-Origin Resource Policy
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"

        # Cross-Origin-Embedder-Policy
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"

        # Cross-Origin-Opener-Policy
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"

        # Cache Control for sensitive endpoints
        if hasattr(response, 'url') and any(sensitive in str(response.url) for sensitive in ['/auth', '/api', '/admin']):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware using sliding window."""

    def __init__(self, app, config: SecurityConfig):
        super().__init__(app)
        self.config = config
        self.requests = {}  # In production, use Redis or similar
        self.cleanup_interval = 300  # 5 minutes
        self.last_cleanup = time.time()

    async def dispatch(self, request: Request, call_next):
        """Apply rate limiting."""
        client_ip = self._get_client_ip(request)

        # Clean up old entries periodically
        if time.time() - self.last_cleanup > self.cleanup_interval:
            self._cleanup_old_requests()
            self.last_cleanup = time.time()

        # Check rate limit
        if self._is_rate_limited(client_ip):
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "message": "Too many requests. Please try again later.",
                    "retry_after": 60
                },
                headers={"Retry-After": "60"}
            )

        # Record request
        self._record_request(client_ip)

        response = await call_next(request)

        # Add rate limit headers
        remaining = max(0, self.config.rate_limit_requests_per_minute -
                       len(self.requests.get(client_ip, [])))
        response.headers["X-RateLimit-Limit"] = str(self.config.rate_limit_requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + 60)

        return response

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address."""
        # Check for forwarded headers (behind proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        return request.client.host if request.client else "unknown"

    def _is_rate_limited(self, client_ip: str) -> bool:
        """Check if client is rate limited."""
        now = time.time()
        window_start = now - 60  # 1 minute window

        if client_ip not in self.requests:
            return False

        # Count requests in the last minute
        recent_requests = [
            req_time for req_time in self.requests[client_ip]
            if req_time > window_start
        ]

        return len(recent_requests) >= self.config.rate_limit_requests_per_minute

    def _record_request(self, client_ip: str) -> None:
        """Record a request timestamp."""
        now = time.time()

        if client_ip not in self.requests:
            self.requests[client_ip] = []

        self.requests[client_ip].append(now)

    def _cleanup_old_requests(self) -> None:
        """Remove old request records."""
        cutoff = time.time() - 3600  # 1 hour ago

        for client_ip in list(self.requests.keys()):
            self.requests[client_ip] = [
                req_time for req_time in self.requests[client_ip]
                if req_time > cutoff
            ]

            # Remove empty entries
            if not self.requests[client_ip]:
                del self.requests[client_ip]

class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    """CSRF protection middleware."""

    def __init__(self, app, secret_key: str):
        super().__init__(app)
        self.secret_key = secret_key

    async def dispatch(self, request: Request, call_next):
        """Apply CSRF protection."""
        # Skip CSRF for safe methods and API endpoints with proper auth
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            response = await call_next(request)
            # Add CSRF token to response for forms
            if "text/html" in request.headers.get("accept", ""):
                csrf_token = self._generate_csrf_token()
                response.headers["X-CSRF-Token"] = csrf_token
            return response

        # Check CSRF token for state-changing operations
        if not self._validate_csrf_token(request):
            return JSONResponse(
                status_code=403,
                content={
                    "error": "CSRF token validation failed",
                    "message": "Invalid or missing CSRF token"
                }
            )

        return await call_next(request)

    def _generate_csrf_token(self) -> str:
        """Generate a CSRF token."""
        timestamp = str(int(time.time()))
        random_value = secrets.token_hex(16)

        # Create HMAC signature
        message = f"{timestamp}:{random_value}"
        signature = hashlib.hmac_sha256(
            self.secret_key.encode(),
            message.encode()
        ).hexdigest()

        return f"{timestamp}:{random_value}:{signature}"

    def _validate_csrf_token(self, request: Request) -> bool:
        """Validate CSRF token."""
        # Get token from header or form data
        token = request.headers.get("X-CSRF-Token")
        if not token and hasattr(request, 'form'):
            form_data = getattr(request, 'form', {})
            token = form_data.get("csrf_token")

        if not token:
            return False

        try:
            parts = token.split(":")
            if len(parts) != 3:
                return False

            timestamp, random_value, signature = parts

            # Check token age (max 1 hour)
            token_time = int(timestamp)
            if time.time() - token_time > 3600:
                return False

            # Verify signature
            message = f"{timestamp}:{random_value}"
            expected_signature = hashlib.hmac_sha256(
                self.secret_key.encode(),
                message.encode()
            ).hexdigest()

            return secrets.compare_digest(signature, expected_signature)

        except (ValueError, TypeError):
            return False

class SecurityAuditMiddleware(BaseHTTPMiddleware):
    """Security audit and monitoring middleware."""

    def __init__(self, app):
        super().__init__(app)
        self.suspicious_patterns = [
            r'<script[^>]*>.*?</script>',  # XSS attempts
            r'union\s+select',  # SQL injection
            r'\.\./',  # Path traversal
            r'<iframe[^>]*>.*?</iframe>',  # Iframe injection
            r'javascript:',  # JavaScript URL schemes
            r'data:text/html',  # Data URL attacks
        ]

    async def dispatch(self, request: Request, call_next):
        """Monitor for security threats."""
        start_time = time.time()

        # Log request details
        self._log_request(request)

        # Check for suspicious patterns
        if self._contains_suspicious_content(request):
            logger.warning(f"Suspicious request detected from {request.client.host}")
            return JSONResponse(
                status_code=400,
                content={"error": "Request blocked by security filter"}
            )

        response = await call_next(request)

        # Log response details
        duration = time.time() - start_time
        self._log_response(request, response, duration)

        return response

    def _log_request(self, request: Request) -> None:
        """Log request for security monitoring."""
        logger.info(
            f"Request: {request.method} {request.url.path} "
            f"from {request.client.host if request.client else 'unknown'} "
            f"User-Agent: {request.headers.get('user-agent', 'unknown')}"
        )

    def _log_response(self, request: Request, response: Response, duration: float) -> None:
        """Log response for security monitoring."""
        logger.info(
            f"Response: {response.status_code} for {request.method} {request.url.path} "
            f"in {duration:.3f}s"
        )

    def _contains_suspicious_content(self, request: Request) -> bool:
        """Check if request contains suspicious patterns."""
        import re

        # Check URL path
        path = str(request.url.path)
        for pattern in self.suspicious_patterns:
            if re.search(pattern, path, re.IGNORECASE):
                return True

        # Check query parameters
        query = str(request.url.query)
        for pattern in self.suspicious_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                return True

        # Check user agent for known bad patterns
        user_agent = request.headers.get("user-agent", "").lower()
        bad_user_agents = ["sqlmap", "nmap", "nikto", "burp", "zap"]
        if any(bad_ua in user_agent for bad_ua in bad_user_agents):
            return True

        return False

def create_secure_app(config: SecurityConfig, secret_key: str) -> FastAPI:
    """Create a FastAPI app with all security middleware configured."""

    app = FastAPI(
        title="Nova Forge API",
        description="Secure API for Nova Forge platform",
        version="1.0.0",
        docs_url="/docs" if config.trusted_hosts else None,  # Disable docs in production
        redoc_url="/redoc" if config.trusted_hosts else None
    )

    # Add trusted host middleware first
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=config.trusted_hosts
    )

    # Add CORS middleware
    if config.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.cors_allow_origins,
            allow_credentials=config.cors_allow_credentials,
            allow_methods=config.cors_allow_methods,
            allow_headers=config.cors_allow_headers,
            expose_headers=config.cors_expose_headers,
            max_age=config.cors_max_age,
        )

    # Add custom security middleware
    app.add_middleware(SecurityAuditMiddleware)
    app.add_middleware(CSRFProtectionMiddleware, secret_key=secret_key)
    app.add_middleware(RateLimitMiddleware, config=config)
    app.add_middleware(SecurityHeadersMiddleware, config=config)

    return app

# Security decorators for additional protection
def require_https(func: Callable) -> Callable:
    """Decorator to require HTTPS for sensitive endpoints."""
    @wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        if request.url.scheme != "https" and not request.url.hostname in ["localhost", "127.0.0.1"]:
            raise HTTPException(
                status_code=403,
                detail="HTTPS required for this endpoint"
            )
        return await func(request, *args, **kwargs)
    return wrapper

def validate_content_type(allowed_types: List[str]):
    """Decorator to validate request content type."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            content_type = request.headers.get("content-type", "")
            if not any(allowed_type in content_type for allowed_type in allowed_types):
                raise HTTPException(
                    status_code=415,
                    detail=f"Unsupported content type. Allowed: {', '.join(allowed_types)}"
                )
            return await func(request, *args, **kwargs)
        return wrapper
    return decorator

def check_request_size(max_size_mb: int = 10):
    """Decorator to check request body size."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            content_length = request.headers.get("content-length")
            if content_length:
                size_mb = int(content_length) / (1024 * 1024)
                if size_mb > max_size_mb:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Request too large. Maximum size: {max_size_mb}MB"
                    )
            return await func(request, *args, **kwargs)
        return wrapper
    return decorator

# Example usage
if __name__ == "__main__":
    import uvicorn

    # Configuration for production
    config = SecurityConfig(
        hsts_max_age=31536000,
        hsts_include_subdomains=True,
        hsts_preload=True,
        cors_allow_origins=["https://nova-forge.com", "https://app.nova-forge.com"],
        cors_allow_credentials=True,
        trusted_hosts=["nova-forge.com", "*.nova-forge.com"],
        rate_limit_requests_per_minute=60
    )

    secret_key = "your-secret-key-here"  # Get from environment
    app = create_secure_app(config, secret_key)

    @app.get("/")
    @require_https
    async def root(request: Request):
        return {"message": "Nova Forge API", "secure": True}

    @app.post("/api/data")
    @require_https
    @validate_content_type(["application/json"])
    @check_request_size(max_size_mb=5)
    async def create_data(request: Request):
        return {"status": "created"}

    # Run the application
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        ssl_keyfile="path/to/key.pem",
        ssl_certfile="path/to/cert.pem"
    )