# Mathangi — Safety and Platform Role Guide

## Proposal responsibility

The initial proposal assigns Mathangi **risk policy and approvals, mock broker and audit trail, UI, security and deployment**. All members still share integration and viva readiness.

## What to present as your contribution

1. Defined the boundary between LLM research and deterministic risk/execution controls.
2. Implemented/explained typed risk checks, exact-payload approval concepts, idempotency and simulated-order reconciliation.
3. Designed `HUMAN_EVIDENCE_OVERRIDE` eligibility, separate immutable review events and linked entry/exit outcome lifecycle.
4. Built/explained the Streamlit/FastAPI UI/API contract, alerts, saved-run restoration and readable error categories.
5. Defined the threat model, E2 defence OFF/ON test, clean false-block measurement and secret handling.
6. Prepared Docker Compose, CI, Prometheus/Grafana and operational evidence while keeping live trading disabled.

## Files you must know

`app/ui.py`, `app/api.py`, `app/live_progress.py`, `app/portfolio_view.py`, `aegistrade/safety.py`, `aegistrade/workflow.py`, `mcp_servers/risk_server.py`, `mcp_servers/action_server.py`, `mcp_servers/records_server.py`, `docker-compose.yml`, `prometheus.yml`, `grafana/`, `.github/workflows/`.

## Your five-minute explanation

Begin with “simulation only.” Show that research agents never receive the restricted write tool. Explain the difference between a C2 recommendation, deterministic risk validation, human evidence override and simulated fill. Walk through one override lifecycle and why protective exits never wait for a person. Then explain E2 attacks/clean controls and how Prometheus/Grafana summarize but do not replace the ledger.

## Questions you must answer

- Which decisions belong to model, code and human?
- What binds an approval to the exact payload?
- How do retries avoid duplicate simulated orders?
- Why is `KEEP_BLOCKED` lighter than `APPROVE_OVERRIDE`?
- What happens if the UI/API restarts during a paused graph?
- What is disabled when E2 defences are OFF, and what remains enforced?
- What is the reviewer token’s limitation?
- Which evidence proves deployment, failed CI and a fired alert?

## Evidence to keep ready

- API health and simulation-only banner.
- One human interrupt/Command(resume) trace.
- One risk/fee recomputation and idempotency record.
- E2 attack and clean-control summary.
- Grafana panel plus the underlying run ID.
- CI result, alert screenshot and secret-scan result.

## Do not overclaim

Do not describe the reviewer token as production RBAC, call Grafana the primary audit record, or imply that a human override rewrites the original C2 decision.
