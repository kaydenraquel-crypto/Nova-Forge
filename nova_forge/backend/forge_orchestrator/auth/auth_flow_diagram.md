# JWT Authentication Flow Documentation

## Overview

The Nova Forge authentication system implements a comprehensive JWT-based authentication with refresh tokens, supporting multiple authentication providers, role-based access control (RBAC), and advanced security features.

## Architecture Components

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client Applications                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │  Web UI  │  │   CLI    │  │   API    │  │  Mobile  │       │
│  └─────┬────┘  └─────┬────┘  └─────┬────┘  └─────┬────┘       │
│        │              │              │              │             │
└────────┼──────────────┼──────────────┼──────────────┼───────────┘
         │              │              │              │
         ▼              ▼              ▼              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Authentication Gateway                        │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  JWT Authentication Layer                  │  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐        │  │
│  │  │   Login    │  │  Refresh   │  │   Verify   │        │  │
│  │  └────────────┘  └────────────┘  └────────────┘        │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                    Middleware Stack                       │  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐        │  │
│  │  │    Auth    │  │ Rate Limit │  │    CORS    │        │  │
│  │  └────────────┘  └────────────┘  └────────────┘        │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Storage Layer                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  PostgreSQL  │  │    Redis     │  │   Vault      │          │
│  │   (Users)    │  │  (Sessions)  │  │  (Secrets)   │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└─────────────────────────────────────────────────────────────────┘
```

## Authentication Flows

### 1. User Registration Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Auth API
    participant D as Database
    participant E as Email Service

    U->>C: Fill registration form
    C->>A: POST /auth/register
    A->>A: Validate input
    A->>A: Hash password
    A->>D: Check existing user
    D-->>A: User not found
    A->>D: Create new user
    A->>E: Send verification email
    E-->>U: Verification email
    A-->>C: Registration successful
    C-->>U: Show success message
```

### 2. Login Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Auth API
    participant J as JWT Handler
    participant D as Database

    U->>C: Enter credentials
    C->>A: POST /auth/login
    A->>D: Find user
    D-->>A: User data
    A->>A: Verify password
    A->>J: Create token pair
    J-->>A: Access + Refresh tokens
    A->>D: Store refresh token
    A->>D: Create session
    A->>D: Log audit event
    A-->>C: Tokens + User info
    C->>C: Store tokens
    C-->>U: Login successful
```

### 3. Token Refresh Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth API
    participant J as JWT Handler
    participant D as Database
    participant B as Blacklist

    C->>A: POST /auth/refresh
    Note right of C: Refresh token in body
    A->>J: Verify refresh token
    J->>B: Check blacklist
    B-->>J: Not blacklisted
    J->>J: Validate claims
    J->>A: Token valid
    A->>J: Create new token pair
    J-->>A: New tokens
    A->>D: Store new refresh token
    A->>D: Revoke old token
    A-->>C: New token pair
    C->>C: Update stored tokens
```

### 4. Protected Request Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant M as Middleware
    participant J as JWT Handler
    participant A as API Endpoint
    participant D as Database

    C->>M: Request with Bearer token
    M->>J: Verify access token
    J->>J: Check expiration
    J->>J: Validate signature
    J-->>M: Token valid + Claims
    M->>M: Check permissions
    M->>A: Forward request + User context
    A->>D: Perform operation
    D-->>A: Result
    A-->>M: Response
    M-->>C: Final response
