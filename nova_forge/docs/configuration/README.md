# Nova Forge Configuration System

Nova Forge uses a simplified YAML-based configuration system that reduces complexity from 50+ environment variables to a clean, self-documenting configuration file.

## Overview

The new configuration system provides:
- **Single source of truth**: All configuration in `nova_forge_config.yml`
- **Environment-specific overrides**: Automatic dev/staging/prod configurations
- **Environment variable support**: Any setting can be overridden via `FORGE_*` variables
- **Self-documenting**: Clear structure with comments and examples
- **Development-friendly**: Sensible defaults for quick setup

## Quick Start

### 1. For New Installations

```bash
# Copy the template configuration
cp nova_forge_config.yml my_config.yml

# Edit the configuration (optional - defaults work for development)
# Set any secrets via environment variables:
export FORGE_JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export FORGE_JWT_REFRESH_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"

# Start Nova Forge
cd backend/forge_orchestrator
python -m uvicorn forge_orchestrator.app:app --reload
```

### 2. For Existing Installations (Migration)

```bash
# Run the migration script to convert from .env files
python scripts/migrate_config_to_yaml.py

# Review the generated configuration
cat nova_forge_config.yml
cat migration_report.md

# Set required environment variables for secrets
export JWT_SECRET_KEY="your_existing_jwt_secret"
export JWT_REFRESH_SECRET_KEY="your_existing_refresh_secret"

# Test the new configuration
python -c "from forge_orchestrator.config_yaml import get_config; print('✓ Configuration loaded successfully')"
```

## Configuration Structure

The configuration is organized into logical sections:

```yaml
# nova_forge_config.yml
environment:          # Application environment settings
database:            # Database connection and pool settings
redis:               # Redis caching and session storage
authentication:      # JWT and user authentication
connectors:          # AI CLI integration (Claude, Codex, etc.)
langgraph:          # Workflow engine configuration
observability:      # OpenTelemetry monitoring
security:           # Security features and rate limiting
external_services:  # Email, SMS, LLM providers
bootstrap:          # Initial admin user setup
```

## Environment-Specific Configuration

The system automatically applies environment-specific overrides:

### Development Environment
- SQLite database (no setup required)
- No Redis required (in-memory fallback)
- Relaxed security settings
- Detailed logging and tracing
- Simplified password requirements

### Production Environment
- PostgreSQL database required
- Redis required for sessions and rate limiting
- Full security features enabled
- Reduced tracing overhead
- Strong password requirements

## Environment Variable Overrides

Any configuration setting can be overridden using environment variables with the `FORGE_` prefix:

```bash
# Override database URL
export FORGE_DATABASE_URL="postgresql://user:pass@host:5432/database"

# Override Redis URL
export FORGE_REDIS_URL="redis://localhost:6379/0"

# Override JWT secrets (required for production)
export FORGE_JWT_SECRET_KEY="your-32-plus-character-secret-key"
export FORGE_JWT_REFRESH_SECRET_KEY="your-32-plus-character-refresh-key"

# Override connector commands
export FORGE_CONNECTOR_CLAUDE_CMD="claude --dangerously-skip-permissions"
export FORGE_CONNECTOR_CODEX_CMD="codex"

# Override security settings
export FORGE_SECURITY_ENABLED="true"
export FORGE_RATE_LIMITING_ENABLED="true"
```

## Migration from Environment Variables

If you're migrating from the old .env system, use the migration script:

```bash
# Automatic migration with report
python scripts/migrate_config_to_yaml.py

# Dry run to preview changes
python scripts/migrate_config_to_yaml.py --dry-run

# Custom output location
python scripts/migrate_config_to_yaml.py --output /path/to/config.yml
```

The migration script will:
1. Scan all `.env` files in your project
2. Convert supported variables to YAML structure
3. Identify secrets that need manual environment variable setup
4. Generate a detailed migration report
5. Provide next steps for completing the migration

## Development Configuration

