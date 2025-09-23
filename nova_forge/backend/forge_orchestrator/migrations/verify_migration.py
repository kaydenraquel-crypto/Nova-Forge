"""Verify parity between SQLite source data and PostgreSQL target."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict, Optional

from sqlmodel import Session

from .common import (
    TableConfig,
    console,
    count_rows,
    create_sqlalchemy_engine,
    iter_table_rows,
    normalize_record,
    now_iso,
    resolve_tables,
    save_json,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify SQLite vs PostgreSQL migration results.")
    parser.add_argument(
        "--sqlite-url",
        default="sqlite:///./nova_forge.db",
        help="SQLAlchemy URL for the source SQLite database.",
    )
    parser.add_argument(
        "--postgres-url",
        default="postgresql+psycopg://nova:nova@localhost:5432/nova_forge",
        help="SQLAlchemy URL for the target PostgreSQL database.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional subset of tables to verify.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Rows to hash per batch when computing checksums.",
    )
    parser.add_argument(
        "--manifest",
        default="backend/forge_orchestrator/migrations/output/manifest.json",
        help="Optional manifest path to include expected row counts/checksums.",
    )
    parser.add_argument(
        "--output",
        help="Optional path to write verification summary as JSON.",
    )
    return parser.parse_args()


def compute_checksum(session: Session, table: TableConfig, *, batch_size: int) -> Dict[str, object]:
    digest = hashlib.sha256()
    total = 0
    for model in iter_table_rows(session, table, batch_size=batch_size):
        record = normalize_record(model)
        line = json.dumps(record, sort_keys=True, separators=(",", ":"))
        digest.update(line.encode("utf-8"))
        total += 1
    return {"row_count": total, "checksum": digest.hexdigest()}


def load_manifest(path: str) -> Optional[Dict[str, object]]:
    manifest_path = Path(path)
    if not manifest_path.exists():
        return None
    with manifest_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    args = parse_args()
    tables = resolve_tables(args.tables)

    manifest = load_manifest(args.manifest)

    sqlite_engine = create_sqlalchemy_engine(args.sqlite_url)
    postgres_engine = create_sqlalchemy_engine(args.postgres_url)

    results: Dict[str, Dict[str, object]] = {}
    overall_match = True

    with Session(sqlite_engine) as sqlite_session, Session(postgres_engine) as postgres_session:
        for cfg in tables:
            sqlite_stats = compute_checksum(sqlite_session, cfg, batch_size=args.batch_size)
            postgres_stats = compute_checksum(postgres_session, cfg, batch_size=args.batch_size)
            entry: Dict[str, object] = {
                "sqlite": sqlite_stats,
                "postgres": postgres_stats,
                "match": sqlite_stats == postgres_stats,
            }
            if manifest:
                expected = manifest.get("tables", {}).get(cfg.name)
                if expected:
                    entry["expected"] = expected
                    if expected.get("row_count") != sqlite_stats["row_count"]:
                        entry.setdefault("issues", []).append(
                            f"SQLite rows {sqlite_stats['row_count']} do not match manifest {expected['row_count']}"
                        )
                    if expected.get("checksum") != sqlite_stats["checksum"]:
                        entry.setdefault("issues", []).append("SQLite checksum differs from manifest")
            if not entry["match"]:
                overall_match = False
                entry.setdefault("issues", []).append("Row counts or checksums differ between databases")
                console(
                    f"[mismatch] {cfg.name}: sqlite={sqlite_stats} postgres={postgres_stats}"
                )
            else:
                console(f"[ok] {cfg.name}: row_count={sqlite_stats['row_count']}")
            results[cfg.name] = entry

    summary = {
        "generated_at": now_iso(),
        "sqlite_url": args.sqlite_url,
        "postgres_url": args.postgres_url,
        "overall_match": overall_match,
        "tables": results,
    }

    if args.output:
        save_json(Path(args.output), summary)
        console("Verification summary written to " + args.output)

    if not overall_match:
        console("Verification failed. See mismatches above.")
        raise SystemExit(1)

    console("Verification succeeded: all tables match.")


if __name__ == "__main__":
    main()
