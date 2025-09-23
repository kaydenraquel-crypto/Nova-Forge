"""Rollback previously imported rows from PostgreSQL using migration logs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from .common import (
    console,
    create_sqlalchemy_engine,
    ensure_directory,
    now_iso,
    resolve_tables,
    save_json,
)

STATE_FILENAME = "import_state.json"
LOG_DIRNAME = "import_log"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rollback PostgreSQL rows inserted during migration.")
    parser.add_argument(
        "--postgres-url",
        default="postgresql+psycopg://nova:nova@localhost:5432/nova_forge",
        help="SQLAlchemy URL for the PostgreSQL database.",
    )
    parser.add_argument(
        "--input-dir",
        default="backend/forge_orchestrator/migrations/output",
        help="Directory that contains import logs and state file.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional subset of tables to roll back.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Primary keys to delete per transaction batch.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Execute deletions. Without this flag a dry-run summary is printed.",
    )
    return parser.parse_args()


def load_log(path: Path) -> List[Dict[str, object]]:
    if not path.exists():
        return []
    entries: List[Dict[str, object]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            entries.append(json.loads(line))
    return entries


def load_state(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    args = parse_args()
    input_dir = Path(args.input_dir)
    log_dir = input_dir / LOG_DIRNAME
    state_path = input_dir / STATE_FILENAME

    tables = resolve_tables(args.tables)
    state = load_state(state_path)

    summary: Dict[str, Dict[str, int]] = {}
    total_rows = 0

    for cfg in tables:
        log_path = log_dir / f"{cfg.name}.jsonl"
        entries = load_log(log_path)
        pk_values = [entry.get("pk") for entry in entries if "pk" in entry]
        summary[cfg.name] = {"entries": len(pk_values)}
        total_rows += len(pk_values)

    console(f"Rollback summary (dry-run={not args.apply}):")
    for table, stats in summary.items():
        console(f"  - {table}: {stats['entries']} rows queued for deletion")
    console(f"Total rows queued: {total_rows}")

    if not args.apply:
        console("Dry run complete. Re-run with --apply to execute rollback.")
        return

    engine = create_sqlalchemy_engine(args.postgres_url)

    try:
        with Session(engine) as session:
            for cfg in tables:
                log_path = log_dir / f"{cfg.name}.jsonl"
                entries = load_log(log_path)
                if not entries:
                    console(f"[skip] No log entries for {cfg.name}")
                    continue
                pk_values = [entry.get("pk") for entry in entries if "pk" in entry]
                if not pk_values:
                    console(f"[skip] No primary key data available for {cfg.name}")
                    continue
                pk_column = getattr(cfg.model, cfg.primary_key)
                deleted = 0
                for index in range(0, len(pk_values), args.batch_size):
                    chunk = pk_values[index : index + args.batch_size]
                    stmt = delete(cfg.model).where(pk_column.in_(chunk))
                    result = session.exec(stmt)
                    session.commit()
                    deleted += result.rowcount if result.rowcount is not None else len(chunk)
                console(f"[done] {cfg.name}: deleted {deleted} rows")
                summary[cfg.name]["deleted"] = deleted
                # Update import state to reflect rollback
                if state:
                    table_state = state.get("tables", {}).get(cfg.name)
                    if table_state:
                        table_state["rows_imported"] = max(
                            0, table_state.get("rows_imported", 0) - summary[cfg.name]["entries"]
                        )
                        table_state["completed"] = False
                        table_state["rolled_back_at"] = now_iso()
        if state:
            save_json(state_path, state)
    except SQLAlchemyError as exc:
        console(f"[error] Rollback failed: {exc}")
        raise

    console("Rollback completed.")


if __name__ == "__main__":
    main()