For development, minimal configuration is needed:

```yaml
# Minimal development config
environment:
  name: development

# All other settings use sensible defaults:
# - SQLite database (no setup required)
# - No Redis (uses fallback)
# - Relaxed security
# - Mock connectors if AI CLIs not available
```

## Production Configuration

Production requires additional security configuration:

```yaml
environment:
  name: production
  debug: false

database:
  url: "postgresql://user:password@host:5432/nova_forge"

redis:
  url: "redis://localhost:6379/0"

# Secrets must be set via environment variables:
# FORGE_JWT_SECRET_KEY
# FORGE_JWT_REFRESH_SECRET_KEY
# FORGE_DATABASE_PASSWORD (if separate)
# FORGE_REDIS_PASSWORD (if required)
```

## Configuration Validation

The configuration system includes comprehensive validation:

```python
from forge_orchestrator.config_yaml import get_config

# Load and validate configuration
try:
    config = get_config()
    print("✓ Configuration is valid")
except ValueError as e:
    print(f"✗ Configuration error: {e}")
```

Common validation checks:
- JWT secrets are at least 32 characters in production
- Database URLs are valid
- Redis connections are working (if configured)
- Required AI CLI commands are available
- Email settings are complete (if email enabled)

## Hot Reload in Development

Configuration supports hot reload for development:

```python
from forge_orchestrator.config_yaml import reload_config

# Reload configuration from file
config = reload_config()
```

## Security Best Practices

1. **Never commit secrets to version control**
   - Use environment variables for all secrets
   - Use the provided secret generation commands

2. **Use strong secrets in production**
   ```bash
   # Generate secure JWT secrets
   export FORGE_JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
   export FORGE_JWT_REFRESH_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
   ```

3. **Enable security features in production**
   - Set `environment.name: production`
   - Configure Redis for persistent rate limiting
   - Use PostgreSQL instead of SQLite

4. **Validate your configuration**
   ```bash
   # Test configuration loading
   python -c "from forge_orchestrator.config_yaml import get_config; get_config()"
   ```

## Troubleshooting

### Configuration Not Loading
```bash
# Check if config file exists
ls -la nova_forge_config.yml

# Test configuration loading
python -c "from forge_orchestrator.config_yaml import get_config; print(get_config().environment.name)"
```

### Environment Variables Not Working
```bash
# Check environment variable format
echo $FORGE_DATABASE_URL

# Test override
FORGE_DATABASE_URL="sqlite:///test.db" python -c "from forge_orchestrator.config_yaml import get_config; print(get_config().database.url)"
```

### Migration Issues
```bash
# Run migration with verbose output
python scripts/migrate_config_to_yaml.py --dry-run

# Check migration report
cat migration_report.md
```

### JWT Secret Issues
```bash
# Generate proper secrets
python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))"
python -c "import secrets; print('JWT_REFRESH_SECRET_KEY=' + secrets.token_urlsafe(32))"

# Test JWT configuration
python -c "from forge_orchestrator.config_yaml import get_config; c=get_config(); print(f'JWT secret length: {len(c.authentication.jwt.secret_key)}')"
```

## Advanced Configuration

### Custom Configuration File Location

```python
from forge_orchestrator.config_yaml import NovaForgeConfigLoader

# Load from custom location
config = NovaForgeConfigLoader.load_config("/path/to/custom_config.yml")
```

### Programmatic Configuration

```python
from forge_orchestrator.config_yaml import NovaForgeConfig, DatabaseConfig

# Create configuration programmatically
config = NovaForgeConfig(
    database=DatabaseConfig(url="postgresql://..."),
    # ... other settings
)
```

### Environment-Specific Files

You can maintain separate configuration files:

```bash
# Development
cp nova_forge_config.yml nova_forge_config_dev.yml

# Production
cp nova_forge_config.yml nova_forge_config_prod.yml

# Load specific config
export NOVA_FORGE_CONFIG="nova_forge_config_prod.yml"
```