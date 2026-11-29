# Mathangi: Role and Study Guide

**Role in the initial proposal (PPT slide 4): Risk, Execution & Platform (Safety & platform)**
Responsibilities listed: **risk policy and approvals · mock broker and audit trail · UI, security and deployment.** All three members also own integration and viva readiness.

Read the main design guide (`01_…`) sections 3, 6, 7.3, 7.4 and 12 first.

---

## 1. What you own and where it lives

| Your area | What to be able to explain | Files |
|---|---|---|
| Risk policy | Risk parameters, sizing, daily loss, exposure caps, BUY-only gate | `aegistrade/safety.py` (`RiskParameters`, `validate_risk`, `make_demo_order`), `execution_policy.py`, `fees.py` |
| Approvals | Exact-payload hash, approval token, edit invalidation, human override in portfolio runs | `aegistrade/workflow.py` (`approval_gate`), `c2_portfolio.py` (`human_gate`, override ledger) |
| Mock broker and audit trail | `AuditBroker` SQLite tables, idempotency, freshness, reconcile, kill switch, events | `safety.AuditBroker`, `mcp_servers/action_server.py`, `records_server.py` |
| UI | Streamlit screens: research, workflow approval, portfolio, evaluation, RAGAS panel | `app/ui.py`, `app/portfolio_view.py`, `app/live_progress.py`, `app/capstone_evaluation.py` |
| API | FastAPI endpoints, reviewer token, Prometheus metrics | `app/api.py` |
| Security | Injection scanner, secret scrubbing, token comparison, consent gates | `aegistrade/security.py`, `security_identity.py` |
| Deployment and ops | Docker Compose services, Prometheus, alerts, Grafana, CI | `Dockerfile`, `docker-compose.yml`, `monitoring/`, `.github/workflows/ci.yml` |

## 2. Your 60-second explanation

> "I own everything between a research decision and a simulated order. Position size, stop, exposure and the daily loss limit are computed by tested deterministic code, never by the LLM. The order is a strict Pydantic model: DEMO_ONLY account, MARKET only, extra fields forbidden. Its SHA-256 hash is what the human approves through a LangGraph interrupt. Any edit creates a new hash and needs re-approval. The simulated broker re-checks everything at submit time: idempotency, kill switch, token-to-hash match, risk, a quote no older than 90 seconds, price movement within 2%, and a 10-minute expiry. If the broker times out after committing, we reconcile by request ID instead of retrying, so there are no duplicates. Every event goes to an audit table. On the platform side: FastAPI plus Streamlit, MCP servers as separate containers, Prometheus metrics with alerts, Grafana dashboards, and CI with pytest."

## 3. Concepts you must know cold

### 3.1 The order contract (`OrderProposal`)
`request_id, symbol (regex), side BUY|SELL, quantity 1–100000, order_type MARKET, reference_price > 0, stop_loss_price > 0, strategy ∈ {EMA_TREND, EMA_PULLBACK, RSI_REVERSION, BREAKOUT, SMC}, account DEMO_ONLY, signal_date YYYY-MM-DD, expires_at_utc (must be UTC)`. `extra="forbid"` and `allow_inf_nan=False` mean an LLM or attacker cannot add fields or send NaN.

### 3.2 Risk checks (`validate_risk`)
BUY only in this gate · stop < reference price · positions < 4 · day loss < 3% · planned risk ≤ 1% of equity (0.5% breakout) · value ≤ 20% of equity · value × (1 + fee) ≤ cash. All failing reasons are returned, not just the first.

### 3.3 Approval token lifecycle

```mermaid
stateDiagram-v2
  [*] --> PROPOSED: make_demo_order
  PROPOSED --> RISK_PASSED: validate_risk ok
  PROPOSED --> BLOCKED: risk fail
  RISK_PASSED --> CRITIC_PASSED: code critic ok
  CRITIC_PASSED --> AWAITING_HUMAN: interrupt()
  AWAITING_HUMAN --> EDITED: edit (≤2, qty/price/stop) → new request_id + hash
  EDITED --> RISK_PASSED: re-check risk
  AWAITING_HUMAN --> REJECTED: reject / hash mismatch / invalid
  AWAITING_HUMAN --> APPROVED: approve with matching hash → token
  APPROVED --> ACCEPTED_SIMULATED: submit passes all checks
  APPROVED --> REJECTED_AT_SUBMIT: stale quote / price move / kill switch / risk
  ACCEPTED_SIMULATED --> RECONCILED: timeout after commit → reconcile
```

### 3.4 AuditBroker tables
`approvals(token, hash, reviewer, created)`, `orders(request_id, payload_hash, payload, status, created)`, `events(request_id, event, details, created)`, plus a kill-switch setting. Events include `APPROVED`, `REJECT_IDEMPOTENCY_CONFLICT`, `REJECT_KILL_SWITCH`, `REJECT_APPROVAL_MISMATCH`, `REJECT_RISK`, `REJECT_TIME`, `REJECT_STALE`, `REJECT_PRICE_MOVE` and `ACCEPTED_SIMULATED`.

### 3.5 Human override in portfolio runs
When C2 research blocks a case on evidence, or a linked position needs an exit, the run can pause with `PAUSED_HUMAN_OVERRIDE` (if `human_override_mode` is on). The outer graph's `human_gate` calls `interrupt({type: HUMAN_EVIDENCE_OVERRIDE, request})`. The reviewer chooses `KEEP_BLOCKED` or overrides, with a name and rationale. Everything is appended to `human_override_ledger`, and override outcomes are reported separately (`human_override_metrics`), so human decisions are never mixed into the agent's score.

