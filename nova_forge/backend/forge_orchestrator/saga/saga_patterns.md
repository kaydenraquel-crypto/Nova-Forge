# Saga Orchestration Pattern Documentation

## Overview

The Saga Orchestration Pattern is a design pattern for managing distributed transactions across multiple microservices or components. It ensures data consistency without using traditional ACID transactions, making it ideal for distributed systems where long-running transactions span multiple services.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Saga Orchestrator                             │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                  Orchestration Engine                     │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │  Steps   │  │  State   │  │ Context  │              │    │
│  │  │ Manager  │  │ Machine  │  │ Manager  │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │              Compensation Manager                         │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │ Rollback │  │  Retry   │  │  Error   │              │    │
│  │  │  Logic   │  │  Policy  │  │ Handling │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                 Persistence Layer                         │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │PostgreSQL│  │  Redis   │  │  State   │              │    │
│  │  │          │  │  Cache   │  │ Snapshots│              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
        ┌──────────┬──────────┬──────────┬──────────┐
        │Service A │Service B │Service C │Service D │
        └──────────┴──────────┴──────────┴──────────┘
```

## Core Components

### 1. Saga Orchestrator (`orchestrator.py`)

The main orchestrator manages the execution of distributed transactions:

```python
from backend.forge_orchestrator.saga.orchestrator import (
    SagaOrchestrator,
    SagaDefinition,
    SagaBuilder,
    SagaStep,
    SagaContext,
    RetryPolicy
)

# Create orchestrator
orchestrator = SagaOrchestrator(
    persistence=persistence,
    compensation_manager=compensation_manager,
    state_machine=state_machine
)

# Define a saga using the builder pattern
saga = (
    SagaBuilder("order_processing")
    .description("Process customer order across services")
    .timeout(300)  # 5 minutes
    .step("validate_order", validate_order_action)
        .compensate_with(cancel_order_action)
        .retry(RetryPolicy(max_attempts=3))
    .step("reserve_inventory", reserve_inventory_action)
        .compensate_with(release_inventory_action)
        .depends_on("validate_order")
    .step("process_payment", process_payment_action)
        .compensate_with(refund_payment_action)
        .depends_on("validate_order")
    .step("ship_order", ship_order_action)
        .compensate_with(cancel_shipment_action)
        .depends_on("reserve_inventory", "process_payment")
    .on_error(PaymentException, handle_payment_error)
    .build()
)

# Execute the saga
execution = await orchestrator.execute(
    saga,
    initial_context={"order_id": "12345", "customer_id": "67890"}
)

# Monitor execution
status = await execution.get_status()
```

### 2. Compensation Manager (`compensations.py`)

Handles rollback and compensation logic:

```python
from backend.forge_orchestrator.saga.compensations import (
    CompensationManager,
    CompensationStrategy,
    CompensationContext,
    CompensationAction,
    RetryableCompensation
)

# Create compensation manager
comp_manager = CompensationManager()

# Register compensations
comp_manager.register_compensation(
    saga_name="order_processing",
    step_name="process_payment",
    action=refund_payment,
    retry_attempts=5,
    allow_failure=False
)

# Compensation strategies
strategies = [
    CompensationStrategy.SEQUENTIAL,     # Reverse order
    CompensationStrategy.PARALLEL,       # All at once
    CompensationStrategy.SELECTIVE,      # Only certain steps
    CompensationStrategy.CASCADING,      # With dependencies
]

# Custom compensation pattern
compensation = RetryableCompensation(
    action=refund_action,
    max_retries=3,
    exponential_backoff=True
)
```

### 3. State Machine (`state_machine.py`)

Manages saga state transitions:

```python
from backend.forge_orchestrator.saga.state_machine import (
    SagaStateMachine,
    SagaState,
    StateTransition,
    TransitionType,
    StateSnapshot
)

# Create state machine
state_machine = SagaStateMachine()

# Initialize saga
await state_machine.initialize(saga_id)

