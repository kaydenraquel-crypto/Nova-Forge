# Nova Forge Foundation Blueprint

## Identity & Purpose
- **System Name**: Nova Forge
- **Mission**: Provide a production-grade orchestration platform that coordinates real AI CLI developers (Codex CLI, Claude CLI, Gemini CLI, Cursor, etc.) to build and maintain NovaSuite and future Nova projects.
- **Primary Outcome**: Deliver NovaSuite features with predictable quality while keeping human operators in control of policy, approvals, and priorities.

## Strategic Objectives
1. **Durable Orchestration** – Planner ? Builder ? Reviewer ? Auditor workflows that can pause, resume, and recover automatically.
2. **Agent Interoperability** – Standardize access to external AI CLIs through MCP-compatible connectors and sandboxed execution harnesses.
3. **Operational Transparency** – Provide operators with real-time visibility into tasks, agent state, artifacts, and audit results via API and UI.
4. **Quality Enforcement** – Maintain a 98% quality bar through automated audits, testing gates, and guardrails around workspace access.
5. **Scalable Foundation** – Design for multi-project support, multi-tenant readiness, and cloud deployment without rework.

## Guiding Principles
- **Human-on-the-loop**: Operators approve high-impact decisions and can intervene at any checkpoint.
- **Composable Services**: Prefer replaceable modules (FastAPI services, LangGraph flows, MCP adapters) over monolithic designs.
- **Security First**: Treat credential isolation, audit trails, and workspace sandboxing as baseline features.
- **Observable Everything**: Emit structured events, metrics, and traces for each workflow step.
- **UI Excellence**: Deliver an intuitive dashboard that non-specialists can navigate with confidence.

## High-Level Architecture
```
+-------------------------------------------+
¦               Nova Forge UI              ¦
¦   Next.js + Tailwind + LangGraph viz     ¦
+-------------------------------------------+
                 ¦ REST/WebSocket
                 ?
+-------------------------------------------+
¦     Orchestration Control Plane (API)     ¦
¦   FastAPI + LangGraph execution lattice   ¦
¦   Scheduler, policy engine, task graphs   ¦
¦   Workspace and audit coordination        ¦
+-------------------------------------------+
   ¦ gRPC/WebSocket       ¦ Redis/Events        ¦ REST
   ?                     ?                     ?
+--------------+  +-----------------+  +-----------------+
¦ MCP Connectors¦ ¦ Workspace &      ¦ ¦ Telemetry Stack ¦
¦ Gemini, Codex ¦ ¦ Artifact Service ¦ ¦ OTel, Prom, S3  ¦
¦ Claude, etc.  ¦ ¦ Git, locks, S3   ¦ ¦ Grafana/LangSmith¦
+--------------+  +-----------------+  +-----------------+
                 ?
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

## Security & Compliance
- Role-scoped API tokens (admin, orchestrator, agent) with short TTLs and audit logging.
- Sandboxed execution for CLI agents via containers or Windows Sandbox analogues.
- Mandatory audit trails for workspace access, artifact uploads, and policy overrides.
- Secrets scanning and dependency policy enforcement baked into audit stage.
- Optional SOC2 alignment checklist (logging retention, access controls, incident response).

## UI/UX Tenets
- Real-time status surfaces (WebSockets/SSE) with optimistic updates and diff previews.
- Drill-down timeline for every task run (LangGraph checkpoint visualization).
- Actionable alerts (audit failure, blocked workspace, agent heartbeat loss).
- Guided onboarding to shorten operator ramp time.
- Dark and light themes aligned with NovaSuite branding.

## Operational Considerations
- **Deployment**: Docker Compose for local dev; Helm/Kubernetes manifests for staged and production environments with Pydantic Settings for configuration.
- **Resilience**: Graceful degradation when individual CLIs fail, auto-requeue policies, and health checks for connectors.
- **Cost Control**: Rate limiting per agent, budget alerts, usage analytics dashboards.
- **Testing Strategy**: Synthetic task graphs for smoke tests, agent simulators for CI, and contract tests for each MCP connector.

## Implementation Roadmap
1. **Phase 0 – Platform Bootstrap**
   - Embed LangGraph in a FastAPI control plane; define base schemas; store state locally.
   - Deliver a hello-world planner ? builder loop with checkpoint logging.
2. **Phase 1 – Agent Connectivity**
   - Ship MCP adapters for Codex and Gemini; implement capability matchmaking and assignment lifecycle.
   - Stream command output, artifacts, and handoff packs through Redis events.
3. **Phase 2 – Experience Layer**
   - Release Nova Forge UI MVP (task kanban, agent roster, live run log, artifact browser).
   - Harden API auth, introduce audit pipeline skeleton, and integrate LangGraph run viewer.
4. **Phase 3 – Quality & Guardrails**
   - Activate Gemini auditor lane, automated regression hooks, and failure auto-retry logic.
   - Add approval workflows, workspace diff previews, and policy dashboards.
5. **Phase 4 – Scale & Insights**
   - Enable multi-project tenancy, analytics, on-demand reporting, and new connector templates.

## Success Metrics
- = 90% of NovaSuite tasks executed end-to-end by Nova Forge without manual intervention.
- 98% auditor pass rate sustained over a rolling 30-day window.
- Mean time to recovery for failed agent runs < 10 minutes via auto-requeue.
- Operator satisfaction = 4.5/5 in quarterly surveys.
- Onboarding a new AI CLI in < 2 days through the connector template.

## Immediate Next Actions
1. Stand up the Phase 0 LangGraph prototype inside the new orchestrator service and validate checkpoint persistence.
2. Define the base connector interface and mock harness so AI CLIs can be plugged in during Phase 1.
3. Draft UI wireframes aligned with these data contracts and confirm with NovaSuite stakeholders.