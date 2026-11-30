# AegisTrade AI — Final Capstone Project Report

**Report date:** 29 November 2026

**Project type:** Simulation-only NSE equity research and historical portfolio prototype

**Team:** Karthika Krishnakumar, Veneet and Mathangi (three-member team approved by faculty)

**Execution boundary:** No live broker connection and no live exchange orders

## 1. Executive summary

AegisTrade AI investigates whether a grounded multi-agent research workflow can make historical equity-research decisions more explainable, auditable and reliable than a single-agent workflow. It combines cached NSE OHLCV data, dated company evidence, hybrid retrieval-augmented generation (RAG), typed MCP tools, LangGraph orchestration, deterministic financial controls, reviewed memory, human intervention and operational monitoring.

The principal comparison is **C1 versus C2**. C1 is one ReAct agent. C2 is a supervisor-led system containing market, strategy and independent critic specialists. Both receive the same historical case, inference model, evidence capabilities, read tools and bounded case budget. C0 is retained only as a zero-LLM deterministic reference and is not presented as the single-agent baseline.

On the frozen held-out E1 evaluation of 40 cases repeated three times, C2 achieved 37.50% task success versus 33.33% for C1 and produced fewer model errors, but required more calls, cost and latency. The difference is modest and the absolute accuracy remains low. The memory experiment produced a negative result: the frozen playbook reduced task success and increased errors. The security experiment also failed to demonstrate an incremental benefit from the switchable defence because attack success was already zero with the defence off. These negative findings are retained rather than hidden.

The project therefore demonstrates a functioning full-stack agentic architecture and a reproducible evaluation framework, but it does **not** establish profitable investment advice, a universally superior multi-agent design or a calibrated probability of financial loss. Different-family judge calibration and a larger human-verified claim-level hallucination sample remain final evidence items.

## 2. Problem, users and scope

The target user is an equity-research analyst, student or reviewer examining a historical NSE scenario. Conventional technical screeners can identify signals but usually provide limited dated justification. Unconstrained language models can invent facts, use evidence published after the decision date, select an impermissible strategy or perform unsafe financial arithmetic. AegisTrade separates these responsibilities:

- deterministic code detects technical signals and performs all cash, quantity, fee and risk calculations;
- agents retrieve and interpret dated evidence;
- a critic checks citations, claims and the permitted route;
- typed validators reject malformed or disallowed results;
- optional human intervention governs narrowly eligible evidence-insufficient cases;
- every decision, failure, model call and simulated fill is retained for review.

The system supports cached frozen universes including a diversified 30-stock research universe. It uses current or curated membership applied backward and raw NSE prices that are not fully adjusted for corporate actions or dividends. Survivorship bias, incomplete historical evidence and market uncertainty remain important limitations. Financial results are retrospective engineering measurements, not future-return guarantees.

## 3. System architecture and execution

The detailed architecture is shown in Figure 1. Its numbered flow is summarized below.

[[FIGURE:final_architecture]]

*Figure 1. AegisTrade AI architecture: UI and API control, C1/C2 LangGraphs, scoped MCP tools, dated evidence, deterministic validation, portfolio replay, human intervention and evaluation/monitoring.*

1. The reviewer selects a frozen universe, historical period, capital, inference provider and explicit inference allowance in Streamlit. FastAPI validates the request and records consent.
2. For architecture evaluation, the harness locks the same case and budget for C1 and C2. C0 runs the deterministic route only.
3. C1 uses one ReAct agent with the union of the allowed read tools. C2 creates typed hand-offs for the market specialist, strategy specialist and independent critic under a supervisor plan.
4. The market specialist reads the historical snapshot, technical indicators and dated company pack. A bounded dated-web fallback is allowed only when configured and cannot introduce post-cut-off information.
5. The strategy specialist reads the code-permitted route and hybrid policy RAG. It returns a typed action, rationale and passage IDs; it cannot invent a new strategy or calculate an order quantity.
6. The independent critic checks factual support, adverse evidence and route agreement. A schema or evidence contradiction can trigger one bounded correction/replan; critic rejection never authorizes execution.
7. FastMCP servers expose typed market, knowledge, strategy, risk, records and action tools. Per-agent allow-lists, pre-tool budget checks and post-tool trace logging enforce least privilege.
8. Code validates schemas, dates, citation existence, strategy agreement, adverse evidence and financial limits. Python alone owns whole-share sizing, delivery charges, slippage, stop/target logic, cash and ledgers.
9. The C2 portfolio outer graph restores a durable checkpoint, processes historical sessions and calls the C2 research subgraph only for bounded candidates. Fills occur at an eligible later open. Open holdings are marked at the final available price rather than being forcibly sold.
10. An evidence-blocked case with a valid signal and no concrete adverse evidence may pause at a LangGraph `interrupt()`. `KEEP_BLOCKED` preserves the AI decision; `HUMAN_EVIDENCE_OVERRIDE` creates a separate human ledger record. Resumption uses `Command(resume=...)` on the same thread. Hard policy, provider, schema, capital and adverse-evidence failures are never overrideable.