# Execute transitions
result = await state_machine.transition(
    saga_id,
    StateTransition(
        from_state=SagaState.EXECUTING,
        to_state=SagaState.COMPLETED,
        transition_type=TransitionType.COMPLETE
    )
)

# Check valid transitions
can_compensate = state_machine.can_transition(
    saga_id,
    SagaState.COMPENSATING
)

# Get available transitions
available = state_machine.get_available_transitions(saga_id)

# Create and restore snapshots
snapshot = state_machine.get_latest_snapshot(saga_id)
await state_machine.restore_from_snapshot(snapshot)
```

### 4. Persistence Layer (`persistence.py`)

Provides durable storage for saga state:

```python
from backend.forge_orchestrator.saga.persistence import (
    SagaPersistence,
    PostgreSQLPersistence,
    RedisPersistence,
    SagaRecord,
    StepRecord
)

# Create persistence with caching
persistence = SagaPersistence(
    backend=PostgreSQLPersistence(
        "postgresql+asyncpg://user:pass@localhost/saga"
    ),
    cache_backend=RedisPersistence(
        "redis://localhost:6379",
        ttl_seconds=3600
    )
)

# Save saga state
await persistence.save_saga(saga_record)

# Query sagas
active_sagas = await persistence.query_sagas(
    status="running",
    created_after=datetime.now() - timedelta(hours=1)
)

# Update step status
await persistence.update_step_status(
    saga_id="123",
    step_name="process_payment",
    status="completed",
    result={"transaction_id": "abc"}
)
```

## Usage Patterns

### 1. Order Processing Saga

```python
# Define order processing saga
async def create_order_saga():
    return (
        SagaBuilder("order_processing")
        .step("validate_order", validate_order)
            .compensate_with(cancel_order)
        .step("check_inventory", check_inventory)
            .compensate_with(restore_inventory)
            .depends_on("validate_order")
        .step("reserve_inventory", reserve_inventory)
            .compensate_with(release_inventory)
            .depends_on("check_inventory")
        .step("calculate_pricing", calculate_pricing)
            .depends_on("validate_order")
        .step("process_payment", process_payment)
            .compensate_with(refund_payment)
            .depends_on("calculate_pricing")
        .step("create_shipment", create_shipment)
            .compensate_with(cancel_shipment)
            .depends_on("reserve_inventory", "process_payment")
        .step("notify_customer", notify_customer)
            .depends_on("create_shipment")
            .allow_partial_success()  # Don't fail saga if notification fails
        .build()
    )

# Execute with context
context = {
    "order_id": "ORD-12345",
    "customer_id": "CUST-67890",
    "items": [
        {"sku": "PROD-001", "quantity": 2},
        {"sku": "PROD-002", "quantity": 1}
    ],
    "payment_method": "credit_card"
}

execution = await orchestrator.execute(
    await create_order_saga(),
    initial_context=context
)
```

### 2. User Onboarding Saga

```python
# Define user onboarding saga
async def create_onboarding_saga():
    return (
        SagaBuilder("user_onboarding")
        .timeout(600)  # 10 minutes
        .compensation_strategy(CompensationStrategy.SELECTIVE)

        .step("create_account", create_user_account)
            .compensate_with(delete_user_account)
            .retry(RetryPolicy(max_attempts=3))

        .step("send_verification", send_verification_email)
            .depends_on("create_account")
            .allow_partial_success()

        .step("setup_profile", setup_user_profile)
            .compensate_with(cleanup_profile)
            .depends_on("create_account")

        .step("assign_permissions", assign_default_permissions)
            .compensate_with(revoke_permissions)
            .depends_on("create_account")

        .step("create_workspace", create_user_workspace)
            .compensate_with(delete_workspace)
            .depends_on("setup_profile")
            .when(lambda ctx: ctx.get_variable("plan") == "premium")

        .step("send_welcome", send_welcome_email)
            .depends_on("setup_profile")
            .pivotal()  # Don't compensate if this fails

        .build()
    )