```

## Token Structure

### Access Token (JWT)

```json
{
  "header": {
    "alg": "HS256",
    "typ": "JWT"
  },
  "payload": {
    "sub": "user_id",
    "username": "john_doe",
    "email": "john@example.com",
    "role": "user",
    "scopes": ["read", "write"],
    "session_id": "session_123",
    "exp": 1234567890,
    "iat": 1234567800,
    "iss": "nova-forge",
    "aud": ["nova-forge-api"],
    "jti": "token_id"
  },
  "signature": "..."
}
```

### Refresh Token

- Longer expiration (30 days default)
- Separate secret key for signing
- Tracked in database for revocation
- Limited reuse count for security

## Security Features

### 1. Token Security

- **Short-lived Access Tokens**: 30 minutes default expiration
- **Refresh Token Rotation**: New refresh token issued on each refresh
- **Token Blacklisting**: Immediate revocation support
- **JTI Tracking**: Unique identifier for each token
- **Separate Secrets**: Different keys for access and refresh tokens

### 2. Password Security

- **Bcrypt Hashing**: Secure password storage
- **Password Complexity**: Minimum 8 characters, configurable rules
- **Password History**: Prevent reuse of recent passwords
- **Reset Tokens**: Short-lived, single-use tokens

### 3. Session Management

- **Multi-device Support**: Track sessions per device
- **Session Termination**: Users can view and terminate sessions
- **Activity Tracking**: Last activity timestamp
- **IP and User Agent**: Track session metadata

### 4. Rate Limiting

```python
# Per-minute and per-hour limits
rate_limits = {
    "login": "5/minute",
    "register": "3/minute",
    "password_reset": "3/hour",
    "api_general": "60/minute"
}
```

### 5. Audit Logging

All security-relevant events are logged:
- Login attempts (success/failure)
- Password changes
- Token refreshes
- Permission changes
- Account modifications

## Role-Based Access Control (RBAC)

### Role Hierarchy

```
super_admin
    │
    ├── admin
    │   │
    │   ├── operator
    │   │   │
    │   │   ├── developer
    │   │   │   │
    │   │   │   └── viewer
    │   │   │       │
    │   │   │       └── user
```

### Permission Matrix

| Role | User Mgmt | Task Mgmt | Agent Control | System Config |
|------|-----------|-----------|---------------|---------------|
| super_admin | ✅ Full | ✅ Full | ✅ Full | ✅ Full |
| admin | ✅ Full | ✅ Full | ✅ Full | ❌ |
| operator | ❌ | ✅ Create/Update | ✅ Execute | ❌ |
| developer | ❌ | ✅ Read | ✅ Read | ❌ |
| viewer | ❌ | ✅ Read | ✅ Read | ❌ |
| user | ❌ | ❌ | ❌ | ❌ |

### Scope-Based Permissions

```python
# Fine-grained permissions
scopes = [
    "user:read",
    "user:write",
    "user:delete",
    "task:create",
    "task:read",
    "task:update",
    "task:delete",
    "agent:execute",
    "agent:configure",
    "system:admin"
]
```

## OAuth 2.0 Integration

### Supported Providers

1. **Google OAuth**
2. **GitHub OAuth**
3. **Microsoft OAuth**
4. **LDAP/Active Directory**

### OAuth Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Auth API
    participant O as OAuth Provider
    participant D as Database

    U->>C: Click "Login with Provider"
    C->>A: GET /auth/oauth/provider
    A->>A: Generate state token
    A->>D: Store state
    A-->>C: Redirect URL
    C->>O: Redirect to provider
    U->>O: Authorize
    O-->>C: Callback with code
    C->>A: POST /auth/oauth/callback
    A->>A: Verify state
    A->>O: Exchange code for token
    O-->>A: Access token + User info
    A->>D: Find or create user
    A->>A: Generate JWT tokens
    A-->>C: JWT tokens
    C-->>U: Login successful
```

## Two-Factor Authentication (2FA)

### Setup Flow

1. User requests 2FA setup
2. System generates TOTP secret
3. QR code generated for authenticator apps
4. Backup codes generated
5. User verifies with code
6. 2FA enabled on account

### Login with 2FA

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Auth API
    participant T as TOTP Validator

    U->>C: Username + Password
    C->>A: POST /auth/login
    A->>A: Verify credentials
    A-->>C: 2FA required
    C->>U: Request 2FA code
    U->>C: Enter TOTP code
    C->>A: POST /auth/2fa/verify
    A->>T: Validate TOTP
    T-->>A: Code valid
    A->>A: Generate tokens
    A-->>C: JWT tokens
    C-->>U: Login successful
