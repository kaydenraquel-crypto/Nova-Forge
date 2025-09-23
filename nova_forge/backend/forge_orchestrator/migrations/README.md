# Nova Forge Migration Utilities

This package contains scripts that orchestrate the transition from the SQLite persistence layer (`sqlite:///./nova_forge.db`) to PostgreSQL. The workflow is intentionally modular so each phase can be validated or retried independently.

## Workflow Overview
1. **Export SQLite data** (`export_sqlite.py`)
   - Streams each table to JSONL files with deterministic ordering
   - Emits a manifest (`manifest.json`) capturing row counts and SHA256 checksums
   - Maintains `export_state.json` so the process can resume after interruptions
2. **Import into PostgreSQL** (`import_postgres.py`)
   - Replays exported JSONL payloads into the target database using SQLModel models
   - Records inserted primary keys per table (`import_log/<table>.jsonl`) to enable rollback
   - Tracks progress and ETA using the manifest metadata
3. **Verify migration** (`verify_migration.py`)
   - Compares row counts and recomputed checksums across both databases
   - Reports any mismatches in a machine-readable summary for CI automation
4. **Rollback if needed** (`rollback.py`)
   - Consumes the import log to delete inserted rows in batches
   - Provides a dry-run mode to preview the scope of a rollback before execution
5. **Benchmark** (`migration_benchmarks.py`)
   - Measures export/import throughput and surfaces slow tables or IO bottlenecks
   - Produces both console output and JSON reports for regression tracking

Shared utilities (connection helpers, progress tracker, JSON serialization) live in `common.py` to keep scripts concise.

All scripts pull database URLs from CLI flags or environment variables to integrate with deployment tooling.
## Running the Toolkit
```
# Export from existing SQLite database
python -m backend.forge_orchestrator.migrations.export_sqlite --sqlite-url sqlite:///./nova_forge.db --output-dir backend/forge_orchestrator/migrations/output

# Import into PostgreSQL target (schema auto-create)
python -m backend.forge_orchestrator.migrations.import_postgres --postgres-url postgresql+psycopg://nova:nova@localhost:5432/nova_forge --input-dir backend/forge_orchestrator/migrations/output --create-schema

# Verify parity between source and target
python -m backend.forge_orchestrator.migrations.verify_migration --sqlite-url sqlite:///./nova_forge.db --postgres-url postgresql+psycopg://nova:nova@localhost:5432/nova_forge --manifest backend/forge_orchestrator/migrations/output/manifest.json

# Roll back rows if required (dry-run by default)
python -m backend.forge_orchestrator.migrations.rollback --postgres-url postgresql+psycopg://nova:nova@localhost:5432/nova_forge --input-dir backend/forge_orchestrator/migrations/output --apply

# Capture benchmark metrics
python -m backend.forge_orchestrator.migrations.migration_benchmarks --sqlite-url sqlite:///./nova_forge.db --postgres-url postgresql+psycopg://nova:nova@localhost:5432/nova_forge --input-dir backend/forge_orchestrator/migrations/output
```

Each CLI honours `--resume` flags and incremental state files so long-running migrations can be stopped and restarted without losing progress.