```

### 3. Data Pipeline Saga

```python
# Define ETL pipeline saga
async def create_etl_saga():
    return (
        SagaBuilder("etl_pipeline")
        .description("Extract, Transform, Load data pipeline")

        .step("extract_source", extract_from_source)
            .compensate_with(cleanup_extracted_data)
            .timeout(120)

        .step("validate_data", validate_extracted_data)
            .depends_on("extract_source")
            .compensate_with(log_validation_failure)

        .step("transform_data", transform_data)
            .depends_on("validate_data")
            .compensate_with(rollback_transformation)
            .retry(RetryPolicy(
                max_attempts=3,
                initial_delay=5.0,
                exponential_base=2.0
            ))

        .step("load_staging", load_to_staging)
            .depends_on("transform_data")
            .compensate_with(cleanup_staging)

        .step("verify_staging", verify_staging_data)
            .depends_on("load_staging")

        .step("load_production", load_to_production)
            .depends_on("verify_staging")
            .compensate_with(rollback_production)
            .pivotal()  # Critical step

        .step("update_metadata", update_pipeline_metadata)
            .depends_on("load_production")
            .allow_partial_success()

        .on_error(DataQualityException, handle_quality_issue)
        .on_error(ConnectionError, handle_connection_error)

        .build()
    )
```

## Compensation Strategies

### Sequential Compensation

Compensates steps in reverse order of execution:

```python
saga = (
    SagaBuilder("sequential_example")
    .compensation_strategy(CompensationStrategy.SEQUENTIAL)
    .step("step1", action1).compensate_with(compensate1)
    .step("step2", action2).compensate_with(compensate2)
    .step("step3", action3).compensate_with(compensate3)
    .build()
)

# On failure at step3:
# Compensates: step3 → step2 → step1
```

### Parallel Compensation

Compensates all steps simultaneously:

```python
saga = (
    SagaBuilder("parallel_example")
    .compensation_strategy(CompensationStrategy.PARALLEL)
    .step("independent1", action1).compensate_with(compensate1)
    .step("independent2", action2).compensate_with(compensate2)
    .step("independent3", action3).compensate_with(compensate3)
    .build()
)

# On failure: All compensations run in parallel
```

### Selective Compensation

Only compensates steps that have compensation defined:

```python
saga = (
    SagaBuilder("selective_example")
    .compensation_strategy(CompensationStrategy.SELECTIVE)
    .step("critical", critical_action).compensate_with(compensate_critical)
    .step("optional", optional_action)  # No compensation
    .step("important", important_action).compensate_with(compensate_important)
    .build()
)

# On failure: Only compensates "critical" and "important"
```

### Cascading Compensation

Compensates with dependency resolution:

```python
saga = (
    SagaBuilder("cascading_example")
    .compensation_strategy(CompensationStrategy.CASCADING)
    .step("base", base_action).compensate_with(compensate_base)
    .step("dependent1", action1)
        .compensate_with(compensate1)
        .depends_on("base")
    .step("dependent2", action2)
        .compensate_with(compensate2)
        .depends_on("dependent1")
    .build()
)

# On failure: Compensates respecting dependencies
```

## State Machine Transitions

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> INITIALIZED
    INITIALIZED --> EXECUTING
    EXECUTING --> EXECUTING: Step Complete
    EXECUTING --> COMPLETED: All Steps Done
    EXECUTING --> FAILED: Step Failed
    EXECUTING --> SUSPENDED: Suspend
    SUSPENDED --> EXECUTING: Resume
    SUSPENDED --> CANCELLED: Cancel
    FAILED --> COMPENSATING: Start Compensation
    CANCELLED --> COMPENSATING: Start Compensation
    COMPENSATING --> COMPENSATED: Success
    COMPENSATING --> FAILED: Compensation Failed
    COMPLETED --> [*]
    COMPENSATED --> [*]
    FAILED --> [*]
```

## Error Handling

### Retry Policies

```python
# Exponential backoff retry
retry_policy = RetryPolicy(
    max_attempts=5,
    initial_delay=1.0,
    max_delay=60.0,
    exponential_base=2.0,
    jitter=True
)

# Apply to specific step
saga.step("flaky_service", call_flaky_service)
    .retry(retry_policy)
```

