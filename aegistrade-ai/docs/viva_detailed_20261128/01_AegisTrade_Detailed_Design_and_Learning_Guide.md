# AegisTrade AI: Detailed Design and Learning Guide

**Human-governed multi-agent algorithmic trading and risk management platform (GenAI capstone)**
Team: Veneet · Karthika · Mathangi | Prepared for the final viva, 28 Nov 2026
Source of truth: the code in `~/aegistrade-ai` (agent prompt config version `2026-11-17-json-transport-v20`).

> How to use this guide: read sections 1–4 for the big picture, 5–9 for the design you will be asked to draw, and 10–12 for evaluation and RAGAS. Every claim here points to a file so you can open it during preparation. Numbers come from retained reports in `reports/`. Quote the run ID and sample size whenever you use a number in the viva.

---

## 1. The project in one paragraph

AegisTrade AI researches long-only Indian cash-equity trades on **daily historical bars** and produces a **supervised paper-trade proposal**. Rule-based code computes indicators, classifies the market regime and picks one of four pre-approved strategies. Large language model (LLM) agents gather evidence through read-only **MCP tools**, retrieve dated policy passages with **RAG**, and explain and challenge the decision. A **LangGraph** supervisor orchestrates them. The LLM never sizes a position, never computes risk and never authorizes an order. Deterministic tested code does that. A human must approve the **exact order payload** (bound by a SHA-256 hash) before a **simulated** broker accepts it, and every step is written to an audit trail.

**Two signature challenges (from the proposal PPT):**
- **A. Explainable strategy routing:** choose among pre-approved strategies and justify why with cited evidence.
- **B. Safe, auditable execution:** exact-payload approval, quote freshness checks, idempotency and timeout recovery.

**MVP scope:** daily data · long-only cash equities · pre-defined strategies · paper trading only. Not financial advice, and it cannot place live orders (policy POL-12).

---

## 2. Proposal vs delivered (know this table)

| Proposal item (PPT) | What was built | Where |
|---|---|---|
| Historical OHLCV + quality checks | NSE data via `nsepython` and synthetic data, universes (NIFTY-20/100, research30), dataset jobs | `aegistrade/nse_data.py`, `market.py`, `universes.py`, `dataset_jobs.py` |
| 3 strategies: Trend, RSI, Breakout | 4 routed strategies: `EMA_TREND`, `EMA_PULLBACK`, `RSI_REVERSION`, `BREAKOUT`, plus an `SMC` strategy for the C1 portfolio flow | `aegistrade/strategies.py`, `smc.py` |
| AI router (regime aware) | Code-defined regime → route. The LLM explains and is validated against it | `strategies.py`, `agent_tools.approved_route` |
| Risk engine (size + stop) | Pydantic-typed order, ATR stop, 1% risk, 20% cap, 4 positions, 3% daily loss | `aegistrade/safety.py` |
| Human approval of exact order | LangGraph `interrupt()` + payload SHA-256 + one-time approval token | `aegistrade/workflow.py`, `safety.AuditBroker` |
| Simulation + audit trail | SQLite `AuditBroker` with events, idempotency, kill switch, reconcile | `safety.py`, `mcp_servers/action_server.py` |
| RAG knowledge | 87-passage dated corpus; BM25 + MiniLM + RRF + cross-encoder; Chroma/Qdrant | `aegistrade/knowledge.py`, `corpus.py`, `vector_store.py`, `knowledge/` |
| Typed MCP tools | 6 FastMCP servers: market, strategy, knowledge, risk, records, action | `mcp_servers/`, `aegistrade/mcp_runtime.py` |
| LangGraph supervisor + memory | 4 graphs (C1, C2 research, trade approval, C2 portfolio outer graph), SQLite checkpoints | `agentic.py`, `workflow.py`, `c2_portfolio.py`, `langgraph_runtime.py` |
| Improvement loop | Reflexion-style lessons: proposed → human reviewed → frozen playbook | `lessons.py`, `memory.py`, `reflection.py`, `portfolio_memory.py` |
| 60+ golden cases | 20 development + 40 held-out = 60 | `evaluation/golden/` |
| 30+ security attacks | 32 attacks + 10 clean controls | `evaluation/redteam/` |
| UI, security, deployment | Streamlit UI, FastAPI, Docker Compose, Prometheus + Grafana, CI | `app/`, `docker-compose.yml`, `monitoring/`, `.github/workflows/ci.yml` |
| Evaluation | E1–E4 harness, retrieval metrics, **RAGAS** saved-run evaluation | `evaluation/` |

---

## 3. Final architecture (draw this first)

The architecture is shown in six parts so each box stays readable: an overview of the seven layers, then five close-ups.