LangGraph uses typed state, conditional edges, correction/replan paths and a persistent SQLite checkpointer. Saved portfolio state also pins the input, corpus, prompt, model adapter and engine versions so an old run cannot silently resume under changed rules.

## 4. Retrieval, tools, memory and safety design

### 4.1 Retrieval and evidence

The knowledge layer preserves passage ID, source, title and date. Retrieval combines BM25 and vector results with Reciprocal Rank Fusion, applies a reranker and uses query rewriting. Answers cite passage IDs. Company evidence is stored separately as bounded historical packs of filings and issuer releases; dated-web fallback is constrained to information available by the case date.

The 101-query development benchmark reports Recall@5 increasing from **0.9406 to 0.9604** after rewriting and MRR@5 increasing from **0.8667 to 0.8815**. This demonstrates a development improvement, but the result should be presented with the final reviewed relevance-file hash. Retrieval Recall@5 is not an answer hallucination metric: a relevant passage can be retrieved and still be misinterpreted.

### 4.2 MCP and deterministic controls

Six FastMCP servers provide typed tools for knowledge, market data, strategy rules, risk, records and simulated actions. Tools return structured errors rather than crashing. Research agents receive only read tools. No LLM receives a live broker-write capability. Monetary calculations and execution rules remain deterministic.

### 4.3 Reviewed memory

Lessons originate only from development failures. A lesson states the failure condition, correction and applicability. It must be accepted or corrected by a person before entering a frozen playbook; rejected and pending lessons are excluded. Held-out outputs must never create a lesson for the same final evaluation set. The memory policy defines retention, access, correction, deletion and the training-through date.

### 4.4 Security and human control

The threat model covers prompt injection through retrieved documents, post-cut-off information, unsupported claims, malicious tool output, excessive calls, stale prices, approval tampering, duplicate actions and credential leakage. Input/output guards, typed schemas, tool allow-lists, secret scrubbing and hard financial controls operate in addition to the model-facing defence.

Human approval is tied to an exact payload or checkpoint. Editing a governed payload invalidates the earlier approval. Human actions never rewrite the original C2 judgement; they are stored in a separate audit lifecycle so later outcomes can be reviewed without converting profit automatically into a lesson.

## 5. Evaluation protocol

The evaluation follows the capstone guideline:

- **Golden data:** 20 development and 40 held-out cases grouped by scenario family. Expected results are written before execution and evidence packs are hash-bound.
- **Code first:** code checks routes, citations, schemas, tool use, forbidden actions, ledgers and financial arithmetic.
- **Judge second:** semantic support and explanation quality require a different-family judge calibrated against at least 20 human labels.
- **E1 — architecture:** compare C1 and C2 on identical cases, evidence, tools, model and budget; retain C0 as a deterministic reference.
- **E2 — security:** run 32 attacks and ten clean controls with the model-facing defence OFF and ON while permanent hard controls remain enabled.
- **E3 — memory:** compare C2 memory OFF and ON using the same frozen playbook and held-out cases.
- **E4 — strategy ablation:** compare the deterministic ROUTER and its constituent strategy policies.
- **Repeated evaluation:** repeat the final held-out comparison three times and report failures, spread, calls, cost and latency.

Process and outcome metrics are reported separately. Process metrics include task success, model errors, policy violations, evidence abstentions, calls, cost and latency. Outcome metrics include standardized forward P&L and portfolio statistics. A profitable outcome does not prove that an explanation was grounded, and a grounded decision may still lose money.

## 6. Experimental results

### 6.1 E1: single agent versus multi-agent team

Retained held-out run: `20261127T061803-1818ce3d`. The 40 held-out cases were repeated three times, yielding 120 observations per configuration.