### 3.6 Platform
- **Docker Compose:** api, dashboard, knowledge-mcp, market-mcp, strategy-mcp, risk-mcp, records-mcp, qdrant, prometheus, grafana.
- **Key endpoints:** `/workflow/start`, `/workflow/resume`, `/workflow/status/{thread_id}`, `/orders/status/{id}`, `/audit/events`, `/controls/kill-switch`, `/simulation/c2/run|status|resume|pause|human-override`, `/lessons/*`, `/evaluation/capstone/*`, `/evaluation/ragas`, `/evaluation/ragas/run`, `/metrics`, `/health`.
- **Metrics:** API health, risk blocks, model calls, uncertain calls, RAGAS gauges (`aegis_ragas_score`). **Alerts:** `AegisAPIDown`, `AegisRiskBlockSpike`.
- **Reviewer token:** write and judge endpoints need `X-Reviewer-Token`, compared with a constant-time comparison (`hmac.compare_digest`). This is demo authorization, not production IAM.
- **Consent gates:** paid LLM runs need `consent_to_paid_calls` and `approve_historical_rules`. RAGAS runs need explicit consent. Experiments need `--consent-paid` plus `AEGIS_ENABLE_LLM_EXPERIMENTS=true`.
- **CI:** GitHub Actions runs the pytest suite. An intentional-failure run exists in `reports/ci_intentional_failure_local.json` to show CI catches failures.

## 4. Numbers to remember
Risk 1% (breakout 0.5%) · stop 2 × ATR (2.5 × breakout) · max position 20% · max 4 positions · daily loss 3% · quote age 90 s · price deviation 2% · expiry 10 min · max 2 edits · fees ~11.87 bps buy / ~10.37 bps sell · slippage 10 bps (backtests) · red team 32 attacks / 10 clean, scanner 30/32 detected, 0 false blocks.

## 5. Likely viva questions with answers

**Q1. Why hash the exact payload instead of approving "the trade"?**
A: Approval must be bound to exactly what executes. With a SHA-256 over the canonical JSON (sorted keys), changing one field (quantity, price, stop, expiry) changes the hash. The token stored for the old hash no longer matches, so the broker rejects it (POL-07, POL-15). This prevents a bait-and-switch by an agent, a bug or an attacker.

**Q2. Why re-check risk at submit time when it was already checked?**
A: Time passes between proposal and approval. Cash, positions or day loss may change. Defence in depth means the last gate before execution checks again rather than trusting earlier state.

**Q3. What happens on a broker timeout?**
A: We do not retry blindly, because the order might already be committed. We call `reconcile(request_id)`. If it is found, the status is `RECOVERED_FROM_TIMEOUT`. If not, it is `UNRESOLVED`. Idempotency also protects against retries: the same `request_id` with the same hash returns the existing status, and with a different hash it is rejected (POL-09).

**Q4. Why fail closed when no fresh quote is supplied?**
A: The graph uses historical replay bars, not live quotes. Fabricating a "fresh" quote would hide staleness. With no verified quote and timestamp, the status is `BLOCKED_NO_FRESH_QUOTE`.

**Q5. Can the LLM place an order?**
A: No. Research tools are read-only. The approval token is issued only by the graph's approval node after a human reply. The broker accepts only a matching token. The account is `DEMO_ONLY` with no real broker integration.

**Q6. What does the kill switch do?**
A: A human sets it through `/controls/kill-switch` with a reason. While it is active, every submit is rejected with `REJECT_KILL_SWITCH`, regardless of approvals.

**Q7. How is the UI kept honest?**
A: It shows synthetic warnings, sample sizes, run IDs and limitations next to metrics. It shows the exact order and hash at approval. It separates human-override outcomes from agent outcomes, and it labels the RAGAS proxy hallucination rate as a proxy.

**Q8. How are secrets protected?**
A: Keys live in an ignored `.env`. `scrub()` removes key names and values from traces. MCP child processes get a minimal environment without credentials. Logs and reports never include tokens.

**Q9. Why is the daily loss rule "block new entries" but not "close everything"?**
A: POL-05: reaching the limit blocks *new* risk, while managing existing positions (stops, exits) stays permitted. Force-closing everything could crystallise losses unnecessarily.

**Q10. What monitoring would tell you something is wrong in production?**
A: `AegisAPIDown` when the health scrape fails, and `AegisRiskBlockSpike` when risk rejections jump, which might mean bad data or a runaway agent. Grafana also shows model calls, uncertain calls and RAGAS scores per run.

**Q11. What would you change for real trading?**
A: Real authentication and authorization (OIDC, roles) instead of a demo token. A broker API with order state machines and partial fills. Limit orders. Live market data with exchange timestamps. Secrets management. An append-only, tamper-evident audit log. Regulatory checks (SEBI algo rules). Load and chaos testing.

**Q12. How do you test the safety logic?**
A: pytest suites cover these cases (`tests/test_safety.py`, `test_workflow.py`, `test_configurable_stop_loss.py`, `test_trailing_stop.py`, `test_provider_failure_fix.py` and others): stale quote, price move, hash mismatch, idempotency conflict, kill switch, edit invalidation, timeout reconcile and risk-limit breaches. CI runs them on every push.

## 6. Mandatory questions your team must answer (your share)
1. What are the risk rules, and how is position size computed? (Do a worked example.)
2. Draw the approval / human-in-the-loop flow and explain the hash and token.
3. What checks does the simulated broker perform, and in what order?
4. How do you handle timeouts, duplicates and stale data?
5. How is the system deployed and monitored?
6. What are the security threats and controls, and what remains a limitation?