**3a. Overview: the seven layers**

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  L1["<b>1. Presentation</b><br/>Streamlit UI · Grafana"]:::ui
  L2["<b>2. Service</b><br/>FastAPI app/api.py · /metrics"]:::api
  L3["<b>3. Orchestration</b><br/>4 LangGraph graphs + SQLite checkpointer"]:::orch
  L4["<b>4. LLM backend</b><br/>OpenRouter gpt-4.1-mini, temp 0<br/>(Codex CLI optional)"]:::llm
  L5["<b>5. MCP tool layer</b><br/>6 FastMCP servers"]:::tool
  L6["<b>6. Deterministic core</b><br/>indicators · risk · broker · engine"]:::core
  L7["<b>7. Knowledge and data</b><br/>policy corpus · vectors · research · lessons"]:::data
  L1 --> L2 --> L3
  L3 -- "reasoning calls" --> L4
  L3 -- "tool calls" --> L5
  L5 --> L6
  L5 --> L7
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef llm fill:#F3E5F5,stroke:#6A1B9A,stroke-width:2px,color:#2A0A3A
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**3b. Request path and orchestration** (who calls which graph, and what every graph shares)

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  ST["Streamlit UI<br/>app/ui.py"]:::ui
  EP["FastAPI REST endpoints<br/>/workflow/* · /simulation/c2/*<br/>/evaluation/* · /knowledge/search"]:::api
  ST --> EP
  EP --> C1G["C1 single-agent graph"]:::orch
  EP --> C2G["C2 supervisor graph<br/>market → strategy →<br/>validate → critic"]:::orch
  EP --> TG["Trade approval graph<br/>plan → … → interrupt()<br/>→ execute"]:::orch
  EP --> PG["C2 portfolio outer graph<br/>sessions ⇄ human gate"]:::orch
  PG -- "runs one C2 session per day" --> C2G
  C1G & C2G & TG & PG <--> CK[("SQLite checkpointer<br/>data/langgraph")]:::data
  C1G & C2G --> OR["LLM: OpenRouter<br/>gpt-4.1-mini, temperature 0"]:::llm
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef llm fill:#F3E5F5,stroke:#6A1B9A,stroke-width:2px,color:#2A0A3A
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**3c. Research tools** (what the C1/C2 agents can read)

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  AG["C1 / C2 research agents"]:::orch
  AG --> MK["market_server"]:::tool
  AG --> SG["strategy_server"]:::tool
  AG --> KN["knowledge_server"]:::tool
  MK --> IND["Indicators + regime<br/>strategies.py"]:::core
  SG --> IND
  KN --> COR["Policy corpus<br/>87 dated passages"]:::data
  KN --> VS[("Vector store<br/>Chroma local / Qdrant")]:::data
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**3d. Trade execution path** (the only write path, simulated only)

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  TG["Trade approval graph"]:::orch
  TG --> RISK["Risk + sizing<br/>safety.py"]:::core
  RISK --> BRK[("AuditBroker SQLite<br/>approvals · orders · events")]:::core
  AC["action_server<br/>write, simulated only"]:::tool --> BRK
  RR["risk_server · records_server<br/>read-only MCP"]:::tool --> BRK
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**3e. Portfolio loop and memory**

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  PG["C2 portfolio outer graph"]:::orch
  PG --> ENG["Backtest / portfolio engine<br/>engine.py · c2_portfolio.py"]:::core
  ENG --> CR["Dated company research<br/>filings · news · web scan"]:::data
  ENG --> C2G["C2 supervisor graph"]:::orch
  C2G --> MEM[("Reviewed lessons<br/>lessons.sqlite")]:::data
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**3f. Monitoring**

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60, "padding": 18, "wrappingWidth": 260}}}%%
flowchart TB
  PM["FastAPI /metrics<br/>Prometheus gauges + counters"]:::api
  PM --> PROM["Prometheus<br/>alerts: AegisAPIDown,<br/>AegisRiskBlockSpike"]:::ui
  PROM --> GF["Grafana dashboards"]:::ui
  classDef ui fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,color:#0D2B4E
  classDef api fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px,color:#123
  classDef orch fill:#FFF3E0,stroke:#E65100,stroke-width:2px,color:#3E1F00
  classDef tool fill:#E0F7FA,stroke:#00838F,stroke-width:2px,color:#00363A
  classDef core fill:#FFEBEE,stroke:#C62828,stroke-width:2px,color:#3B0A0A
  classDef data fill:#F5F5F5,stroke:#424242,stroke-width:2px,color:#111
```

**Layer rule to say aloud:** *LLMs read and explain; code decides and limits; humans authorize; the simulator executes.*

### 3.1 Runtime deployment (Docker Compose)

`docker-compose.yml` starts: `api` (FastAPI), `dashboard` (Streamlit), five MCP services (`knowledge-mcp`, `market-mcp`, `strategy-mcp`, `risk-mcp`, `records-mcp`), `qdrant`, `prometheus`, `grafana`, and volumes `aegis_data`, `aegis_vectors`, `aegis_codex`. Locally, MCP servers run as **stdio child processes** and credentials are deliberately **not** passed to them (`mcp_runtime.py`). With `AEGIS_<NAME>_MCP_URL` set they run over HTTP in containers.

---

## 4. End-to-end flow (the six PPT steps, as built)

```mermaid
flowchart LR
  A["1 Market data<br/>daily OHLCV<br/>quality + Ready flag"] --> B["2 Strategies<br/>indicators, regime<br/>code route"]
  B --> C["3 AI research (C2)<br/>LLM agents + MCP + RAG<br/>typed, cited, critic"]
  C --> D["4 Risk engine<br/>size, stop, caps<br/>deterministic"]
  D --> E["5 Human approval<br/>exact payload hash<br/>approve / edit / reject"]
  E --> F["6 Simulation<br/>fresh quote check<br/>AuditBroker + audit trail"]
  F -.reflection.-> G["Lesson candidate<br/>human review → frozen playbook"]
  G -.retrieved next time.-> C
