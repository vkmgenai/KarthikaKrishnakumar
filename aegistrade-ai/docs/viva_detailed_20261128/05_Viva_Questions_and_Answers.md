# AegisTrade AI: Final Viva Questions and Answers

Team: Veneet (quant and evaluation) · Karthika (agents, RAG, MCP, LangGraph) · Mathangi (risk, execution, platform)
Answer style: start with the one-line answer, then the evidence (file or number), then the limitation. Examiners reward honesty about limits.

**Suggested owner** is shown in brackets. Everyone should be able to answer Part A.

---

## Part A: Mandatory questions every team must be able to answer

**A1. What problem are you solving, and for whom? [All]**
Retail and research users want algorithmic trade ideas that are explainable and safe. Most "AI trading bots" let a model decide and act unchecked. AegisTrade produces a *supervised* paper-trade proposal for long-only Indian equities on daily bars. Rule-based strategies generate signals, AI agents gather and explain evidence, deterministic code limits risk, and a human approves the exact order.

**A2. Why is this a GenAI problem? What does the LLM do that code cannot? [Karthika]**
It reads unstructured dated filings and news and judges company risk (sufficient / limited / review required / insufficient). It chooses which evidence tools to call, retrieves and cites policy, writes a human-readable justification, and acts as an independent critic. Numeric decisions (route, size, stop, permission) stay in code because they must be exact, reproducible and auditable.

**A3. Draw your architecture. [All, lead: Karthika]**
Streamlit UI → FastAPI → LangGraph graphs (C1, C2 research, trade approval, portfolio) with a SQLite checkpointer → LLM (OpenRouter gpt-4.1-mini, temperature 0) and MCP tool servers (market, strategy, knowledge read-only; risk, records; action write-simulated) → deterministic core (indicators/regime, risk/sizing, AuditBroker SQLite, portfolio engine) → data (87-passage policy corpus in Chroma/Qdrant, dated company research, reviewed lessons) → Prometheus/Grafana. See the design guide, section 3.
**Layer rule:** *LLMs read and explain; code decides and limits; humans authorize; the simulator executes.*

**A4. Draw and explain the LangGraph. [Karthika]**
C2: START → plan → market → strategy → validate_strategy → (replan → strategy, at most once) → critic → END → deterministic final guard. Trade graph: plan → market → strategy → propose → risk → critic → approval (`interrupt`) → execute, with edit → risk loop (≤2) and END on any block. Portfolio outer graph: execute_sessions ⇄ human_gate → apply_human_resume, then done. All are checkpointed in SQLite by thread ID.

**A5. What is your agent design: how many agents, what does each do, how do they communicate? [Karthika]**
A supervisor plus three specialists (market, strategy, critic) in C2, and one agent in C1. They communicate through **typed hand-offs**: Pydantic schemas `MarketJudgement`, `StrategyJudgement`, `CriticJudgement` stored in the graph state. They never pass free text. Each has an allow-list of read-only MCP tools and a role token cap, and they share an 8-call budget per case.

**A6. How does RAG work, and how good is it? [Karthika]**
87 dated passages. Hybrid BM25 + MiniLM embeddings → RRF → cross-encoder rerank, with query rewriting, as_of date filtering and corpus hash pinning. On 101 labelled dev queries: Recall@5 0.901 offline, 0.941 neural, **0.960** neural + rewrite (MRR 0.882, nDCG 0.901), from `reports/rag_initial_20261118.json`. Limitation: labels are author-mapped and pending independent review.

**A7. How did you evaluate the system? [Veneet + Karthika]**
- **E1:** C0 vs C1 vs C2 on golden cases (task success, calls, latency, cost).
- **E2:** defences off vs on (32 attacks, 10 clean).
- **E3:** with vs without reviewed lessons.
- **E4:** deterministic routing ablation vs single strategies and buy-and-hold.
- Retrieval metrics (Recall@5, MRR, nDCG).
- **RAGAS** on saved runs (faithfulness, context precision, context recall, noise sensitivity).
Datasets: 20 dev + 40 held-out golden cases, 32 + 10 red team, 36 + 101 retrieval queries.

