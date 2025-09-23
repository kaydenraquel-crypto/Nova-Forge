"""Export Nova Forge SQLite data to JSON for PostgreSQL migration."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict, List

from sqlmodel import Session

from .common import (
    ProgressTracker,
    console,
    count_rows,
    create_sqlalchemy_engine,
    ensure_directory,
    iter_table_rows,
    load_json,
    normalize_record,
    now_iso,
    read_existing_lines,
    resolve_tables,
    save_json,
)

STATE_FILENAME = "export_state.json"
MANIFEST_FILENAME = "manifest.json"
DATA_DIRNAME = "data"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Nova Forge SQLite data to JSONL files.")
    parser.add_argument(
        "--sqlite-url",
        default="sqlite:///./nova_forge.db",
        help="SQLAlchemy URL for the source SQLite database.",
    )
    parser.add_argument(
        "--output-dir",
        default="backend/forge_orchestrator/migrations/output",
        help="Directory where export artifacts will be written.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional subset of tables to export (defaults to all supported tables).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from an existing export state without re-writing completed rows.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Number of rows to stream per database batch.",
    )
    return parser.parse_args()


def fresh_state(source_url: str) -> Dict[str, object]:
    return {
        "source_url": source_url,
        "started_at": now_iso(),
        "tables": {},
    }


def load_state(path: Path, source_url: str, *, resume: bool) -> Dict[str, object]:
    if not resume:
        return fresh_state(source_url)
    payload = load_json(path, None)
    if not payload:
        return fresh_state(source_url)
    if payload.get("source_url") != source_url:
        console(
            "[warn] Export state source URL does not match provided URL; starting new state file."
        )
        return fresh_state(source_url)
    return payload


def save_state(path: Path, state: Dict[str, object]) -> None:
    save_json(path, state)


def update_state(path: Path, state: Dict[str, object], table_name: str, rows_written: int, *, completed: bool) -> None:
    table_state = state.setdefault("tables", {}).setdefault(
        table_name, {"rows_written": 0, "completed": False}
    )
    table_state["rows_written"] = rows_written
    table_state["completed"] = completed
    save_state(path, state)


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    ensure_directory(output_dir)
    data_dir = output_dir / DATA_DIRNAME
    ensure_directory(data_dir)
    state_path = output_dir / STATE_FILENAME
    manifest_path = output_dir / MANIFEST_FILENAME

    state = load_state(state_path, args.sqlite_url, resume=args.resume)

    tables = resolve_tables(args.tables)
    engine = create_sqlalchemy_engine(args.sqlite_url)

    with Session(engine) as session:
        table_counts: Dict[str, int] = {cfg.name: count_rows(session, cfg) for cfg in tables}

    total_rows = sum(table_counts.values())
    starting_rows = 0
    if args.resume:
        starting_rows = sum(
            state.get("tables", {}).get(cfg.name, {}).get("rows_written", 0) for cfg in tables
        )
    tracker = ProgressTracker(total_rows, start_offset=starting_rows)

    manifest_tables: Dict[str, Dict[str, object]] = {}

    with Session(engine) as session:
        for cfg in tables:
            total_for_table = table_counts[cfg.name]
            existing_lines: List[str] = []
            if args.resume:
                existing_lines = read_existing_lines(data_dir / f"{cfg.name}.jsonl")
            rows_written = len(existing_lines) if args.resume else 0

            digest = hashlib.sha256()
            if existing_lines:
                for line in existing_lines:
                    if not line:
                        continue
                    digest.update(line.encode("utf-8"))
                console(f"[resume] {cfg.name}: found {len(existing_lines)} rows; continuing export.")

            path = data_dir / f"{cfg.name}.jsonl"
            mode = "a" if args.resume and rows_written else "w"
            processed = rows_written

            if total_for_table == 0:
                update_state(state_path, state, cfg.name, 0, completed=True)
                manifest_tables[cfg.name] = {
                    "row_count": 0,
                    "checksum": digest.hexdigest(),
                }
                continue

            with path.open(mode, encoding="utf-8") as handle:
                if processed >= total_for_table:
                    console(f"[skip] {cfg.name}: already exported {processed} rows.")
                for model in iter_table_rows(
                    session, cfg, batch_size=args.batch_size, offset=processed
                ):
                    record = normalize_record(model)
                    line = json.dumps(record, sort_keys=True, separators=(",", ":"))
                    handle.write(line + "\n")
                    digest.update(line.encode("utf-8"))
                    processed += 1
                    tracker.advance(1)
                    if processed % args.batch_size == 0 or processed == total_for_table:
                        update_state(
                            state_path,
                            state,
                            cfg.name,
                            processed,
                            completed=processed >= total_for_table,
                        )
                        console(tracker.render(prefix=f"[{cfg.name}] "))

            update_state(
                state_path,
                state,
                cfg.name,
                processed,
                completed=processed >= total_for_table,
            )
            manifest_tables[cfg.name] = {
                "row_count": total_for_table,
                "checksum": digest.hexdigest(),
            }

    manifest = {
        "source_url": args.sqlite_url,
        "generated_at": now_iso(),
        "tables": manifest_tables,
    }
    save_json(manifest_path, manifest)
    console("Export complete. Manifest written to " + str(manifest_path))


if __name__ == "__main__":
    main()