### Error Handlers

```python
# Global error handlers
saga.on_error(NetworkError, handle_network_error)
saga.on_error(ValidationError, handle_validation_error)

async def handle_network_error(error: NetworkError, context: SagaContext):
    # Log error
    logger.error(f"Network error in saga {context.saga_id}: {error}")

    # Update context
    context.set_variable("network_error", str(error))

    # Trigger alert
    await alert_service.send_alert(
        f"Saga {context.saga_id} failed due to network error"
    )
```

### Pivotal Steps

Steps marked as pivotal don't trigger compensation on failure:

```python
saga.step("optional_analytics", send_analytics)
    .pivotal()  # Failure won't trigger saga compensation

saga.step("critical_payment", process_payment)
    .compensate_with(refund_payment)  # Will trigger compensation
```

## Monitoring and Observability

### Lifecycle Hooks

```python
# Add monitoring hooks
saga.before_saga(log_saga_start)
saga.after_saga(log_saga_complete)
saga.before_step(log_step_start)
saga.after_step(log_step_complete)
saga.on_compensation(log_compensation)

async def log_saga_start(context: SagaContext):
    await metrics.increment("saga.started", tags={"saga": context.saga_id})

async def log_step_complete(context: SagaContext, step: SagaStep):
    await metrics.timing(
        f"saga.step.duration",
        duration,
        tags={"saga": context.saga_id, "step": step.name}
    )
```

### State Snapshots

```python
# Get saga history
history = state_machine.get_history(saga_id)
for transition in history:
    print(f"{transition.timestamp}: {transition.from_state} → {transition.to_state}")

# Visualize state machine
diagram = StateMachineVisualizer.generate_mermaid_diagram(
    state_machine,
    saga_id
)

# Get timeline
timeline = StateMachineVisualizer.generate_history_timeline(
    state_machine,
    saga_id
)
```

## Best Practices

### 1. Idempotent Operations

Ensure all saga steps and compensations are idempotent:

```python
async def reserve_inventory(context: SagaContext):
    order_id = context.get_variable("order_id")

    # Check if already reserved
    existing = await inventory_service.get_reservation(order_id)
    if existing:
        return existing

    # Create new reservation
    return await inventory_service.reserve(order_id, items)
```

### 2. Timeout Management

Set appropriate timeouts for steps and sagas:

```python
saga = (
    SagaBuilder("time_sensitive")
    .timeout(300)  # Overall saga timeout
    .step("quick_check", quick_action)
        .timeout(5)  # Step timeout
    .step("slow_process", slow_action)
        .timeout(60)
    .build()
)
```

### 3. Context Management

Use context effectively for passing data between steps:

```python
async def step1(context: SagaContext):
    result = await service.call()
    context.set_step_result("step1", result)
    context.set_variable("important_id", result["id"])
    return result

async def step2(context: SagaContext):
    step1_result = context.get_step_result("step1")
    important_id = context.get_variable("important_id")
    # Use data from previous step
```

### 4. Compensation Design

Design compensations to handle partial failures:

```python
async def compensate_payment(context: SagaContext):
    payment_id = context.get_step_result("process_payment").get("payment_id")

    if not payment_id:
        logger.warning("No payment to refund")
        return

    try:
        return await payment_service.refund(payment_id)
    except PaymentAlreadyRefunded:
        logger.info("Payment already refunded")
        return {"status": "already_refunded"}
```

### 5. Testing Sagas

```python
# Unit test individual steps
async def test_payment_step():
    context = SagaContext(
        saga_id="test-123",
        correlation_id="corr-456",
        initiated_by="test"
    )
    context.set_variable("amount", 100)

    result = await process_payment(context)
    assert result["status"] == "success"

# Integration test full saga
async def test_order_saga():
    saga = await create_order_saga()
    execution = await orchestrator.execute(
        saga,
        initial_context={"order_id": "test-order"}
    )

    # Wait for completion
    while execution.status == SagaStatus.RUNNING:
        await asyncio.sleep(0.1)

    assert execution.status == SagaStatus.COMPLETED

# Test compensation
async def test_saga_compensation():
    # Force failure at specific step
    with mock.patch("process_payment", side_effect=PaymentError):
        execution = await orchestrator.execute(saga, context)

    assert execution.status == SagaStatus.COMPENSATED
    # Verify compensations were called
```