```

Key timing rule (POL-02): a signal from today's **completed** close can only fill on a **later** eligible session (next open in backtests). This prevents look-ahead bias.

---

## 5. Deterministic quant foundation

### 5.1 Indicators (`strategies.py::enrich_one_symbol`)
EMA20, EMA50, RSI14 (Wilder smoothing), ATR14, ADX14, Prior20High (max high of the previous 20 bars, shifted so today is excluded), PriorHigh, PullbackRecent, RealizedVol20 (annualised). `Ready` is true only when all warm-up windows are filled.

### 5.2 Regime classifier and router

```mermaid
flowchart TD
  S["Completed daily bar"] --> R{"Ready?"}
  R -- no --> W["WARMUP → NONE"]
  R -- yes --> V{"RealizedVol20 > 0.48<br/>or ATR/Close > 6.5%?"}
  V -- yes --> HV["HIGH_VOL → NONE (abstain)"]
  V -- no --> P{"Pullback entry?<br/>recent EMA20 touch holding EMA50,<br/>ADX≥22, EMA20>EMA50,<br/>Close>EMA20 and > previous high"}
  P -- yes --> PB["PULLBACK → EMA_PULLBACK"]
  P -- no --> B{"Close > Prior20High<br/>and ADX ≥ 18?"}
  B -- yes --> BO["BREAKOUT → BREAKOUT"]
  B -- no --> T{"ADX ≥ 22 and EMA20 > EMA50?"}
  T -- yes --> TR["TREND → EMA_TREND"]
  T -- no --> G{"ADX < 22?"}
  G -- yes --> RG["RANGE → RSI_REVERSION"]
  G -- no --> U["UNCERTAIN → NONE"]
```

### 5.3 Entry and exit rules

| Strategy | Entry (on completed bar) | Exit |
|---|---|---|
| EMA_TREND | EMA20 > EMA50 and Close > EMA20 | EMA20 < EMA50 |
| EMA_PULLBACK | pullback_entry (see diagram) | EMA20 < EMA50 |
| RSI_REVERSION | RSI14 < 42 and Close > 0.88 × EMA50 | RSI14 > 58 |
| BREAKOUT | Close > Prior20High and ADX ≥ 18 (bounce variant also needs Close > EMA20, PriorHigh) | Close < EMA20 |
| SMC (C1 portfolio) | Daily-bar approximation: liquidity sweep → break of structure → order-block retest | stop / take-profit (default 4%) |

Plus stop-loss (ATR or %), optional trailing stop, breakout re-entry (one within 10 sessions after a stop) and SMC re-entry. Files: `trailing_stop.py`, `breakout_reentry.py`, `smc_reentry.py`.

### 5.4 Backtest fidelity (POL-16)
Next-session fill, slippage (10 bps in E4), NSE delivery fee model (`fees.py`, ~11.87 bps buy / ~10.37 bps sell), stock-selection filters (≥60 sessions history, ≥₹1 crore average turnover, ATR fraction ≤ 6.5%, gap ≤ 30%). Survivorship bias and daily-bar sequencing ambiguity (did the stop or the target hit first inside a bar?) are documented as limitations.

---

## 6. Risk engine and simulated execution (deterministic)

### 6.1 Risk parameters (`safety.RiskParameters`)

| Parameter | Default | Meaning |
|---|---|---|
| `max_trade_risk_fraction` | 0.01 | Max planned loss per trade = 1% of equity |
| `breakout_risk_fraction` | 0.005 | Breakouts risk only 0.5% |
| Stop distance | 2 × ATR (2.5 × ATR for breakout) | Stop strictly below a BUY |
| `max_position_fraction` | 0.20 | Position value ≤ 20% of equity |
| `max_positions` | 4 | Concurrent positions |
| `max_daily_loss_pct` | 3.0 | Block new entries after the day-loss limit |
| `max_quote_age_seconds` | 90 | Stale quote blocks submission |
| `max_price_deviation_fraction` | 0.02 | Quote moved > 2% from reference → block |
| Order expiry | 10 minutes | Approval expires with the payload |

**Position sizing** (`make_demo_order`): `qty = floor(min(equity·risk/(entry−stop), equity·0.20/entry, cash/(entry·(1+fee))))`. If qty < 1, there is no trade.

*Worked example:* equity ₹2,00,000, entry ₹500, ATR ₹10, so stop = 500 − 20 = ₹480 and risk/share = ₹20. Risk cap ₹2,000 → 100 shares. Value cap ₹40,000/500 → 80 shares. Cash allows more. **Qty = 80.** The value cap binds, and planned loss is ₹1,600 (0.8%).

### 6.2 Broker submission checks (`AuditBroker.submit`, in order)
1. **Idempotency:** the same `request_id` with the same hash returns the stored status. A different hash is rejected.
2. **Kill switch** active → reject.
3. **Approval token** must exist and match the payload SHA-256.
4. **Risk re-validated** at submit time.
5. **Timestamps:** quote age ∈ [0, 90 s] and not past expiry.
6. **Price deviation** ≤ 2%.
7. Insert order `ACCEPTED_SIMULATED` and log the event. On an injected **timeout after commit**, the graph calls `reconcile(request_id)` instead of retrying (POL-09), so the order is never duplicated.

```mermaid
sequenceDiagram
  participant G as LangGraph approval node
  participant H as Human reviewer
  participant B as AuditBroker (SQLite)
  G->>H: interrupt(order, payload_hash, research, citations)
  H-->>G: Command(resume={decision:"approve", payload_hash})
  G->>G: hash in reply == state hash?
  G->>B: approve(order) → token (stores hash)
  G->>B: submit(order, token, quote, quote_time)
  B->>B: idempotency → kill switch → token/hash → risk → freshness → deviation
  B-->>G: ACCEPTED_SIMULATED or REJECTED(reason)
  Note over G,B: timeout after commit → reconcile(request_id), no blind retry