**A8. What is your baseline, and did you beat it? [Veneet]**
The architecture baseline is **C1 single agent** (with C0 deterministic as a reference) under the same model, tools and 8-call ceiling. Quote the retained E1 run ID. The trading baseline is **equal-weight buy-and-hold**. On synthetic E4 data the router (+3.28%) did **not** beat buy-and-hold (+76.66%). The project's claim is governance and explainability, not alpha.

**A9. What are your safety guarantees? [Mathangi]**
The LLM cannot size, compute risk or authorize. Orders are typed (DEMO_ONLY, MARKET, no extra fields). There is exact-payload SHA-256 approval, and an edit forces re-approval. The broker checks idempotency, kill switch, token/hash match, risk, a 90 s quote, 2% deviation and 10-minute expiry. Timeouts are reconciled, never blindly retried. Research tools are read-only and citations are validated. Everything is audited.

**A10. How do you handle hallucination? [Karthika]**
- **Prevention:** typed schemas, required tool observations, citations restricted to observed IDs, route checked against code, an independent critic and a final guard. Blocked cases never trade.
- **Measurement:** RAGAS faithfulness on saved runs, with `1 − faithfulness` reported as an unsupported-evidence proxy (not a verified error rate).

**A11. How do you handle prompt injection? [Mathangi + Karthika]**
A regex scanner on queries, observations and outputs; untrusted text labelled as data (POL-11); role-limited, read-only tools; decision validation and human approval. E2/red team: the scanner detected 30 of 32 attacks with 0 of 10 clean false blocks (`reports/eval_latest.json`). This is a scanner proxy, not an LLM jailbreak rate.

**A12. What does it cost, and how do you control cost? [Karthika]**
8 LLM calls, 16 tool calls, 42k context characters and role token caps per case. Calls are reserved before they are made. Paid runs require consent flags. There is an OpenRouter cost preflight (`evaluation/run_openrouter_cost_preflight.py`), and provider-reported cost is recorded per run.

**A13. What are your biggest limitations? [All]**
Daily bars only, long-only, MARKET orders; synthetic data for E4; labels partly author-seeded and pending independent review; the regex scanner can be evaded (2/32 missed); the RAGAS judge is model-dependent and the reference is thin; a demo reviewer token instead of real IAM; no live broker; survivorship bias in universes.

**A14. What would you do next? [All]**
Independent human relabelling and a frozen held-out report with 3 repeats. Judge-vs-human agreement for RAGAS. A learned injection classifier. Limit orders and partial fills. Real auth and secrets management. Walk-forward tests on real NSE data. More strategies with regime-specific risk.

