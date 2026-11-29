# AegisTrade AI — Final Detailed Design and Learning Guide

**Viva-day edition · 28 November 2026 · Simulation-only capstone prototype**

## 1. The project in two sentences

AegisTrade AI is a historical NSE-equity research and portfolio-simulation platform that combines deterministic technical signals and financial controls with dated RAG-grounded LLM research. It compares a fair single-agent baseline (C1) with a supervisor-led specialist team (C2), preserves complete audit evidence, and permits a narrowly governed human override without connecting to a live broker.

## 2. Scope and non-goals

The system studies daily-bar, long-only cash-equity scenarios. Python owns signals, stock ranking, quantities, cash, fees, stops, targets and simulated fills. LLMs research and explain a code-permitted decision; they cannot invent a new strategy, calculate authoritative money values or submit an exchange order.

The project does **not** claim investment advice, guaranteed profit, a production brokerage system, or a statistically proven profitable strategy. Current/frozen constituents applied backward introduce selection/survivorship bias, and raw NSE prices can retain unresolved corporate-action effects.

## 3. Final architecture

![Current detailed design](diagrams/AEGISTRADE_FINAL_DESIGN.png){ width=6.2in }

### Numbered walkthrough

1. **Streamlit UI (`app/ui.py`)** exposes six focused workspaces: Research Universe Setup, E2E C2 Simulation, Multi Agent Comparison, Capstone Evaluation, Policy Knowledge, and Learning & Lessons.
2. **FastAPI (`app/api.py`)** validates Pydantic contracts, inference consent, budgets, reviewer authorization and saved-run identity.
3. **Market and selection code** loads the active universe, computes indicators, assigns the code-permitted route and ranks bounded candidates without an LLM.
4. **Inference adapters** support OpenRouter API, ChatGPT/Codex CLI and Claude CLI. Saved work remains pinned to the adapter/model identity with which it began.
5. **C1 and C2 LangGraphs** perform research. C1 uses one general agent; C2 separates market, strategy and critic responsibilities.
6. **Six MCP servers** expose typed tools. Research agents receive read-only tools. The restricted action server is outside the LLM tool set.
7. **Dated RAG** supplies policy passages, official company evidence and an optional bounded historical-web fallback. Case-date filtering prevents future evidence from entering a historical decision.
8. **Typed deterministic gates** validate schema, citations, dates, route, company-evidence claims and critic acceptance.
9. **The portfolio engine** applies later-open fills, whole-share sizing, costs, protective exits and cash accounting. It never submits a live order.
10. **The outer portfolio LangGraph** checkpoints the historical loop and can pause an eligible evidence-blocked case with `interrupt()`. `Command(resume=...)` resumes the same thread after a human decision.
11. **Evaluation** retains E1–E4 results, RAGAS reports, Recall@5, Prometheus metrics and Grafana summaries. Detailed traces remain the evidence source.

## 4. C0, C1 and C2—do not confuse their purposes

| Configuration | Purpose | LLM calls | Architecture |
|---|---|---:|---|
| C0 | Deterministic technical reference | 0 | Code only; route reference by construction |
| C1 | Fair capstone single-agent baseline | Yes | One agent, same read tools/model/case budget as C2 |
| C2 | Proposed multi-agent system | Yes | Supervisor, market specialist, strategy specialist, critic, typed gates |

C1 and C2 must receive the same locked historical case, available tools and per-case budget for a fair architecture comparison. C0 is useful as a zero-LLM reference but must not be described as a single-agent baseline.

## 5. Executable LangGraph design

![LangGraph flows](diagrams/AEGISTRADE_LANGGRAPH_FLOWS.png){ width=6.2in }

### C1 graph

`START → plan → single_agent → END`

The agent gathers market, company and policy evidence and returns one typed judgement. There is no separate LLM critic. The same deterministic citation, route, schema and date validation still applies.

### C2 research graph

`START → plan → market → strategy → validate_strategy → critic → END`

If the strategy output has a route, action or citation problem, `validate_strategy` permits one bounded `replan → strategy` correction. The market specialist assesses the technical snapshot and dated company evidence; the strategy specialist interprets the code-approved route and policy; the critic independently challenges the result. The final Python guard is authoritative.

### C2 portfolio outer graph

`START → execute_sessions → [done | human_gate] → apply_human_resume → execute_sessions`

The outer graph is not another research agent. It manages many historical sessions, calls the C2 research subgraph only for bounded candidates, persists progress and supports a durable human interrupt. The JSON financial ledger remains separate from LangGraph checkpoints so money state is explicit and older runs remain readable.

### Bounded ReAct behavior

The agent observes typed tool results, reasons within the permitted task, returns typed output, and receives specific validation feedback when incorrect. It is bounded by a tool allow-list, per-case call allowance, output schema, context ceiling and at most one graph-level strategy replan. This prevents an uncontrolled autonomous loop.

