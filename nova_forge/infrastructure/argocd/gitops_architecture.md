# Nova Forge GitOps Architecture with ArgoCD

## Overview

This document describes the GitOps architecture for Nova Forge using ArgoCD, implementing continuous deployment across development, staging, and production environments.

## Architecture Principles

### 1. Git as Single Source of Truth
- All application configurations stored in Git
- Declarative configuration using Helm charts
- Version-controlled infrastructure as code
- Audit trail through Git history

### 2. Pull-Based Deployment
- ArgoCD pulls changes from Git repositories
- No direct kubectl access required
- Reduced attack surface
- Automated reconciliation

### 3. Environment Segregation
- Separate ArgoCD projects per environment
- Role-based access control (RBAC)
- Environment-specific configuration overrides
- Progressive deployment strategy

## Directory Structure

```
argocd/
├── apps/                      # Application definitions
│   ├── nova-forge-dev.yaml
│   ├── nova-forge-staging.yaml
│   └── nova-forge-prod.yaml
├── projects/                  # ArgoCD projects
│   ├── nova-forge-dev.yaml
│   ├── nova-forge-staging.yaml
│   └── nova-forge-prod.yaml
├── appsets/                   # ApplicationSets
│   └── nova-forge-multienv.yaml
├── overlays/                  # Kustomize overlays
│   ├── dev/
│   ├── staging/
│   └── prod/
├── argocd-cm.yaml            # ArgoCD configuration
├── argocd-rbac-cm.yaml       # RBAC configuration
├── argocd-notifications-cm.yaml  # Notifications
└── gitops_architecture.md     # This document
```

## Environment Configuration

### Development Environment
- **Branch**: `develop`
- **Namespace**: `nova-dev`
- **Auto-sync**: Enabled
- **Self-heal**: Enabled
- **Prune**: Enabled
- **Replicas**: 1
- **Resources**: Minimal

### Staging Environment
- **Branch**: `staging`
- **Namespace**: `nova-staging`
- **Auto-sync**: Enabled
- **Self-heal**: Enabled
- **Prune**: Enabled
- **Replicas**: 2
- **Resources**: Moderate

### Production Environment
- **Branch**: `main` (tagged releases)
- **Namespace**: `nova-prod`
- **Auto-sync**: Disabled (manual)
- **Self-heal**: Disabled
- **Prune**: Disabled
- **Replicas**: 3+
- **Resources**: Full

## Deployment Workflow

### 1. Development Workflow
```mermaid
graph LR
    A[Developer Push] --> B[develop branch]
    B --> C[ArgoCD Sync]
    C --> D[Deploy to Dev]
    D --> E[Automated Tests]
    E --> F[Dev Environment]
```

### 2. Staging Workflow
```mermaid
graph LR
    A[PR Merged] --> B[staging branch]
    B --> C[ArgoCD Sync]
    C --> D[Deploy to Staging]
    D --> E[QA Testing]
    E --> F[Performance Tests]
    F --> G[Staging Environment]
```

### 3. Production Workflow
```mermaid
graph LR
    A[Release Tag] --> B[main branch]
    B --> C[Manual Approval]
    C --> D[ArgoCD Sync]
    D --> E[Canary Deployment]
    E --> F[Health Checks]
    F --> G[Full Rollout]
    G --> H[Production Environment]
```

## ApplicationSet Strategy

The ApplicationSet enables:
- Multi-environment deployment from single definition
- Progressive rollout across environments
- Feature branch deployments
- Pull request previews

### Progressive Rollout Steps:
1. **Development**: Immediate deployment (100%)
2. **Staging**: 50% traffic → wait 30m → 100%
3. **Production**: 10% → wait 2h → 50% → wait 4h → 100%

## Security Model

### RBAC Roles

| Role | Development | Staging | Production |
|------|------------|---------|------------|
| Admin | Full Access | Full Access | Full Access |
| SRE | Read/Sync/Exec | Read/Sync/Exec | Read/Sync |
| Developer | Full Access | Read Only | Read Only |
| QA | Read Only | Full Access | Read Only |
| Release Manager | Read Only | Read/Sync | Sync/Rollback |
| Viewer | Read Only | Read Only | Read Only |

### Access Control
- OIDC integration with corporate SSO
- GitHub team-based permissions
- Service account tokens for CI/CD
- Break-glass emergency access

## Sync Windows

### Development
- **Allowed**: Always
- **Restrictions**: None

### Staging
- **Allowed**: Monday-Friday, 8 AM - 6 PM
- **Blocked**: Weekends

### Production
- **Allowed**: Tuesday-Thursday, 2-4 AM
- **Blocked**: Friday-Monday, December, holidays
- **Emergency**: Requires approval

## Notification Configuration

### Channels
- **Slack**: Real-time notifications
- **Email**: Deployment summaries
- **PagerDuty**: Production alerts

