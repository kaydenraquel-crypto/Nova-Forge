# Nova Forge Operational Runbooks

## Table of Contents

1. [System Health Monitoring](#system-health-monitoring)
2. [Database Operations](#database-operations)
3. [Security Incident Response](#security-incident-response)
4. [Performance Troubleshooting](#performance-troubleshooting)
5. [Backup and Recovery](#backup-and-recovery)
6. [Scaling Operations](#scaling-operations)
7. [Emergency Procedures](#emergency-procedures)

## System Health Monitoring

### Daily Health Checks

**Frequency**: Every 24 hours
**Owner**: Operations Team
**SLA**: Complete within 30 minutes

#### Procedure

1. **Check Application Status**
   ```bash
   # Verify all pods are running
   kubectl get pods -n nova-forge-prod

   # Check service endpoints
   kubectl get endpoints -n nova-forge-prod

   # Test application health
   curl -f https://nova-forge.yourdomain.com/health
   curl -f https://nova-forge.yourdomain.com/api/health
   ```

2. **Database Health**
   ```bash
   # Check PostgreSQL connections
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     from forge_orchestrator.persistence import create_engine_from_settings
     engine = create_engine_from_settings()
     with engine.connect() as conn:
         result = conn.execute('SELECT COUNT(*) FROM tasks').scalar()
         print(f'Total tasks: {result}')
     "

   # Check connection pool status
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod | \
     grep -i "connection" | tail -10
   ```

3. **Redis Health**
   ```bash
   # Test Redis connectivity
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     import redis
     r = redis.from_url('redis://redis-host:6379/0')
     print(f'Redis ping: {r.ping()}')
     print(f'Active sessions: {len(r.keys(\"session:*\"))}')
     "
   ```

4. **Resource Utilization**
   ```bash
   # Check resource usage
   kubectl top pods -n nova-forge-prod
   kubectl top nodes

   # Check HPA status
   kubectl get hpa -n nova-forge-prod
   ```

#### Expected Results

- All pods: `Running` status
- Health endpoints: HTTP 200 response
- Database: Connection successful, query returns data
- Redis: Ping successful, session count > 0
- Resource usage: < 80% CPU, < 85% memory

#### Escalation

If any check fails:
1. Check recent deployments and changes
2. Review application logs for errors
3. If persistent, escalate to development team

---

## Database Operations

### PostgreSQL Connection Pool Tuning

**Frequency**: As needed (weekly review)
**Owner**: Database Team
**SLA**: Complete within 1 hour

#### When to Execute

- Connection pool exhaustion alerts
- High database connection count
- Slow query performance

#### Procedure

1. **Analyze Current Connections**
   ```sql
   -- Connect to PostgreSQL
   \c nova_forge_prod

   -- Check active connections
   SELECT
       state,
       COUNT(*) as connection_count,
       AVG(EXTRACT(EPOCH FROM (now() - state_change))) as avg_duration
   FROM pg_stat_activity
   WHERE datname = 'nova_forge_prod'
   GROUP BY state;

   -- Check long-running queries
   SELECT
       pid,
       state,
       query_start,
       EXTRACT(EPOCH FROM (now() - query_start)) as duration,
       LEFT(query, 100) as query_preview
   FROM pg_stat_activity
   WHERE datname = 'nova_forge_prod'
       AND state = 'active'
       AND EXTRACT(EPOCH FROM (now() - query_start)) > 60
   ORDER BY duration DESC;
   ```

2. **Adjust Pool Settings**
   ```bash
   # Update application configuration
   kubectl patch configmap nova-forge-config -n nova-forge-prod --patch='
   data:
     FORGE_DB_POOL_SIZE: "25"
     FORGE_DB_MAX_OVERFLOW: "50"
     FORGE_DB_POOL_TIMEOUT: "20"
   '

   # Restart deployment to apply changes
   kubectl rollout restart deployment/nova-forge-backend -n nova-forge-prod
   kubectl rollout status deployment/nova-forge-backend -n nova-forge-prod
   ```

3. **Monitor Impact**
   ```bash
   # Watch connection metrics
   watch -n 5 'kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     from forge_orchestrator.persistence import create_engine_from_settings
     engine = create_engine_from_settings()
     pool = engine.pool
     print(f\"Pool size: {pool.size()}\")
     print(f\"Checked out: {pool.checkedout()}\")
     print(f\"Overflow: {pool.overflow()}\")
     print(f\"Checked in: {pool.checkedin()}\")
     "'
   ```

#### Expected Results

- Connection pool utilization < 80%
- No connection timeouts in application logs
- Query response times within SLA

### Database Migration

**Frequency**: During deployments
**Owner**: Development Team (with DBA support)
**SLA**: Complete within maintenance window

#### Procedure

1. **Pre-Migration Checks**
   ```bash
   # Create backup before migration
   pg_dump -h postgres-host -U nova_forge_user nova_forge_prod > \
     "/backups/pre_migration_$(date +%Y%m%d_%H%M%S).sql"

   # Check disk space
   du -sh /backups/
   df -h

   # Verify backup integrity
   pg_restore --list "/backups/pre_migration_$(date +%Y%m%d_%H%M%S).sql" > /dev/null
   echo "Backup verification: $?"
   ```

2. **Execute Migration**
   ```bash
   # Run Alembic migrations
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     alembic upgrade head

   # Verify migration success
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     alembic current
   ```

3. **Post-Migration Validation**
   ```bash
   # Test application functionality
   curl -X POST https://nova-forge.yourdomain.com/api/tasks \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer $TEST_TOKEN" \
     -d '{"description": "migration test task"}'

   # Verify database constraints
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     from forge_orchestrator.persistence import create_engine_from_settings
     from sqlalchemy import inspect
     engine = create_engine_from_settings()
     inspector = inspect(engine)
     tables = inspector.get_table_names()
     print(f'Tables: {len(tables)}')
     for table in tables:
         fks = inspector.get_foreign_keys(table)
         print(f'{table}: {len(fks)} foreign keys')
     "
   ```

---

## Security Incident Response

### Suspicious Authentication Activity

**Frequency**: As needed (alert-driven)
**Owner**: Security Team
**SLA**: Initial response within 15 minutes

#### Trigger Conditions

- Multiple failed login attempts from single IP
- Successful logins from unusual locations
- Elevated privilege usage
- Security scanning detected

#### Procedure

1. **Immediate Assessment**
   ```bash
   # Check authentication logs
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod --since=1h | \
     grep -E "(401|403|authentication|authorization)" | \
     tail -50

   # Check rate limiting violations
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod --since=1h | \
     grep -i "rate.limit" | \
     tail -20

   # Review active sessions
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     import redis
     r = redis.from_url('redis://redis-host:6379/0')
     sessions = r.keys('session:*')
     print(f'Active sessions: {len(sessions)}')
     for session in sessions[:10]:
         data = r.hgetall(session)
         print(f'Session: {session}, User: {data.get(b\"user_id\", b\"unknown\")}')
     "
   ```

2. **Containment Actions**
   ```bash
   # Block suspicious IP addresses (if identified)
   kubectl apply -f - << EOF
   apiVersion: networking.k8s.io/v1
   kind: NetworkPolicy
   metadata:
     name: block-suspicious-ips
     namespace: nova-forge-prod
   spec:
     podSelector:
       matchLabels:
         app: nova-forge-backend
     policyTypes:
     - Ingress
     ingress:
     - from: []
       except:
       - ipBlock:
           cidr: SUSPICIOUS_IP/32
   EOF

   # Revoke all active sessions for compromised user
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     import redis
     r = redis.from_url('redis://redis-host:6379/0')
     # Replace USER_ID with actual compromised user ID
     sessions = r.keys('session:*')
     for session in sessions:
         data = r.hgetall(session)
         if data.get(b'user_id') == b'COMPROMISED_USER_ID':
             r.delete(session)
             print(f'Revoked session: {session}')
     "
   ```

3. **Investigation and Documentation**
   ```bash
   # Export security event logs
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod --since=24h > \
     "/security/incident_logs_$(date +%Y%m%d_%H%M%S).log"

   # Generate security report
   grep -E "(401|403|authentication|authorization|JWT)" \
     "/security/incident_logs_$(date +%Y%m%d_%H%M%S).log" > \
     "/security/security_events_$(date +%Y%m%d_%H%M%S).log"
   ```

#### Expected Results

- Incident contained within 30 minutes
- No further unauthorized access
- Complete audit trail documented
- Security measures enhanced

---

## Performance Troubleshooting

### High Response Time Investigation

**Frequency**: As needed (alert-driven)
**Owner**: Operations Team
**SLA**: Investigation complete within 1 hour

#### Trigger Conditions

- 95th percentile response time > 2 seconds
- Error rate > 5%
- Timeout errors increasing

#### Procedure

1. **Performance Analysis**
   ```bash
   # Check application metrics
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     import time, requests, statistics
     times = []
     for i in range(10):
         start = time.time()
         r = requests.get('http://localhost:8000/health')
         end = time.time()
         times.append(end - start)
         time.sleep(1)
     print(f'Average response time: {statistics.mean(times):.3f}s')
     print(f'95th percentile: {statistics.quantiles(times, n=20)[18]:.3f}s')
     "

   # Analyze database performance
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     from forge_orchestrator.persistence import create_engine_from_settings
     engine = create_engine_from_settings()
     with engine.connect() as conn:
         result = conn.execute('
             SELECT query, calls, mean_time, max_time
             FROM pg_stat_statements
             ORDER BY mean_time DESC
             LIMIT 10
         ')
         for row in result:
             print(f'Query: {row[0][:50]}...')
             print(f'  Calls: {row[1]}, Mean: {row[2]:.2f}ms, Max: {row[3]:.2f}ms')
     "
   ```

2. **Resource Investigation**
   ```bash
   # Check CPU and memory usage
   kubectl top pods -n nova-forge-prod

   # Check container resource limits
   kubectl describe pods -n nova-forge-prod | grep -A 5 -B 5 "Limits\|Requests"

   # Check for CPU throttling
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     cat /sys/fs/cgroup/cpu/cpu.stat
   ```

3. **Optimization Actions**
   ```bash
   # Scale up if needed
   kubectl scale deployment nova-forge-backend --replicas=5 -n nova-forge-prod

   # Increase resource limits if CPU bound
   kubectl patch deployment nova-forge-backend -n nova-forge-prod --patch='
   spec:
     template:
       spec:
         containers:
         - name: nova-forge-backend
           resources:
             limits:
               cpu: "2000m"
               memory: "3Gi"
             requests:
               cpu: "500m"
               memory: "1Gi"
   '

   # Monitor improvement
   watch -n 10 'kubectl top pods -n nova-forge-prod'
   ```

#### Expected Results

- Response times return to < 2 seconds 95th percentile
- Error rate < 1%
- Resource utilization stable

---

## Backup and Recovery

### Daily Backup Verification

**Frequency**: Daily
**Owner**: Operations Team
**SLA**: Complete within 1 hour

#### Procedure

1. **Verify Database Backup**
   ```bash
   # Check latest backup exists
   LATEST_BACKUP=$(ls -t /backups/postgres/nova_forge_backup_*.sql.gz | head -1)
   echo "Latest backup: $LATEST_BACKUP"

   # Verify backup integrity
   gunzip -t "$LATEST_BACKUP"
   echo "Backup integrity check: $?"

   # Check backup size (should be > 1MB for active system)
   ls -lh "$LATEST_BACKUP"
   ```

2. **Test Backup Restore (Weekly)**
   ```bash
   # Create test database
   createdb -h postgres-host -U postgres nova_forge_test

   # Restore backup to test database
   gunzip -c "$LATEST_BACKUP" | \
     psql -h postgres-host -U nova_forge_user nova_forge_test

   # Verify data integrity
   psql -h postgres-host -U nova_forge_user nova_forge_test -c "
     SELECT
         'tasks' as table_name, COUNT(*) as record_count
     FROM tasks
     UNION ALL
     SELECT
         'forge_runs' as table_name, COUNT(*) as record_count
     FROM forge_runs;
   "

   # Cleanup test database
   dropdb -h postgres-host -U postgres nova_forge_test
   ```

3. **Verify Redis Persistence**
   ```bash
   # Check Redis persistence files
   redis-cli --rdb /tmp/redis_backup_$(date +%Y%m%d).rdb
   ls -lh /tmp/redis_backup_*.rdb

   # Verify AOF integrity (if enabled)
   redis-cli --eval "return redis.call('BGREWRITEAOF')" 0
   ```

### Disaster Recovery Procedure

**Frequency**: As needed
**Owner**: Operations Team + DBA
**SLA**: RTO 4 hours, RPO 1 hour

#### Full System Recovery

1. **Assess Damage**
   ```bash
   # Check what's still operational
   kubectl get pods -n nova-forge-prod
   kubectl get services -n nova-forge-prod
   kubectl get pvc -n nova-forge-prod

   # Check database accessibility
   pg_isready -h postgres-host -p 5432

   # Check Redis accessibility
   redis-cli -h redis-host -p 6379 ping
   ```

2. **Database Recovery**
   ```bash
   # If database is corrupted, restore from backup
   RESTORE_BACKUP=$(ls -t /backups/postgres/nova_forge_backup_*.sql.gz | head -1)

   # Drop and recreate database (CAUTION!)
   dropdb -h postgres-host -U postgres nova_forge_prod
   createdb -h postgres-host -U postgres nova_forge_prod

   # Restore data
   gunzip -c "$RESTORE_BACKUP" | \
     psql -h postgres-host -U nova_forge_user nova_forge_prod

   # Verify restore
   psql -h postgres-host -U nova_forge_user nova_forge_prod -c "
     SELECT COUNT(*) FROM tasks;
     SELECT COUNT(*) FROM forge_runs;
   "
   ```

3. **Application Recovery**
   ```bash
   # Redeploy application if pods are corrupted
   kubectl delete deployment nova-forge-backend -n nova-forge-prod
   kubectl apply -f k8s/production/deployment.yaml

   # Wait for deployment
   kubectl rollout status deployment/nova-forge-backend -n nova-forge-prod

   # Verify functionality
   curl -f https://nova-forge.yourdomain.com/health
   ```

---

## Scaling Operations

### Horizontal Pod Autoscaling Tuning

**Frequency**: Weekly review
**Owner**: Operations Team
**SLA**: Complete within 2 hours

#### Procedure

1. **Analyze Current Scaling Patterns**
   ```bash
   # Check HPA status
   kubectl get hpa -n nova-forge-prod -o wide

   # Review scaling events
   kubectl describe hpa nova-forge-backend-hpa -n nova-forge-prod

   # Check resource usage patterns
   kubectl top pods -n nova-forge-prod --sort-by=cpu
   kubectl top pods -n nova-forge-prod --sort-by=memory
   ```

2. **Adjust Scaling Thresholds**
   ```bash
   # Update HPA if needed
   kubectl patch hpa nova-forge-backend-hpa -n nova-forge-prod --patch='
   spec:
     metrics:
     - type: Resource
       resource:
         name: cpu
         target:
           type: Utilization
           averageUtilization: 60
     - type: Resource
       resource:
         name: memory
         target:
           type: Utilization
           averageUtilization: 70
   '
   ```

3. **Monitor Scaling Effectiveness**
   ```bash
   # Watch scaling in action
   watch -n 30 'kubectl get pods -n nova-forge-prod; echo "---"; kubectl get hpa -n nova-forge-prod'
   ```

### Database Connection Scaling

**Frequency**: During high-load periods
**Owner**: Database Team
**SLA**: Complete within 30 minutes

#### Procedure

1. **Monitor Connection Pool Pressure**
   ```bash
   # Check current pool utilization
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     python -c "
     from forge_orchestrator.persistence import create_engine_from_settings
     engine = create_engine_from_settings()
     pool = engine.pool
     utilization = (pool.checkedout() / pool.size()) * 100
     print(f'Pool utilization: {utilization:.1f}%')
     print(f'Overflow connections: {pool.overflow()}')
     "
   ```

2. **Scale Database Connections**
   ```bash
   # Increase pool size temporarily
   kubectl patch configmap nova-forge-config -n nova-forge-prod --patch='
   data:
     FORGE_DB_POOL_SIZE: "30"
     FORGE_DB_MAX_OVERFLOW: "60"
   '

   # Rolling restart to apply changes
   kubectl rollout restart deployment/nova-forge-backend -n nova-forge-prod
   ```

---

## Emergency Procedures

### Complete System Shutdown

**Frequency**: Emergency only
**Owner**: Operations Manager
**SLA**: Complete within 15 minutes

#### Procedure

1. **Graceful Application Shutdown**
   ```bash
   # Scale down application
   kubectl scale deployment nova-forge-backend --replicas=0 -n nova-forge-prod

   # Wait for pods to terminate
   kubectl wait --for=delete pod -l app=nova-forge-backend -n nova-forge-prod --timeout=300s

   # Verify shutdown
   kubectl get pods -n nova-forge-prod
   ```

2. **Database Shutdown**
   ```bash
   # Stop accepting new connections
   psql -h postgres-host -U postgres -c "
     ALTER SYSTEM SET max_connections = 1;
     SELECT pg_reload_conf();
   "

   # Terminate active connections
   psql -h postgres-host -U postgres -c "
     SELECT pg_terminate_backend(pid)
     FROM pg_stat_activity
     WHERE datname = 'nova_forge_prod' AND pid <> pg_backend_pid();
   "
   ```

### Emergency Rollback

**Frequency**: Emergency only
**Owner**: Development Team
**SLA**: Complete within 10 minutes

#### Procedure

1. **Immediate Rollback**
   ```bash
   # Rollback to previous version
   kubectl rollout undo deployment/nova-forge-backend -n nova-forge-prod

   # Monitor rollback progress
   kubectl rollout status deployment/nova-forge-backend -n nova-forge-prod

   # Verify functionality
   curl -f https://nova-forge.yourdomain.com/health
   ```

2. **Database Rollback (if needed)**
   ```bash
   # Restore database from backup (last resort)
   LAST_GOOD_BACKUP="/backups/postgres/nova_forge_backup_YYYYMMDD_HHMMSS.sql.gz"

   # Create current backup first
   pg_dump -h postgres-host -U nova_forge_user nova_forge_prod > \
     "/backups/emergency_backup_$(date +%Y%m%d_%H%M%S).sql"

   # Restore from backup
   gunzip -c "$LAST_GOOD_BACKUP" | \
     psql -h postgres-host -U nova_forge_user nova_forge_prod
   ```

---

## Escalation Contacts

### Primary On-Call

- **Operations Team**: +1-555-OPS-TEAM
- **Database Team**: +1-555-DBA-TEAM
- **Security Team**: +1-555-SEC-TEAM
- **Development Team**: +1-555-DEV-TEAM

### Emergency Escalation

1. **Severity 1** (System Down): Immediate call to Operations Manager
2. **Severity 2** (Degraded Performance): Page on-call engineer
3. **Severity 3** (Minor Issues): Create ticket, normal business hours

### External Vendors

- **Cloud Provider Support**: Available 24/7
- **Database Vendor Support**: Available 24/7 with premium support
- **Security Vendor Support**: Available 24/7

---

*Last Updated: $(date)*
*Version: 1.0*
*Maintained by: Operations Team*