"use client";

import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_FORGE_API_URL ?? "http://localhost:8100";

export function MetricsSummary() {
  const [metrics, setMetrics] = useState<string>("");
  const [error, setError] = useState<string>("");

  useEffect(() => {
    fetch(`${API_BASE}/metrics`)
      .then((res) => (res.ok ? res.text() : ""))
      .then((text) => {
        setMetrics(text);
        setError("");
      })
      .catch((err) => {
        setError(err.message || "Failed to load metrics");
        setMetrics("");
      });
  }, []);

  return (
    <div className="space-y-2 rounded border border-slate-800 bg-slate-900/40 p-4">
      <h2 className="text-lg font-semibold">Metrics Snapshot</h2>
      {error && (
        <div className="rounded border border-red-500/40 bg-red-900/30 p-2 text-xs text-red-200">
          {error}
        </div>
      )}
      <pre className="max-h-60 overflow-y-auto text-xs text-slate-300">
        {metrics || "No metrics available."}
      </pre>
    </div>
  );
}