"""Generate human-friendly performance reports from benchmark outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _load_payloads(paths: Iterable[Path]) -> List[Dict[str, Any]]:
    payloads: List[Dict[str, Any]] = []
    for path in paths:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            payloads.append(data)
    return payloads


def _render_markdown(payloads: List[Dict[str, Any]]) -> str:
    lines: List[str] = []
    for idx, payload in enumerate(payloads, start=1):
        lines.append(f"## Run {idx}")
        summary = payload.get("summary") or payload.get("summary_text")
        if isinstance(summary, str):
            lines.append(f"Summary: {summary}")
        cycles = payload.get("cycles") or payload.get("snapshots", [])
        if isinstance(cycles, int):
            lines.append(f"Cycles: {cycles}")
        avg_cpu = payload.get("avg_cpu_percent")
        if avg_cpu is None and payload.get("snapshots"):
            cpu_values = [snap.get("cpu_percent", 0) for snap in payload["snapshots"]]
            if cpu_values:
                avg_cpu = sum(cpu_values) / len(cpu_values)
        if avg_cpu is not None:
            lines.append(f"Average CPU: {avg_cpu:.2f}%")
        peak_memory = payload.get("peak_memory_mb")
        if peak_memory is None and payload.get("memory"):
            peak_memory = payload["memory"].get("peak_mb") or payload["memory"].get("rss_mb")
        if peak_memory is not None:
            lines.append(f"Peak memory: {peak_memory:.2f} MB")
        findings = payload.get("findings") or payload.get("bottlenecks")
        if findings:
            lines.append("Findings:")
            for finding in findings:
                category = finding.get("category", "unknown")
                severity = finding.get("severity", "info")
                description = finding.get("description", "")
                lines.append(f"- [{severity.upper()}] {category}: {description}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render performance benchmark reports")
    parser.add_argument("inputs", nargs="+", type=Path, help="JSON files from benchmark/load tools")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--output", type=Path, help="Optional file to write report")
    args = parser.parse_args()

    payloads = _load_payloads(args.inputs)
    if args.format == "json":
        report = json.dumps(payloads, indent=2)
    else:
        report = _render_markdown(payloads)

    print(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report)


if __name__ == "__main__":
    main()