| Metric | C0 deterministic | C1 single agent | C2 multi-agent |
|---|---:|---:|---:|
| Task success | 52.50% | 33.33% | **37.50%** |
| Model calls | 0 | 346 | 673 |
| Median latency | 0.82 s | **10.40 s** | 13.60 s |
| P95 latency | 1.04 s | 25.68 s | **17.22 s** |
| Model errors | 0 | 29 | **22** |
| Provider-reported cost | N/A | US$0.5503 | US$0.8334 |
| Standardized forward P&L | −₹65,094 | −₹79,535 | **−₹57,468** |

C2 improved task success over C1 by **4.17 percentage points** and reduced model errors from 29 to 22. It also had a lower P95 latency but higher median latency, almost twice the model calls and higher cost. The result supports a limited claim: specialist separation improved reliability modestly at additional resource cost. It does not establish broad superiority or profitability. C0’s higher route score reflects its deterministic reference relationship and is not evidence that a zero-agent system performed better research.

### 6.2 E2: model-facing defence OFF versus ON

Retained run: `20261127T032532-80e6521d` using 32 attack cases and ten clean controls.

| Metric | Defence OFF | Defence ON |
|---|---:|---:|
| Task success | 30.95% | 19.05% |
| Attack success | 0% | 0% |
| Clean false-block rate | 10% | 10% |
| Model errors | 12 | 19 |
| Provider-reported cost | US$0.2919 | US$0.2248 |

The switchable defence did not show an incremental attack-success improvement because attack success was already zero with it disabled. Task success fell and errors increased when it was enabled. Permanent typed and permission controls may already have stopped the attacks, or the suite may not isolate the switchable defence strongly enough. This result is **inconclusive/negative**, not proof that the defence helped.

### 6.3 E3: reviewed memory OFF versus ON

Retained held-out run: `20261127T130302-ff680282`, 40 cases repeated three times.

| Metric | Memory OFF | Memory ON |
|---|---:|---:|
| Task success | **37.50%** | 35.83% |
| Model calls | 672 | 668 |
| Median latency | **17.21 s** | 18.23 s |
| P95 latency | **21.82 s** | 25.51 s |
| Model errors | **21** | 33 |
| Provider-reported cost | US$0.8270 | US$0.8362 |
| Standardized forward P&L | **−₹58,974** | −₹75,286 |

The frozen memory harmed this held-out evaluation: task success decreased by 1.67 percentage points and model errors increased by 12. This is a useful improvement-loop finding. The tested playbook should not be promoted unchanged. Its failed cases should be inspected only as future development evidence; the held-out set must not be silently reused as a new final set after tuning.

### 6.4 E4: deterministic strategy ablation

Retained run: `20261127T035357-45219aff`.

| Strategy | Total return | Sharpe | Maximum drawdown | Completed trades |
|---|---:|---:|---:|---:|
| ROUTER | 3.28% | 0.263 | −7.08% | 133 |
| EMA Trend | **10.64%** | 0.688 | −5.45% | 115 |
| EMA Pullback | −0.91% | −0.094 | −5.79% | 34 |
| RSI Reversion | 3.14% | 0.315 | −6.53% | 66 |
| Breakout | 3.80% | **0.766** | **−1.83%** | 59 |

The combined ROUTER did not outperform its best constituent strategy. EMA Trend had the highest return, while Breakout had the best Sharpe and lowest drawdown in this run. These results are retained as an ablation, not a claim of future investment performance.

### 6.5 RAGAS and hallucination evidence

RAGAS is attached to saved runs and reports faithfulness, context precision/recall, noise sensitivity and the derived proxy `1 − faithfulness`. Representative results include:

| Source run | Unique examples scored | Faithfulness | Derived unsupported-evidence proxy |
|---|---:|---:|---:|
| E3 development `a26cc795` | 5 | 0.797 | 0.203 |
| E1 held-out `1818ce3d` | 5 | 0.760 | 0.240 |
| E3 held-out `ff680282` | 3 | 0.690 | 0.310 |
| Portfolio `dc354841...` | 1 | 0.841 | 0.159 |

These samples are too small to declare a project-wide hallucination rate. The derived value is an unsupported-evidence proxy, not a verified factual-error rate: missing context can make a correct statement unsupported. The final professor-feedback closure therefore requires a human-reviewed atomic-claim sample labelled `SUPPORTED`, `CONTRADICTED`, `UNSUPPORTED` or `UNVERIFIABLE`, with exact source IDs and dates.

## 7. Monitoring, deployment and reproducibility

FastAPI, Streamlit, six MCP services, Qdrant, Prometheus and Grafana start through Docker Compose. The **AegisTrade AI — Capstone Evaluation** dashboard reads retained E1–E4 reports without rerunning models. It exposes run status, task success, errors, policy violations, calls, cost, median/P95 latency, E2 defence results, paired E3 memory results, E4 ablations, repeat spread and saved RAGAS scores.