### Events
| Event | Dev | Staging | Production |
|-------|-----|---------|------------|
| Sync Success | Slack | Slack | Slack + Email |
| Sync Failed | Slack | Slack + Email | All channels |
| Health Degraded | - | Slack | All channels |
| Deployment Complete | - | Slack | All channels |

## Disaster Recovery

### Backup Strategy
- Git repository backups
- ArgoCD configuration exports
- Application state snapshots
- Secret backups (encrypted)

### Rollback Procedures
1. **Application Rollback**:
   ```bash
   argocd app rollback nova-forge-prod <revision>
   ```

2. **Git Revert**:
   ```bash
   git revert HEAD
   git push origin main
   ```

3. **Emergency Override**:
   ```bash
   kubectl patch app nova-forge-prod -n argocd \
     --type json -p='[{"op": "remove", "path": "/metadata/finalizers"}]'
   ```

## Monitoring and Observability

### Metrics
- Sync status and duration
- Deployment frequency
- Rollback rate
- Resource utilization
- Application health score

### Dashboards
- ArgoCD application dashboard
- Grafana deployment metrics
- Prometheus alerts
- Custom business metrics

## Best Practices

### 1. Repository Structure
- Separate repos for application code and configuration
- Use semantic versioning for releases
- Tag-based deployments for production
- Branch protection rules

### 2. Secret Management
- Use Sealed Secrets or External Secrets Operator
- Never commit plain text secrets
- Rotate secrets regularly
- Separate secret repos with restricted access

### 3. Resource Management
- Set resource requests and limits
- Use horizontal pod autoscaling
- Implement pod disruption budgets
- Configure liveness and readiness probes

### 4. Change Management
- All changes through pull requests
- Require approvals for production
- Automated testing gates
- Deployment documentation

## Troubleshooting

### Common Issues

#### 1. Sync Out of Sync
```bash
# Force sync
argocd app sync nova-forge-dev --force

# Hard refresh
argocd app get nova-forge-dev --hard-refresh
```

#### 2. Degraded Health
```bash
# Check application health
argocd app health nova-forge-staging

# View resource details
argocd app resources nova-forge-staging
```

#### 3. Rollback Failed
```bash
# Manual rollback
argocd app rollback nova-forge-prod <revision> --prune

# Force deletion
argocd app delete nova-forge-prod --cascade=false
```

## CI/CD Integration

### GitHub Actions Integration
```yaml
- name: Sync ArgoCD Application
  uses: omegion/argocd-actions@v1
  with:
    address: argocd.nova-forge.io
    token: ${{ secrets.ARGOCD_TOKEN }}
    action: sync
    appName: nova-forge-${{ env.ENVIRONMENT }}
```

### Jenkins Integration
```groovy
stage('Deploy via ArgoCD') {
    steps {
        sh """
            argocd app sync nova-forge-${env.ENVIRONMENT} \
              --auth-token ${ARGOCD_TOKEN} \
              --server argocd.nova-forge.io \
              --grpc-web
        """
    }
}
```

## Migration Strategy

### Phase 1: Development Environment
1. Deploy ArgoCD to development cluster
2. Create development project and application
3. Validate sync and rollback procedures
4. Train development team

### Phase 2: Staging Environment
1. Replicate setup to staging
2. Implement automated testing
3. Configure notifications
4. QA team validation

### Phase 3: Production Environment
1. Deploy with manual sync initially
2. Implement approval workflows
3. Configure monitoring and alerts
4. Gradual automation enablement

## Compliance and Auditing

### Audit Requirements
- All deployments tracked in Git
- User actions logged in ArgoCD
- Compliance reports generated monthly
- Security scanning on every deployment

### Compliance Controls
- Segregation of duties
- Change approval process
- Audit trail preservation
- Regular access reviews

## Performance Optimization

### Sync Performance
- Limit resource tracking scope
- Use selective sync
- Optimize refresh intervals
- Implement sync waves

### Resource Optimization
- Use resource hooks
- Implement garbage collection
- Prune unused resources
- Optimize image sizes

## Future Enhancements

### Planned Improvements
1. **Multi-cluster support**: Extend to multiple regions
2. **Progressive delivery**: Integrate with Flagger
3. **Policy enforcement**: Add OPA policies
4. **Cost optimization**: FinOps integration
5. **Advanced rollbacks**: Automated rollback triggers

### Technology Considerations
- Service mesh integration (Istio/Linkerd)
- Secrets management (Vault/Sealed Secrets)
- Image scanning (Trivy/Snyk)
- Compliance scanning (Falco/Open Policy Agent)

## Conclusion

The GitOps architecture with ArgoCD provides:
- Declarative, version-controlled deployments
- Automated synchronization and drift detection
- Environment segregation with RBAC
- Comprehensive audit trail
- Disaster recovery capabilities
- Progressive deployment strategies

This architecture ensures reliable, secure, and scalable deployment of Nova Forge across all environments while maintaining compliance and operational excellence.