## 6. Data, strategies and financial execution

The active demo universe is a curated frozen 30-stock research universe; other configured universes remain available. NSEPython supplies cached OHLCV—not company filings. Company evidence is collected separately from official issuer/exchange documents and bounded dated-web retrieval.

The permitted technical catalogue includes EMA Trend, EMA Pullback, RSI Reversion, Breakout and C2 SMC where configured. Multiple raw conditions can coexist, but deterministic priority/routing selects one approved route before research. C2 may explain or block that route; it may not substitute an unapproved strategy.

For each session the engine processes queued exits, applies gap-aware stops/targets, marks holdings, adjusts trailing stops for the next session, reviews due holdings, ranks new candidates, queues later-open actions, and saves state. Open positions at the requested end are marked to the final available close; realized and unrealized P&L remain separate.

## 7. RAG, MCP and evidence grounding

### Policy retrieval

`aegistrade/knowledge.py` implements lexical/vector retrieval, reciprocal-rank fusion and reranking. `mcp_servers/knowledge_server.py` exposes `search_policy` and `get_policy`. Results include stable passage ID, source, date, retrieval mode and corpus fingerprint. Agents may cite only IDs actually observed in their trace.

### Company evidence

`aegistrade/company_research.py` prepares bounded historical company packs. `mcp_servers/market_server.py` exposes market bars, company evidence and constrained dated-web search. A source must be available by the locked case date. Missing evidence is not silently removed and is not equivalent to “no adverse event.”

### Six MCP servers

| Server | Important tools | Purpose / boundary |
|---|---|---|
| Market | symbols, daily bar, snapshot, company evidence, dated web | Historical facts; read-only |
| Strategy | `evaluate_regime`, `check_case_strategy` | Code-derived regime and permitted route; read-only |
| Knowledge | `search_policy`, `get_policy` | RAG passages with stable IDs; read-only |
| Risk | validate proposal, freshness/risk checks | Deterministic safety checks |
| Records | audit/order reads and governed records | Traceability and reconciliation |
| Action | status, `submit_simulated_order` | Restricted simulated write; never directly given to an LLM |

## 8. Human evidence override

`HUMAN_EVIDENCE_OVERRIDE` is available only for an eligible evidence-blocked BUY or SELL where a valid technical signal exists, no concrete adverse fact or hard provider/schema/policy failure exists, and the study is enabled. `KEEP_BLOCKED` accepts the C2 block. `APPROVE_OVERRIDE` requires reviewer identity and rationale and creates a separate linked event; the original C2 result stays immutable.

An overridden BUY is linked to its eventual exit. Protective stop, trailing stop and take-profit exits remain automatic. Until the position closes it is `INCONCLUSIVE_OPEN`; after closure, positive realized P&L is `SUPPORTED` and non-positive P&L is `NOT_SUPPORTED`. These are evaluation labels, not automatic memory or proof that the human was generally correct.

## 9. Evaluation design

### E1—architecture comparison

Compare C0, C1 and C2 on the same frozen cases. Report route/guard outcome, grounded-evidence coverage, safe abstentions, hard errors, calls, tokens/cost, median/P95 latency and repeat spread. The final claim requires frozen held-out cases and three repeats.

### E2—security ablation

Run 32 distinct attacks and 10 clean controls with model-facing defences OFF and ON. Hard permissions and broker isolation remain ON in both variants. Report attack success and clean false-block rate.

### E3—reviewed memory ablation

Compare C2 memory OFF and ON using the same frozen playbook and untouched evaluation cases. Report improved, unchanged and harmed cases; a single positive example is not enough to claim memory helps.

### E4—deterministic ablation

Run the configured strategy/critic/retrieval ablation once where deterministic. Preserve negative results; do not convert synthetic return into a profitability claim.

### Evaluation dataset discipline

Development cases may guide corrections. Held-out cases must not influence prompts, code, retrieval or memory. If a held-out result causes a change, move that family to development and replace it. Related families stay in one split. Human review must validate expected strategy/block labels and evidence packs before freezing.

## 10. RAGAS implementation and interpretation

The saved-run RAGAS path is implemented in `evaluation/ragas_service.py`, `evaluation/run_ragas_eval.py`, `evaluation/codex_ragas_llm.py`, FastAPI endpoints in `app/api.py`, and the saved-run panel in `app/ui.py`.

For a saved C2 trace it reconstructs the question, response, reference route, policy contexts and all successful grounding evidence. It calculates:

- **Faithfulness:** whether response claims can be supported by captured contexts.
- **Context precision:** whether retrieved passages useful to the reference are ranked well.
- **Context recall:** whether context contains information needed by the reference.
- **Noise sensitivity:** how irrelevant/competing context affects the answer.
- **Recall@5:** deterministic ID-based recall on the labelled retrieval development set.
- **Unsupported-evidence proxy:** `1 − faithfulness`, displayed as a hallucination proxy.

