# Nova Forge GitHub Actions Workflows

This directory contains comprehensive CI/CD workflows for the Nova Forge AI orchestration platform.

## Workflow Overview

### Core Workflows

#### 🔨 `ci.yml` - Continuous Integration
**Triggers:** PR to main/develop, push to main/develop  
**Purpose:** Comprehensive code quality, testing, and security checks

**Jobs:**
- **Code Quality:** Ruff linting, formatting, MyPy type checking
- **Backend Tests:** Unit tests with PostgreSQL + Redis services (Python 3.11, 3.12)
- **Frontend Tests:** ESLint, type checking, build verification
- **Integration Tests:** End-to-end API testing
- **Security Scanning:** Safety, Bandit, Semgrep vulnerability scans
- **Build & Package:** Docker image build with Trivy security scanning

**Key Features:**
- Matrix testing across Python versions
- Database migration testing
- 80% code coverage requirement
- Parallel job execution for speed
- Comprehensive artifact collection

---

#### 🚀 `cd-dev.yml` - Development Deployment
**Triggers:** Push to develop branch  
**Purpose:** Automated deployment to development environment

**Jobs:**
- **CI Gate:** Runs full CI pipeline first
- **Build & Push:** Docker image to GitHub Container Registry
- **Deploy:** Kubernetes deployment with Kustomize overlays
- **Smoke Tests:** Health and API endpoint verification
- **Post-Deploy Tests:** Integration and light load testing
- **Rollback:** Automatic rollback on failure

**Environment:** `development`  
**URL:** https://dev.nova-forge.example.com  
**Resources:** 2 replicas, 250m CPU, 512Mi RAM

---

#### 🎯 `cd-staging.yml` - Staging Deployment
**Triggers:** Push to main branch  
**Purpose:** Production-like environment with approval gates

**Jobs:**
- **CI Gate:** Full CI pipeline validation
- **Security & Compliance:** Enhanced security scans, OWASP ZAP
- **Build & Push:** Production image with container signing
- **Approval Gate:** Manual approval required
- **Deploy:** Blue-green deployment with database migrations
- **Full Test Suite:** Comprehensive E2E and load testing
- **Performance Benchmark:** Response time validation
- **Release Tagging:** GitHub release creation

**Environment:** `staging`  
**URL:** https://staging.nova-forge.example.com  
**Resources:** 3 replicas, 500m CPU, 1Gi RAM

---

#### 🔐 `cd-prod.yml` - Production Deployment
**Triggers:** Manual workflow dispatch only  
**Purpose:** Production deployment with strict controls

**Jobs:**
- **Pre-Production Validation:** Staging health verification
- **Production Readiness:** Manual readiness review
- **Final Approval:** Executive approval gate
- **Production Deploy:** Blue-green with backup creation
- **Post-Production Verification:** SLA compliance testing
- **Monitoring Setup:** Production alerting configuration
- **Emergency Rollback:** Automatic failure recovery

**Environment:** `production`  
**URL:** https://nova-forge.example.com  
**Resources:** 5 replicas, 1000m CPU, 2Gi RAM

---

#### 🔒 `security-scan.yml` - Security Scanning
**Triggers:** Daily schedule, security-related changes, manual dispatch  
**Purpose:** Comprehensive security analysis

**Scan Types:**
- **Dependency Vulnerabilities:** Safety (Python), npm audit (Node.js)
- **Static Code Analysis:** Bandit, Semgrep
- **Secret Scanning:** detect-secrets, GitLeaks
- **Container Security:** Trivy vulnerability scanner
- **Infrastructure Security:** Checkov, kube-score
- **License Compliance:** License compatibility checking
- **OWASP Dependency Check:** CVE database scanning

**Reports:** Security gate evaluation, SARIF uploads to GitHub Security tab

---

#### 📦 `dependency-update.yml` - Dependency Management
**Triggers:** Weekly schedule (Mondays), manual dispatch  
**Purpose:** Automated dependency updates with testing

**Update Types:**
- **Patch:** Bug fixes only (safest)
- **Minor:** New features, backward compatible
- **Major:** Breaking changes (manual review)
- **Security-only:** Security vulnerabilities only

**Process:**
1. Dependency analysis and update availability check
2. Automated updates based on selected type
3. Test suite execution post-update
4. Security scanning of updated dependencies
5. Pull request creation with detailed change summary
6. Automatic rollback on test failures

---

## Workflow Features