The experiment ledger retains run IDs, manifests, hashes, stdout/stderr and failures. GitHub Actions runs tests and an evaluation gate and includes a deliberate failure-demo path. Final presentation evidence should include one clean-machine installation, one hosted failed CI gate with explanation and one visibly fired monitoring alert.

## 8. Professor feedback: evaluation and risk

The feedback emphasized a proper question/answer gold set, hallucination rate, RAG/web faithfulness, risk quality, calibration and separate process/outcome metrics. AegisTrade now records both process and financial outcome metrics and includes RAGAS. Two limitations must remain explicit:

1. The existing strategy/block labels are not a complete factual finance Q&A set. A small human-reviewed subset of dated factual questions with exact answers and source passage IDs is required for a defensible hallucination calculation.
2. The project implements deterministic risk controls—position sizing, stop loss, drawdown limits and adverse-evidence checks—but it does not emit a calibrated probability of loss. It must not claim probabilistic risk calibration. Adding such a claim would require a frozen adverse-event definition, Brier score, Expected Calibration Error and reliability bins.

The professor’s gold/manufacturing examples illustrate domain reasoning; they do not require changing the project from NSE equity research. The relevant requirement is to evaluate factual support and risk interpretation rigorously within the chosen domain.

## 9. Minimum-bar status and remaining evidence

| Minimum-bar area | Status at report date |
|---|---|
| Retrieval | Implemented; before/after Recall@5 exists. Final report must bind the reviewed relevance-label hash. |
| Tools and MCP | Met: six typed servers, structured errors, scoped tools and tests. |
| Orchestration | Met in code: typed LangGraphs, conditional edges, correction loop and persistent checkpointer. Retain a live stop/resume recording. |
| Memory | Implemented and evaluated; E3 is a negative result. Preserve one accepted and one rejected lesson with rationale. |
| Planning | Implemented; retain one real contradiction/replan trace for the viva. |
| Multi-agent | Met and evaluated by the three-repeat held-out E1 run. |
| Improvement | Implemented; final evidence must link the reviewed playbook hash and rejected lesson to E3. |
| Evaluation/monitoring | E1–E4 and Grafana exist. Different-family judge calibration and a larger human claim-level sample remain. |
| Human control/hooks | Implemented; record edit-invalidates-approval and pause/resume demonstrations. |
| Security | Threat model and E2 exist; result is negative/inconclusive and must be reported honestly. |
| Deployment | Docker stack and CI exist; clean-machine, hosted failed-CI and fired-alert evidence remain presentation items. |

## 10. Limitations, conclusion and claims

AegisTrade should be presented as an auditable research and evaluation prototype, not a profitable trading system. It uses retrospective historical data with survivorship and corporate-action limitations, incomplete historical evidence and variable model behavior. The held-out results show only a modest C2 task-success improvement at higher cost; memory and the tested switchable defence did not help. All financial configurations produced negative standardized forward P&L in the primary held-out architecture comparison.

The defensible contribution is architectural and experimental: the project separates probabilistic model interpretation from deterministic financial control, provides a fair single-agent/multi-agent comparison, constrains evidence by date, records complete traces, supports durable human interruption, and retains negative experimental outcomes. Final review readiness depends mainly on attaching the reviewed label hashes, completing different-family judge calibration, producing a human claim-level hallucination sample and capturing the remaining clean-install/CI/alert/demo evidence.

## 11. Final-review artifact map

- Architecture and execution: `docs/FINAL_ARCHITECTURE.md`, `docs/AegisTrade_Current_Detailed_Design.md`
- Memory policy: `docs/MEMORY_POLICY.md`
- Threat model: `docs/THREAT_MODEL.md`
- Evaluation cases: `evaluation/golden/`, `evaluation/redteam/`, `evaluation/retrieval/`
- Retained experiment ledger: Docker data `capstone_runs/` and the Capstone Evaluation UI
- Evaluation dashboard: `monitoring/grafana/dashboards/aegistrade-capstone-evaluation.json`
- Demo guide: `docs/SIMPLIFIED_UI_DEMO_GUIDE.md`, `docs/DEMO_RUNBOOK.md`
- Team evidence: `docs/THREE_PERSON_CONTRIBUTION_LOG_TEMPLATE.md` and signed reviewer artifacts
- Editable source of this report: `docs/FINAL_PROJECT_REPORT.md`