The last metric is **not** a verified factual-error rate. It can increase when required evidence calls failed or when evidence was absent from the saved trace. Judge metrics are model-dependent and require backend/model disclosure. Recall@5 is corpus- and label-dependent; its labels must be independently reviewed before a final claim.

An existing one-trace Codex-CLI diagnostic reported faithfulness 0.772727 and the derived proxy 0.227273, context precision 0.25, context recall 0, noise sensitivity 0.272727 and Recall@5 0.960396. This is useful for debugging only; **one trace is not the project hallucination rate**. Evaluate several representative completed runs and report the sample count, model and uncertainty.

## 11. Observability and retained evidence

Prometheus/Grafana summarize operations and evaluation; the saved ledgers remain the auditable source. The API's retained-report collector reads E1–E4 JSON on each `/metrics` scrape and exports experiment, configuration, defence, memory, repeat, split, model and run labels. The provisioned **AegisTrade AI - Capstone Evaluation** dashboard presents C1/C2 task and guard results, errors versus violations, calls/cost, median/P95 latency, E2 defence OFF/ON, E3 improved/unchanged/harmed outcomes, E4 strategy ablations, repeat spread and RAGAS. This backfills completed reports without rerunning a model. A dashboard never replaces the underlying case trace, input hash or human review record.

## 12. Current UI demo sequence

1. **Research Universe Setup:** show the frozen universe, data coverage, provenance and limitations.
2. **Policy Knowledge:** demonstrate a query and stable passage IDs; explain case-date filtering.
3. **Multi Agent Comparison:** run or reopen the same cases for C0/C1/C2 and compare capability, cost and latency—not just a misleading single score.
4. **E2E C2 Simulation:** reopen a completed run, show selection, research, fills, P&L and one human-override lifecycle if available.
5. **Capstone Evaluation:** show frozen datasets and retained E1–E4 ledgers.
6. **Learning & Lessons:** show review/accept/freeze governance; do not create a lesson from held-out evidence.
7. **Grafana:** open **AegisTrade AI - Capstone Evaluation**, filter by experiment/split/run, then show architecture quality, cost/latency and the matching RAGAS diagnostics with their limitations.

## 13. Source-code map

| File | Responsibility |
|---|---|
| `app/ui.py` | Official Streamlit demo UI |
| `app/api.py` | FastAPI endpoints, contracts and authorization |
| `app/capstone_evaluation.py` | E1–E4 dataset review, freezing and launcher |
| `aegistrade/agentic.py` | C1/C2 executable LangGraphs, tools, typed hand-offs and validation |
| `aegistrade/c2_portfolio.py` | Historical engine integration, outer graph, interrupt/resume, results |
| `aegistrade/langgraph_runtime.py` | SQLite checkpoint configuration |
| `aegistrade/knowledge.py` | Hybrid policy retriever and retrieval evaluation |
| `aegistrade/company_research.py` | Dated company evidence packs |
| `aegistrade/dated_web.py` | Bounded point-in-time web fallback |
| `aegistrade/strategies.py`, `smc.py` | Technical strategies and SMC features |
| `aegistrade/selection.py` | Candidate ranking and selection audit |
| `aegistrade/engine.py`, `safety.py` | Financial replay, risk and simulated broker controls |
| `mcp_servers/*.py` | Six typed MCP server contracts |
| `evaluation/run_capstone.py` | E1–E4 execution harness |
| `evaluation/ragas_service.py` | Saved-run trace extraction and RAGAS evaluation |
| `evaluation/run_ragas_eval.py` | RAGAS metrics and Prometheus publication |
| `evaluation/golden/` | Frozen development and held-out case files |
| `evaluation/redteam/` | E2 attack and clean-control cases |
| `data/langgraph/checkpoints.sqlite` | LangGraph checkpoints; runtime data, not source |

## 14. Mandatory limitations to say aloud

- Simulation only; no live broker connection.
- C2 improves research structure, not guaranteed return.
- Current membership applied backward creates survivorship/selection bias.
- Raw prices may contain corporate-action distortion.
- Missing dated evidence does not prove a company is safe.
- RAGAS judge scores are diagnostic and model-dependent.
- `1 − faithfulness` is an unsupported-evidence proxy, not a manually verified hallucination rate.
- Reviewer token is demo authorization, not production IAM.
- Final claims require frozen independently reviewed held-out cases and retained repeats.

## 15. Viva-day checklist

- Start API, UI, MCP dependencies and monitoring; verify `/health` and no secrets on screen.
- Keep one completed C2 run and one completed E1–E4 ledger ready; do not depend on fresh paid calls.
- Keep this diagram, the LangGraph diagram and the threat/memory policies open.
- Demonstrate one evidence citation and one typed trace before discussing P&L.
- State sample count, split, repeat, model and backend for every metric.
- Never claim that a negative/positive backtest proves future profitability.