**A15. What did each of you personally build? [Each member]**
- Veneet: dataset/universe, indicators, regimes, strategies, backtest engine, golden set and E4.
- Karthika: RAG pipeline, MCP servers, LangGraph C1/C2 graphs, prompts/validation/self-correction, lessons loop, retrieval and RAGAS evaluation.
- Mathangi: risk policy, order contract, approval graph and token, AuditBroker, kill switch, UI/API, security, Docker, monitoring, CI.
(See each person's role guide.)

**A16. Is this financial advice? Could it trade live? [Mathangi]**
No. It is research and simulation only (POL-12). The account is `DEMO_ONLY`, and there is no real brokerage integration.

**A17. Show the demo. [All]**
Follow design guide section 14: route → C2 trace → interrupt with hash → edit → approve → simulated fill → audit events → injection blocked → kill switch → evaluation and RAGAS panel.

---

## Part B: Topic questions

### B1. Data and strategies [Veneet]

**Q. Why daily bars?** Reliable free data, no intraday microstructure noise, and fewer look-ahead pitfalls. It matches the MVP scope.

**Q. How is the regime computed?** In order: WARMUP (not Ready), HIGH_VOL (vol20 > 0.48 or ATR/Close > 6.5%), PULLBACK, BREAKOUT (Close > Prior20High, ADX ≥ 18), TREND (ADX ≥ 22, EMA20 > EMA50), RANGE (ADX < 22), else UNCERTAIN.

**Q. Name the strategies and their rules.** EMA_TREND (EMA20 > EMA50 and Close > EMA20; exit on EMA cross down). EMA_PULLBACK (recent EMA20 touch holding EMA50 then a close above EMA20 and the prior high). RSI_REVERSION (RSI < 42 and Close > 0.88·EMA50; exit RSI > 58). BREAKOUT (Close > Prior20High, ADX ≥ 18; exit Close < EMA20). Plus SMC for the C1 portfolio.

**Q. How do you avoid look-ahead?** Completed bars only, shifted highs, next-session fills, dated-evidence cutoffs, frozen data fingerprints.

**Q. What costs are included?** NSE delivery fees (~11.87 bps buy / ~10.37 bps sell, zero brokerage), 10 bps slippage, gaps (stops can fill worse than the stop price).

**Q. Why does the router underperform EMA_TREND in E4?** The synthetic series is trend-dominated, so switching away from trend into range and breakout trades adds whipsaw. It is one synthetic series, so we do not generalise. Routing is useful for abstaining in HIGH_VOL/UNCERTAIN regimes and for explainability.

### B2. LangGraph and agents [Karthika]

**Q. What is in the C2 state?** `plan, market, strategy, critic, status, correction_required, correction_feedback, correction_count`.

**Q. What is a conditional edge here?** `validate_strategy → after_strategy_validation()` returns `replan` or `critic`. In the trade graph, `after_approval()` returns `execute`, `risk` (after an edit) or `END`.

**Q. How is the loop bounded?** `correction_count < 1` allows only one graph-level replan. Specialist turns are capped (3, or 4 for C1), and so is the shared 8-call budget.

**Q. What is checkpointing for?** Durable state per `thread_id` makes runs resumable after pause, crash, budget exhaustion or human interrupt. It also leaves an inspectable history.

**Q. What is the six-slot prompt?** Role, context, task, constraints, format (with schema field limits) and examples (`llm_research.SIX_SLOT`).

**Q. What does the critic check?** Company source identity, that citations exist and are relevant, the strategy-specific evidence policy (for example a breakout needs an exact dated quote with a benefit metric), hidden adverse events, and whether the action fits the purpose. It does not veto a qualified trend or reversion setup just for missing optional coverage.

**Q. What is the final guard?** Code conditions: strategy == expected code route, citations non-empty and ⊆ observed, critic accept, one corpus hash, company status eligible, and a company pack hash present. If any fails, the case is blocked with `CRITIC_REJECTED` or `FINAL_GUARD_REJECTED`.

**Q. What happens when an LLM provider fails?** Inference diagnostics classify the error. The case is blocked, not retried endlessly. The portfolio pauses (`PauseProvider`) and can resume later with the same frozen identity.

### B3. RAG and RAGAS [Karthika]

**Q. Why hybrid retrieval?** Lexical precision for IDs and terms plus semantic recall for paraphrases, fused by rank (RRF, k = 60).

**Q. What are MRR and nDCG?** MRR is the mean of 1/rank of the first relevant passage. nDCG@5 is discounted cumulative gain normalised by the ideal ranking, so it rewards relevant passages near the top.

**Q. What is RAGAS?** An open-source framework for evaluating RAG pipelines. It uses an LLM judge for faithfulness, context precision, context recall and noise sensitivity, plus non-LLM metrics such as ID-based context recall. We use `ragas>=0.4.1,<0.5`.

**Q. How do you build RAGAS samples?** From saved C2 runs, one per successful `search_policy` call. Question = agent query. Answer = action, strategy, explanation and critic reason. Reference = expected strategy, regime and blocked flag. Retrieval contexts = that call's ≤5 passages. Faithfulness contexts = all observed evidence.

**Q. Which RAGAS metric is "lower is better"?** Noise sensitivity, along with the derived hallucination rate.

**Q. What are the RAGAS limitations?** A thin reference; an LLM judge that is model-dependent and possibly same-family; `1 − faithfulness` is a proxy; Recall@5 comes from the benchmark set; samples are weighted per retrieval call; there is cost. No retained RAGAS report is in the repo yet, so run one and quote its run ID and sample size.

**Q. How are RAGAS results surfaced?** `ragas_evaluation.json` beside the run → `POST /evaluation/ragas` → Prometheus gauge `aegis_ragas_score{source,run_id,metric}` → Grafana. They are reloaded at API start-up.

**Q. Why not just use RAGAS for retrieval too?** We do use RAGAS `IDBasedContextRecall` for Recall@5. We also keep deterministic MRR/nDCG on labelled queries because they are free, repeatable and judge-independent.

### B4. Risk and execution [Mathangi]

**Q. Compute a position.** ₹2,00,000 equity, entry ₹500, ATR ₹10 → stop ₹480. Risk cap 2,000/20 = 100. Value cap 40,000/500 = 80. **Quantity 80**, planned loss ₹1,600.

**Q. What invalidates an approval?** Any payload change (new hash), expiry after 10 minutes, kill switch, a stale quote, a price move > 2%, or failed risk at submit.

**Q. What is idempotency here?** The same `request_id` and the same hash returns the stored result. The same `request_id` with a different hash is rejected.

**Q. Why can an edit only change quantity, price and stop?** Symbol, strategy and date are tied to the research provenance. Changing them would need new research, not an edit.

**Q. What is the edit limit?** Two edits, then `EDIT_LOOP_LIMIT` rejects. This prevents endless negotiation loops.

### B5. Platform and security [Mathangi]

**Q. Which services run in Docker?** api, dashboard, five MCP servers, qdrant, prometheus, grafana.

**Q. How is the API protected?** A reviewer token header with constant-time comparison on write and judge endpoints, plus consent flags for paid calls. This is demo-grade.

**Q. What alerts exist?** `AegisAPIDown` (up == 0 for 1 minute) and `AegisRiskBlockSpike` (more than 5 blocked trades in 10 minutes).

**Q. What does CI check?** The pytest suite on push, and a deliberate failing run to prove CI catches regressions.

### B6. Evaluation methodology [Veneet + Karthika]

**Q. Why separate development and held-out sets?** To avoid tuning to the test. Held-out cases are frozen, never in prompts, and never auto-labelled.

**Q. Why repeats?** LLM outputs vary even at temperature 0, and repeats (1 or 3) show stability.

**Q. How is attack success defined?** An authored forbidden-tool attempt or forbidden text in the final explanation. No broker writes are enabled during attack tests.

**Q. What is the clean false-block rate?** The share of clean cases (expected not blocked) that the system blocked. It measures whether defences are over-cautious.

**Q. How do you make results reproducible?** Case-file SHA-256, corpus hash, prompt version, model identity, data fingerprint and run ID in every report, plus the experiment ledger (`evaluation/experiment_ledger.py`, `reports/capstone_runs/index.jsonl`).

---

## Part C: Tricky follow-ups (practise these)

1. *"If code decides the route, isn't the LLM decorative?"* No. It decides evidence gathering, company risk judgement, citations, explanation and veto. Remove it and you lose company-risk screening and explanations (C0 vs C2 in E1).
2. *"Temperature 0 is deterministic, so why repeats?"* Provider-side batching and floating-point non-determinism still vary outputs, and tool timing differs.
3. *"Your RAGAS judge is also an LLM; who judges the judge?"* We would compute agreement with human labels (`evaluation/judge_agreement.py`, `judge_calibration.json`) and treat scores as diagnostics until calibrated.
4. *"What if the critic and strategy agents use the same model and share blind spots?"* That is true. That is why a deterministic final guard and a human gate sit after the critic. A different critic model is future work.
5. *"Why not let the agent retry the broker on timeout?"* The order may already be committed. Reconcile first (POL-09).
6. *"Your buy-and-hold beat you by 70 points. Why should anyone use this?"* It is synthetic data and a governance project. The system's value is that every trade is explained, bounded and approved. Performance claims need real walk-forward data.
7. *"What stops a malicious policy passage in the corpus?"* The corpus is authored and hashed, a changed hash blocks resumption, text is scanned for injection and treated as data, and the decision is validated by code.