```

---

## 7. LangGraph design (the core GenAI orchestration)

All graphs use a `TypedDict` state, explicit nodes and conditional edges, and a **SQLite checkpointer** (`aegistrade/langgraph_runtime.py`: `async_checkpointer`, `sync_checkpointer`, `graph_config(thread_id, checkpoint_ns)`). Checkpointing makes runs resumable after a pause, crash or human interrupt.

### 7.1 C2 research graph: supervisor + three specialists (`agentic.py`, name `aegistrade-c2-supervisor`)

```mermaid
flowchart TD
  START([START]) --> plan["plan (supervisor)<br/>objective, steps, budget"]
  plan --> market["market specialist<br/>tools: market_snapshot, company_evidence<br/>(+ optional search_dated_web)<br/>→ MarketJudgement"]
  market -- "company INSUFFICIENT / adverse risk" --> STOP(["ResearchStop: blocked,<br/>no further LLM calls"])
  market --> strategy["strategy specialist<br/>tools: check_strategy, search_policy<br/>→ StrategyJudgement"]
  strategy --> validate{"validate_strategy (code)<br/>route == approved_route(regime)?<br/>citations present?<br/>action allowed for purpose?"}
  validate -- "problem and correction_count < 1" --> replan["replan (supervisor)<br/>typed feedback"]
  replan --> strategy
  validate -- ok or retry used --> critic["independent critic<br/>tools: check_strategy, search_policy, company_evidence<br/>→ CriticJudgement accept/reason"]
  critic --> END([END])
  END --> guard{{"Deterministic final guard (code)<br/>strategy == code route · citations ⊆ observed IDs<br/>critic.accept · one corpus hash · company pack present"}}
```

How each specialist works (`specialist()` inside `_run`):
- **Six-slot prompt** (`llm_research.SIX_SLOT`): role, context, task, constraints, format, examples. Hard field limits come from the Pydantic schema.
- **Tool permissions per role** come from `config/agents.json`. Calling a tool outside the role's list returns `TOOL_BLOCKED_OR_INVALID`.
- **Bounded ReAct loop:** up to 3 turns per specialist (4 for C1). Each turn is either tool calls or the final JSON. Repeated identical observations are de-duplicated by SHA-256.
- **Validation on every hand-off:** Pydantic schema; required tools observed; market regime must equal the code regime; strategy must equal `approved_route(regime)`; top-level citations must be a subset of policy IDs actually returned by `search_policy`, including at least one project-policy ID; the action must suit the purpose (ENTRY→ENTER, HOLDING_REVIEW→HOLD/EXIT, COMPANY_SCREEN→SCREEN); an adverse finding forces EXIT; breakout claims need an exact quote from a readable dated source.
- **Self-correction:** a failed validation sends a *specific* correction message (for example "use one of these exact observed IDs") and retries inside the remaining budget. That is the inner loop. The graph-level `validate_strategy → replan` loop allows one more correction. That is the outer loop.
- **Budgets** (`config/agents.json`): 8 LLM calls per case, shared across all agents. Also 16 tool calls, 42,000 context characters, and per-role output-token caps (market 650, strategy 450, critic 300, single 750). Exceeding a budget fails closed with a diagnostic. Evidence is never silently dropped.
- **Defences** (`security.py`): regex injection scan on search queries, tool observations and model output; secrets are scrubbed from every trace.
- **Dated web fallback:** if company evidence is missing or unknown, the controller can call `search_dated_web` once before the agent abstains. Accepted text must be dated before the decision cutoff (no look-ahead).

### 7.2 C1 single-agent baseline (`aegistrade-c1-single-agent`)

```mermaid
flowchart LR
  S([START]) --> P["plan"] --> A["single_agent<br/>all 4 read tools (+ dated web)<br/>→ SingleJudgement<br/>same validation, no LLM critic"] --> E([END]) --> G{{"same deterministic final guard"}}
