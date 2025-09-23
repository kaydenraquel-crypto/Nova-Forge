"use client";

import { useEffect, useRef, useState } from "react";

import { API_BASE } from "../lib/api";

type TelemetryEvent = {
  event: string;
  timestamp: string;
  [key: string]: unknown;
};

export function TelemetryLog() {
  const [entries, setEntries] = useState<TelemetryEvent[]>([]);
  const [status, setStatus] = useState<string>("Connecting…");
  const retryRef = useRef<number>(0);
  const eventSourceRef = useRef<EventSource | null>(null);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const connect = () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
      setStatus("Connecting…");
      const source = new EventSource(`${API_BASE}/telemetry/stream`);
      eventSourceRef.current = source;

      source.onopen = () => {
        retryRef.current = 0;
        setStatus("Connected");
      };

      source.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data) as TelemetryEvent;
          setEntries((prev) => {
            const next = [...prev, parsed];
            if (next.length > 100) {
              next.shift();
            }
            return next;
          });
        } catch (err) {
          setStatus(`Telemetry parse error: ${(err as Error).message}`);
        }
      };

      source.onerror = () => {
        source.close();
        eventSourceRef.current = null;
        const nextDelay = Math.min(15000, 1000 * 2 ** retryRef.current);
        retryRef.current += 1;
        setStatus(`Disconnected. Retrying in ${Math.round(nextDelay / 1000)}s…`);
        if (reconnectTimeoutRef.current) {
          clearTimeout(reconnectTimeoutRef.current);
        }
        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, nextDelay);
      };
    };

    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  return (
    <div className="space-y-2 rounded border border-slate-800 bg-slate-900/40 p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Live Telemetry</h2>
        <span className="text-xs uppercase tracking-wide text-slate-400">{status}</span>
      </div>
      <div className="max-h-80 overflow-y-auto text-xs text-slate-300">
        {entries.length === 0 && status === "Connected" && <p>Waiting for telemetry events…</p>}
        {entries
          .slice()
          .reverse()
          .map((entry, index) => (
            <pre
              key={`${entry.timestamp}-${index}`}
              className="whitespace-pre-wrap border-b border-slate-800 pb-2"
            >
              {JSON.stringify(entry, null, 2)}
            </pre>
          ))}
      </div>
    </div>
  );
}