```

## API Endpoints

### Public Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | User registration |
| POST | `/auth/login` | User login |
| POST | `/auth/refresh` | Refresh tokens |
| POST | `/auth/forgot-password` | Request password reset |
| POST | `/auth/reset-password` | Reset password with token |
| POST | `/auth/verify-email` | Verify email address |
| GET | `/auth/oauth/{provider}` | Initiate OAuth flow |
| POST | `/auth/oauth/callback` | OAuth callback |

### Protected Endpoints

| Method | Endpoint | Description | Required Role |
|--------|----------|-------------|---------------|
| POST | `/auth/logout` | Logout user | Any |
| GET | `/auth/me` | Get current user | Any |
| PUT | `/auth/me` | Update current user | Any |
| POST | `/auth/change-password` | Change password | Any |
| GET | `/auth/sessions` | List user sessions | Any |
| DELETE | `/auth/sessions/{id}` | Terminate session | Any |
| POST | `/auth/2fa/setup` | Setup 2FA | Any |
| POST | `/auth/2fa/verify` | Verify 2FA code | Any |
| GET | `/auth/users` | List all users | Admin |
| DELETE | `/auth/users/{id}` | Delete user | Admin |

## Error Handling

### Standard Error Responses

```json
{
  "status_code": 401,
  "detail": "Invalid credentials",
  "type": "authentication_error",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Error Codes

| Code | Type | Description |
|------|------|-------------|
| 400 | `validation_error` | Invalid input data |
| 401 | `authentication_error` | Invalid credentials or token |
| 403 | `authorization_error` | Insufficient permissions |
| 404 | `not_found` | Resource not found |
| 409 | `conflict` | Resource already exists |
| 429 | `rate_limit_exceeded` | Too many requests |
| 500 | `internal_error` | Server error |

## Security Best Practices

### 1. Token Storage (Client-side)

```javascript
// Recommended: Store in memory + httpOnly cookies
class TokenManager {
  constructor() {
    this.accessToken = null;
    // Refresh token in httpOnly cookie
  }

  setAccessToken(token) {
    this.accessToken = token;
  }

  getAccessToken() {
    return this.accessToken;
  }

  clearTokens() {
    this.accessToken = null;
    // Server clears httpOnly cookie
  }
}
```

### 2. Request Interceptors

```javascript
// Auto-refresh on 401
axios.interceptors.response.use(
  response => response,
  async error => {
    if (error.response?.status === 401) {
      const newTokens = await refreshTokens();
      if (newTokens) {
        return axios.request(error.config);
      }
    }
    return Promise.reject(error);
  }
);
```

### 3. Security Headers

```python
# Required security headers
headers = {
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Content-Security-Policy": "default-src 'self'"
}
```

## Monitoring and Alerting

### Key Metrics

1. **Authentication Metrics**
   - Login success/failure rate
   - Token refresh rate
   - Average session duration

2. **Security Metrics**
   - Failed login attempts
   - Suspicious activity patterns
   - Token revocation rate

3. **Performance Metrics**
   - Auth endpoint latency
   - Token generation time
   - Database query time

### Alert Conditions

- Multiple failed login attempts from same IP
- Unusual token refresh patterns
- Expired token usage attempts
- Privilege escalation attempts

## Migration and Deployment

### Environment Variables

```env
# JWT Configuration
JWT_SECRET_KEY=your-secret-key
JWT_REFRESH_SECRET_KEY=your-refresh-secret
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=30

# OAuth Providers
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-secret
GITHUB_CLIENT_ID=your-github-client-id
GITHUB_CLIENT_SECRET=your-github-secret

# Security Settings
REQUIRE_EMAIL_VERIFICATION=true
ENABLE_TOKEN_BLACKLIST=true
MAX_LOGIN_ATTEMPTS=5
LOCKOUT_DURATION_MINUTES=15
```

### Database Schema

```sql
-- Core tables
CREATE TABLE users (
    id UUID PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255),
    role VARCHAR(50),
    status VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE refresh_tokens (
    id UUID PRIMARY KEY,
    token_hash VARCHAR(255) UNIQUE NOT NULL,
    user_id UUID REFERENCES users(id),
    expires_at TIMESTAMP NOT NULL,
    revoked BOOLEAN DEFAULT FALSE
);

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY,
    session_id VARCHAR(255) UNIQUE NOT NULL,
    user_id UUID REFERENCES users(id),
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    action VARCHAR(100),
    status VARCHAR(50),
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT NOW()
);
```

## Conclusion

The Nova Forge authentication system provides a robust, secure, and scalable solution for managing user authentication and authorization. With support for JWT tokens, refresh tokens, OAuth integration, 2FA, and comprehensive security features, it ensures both security and usability for all types of client applications.