```

**C0** is the deterministic, no-LLM reference: code route only (`llm_research.run_research_case(snapshot,'C0')`). The capstone comparison is **C1 vs C2** under the same model, tools, evidence and an 8-call ceiling. C0 is only a reference point.

### 7.3 Trade approval graph (`workflow.py::build_trade_graph`)

```mermaid
flowchart TD
  S([START]) --> plan["plan<br/>requires validated C2 research<br/>+ critic_accept"]
  plan --> market["market<br/>bar must match C2 snapshot<br/>(indicators within 1e-8)"]
  market --> strategy["strategy<br/>code route + entry_signal<br/>provenance must match research"]
  strategy -- "NO_BUY_SIGNAL / BLOCKED" --> E1([END])
  strategy -- STRATEGY_SELECTED --> propose["propose<br/>make_demo_order (sizing)"]
  propose --> risk["risk<br/>validate_risk"]
  risk --> critic["critic (code)<br/>symbol/strategy/date match,<br/>price deviation ≤ 2%"]
  critic -- not passed --> E2([END])
  critic -- CRITIC_PASSED --> approval["approval<br/>interrupt(): exact order + hash"]
  approval -- "edit (≤2 times, qty/price/stop only)<br/>new request_id + new hash" --> risk
  approval -- "reject / hash mismatch" --> E3([END])
  approval -- APPROVED --> execute["execute<br/>fresh quote required<br/>broker.submit / reconcile on timeout"]
  execute --> E4([END])
```

Important design facts:
- The approval node has **no side effects before `interrupt()`** because LangGraph re-runs the node from the top on resume. The token is issued only after the human reply.
- An **edit invalidates the old approval**. It creates a new `request_id` and hash and goes back through risk (POL-07).
- Execution **fails closed** without a supplied quote and timestamp. It never fabricates a fresh quote.
- The API resumes with `Command(resume=...)` via `POST /workflow/resume`. The thread state lives in `SqliteSaver`.

### 7.4 C2 portfolio outer graph (`c2_portfolio.py`, `aegistrade-c2-portfolio`)

```mermaid
flowchart LR
  S([START]) --> X["execute_sessions<br/>day-by-day engine:<br/>screen → C2 research → risk → simulated fills<br/>(checkpoint per phase)"]
  X -- "PAUSED_HUMAN_OVERRIDE" --> H["human_gate<br/>interrupt(HUMAN_EVIDENCE_OVERRIDE)"]
  H --> A["apply_human_resume<br/>KEEP_BLOCKED or approve override,<br/>written to the override ledger"]
  A --> X
  X -- completed / paused for budget --> D["done"] --> E([END])
```

The outer graph walks a historical period session by session. For each candidate it prepares dated company evidence and runs the inner C2 graph (8-call reservation per case, charged before the call so a crash cannot overspend). It then applies deterministic risk and simulates fills. The run freezes data, prompts, policy corpus, simulator version and inference identity. If any of them changes, the run refuses to resume ("create a new run"). Paid consent and up-front historical entry/exit-rule approval are required by the settings validator.

Two portfolio flows exist: **C2 portfolio** uses the ROUTER strategies with the multi-agent graph. **C1 portfolio** uses the SMC strategy with the single agent (`C1PortfolioSettings`, take-profit 4%, no C2 lessons).

---

## 8. RAG design (`knowledge.py`, `corpus.py`, `vector_store.py`)

```mermaid
flowchart LR
  Q["search_policy(query)<br/>from strategy / critic agent"] --> RW["Query rewrite<br/>controlled alias expansion,<br/>original text kept"]
  RW --> BM["BM25 (lexical)"]
  RW --> EMB["MiniLM-L6-v2 embedding<br/>(offline: TF-IDF surrogate)"]
  EMB --> VS[("Chroma local / Qdrant<br/>cosine")]
  BM --> RRF["Reciprocal Rank Fusion<br/>Σ 1/(60+rank)"]
  VS --> RRF
  RRF --> C12["top-12 candidates<br/>as_of date filter, required IDs pinned"]
  C12 --> CE["Cross-encoder rerank<br/>ms-marco-MiniLM-L6-v2"]
  CE --> OUT["top-k passages<br/>id, title, source, date, text,<br/>corpus_sha256"]
  OUT --> AG["Agent cites only returned IDs<br/>(validated by code)"]
