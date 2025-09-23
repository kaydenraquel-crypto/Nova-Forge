"""Collect simple throughput benchmarks for Nova Forge migration assets."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, Optional

from sqlmodel import Session

from .common import (
    console,
    count_rows,
    create_sqlalchemy_engine,
    iter_table_rows,
    resolve_tables,
    save_json,
)

DATA_DIRNAME = "data"
MANIFEST_FILENAME = "manifest.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark migration data access throughput.")
    parser.add_argument(
        "--sqlite-url",
        default="sqlite:///./nova_forge.db",
        help="SQLAlchemy URL for the source SQLite database.",
    )
    parser.add_argument(
        "--postgres-url",
        default="postgresql+psycopg://nova:nova@localhost:5432/nova_forge",
        help="SQLAlchemy URL for PostgreSQL target (optional).",
    )
    parser.add_argument(
        "--input-dir",
        default="backend/forge_orchestrator/migrations/output",
        help="Directory containing exported JSONL files.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional subset of tables to benchmark.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Batch size used when iterating database rows.",
    )
    parser.add_argument(
        "--output",
        help="Optional JSON file path to write benchmark results.",
    )
    return parser.parse_args()


def benchmark_sqlite(sqlite_url: str, tables, batch_size: int) -> Dict[str, Dict[str, float]]:
    engine = create_sqlalchemy_engine(sqlite_url)
    metrics: Dict[str, Dict[str, float]] = {}
    with Session(engine) as session:
        for cfg in tables:
            start = time.monotonic()
            rows = 0
            for _ in iter_table_rows(session, cfg, batch_size=batch_size):
                rows += 1
            duration = time.monotonic() - start
            metrics[cfg.name] = {
                "rows": rows,
                "seconds": duration,
                "rows_per_second": rows / duration if duration > 0 else 0.0,
            }
    return metrics


def benchmark_postgres(postgres_url: str, tables, batch_size: int) -> Optional[Dict[str, Dict[str, float]]]:
    if not postgres_url:
        return None
    engine = create_sqlalchemy_engine(postgres_url)
    metrics: Dict[str, Dict[str, float]] = {}
    try:
        with Session(engine) as session:
            for cfg in tables:
                start = time.monotonic()
                rows = 0
                for _ in iter_table_rows(session, cfg, batch_size=batch_size):
                    rows += 1
                duration = time.monotonic() - start
                metrics[cfg.name] = {
                    "rows": rows,
                    "seconds": duration,
                    "rows_per_second": rows / duration if duration > 0 else 0.0,
                }
    except Exception as exc:  # pragma: no cover
        console(f"[warn] Unable to benchmark PostgreSQL: {exc}")
        return None
    return metrics


def benchmark_files(input_dir: Path, tables) -> Dict[str, Dict[str, float]]:
    data_dir = input_dir / DATA_DIRNAME
    metrics: Dict[str, Dict[str, float]] = {}
    for cfg in tables:
        file_path = data_dir / f"{cfg.name}.jsonl"
        if not file_path.exists():
            continue
        start = time.monotonic()
        rows = 0
        with file_path.open("r", encoding="utf-8") as handle:
            for _ in handle:
                rows += 1
        duration = time.monotonic() - start
        metrics[cfg.name] = {
            "rows": rows,
            "seconds": duration,
            "rows_per_second": rows / duration if duration > 0 else 0.0,
        }
    return metrics


def main() -> None:
    args = parse_args()
    tables = resolve_tables(args.tables)

    console("Benchmarking SQLite streaming throughput...")
    sqlite_metrics = benchmark_sqlite(args.sqlite_url, tables, args.batch_size)

    console("Benchmarking PostgreSQL streaming throughput...")
    postgres_metrics = benchmark_postgres(args.postgres_url, tables, args.batch_size)

    console("Benchmarking JSONL file read throughput...")
    file_metrics = benchmark_files(Path(args.input_dir), tables)

    summary = {
        "sqlite": sqlite_metrics,
        "postgres": postgres_metrics,
        "files": file_metrics,
        "batch_size": args.batch_size,
    }

    if args.output:
        save_json(Path(args.output), summary)
        console("Benchmark results saved to " + args.output)

    def summarize(metrics: Optional[Dict[str, Dict[str, float]]], label: str) -> None:
        if metrics is None:
            console(f"{label}: unavailable")
            return
        total_rows = sum(entry["rows"] for entry in metrics.values())
        total_seconds = sum(entry["seconds"] for entry in metrics.values())
        throughput = total_rows / total_seconds if total_seconds > 0 else 0.0
        console(f"{label}: rows={total_rows} seconds={total_seconds:0.2f} throughput={throughput:0.2f} rows/s")

    summarize(sqlite_metrics, "SQLite")
    summarize(postgres_metrics, "PostgreSQL")
    summarize(file_metrics, "JSONL files")


if __name__ == "__main__":
    main()