### 🏗️ **Infrastructure as Code**
- Kubernetes manifests with Kustomize overlays
- Environment-specific configurations (dev/staging/prod)
- Resource limits and health checks
- Blue-green deployment strategy

### 🔐 **Security First**
- Container image signing with Cosign
- SBOM (Software Bill of Materials) generation
- Multi-layer security scanning
- Secret management with GitHub Secrets
- Security gate enforcement

### 📊 **Observability**
- Comprehensive logging and artifact collection
- Performance benchmarking and SLA monitoring
- GitHub deployment status tracking
- Prometheus metrics integration
- Real-time notification system

### ⚡ **Performance Optimization**
- Docker layer caching
- Dependency caching (Poetry, npm)
- Parallel job execution
- Matrix builds for efficiency
- Resource-aware job scheduling

---

## Environment Configuration

### Required Secrets

#### Development
- `DEV_KUBECONFIG` - Base64 encoded kubeconfig
- `DEV_DB_URL` - PostgreSQL connection string
- `DEV_REDIS_URL` - Redis connection string
- `DEV_API_KEY` - API key for testing

#### Staging
- `STAGING_KUBECONFIG` - Base64 encoded kubeconfig
- `STAGING_DB_URL` - PostgreSQL connection string
- `STAGING_REDIS_URL` - Redis connection string
- `STAGING_API_KEY` - API key for testing

#### Production
- `PROD_KUBECONFIG` - Base64 encoded kubeconfig
- `PROD_DB_URL` - PostgreSQL connection string
- `PROD_REDIS_URL` - Redis connection string
- `PROD_API_KEY` - API key for testing

### Environment Protection Rules

#### Development
- No protection (automatic deployment)
- 2 replicas minimum
- Basic health checks

#### Staging
- Manual approval required
- Security scan gates
- Performance baseline validation
- 3 replicas minimum

#### Production
- Multi-level approval required
- Executive sign-off needed
- Comprehensive testing mandatory
- 5 replicas minimum
- SLA enforcement

---

## Usage Examples

### Manual Development Deployment
```bash
# Trigger via GitHub UI or CLI
gh workflow run cd-dev.yml
```

### Emergency Production Rollback
```bash
# Rollback to previous version
gh workflow run cd-prod.yml \
  --field rollback_version=prod-20240115-143022
```

### Security-Only Updates
```bash
# Update only security vulnerabilities
gh workflow run dependency-update.yml \
  --field update_type=security-only \
  --field component=all
```

### Manual Security Scan
```bash
# Run comprehensive security analysis
gh workflow run security-scan.yml
```

---

## Monitoring and Alerts

### Deployment Status
- GitHub deployment status API integration
- Real-time deployment tracking
- Environment-specific status pages

### Failure Notifications
- Automatic GitHub issue creation on failures
- PR comments for security scan results
- Team notifications via GitHub Actions

### Performance Monitoring
- Response time SLA enforcement (< 2s per endpoint)
- Resource utilization tracking
- Performance regression detection

---

## Troubleshooting

### Common Issues

#### CI Pipeline Failures
1. **Test Failures:** Check test logs, verify database seeding
2. **Type Errors:** Run `mypy .` locally, fix type annotations
3. **Security Scans:** Review vulnerability reports, update dependencies

#### Deployment Failures
1. **Resource Constraints:** Check cluster capacity, adjust resource limits
2. **Migration Errors:** Verify database connectivity, check migration scripts
3. **Health Check Failures:** Verify environment variables, check service dependencies

#### Dependency Updates
1. **Breaking Changes:** Review changelog, test locally before merge
2. **Security Conflicts:** Prioritize security updates, may require code changes
3. **Test Failures:** Update tests for new dependency behavior

### Support Contacts
- **Platform Team:** @nova-platform-team
- **Security Team:** @nova-security-team
- **DevOps Team:** @nova-devops-team

---

## Development Guidelines

### Adding New Workflows
1. Follow naming convention: `{purpose}-{environment}.yml`
2. Include comprehensive job documentation
3. Add appropriate secrets and environment configuration
4. Test in development environment first

### Modifying Existing Workflows
1. Create feature branch for workflow changes
2. Test changes in non-production environments
3. Document breaking changes
4. Coordinate with platform team for production changes

### Best Practices
- Use job dependencies to control execution flow
- Include cleanup steps for failed jobs
- Provide clear error messages and troubleshooting steps
- Maintain backwards compatibility when possible
- Regular review and updates of workflow efficiency

---

*This documentation is automatically updated with workflow changes. Last updated: 2025-09-21*