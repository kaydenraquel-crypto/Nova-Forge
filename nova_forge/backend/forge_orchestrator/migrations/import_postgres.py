"""Import exported Nova Forge data into PostgreSQL."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict, List

from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, SQLModel

from .common import (
    ProgressTracker,
    console,
    create_sqlalchemy_engine,
    ensure_directory,
    now_iso,
    resolve_tables,
    save_json,
)

STATE_FILENAME = "import_state.json"
LOG_DIRNAME = "import_log"
DATA_DIRNAME = "data"
MANIFEST_FILENAME = "manifest.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import Nova Forge JSON export into PostgreSQL.")
    parser.add_argument(
        "--postgres-url",
        default="postgresql+psycopg://nova:nova@localhost:5432/nova_forge",
        help="SQLAlchemy URL for the target PostgreSQL database.",
    )
    parser.add_argument(
        "--input-dir",
        default="backend/forge_orchestrator/migrations/output",
        help="Directory containing export artifacts (manifest + data files).",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional subset of tables to import.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing import state and logs.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Rows to ingest per transaction batch.",
    )
    parser.add_argument(
        "--create-schema",
        action="store_true",
        help="Ensure tables exist in Postgres before import (default: False).",
    )
    return parser.parse_args()


def fresh_state(target_url: str, manifest_hash: str) -> Dict[str, object]:
    return {
        "target_url": target_url,
        "manifest_hash": manifest_hash,
        "started_at": now_iso(),
        "tables": {},
    }


def manifest_digest(manifest_path: Path) -> str:
    return hashlib.sha256(manifest_path.read_bytes()).hexdigest()


def load_manifest(path: Path) -> Dict[str, object]:
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found at {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_state(path: Path, target_url: str, manifest_hash: str, resume: bool) -> Dict[str, object]:
    if not resume or not path.exists():
        return fresh_state(target_url, manifest_hash)
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if payload.get("target_url") != target_url or payload.get("manifest_hash") != manifest_hash:
        console("[warn] Import state does not match requested target/manifest; starting fresh.")
        return fresh_state(target_url, manifest_hash)
    return payload


def write_state(path: Path, state: Dict[str, object]) -> None:
    save_json(path, state)


def update_state(state_path: Path, state: Dict[str, object], table_name: str, rows: int, completed: bool) -> None:
    table_state = state.setdefault("tables", {}).setdefault(
        table_name, {"rows_imported": 0, "completed": False}
    )
    table_state["rows_imported"] = rows
    table_state["completed"] = completed
    write_state(state_path, state)


def iter_data_lines(path: Path, skip: int) -> Iterable[str]:
    with path.open("r", encoding="utf-8") as handle:
        for index, line in enumerate(handle):
            if index < skip:
                continue
            yield line


def main() -> None:
    args = parse_args()
    input_dir = Path(args.input_dir)
    manifest_path = input_dir / MANIFEST_FILENAME
    data_dir = input_dir / DATA_DIRNAME
    log_dir = input_dir / LOG_DIRNAME
    ensure_directory(log_dir)

    manifest = load_manifest(manifest_path)
    manifest_hash = manifest_digest(manifest_path)
    tables = resolve_tables(args.tables)

    state_path = input_dir / STATE_FILENAME
    state = load_state(state_path, args.postgres_url, manifest_hash, args.resume)

    total_expected = sum(manifest.get("tables", {}).get(cfg.name, {}).get("row_count", 0) for cfg in tables)
    starting_rows = 0
    if args.resume:
        starting_rows = sum(
            state.get("tables", {}).get(cfg.name, {}).get("rows_imported", 0) for cfg in tables
        )

    tracker = ProgressTracker(total_expected, start_offset=starting_rows)

    engine = create_sqlalchemy_engine(args.postgres_url)
    if args.create_schema:
        SQLModel.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            for cfg in tables:
                table_manifest = manifest.get("tables", {}).get(cfg.name)
                if not table_manifest:
                    console(f"[skip] No manifest entry for table {cfg.name}; skipping.")
                    continue
                expected_rows = int(table_manifest.get("row_count", 0))
                log_path = log_dir / f"{cfg.name}.jsonl"
                data_path = data_dir / f"{cfg.name}.jsonl"
                if not data_path.exists():
                    console(f"[warn] Data file missing for {cfg.name}, expected at {data_path}.")
                    continue

                table_state = state.setdefault("tables", {}).setdefault(
                    cfg.name, {"rows_imported": 0, "completed": False}
                )
                imported_rows = table_state.get("rows_imported", 0) if args.resume else 0

                if imported_rows >= expected_rows and expected_rows > 0:
                    console(f"[skip] {cfg.name}: already imported {imported_rows} rows.")
                    update_state(state_path, state, cfg.name, imported_rows, completed=True)
                    continue

                if not args.resume and log_path.exists():
                    log_path.unlink()
                ensure_directory(log_path.parent)

                pending_instances: List[SQLModel] = []
                pending_keys: List[object] = []

                for line in iter_data_lines(data_path, imported_rows):
                    payload = json.loads(line)
                    instance = cfg.model.model_validate(payload)
                    pending_instances.append(instance)
                    pending_keys.append(cfg.pk_value(payload))
                    if len(pending_instances) >= args.batch_size:
                        for item in pending_instances:
                            session.merge(item)
                        session.commit()
                        with log_path.open("a", encoding="utf-8") as log_handle:
                            for pk in pending_keys:
                                log_handle.write(json.dumps({"pk": pk}) + "\n")
                        imported_rows += len(pending_instances)
                        tracker.advance(len(pending_instances))
                        update_state(
                            state_path,
                            state,
                            cfg.name,
                            imported_rows,
                            completed=imported_rows >= expected_rows,
                        )
                        console(tracker.render(prefix=f"[{cfg.name}] "))
                        pending_instances.clear()
                        pending_keys.clear()

                if pending_instances:
                    for item in pending_instances:
                        session.merge(item)
                    session.commit()
                    with log_path.open("a", encoding="utf-8") as log_handle:
                        for pk in pending_keys:
                            log_handle.write(json.dumps({"pk": pk}) + "\n")
                    tracker.advance(len(pending_instances))
                    imported_rows += len(pending_instances)
                    update_state(
                        state_path,
                        state,
                        cfg.name,
                        imported_rows,
                        completed=imported_rows >= expected_rows,
                    )
                    console(tracker.render(prefix=f"[{cfg.name}] "))
                    pending_instances.clear()
                    pending_keys.clear()

                if imported_rows >= expected_rows:
                    console(f"[done] {cfg.name}: imported {imported_rows} rows.")
                else:
                    console(
                        f"[warn] {cfg.name}: expected {expected_rows} rows but only imported {imported_rows}."
                    )

    except SQLAlchemyError as exc:
        console(f"[error] Import failed due to database error: {exc}")
        raise

    console("Import completed.")


if __name__ == "__main__":
    main()