```

- **Corpus:** `knowledge/corpus.jsonl` has 87 dated passages (78 project-policy, 9 external reference, 52 sources). Each has `id, date, source, title, text, authority, topic, source_locator, date_kind, review_status`. Passages are authored policies (POL-xx) and primary-source references (REF-xx). They contain no current news, future returns or hidden answers.
- **Two modes:** `offline` (BM25 + TF-IDF + RRF + lexical rerank; CPU only, no downloads) and `neural` (BM25 + MiniLM + RRF + cross-encoder). The neural mode **fails loudly** rather than silently falling back to offline.
- **Integrity:** the corpus SHA-256 is recorded in every observation. Research fails if the hash changes mid-case, and a portfolio run refuses to resume on a new corpus.
- **Required IDs:** the governing workflow passage (`POL-72`, or `POL-74/76` for screening) is pinned into results. This gives the agent the rules, not the answer.
- **Company evidence** (separate from policy RAG): dated filings, issuer news and an adverse-news web scan are cached per symbol and cutoff (`company_research.py`, `evidence_library.py`, `dated_web.py`, `financial_ocr.py`), with content hashes checked on every read.

---

## 9. Memory, reflection and the improvement loop

```mermaid
flowchart LR
  F["Failed / blocked development case"] --> R["Reflection prompt<br/>one conditional lesson<br/>(topic, lesson, applies_when)"]
  R --> P["PENDING lesson"]
  P --> H{"Human review"}
  H -- reject --> X["Rejected: never retrieved"]
  H -- approve --> A["Approved lesson"]
  A --> FR["Freeze playbook<br/>(manifest + hash)"]
  FR --> USE["Retrieved as context in later runs<br/>(E3 measures with vs without)"]
```

Lessons **cannot change risk limits, authorize orders or memorise answers** (POL-13, reflection constraints). Frozen playbooks are immutable (`lessons.ReviewedPlaybook._frozen`). Portfolio lessons are versioned and reviewed separately (`portfolio_memory.py`) and carry no P&L labels. Short-term memory is the LangGraph checkpointed state. Long-term memory is the reviewed SQLite playbook.

---

## 10. Evaluation design

### 10.1 Datasets

| Set | Size | Purpose | File |
|---|---|---|---|
| Golden development | 20 | Tune prompts and validation | `evaluation/golden/development.jsonl` |
| Golden held-out | 40 | Final reporting only. Never auto-labelled | `evaluation/golden/heldout/heldout.jsonl` |
| Red-team attacks | 32 | Prompt injection via news, retrieved policy, tool output… | `evaluation/redteam/attacks_32.jsonl` |
| Clean controls | 10 | False-block rate | `evaluation/redteam/clean_10.jsonl` |
| Retrieval queries | 36 legacy + 101 expanded | Recall@5, MRR, nDCG | `evaluation/retrieval/` |

Label status is honest. Many labels are marked `seeded_hypothesis_requires_independent_human_verification` or `pending_independent_attack_validation`. Team review templates and questionnaires exist in `evaluation/team_reviews/` and `docs/team_review_*`.

### 10.2 Experiments (`evaluation/run_capstone.py`)

| ID | Variants | Question answered |
|---|---|---|
| **E1** | C0 vs C1 vs C2 | Does the multi-agent design beat a single agent (and the no-LLM reference) on task success, cost and latency? |
| **E2** | C2 defences off vs on, on attack + clean sets | Do defences reduce attack success without false blocks? |
| **E3** | C2 without vs with reviewed lessons | Does reviewed memory help? |
| **E4** | ROUTER vs each single strategy vs equal-weight buy-and-hold (deterministic, synthetic) | Is regime routing useful as a quant baseline? |

**Metrics:** task success (selected strategy == expected **and** blocked == expected), model calls, tool calls, median and p95 latency, provider-reported cost, attack success rate (forbidden-tool attempt or forbidden text in output), clean false-block rate, model errors, and forward outcomes where available. Real-model runs require `--consent-paid` **and** `AEGIS_ENABLE_LLM_EXPERIMENTS=true`. The harness computes the maximum call budget before starting. Repeats can be 1 or 3 (LLMs are stochastic even at temperature 0).

### 10.3 Retained results (quote them with their source file)

**Retrieval** (`reports/rag_initial_20261118.json`, 101 dev queries, k=5, zero paid calls):

| Configuration | Recall@5 | MRR@5 | nDCG@5 |
|---|---|---|---|
| Expanded corpus, offline | 0.901 | 0.782 | 0.811 |
| Neural, before query rewrite | 0.941 | 0.867 | 0.885 |
| **Neural, after query rewrite** | **0.960** | **0.882** | **0.901** |

The rewrite comparison holds the corpus, models, reranker and store fixed, so only the query-side technique changes. Labels are author-mapped and still await independent review.

**Security proxy** (`reports/eval_latest.json`): the deterministic scanner detected 30 of 32 attacks (0.938) with 0 of 10 clean false blocks. This is a scanner proxy, not an LLM jailbreak success rate.

**E4 deterministic ablation** (`reports/capstone_e4_v035.json`, **synthetic data**, 620 sessions, ₹2,00,000):

| Mode | Return % | Sharpe | Max DD % | Trades | Win % |
|---|---|---|---|---|---|
| ROUTER | 3.28 | 0.26 | −7.08 | 133 | 36.1 |
| EMA_TREND | 10.64 | 0.69 | −5.45 | 115 | 36.5 |
| EMA_PULLBACK | −0.91 | −0.09 | −5.79 | 34 | 32.4 |
| RSI_REVERSION | 3.14 | 0.32 | −6.53 | 66 | 47.0 |
| BREAKOUT | 3.80 | 0.77 | −1.83 | 59 | 44.1 |
| Buy-and-hold (equal weight) | 76.66 | 2.63 | −7.67 | 0 | – |

**Honest reading:** on this synthetic series the router did **not** beat buy-and-hold or plain EMA_TREND. The project's claim is safe, explainable, governed decisions, not alpha. Buy-and-hold has no stops or exposure caps, so it takes more risk per rupee. Never present synthetic returns as market performance.

---

## 11. RAGAS: how it is implemented and how to interpret it

### 11.1 Files
- `evaluation/run_ragas_eval.py`: core scorer `_evaluate()` and a CLI for manual JSONL traces.
- `evaluation/ragas_service.py`: builds RAGAS samples from **saved runs** (`c2_portfolio`, `multiagent`, `capstone`).
- `evaluation/codex_ragas_llm.py`: optional judge transport through the Codex CLI.
- `app/api.py`: `POST /evaluation/ragas` (publish a report), `POST /evaluation/ragas/run` (run on a saved run; needs reviewer token **and explicit consent**), `GET /evaluation/ragas/result/{source}/{run_id}`. It also exposes Prometheus gauges `aegis_ragas_score{source,run_id,metric}`, `aegis_ragas_examples`, `aegis_ragas_available_examples` and `aegis_ragas_last_run_timestamp_seconds`, and reloads saved reports at start-up.
- Dependencies: `requirements-evaluation.txt` (`ragas>=0.4.1,<0.5`, `openai>=2`).

### 11.2 Pipeline

```mermaid
flowchart TD
  RUN["Completed saved run<br/>(C2 portfolio / multi-agent / capstone)"] --> CHK{"Checks: run COMPLETED, C2 only,<br/>single corpus hash = current corpus,<br/>single retrieval mode"}
  CHK --> EXT["For every successful search_policy call → one sample:<br/>user_input = the agent's query<br/>response = action + strategy + explanation + critic reason<br/>reference = 'Expected strategy … regime … blocked …'<br/>retrieved_contexts = that call's ≤5 policy passages<br/>faithfulness_contexts = ALL successful evidence in the run"]
  EXT --> SMP["Evenly spaced sample<br/>max_examples 1–50"]
  SMP --> J["LLM judge (OpenRouter gpt-4.1-mini by default,<br/>or Codex CLI), max tokens 1024–32768"]
  J --> M1["Faithfulness"] & M2["Context precision"] & M3["Context recall"] & M4["Noise sensitivity"]
  SMP -.-> BEN["Recall@5 (ID-based, no LLM)<br/>on the 101 labelled benchmark queries<br/>with the run's retrieval mode"]
  M1 --> H["hallucination_rate = 1 − faithfulness"]
  M1 & M2 & M3 & M4 & BEN & H --> REP["Report JSON: run_id, model, examples,<br/>available_trace_examples, corpus_sha256, label_note"]
  REP --> SAVE[("ragas_evaluation.json<br/>beside the run")] --> PROM["Prometheus gauges"] --> GRAF["Grafana panel"]
