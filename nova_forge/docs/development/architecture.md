# Nova Forge Architecture

## Overview

Nova Forge is built on a set of guiding principles:

- **Human-on-the-loop**: Operators approve high-impact decisions and can intervene at any checkpoint.
- **Composable Services**: Prefer replaceable modules (FastAPI services, LangGraph flows, MCP adapters) over monolithic designs.
- **Security First**: Treat credential isolation, audit trails, and workspace sandboxing as baseline features.
- **Observable Everything**: Emit structured events, metrics, and traces for each workflow step.
- **UI Excellence**: Deliver an intuitive dashboard that non-specialists can navigate with confidence.

## High-Level Architecture

```
+-------------------------------------------+
|               Nova Forge UI              |
|   Next.js + Tailwind + LangGraph viz     |
+-------------------------------------------+
                 ^ REST/WebSocket
                 v
+-------------------------------------------+
|     Orchestration Control Plane (API)     |
|   FastAPI + LangGraph execution lattice   |
|   Scheduler, policy engine, task graphs   |
|   Workspace and audit coordination        |
+-------------------------------------------+
   ^ gRPC/WebSocket       ^ Redis/Events        ^ REST
   v                     v                     v
+--------------+  +-----------------+  +-----------------+
| MCP Connectors| | Workspace &      | | Telemetry Stack |
| Gemini, Codex | | Artifact Service | | OTel, Prom, S3  |
| Claude, etc.  | | Git, locks, S3   | | Grafana/LangSmith|
+--------------+  +-----------------+  +-----------------+
                 v
        AI CLI Agents in Sandboxed Runtimes
```

## Core Components

- **LangGraph Execution Lattice**: Encodes planner, builder, reviewer, and auditor states with checkpoint persistence and human breakpoints.
- **Task & Capability Graph**: Stores objectives, dependencies, skill tags, and progress telemetry (PostgreSQL + pgvector).
- **Agent Registry & Workload Manager**: Tracks registered AI CLIs, heartbeats, throttling, and capability-aware scheduling.
- **Workspace & Artifact Service**: Provisions isolated git worktrees, enforces file locks, and publishes artifacts to MinIO/S3.
- **Audit & Compliance Engine**: Aggregates automated tests, Gemini auditing flows, static analysis, and policy verdicts.
- **Observability Mesh**: Unified event schemas in Redis, metrics via Prometheus/OpenTelemetry, and LangGraph trace integration.
- **Nova Forge UI**: Next.js dashboard featuring kanban views, live agent feeds, execution traces, diff viewers, and approval workflows.

## Agent Ecosystem & Connectors

| Agent | Role | Connector Strategy |
|-------|------|--------------------|
| Codex CLI | Rapid coder, algorithmic tasks | MCP wrapper emitting git-safe patches and test hooks |
| Claude CLI / Cline | Planner and integrator for complex features | VS Code bridge + REST proxy for approvals |
| Gemini CLI | Master auditor, documentation, RAG QA | MCP server with audit/report tooling and structured JSON output |
| Cursor | Frontend/UI specialist | Socket proxy to orchestrate Cursor tasks |
| Aider | Git-native implementation assistant | Direct subprocess runner with structured diff capture |
| Future Agents | DevOps bots, OpenHands, etc. | MCP-first integration templates |

## Data & Persistence Strategy

- **PostgreSQL**: Canonical store for tasks, agents, workspaces, audits, and handoff summaries.
- **pgvector**: Semantic retrieval for context bundles and task memory.
- **Redis**: Event backbone (Pub/Sub, queues), transient locks, and rate control.
- **Object Storage (MinIO/S3)**: Large artifacts, logs, and model outputs.
- **Checkpoint Storage**: LangGraph durable execution records (Redis stream + Postgres fallback).
- **Secrets Management**: Vault-compatible interface with per-agent token scoping and rotation.