## Performance Considerations

### 1. Parallel Execution

Execute independent steps in parallel:

```python
saga = (
    SagaBuilder("parallel_processing")
    .step("fetch_user", fetch_user_data)
    .step("fetch_orders", fetch_order_data)
        # No dependencies, runs in parallel with fetch_user
    .step("fetch_inventory", fetch_inventory_data)
        # No dependencies, runs in parallel
    .step("aggregate", aggregate_data)
        .depends_on("fetch_user", "fetch_orders", "fetch_inventory")
    .build()
)
```

### 2. Caching

Use Redis cache for frequently accessed saga state:

```python
persistence = SagaPersistence(
    backend=PostgreSQLPersistence(db_url),
    cache_backend=RedisPersistence(
        redis_url,
        ttl_seconds=3600  # 1 hour cache
    )
)
```

### 3. Batch Operations

Batch multiple operations in a single step:

```python
async def batch_process(context: SagaContext):
    items = context.get_variable("items")

    # Process in batches
    batch_size = 100
    results = []

    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        batch_results = await process_batch(batch)
        results.extend(batch_results)

    return results
```

## Troubleshooting

### Common Issues

1. **Compensation Failures**: Ensure compensations are idempotent and handle partial states
2. **Timeout Errors**: Adjust step and saga timeouts based on service SLAs
3. **State Inconsistencies**: Use snapshots for recovery and debugging
4. **Memory Issues**: Implement pagination for large data sets in context

### Debugging Tools

```python
# Enable debug logging
logging.getLogger("backend.forge_orchestrator.saga").setLevel(logging.DEBUG)

# Inspect saga state
status = await execution.get_status()
print(json.dumps(status, indent=2))

# Get detailed history
history = state_machine.get_history(saga_id)
for transition in history:
    print(f"{transition.timestamp}: {transition}")

# Query failed sagas
failed_sagas = await persistence.query_sagas(
    status="failed",
    created_after=datetime.now() - timedelta(hours=1)
)
```

## Migration Guide

### From Traditional Transactions

```python
# Before: Traditional transaction
async def traditional_transaction():
    async with db.begin() as tx:
        await create_order(tx)
        await reserve_inventory(tx)
        await process_payment(tx)
        # All or nothing

# After: Saga pattern
saga = (
    SagaBuilder("order_processing")
    .step("create_order", create_order_action)
        .compensate_with(delete_order_action)
    .step("reserve_inventory", reserve_inventory_action)
        .compensate_with(release_inventory_action)
    .step("process_payment", process_payment_action)
        .compensate_with(refund_payment_action)
    .build()
)
```

### From Event-Driven Choreography

```python
# Before: Event-driven choreography
# Multiple services listening to events independently

# After: Orchestrated saga
# Central orchestrator coordinates all services
saga = (
    SagaBuilder("coordinated_workflow")
    .step("service_a", call_service_a)
    .step("service_b", call_service_b)
        .depends_on("service_a")
    .step("service_c", call_service_c)
        .depends_on("service_b")
    .build()
)
```

## Conclusion

The Saga Orchestration Pattern implementation in Nova Forge provides:

- **Distributed Transaction Management**: Coordinate complex workflows across services
- **Automatic Compensation**: Handle failures gracefully with rollback mechanisms
- **State Management**: Track and persist saga execution state
- **Flexible Execution**: Support for sequential, parallel, and conditional steps
- **Production Ready**: Built-in retry, timeout, and error handling
- **Observable**: Comprehensive monitoring and debugging capabilities

Use this pattern when you need to maintain data consistency across multiple services without traditional distributed transactions.