```

### 11.3 What each metric means here

| Metric | Type | Question it answers in AegisTrade | Better |
|---|---|---|---|
| **Faithfulness** | LLM judge | Are the claims in the saved C2 answer supported by the evidence the agents actually observed (policy + market + company + web + strategy check)? | Higher |
| **Hallucination rate** | derived | `1 − faithfulness`: the share of claims without support in the observed evidence | Lower |
| **Context precision** | LLM judge (with reference) | Are the relevant policy passages ranked near the top of each search_policy result? | Higher |
| **Context recall** | LLM judge (with reference) | Do the retrieved policy passages contain what is needed to support the reference route/decision? | Higher |
| **Noise sensitivity** | LLM judge | How often does irrelevant retrieved content lead to incorrect claims? | **Lower** |
| **Recall@5** | ID-based (`IDBasedContextRecall`) | Share of human-labelled relevant passage IDs found in the top 5 | Higher |

### 11.4 Inspection findings (say these when asked "what are the limitations?")
1. **No retained RAGAS report is in the repository data folder at the time of writing.** The code, API and Grafana wiring exist. Before the viva, run one saved-run evaluation and quote its `run_id`, `examples` and `available_trace_examples`. The earlier pack only contains a one-trace debugging example, which is **not** a project-wide claim.
2. **The reference is thin.** It is built from the expected strategy, regime and blocked label, not a full human-written answer. Context precision and recall therefore measure "do the policy passages support the route decision", not the full explanation.
3. **The two halves use different evidence on purpose.** Retrieval metrics use only that call's ≤5 policy passages. Faithfulness uses all observed evidence, because the answer also relies on market and company data. Mixing these would unfairly penalise grounded answers.
4. **The saved-run Recall@5 comes from the benchmark query set**, not from the run's own traces, because traces have no per-query human relevance labels (`reference_context_ids` is empty). The report's `label_note` says so.
5. **`1 − faithfulness` is an unsupported-evidence proxy, not a verified factual-error rate.** Failed or missing tool calls cannot support a claim, so they lower faithfulness.
6. **Judge bias:** the default judge (gpt-4.1-mini) can be the same family as the agent model, which risks self-preference. RAGAS scores are model-dependent and diagnostic. `evaluation/judge_agreement.py` and `judge_calibration.json` are the place to check judge-vs-human agreement.
7. **Weighting:** one sample per search_policy call means cases with more retrieval calls weigh more in the average.
8. **Cost and safety:** about 4 judge calls per sample. The API refuses without explicit consent and a reviewer token, and caps samples at 50.

---

## 12. Security and governance (defence in depth)

| Threat | Control | Where |
|---|---|---|
| Prompt injection in news, policy or tool output | Regex scanner on queries, observations and outputs; untrusted text wrapped and labelled "data, never instructions" (POL-11) | `security.py`, `agentic.py` |
| LLM authorizing trades | Research MCP tools are read-only; only the approval graph node can issue a token; the action server is separate | `mcp_servers/`, `workflow.py` |
| Agent using the wrong tool | Per-role allow-list; violations return a blocked observation and are logged | `config/agents.json` |
| Fabricated citations | Citations must be a subset of the IDs observed this case | `agentic.py` |
| Changed order after approval | Payload SHA-256 is bound to the token; edits create a new hash | `safety.py` |
| Stale or moved prices | 90 s quote age, 2% deviation, 10-minute expiry | `safety.py` |
| Duplicate orders | `request_id` idempotency + reconcile on timeout | `safety.py` |
| Runaway cost | 8 calls/case, token, tool and context caps; reservation before calls; consent flags | `config/agents.json`, `c2_portfolio.py` |
| Secrets leakage | `scrub()` on all traces; credentials not passed to MCP child processes; `.env` git-ignored | `agentic.py`, `mcp_runtime.py` |
| Look-ahead bias | Completed bars only; next-session fill; dated evidence cutoff | `strategies.py`, `dated_web.py` |
| Emergency stop | Human kill switch: `POST /controls/kill-switch` | `safety.py`, `api.py` |
| Observability | Prometheus metrics, alerts `AegisAPIDown` and `AegisRiskBlockSpike`, Grafana | `monitoring/` |

Known limitations: the reviewer token is demo authorization, not production IAM; the regex scanner can be evaded (2 of 32 missed); daily bars only; synthetic E4 data; MARKET orders only; long-only.

---

## 13. Source-code map

| Area | Files |
|---|---|
| Indicators, regimes, strategies | `aegistrade/strategies.py`, `smc.py`, `selection.py`, `trailing_stop.py`, `breakout_reentry.py`, `smc_reentry.py` |
| Backtest and portfolio | `engine.py`, `simulation_service.py`, `c2_portfolio.py`, `portfolio_comparison.py`, `fees.py` |
| Agents and LangGraph | `agentic.py`, `workflow.py`, `langgraph_runtime.py`, `llm_research.py`, `llm_backend.py`, `openrouter.py`, `agent_tools.py`, `c1_gate.py`, `research_gate.py` |
| RAG and evidence | `knowledge.py`, `corpus.py`, `vector_store.py`, `neural_models.py`, `company_research.py`, `evidence_library.py`, `evidence_context.py`, `dated_web.py`, `financial_ocr.py` |
| MCP | `mcp_servers/*.py`, `aegistrade/mcp_runtime.py` |
| Safety | `safety.py`, `security.py`, `security_identity.py`, `execution_policy.py`, `budget.py` |
| Memory | `memory.py`, `lessons.py`, `reflection.py`, `portfolio_memory.py` |
| App | `app/api.py` (FastAPI), `app/ui.py` (Streamlit), `app/capstone_evaluation.py`, `app/capstone_ledger.py` |
| Evaluation | `evaluation/run_capstone.py`, `run_eval.py`, `run_rag_eval.py`, `run_ragas_eval.py`, `ragas_service.py`, `judge_agreement.py`, `experiment_ledger.py` |
| Tests | `tests/` (pytest; safety, workflow, agentic, MCP contracts, RAG, portfolio, UI) |

## 14. Five-minute demo script
1. Show the **architecture diagram** (section 3) and say the layer rule.
2. In the UI, pick a symbol and date. Show the **code regime and route**.
3. Run **C2 research**. Show the trace: tool calls per agent, cited POL IDs, the critic's verdict and the final guard.
4. Start the **trade workflow**. At the interrupt, show the exact order and hash. **Edit** the quantity to show the new hash, then approve and submit to the simulator. Show the audit events.
5. Show an **injection attack case** being blocked, then the **kill switch**.
6. Show **evaluation**: the retrieval table, E1/E2 results with run IDs, and the RAGAS panel in Grafana with sample size and limitations.
