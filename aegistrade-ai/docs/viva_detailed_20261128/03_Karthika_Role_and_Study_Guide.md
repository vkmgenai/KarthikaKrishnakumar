# Karthika: Role and Study Guide

**Role in the initial proposal (PPT slide 4): AI Agents & Orchestration (Agents & intelligence)**
Responsibilities listed: **RAG knowledge retrieval · MCP tools and LangGraph · routing and improvement loop.** All three members also own integration and viva readiness.

Read the main design guide (`01_…`) sections 3, 7, 8, 9 and 11 first. You are the person most likely to be asked to **draw the LangGraph** and **explain RAGAS**.

---

## 1. What you own and where it lives

| Your area | What to be able to explain | Files |
|---|---|---|
| RAG | Corpus, hybrid retrieval, RRF, reranker, query rewrite, vector store, corpus hash | `aegistrade/knowledge.py`, `corpus.py`, `vector_store.py`, `neural_models.py`, `knowledge/corpus.jsonl` |
| MCP tools | 6 FastMCP servers, stdio vs HTTP, read vs write, per-role permissions | `mcp_servers/*.py`, `aegistrade/mcp_runtime.py`, `agent_tools.py` |
| LangGraph | C1, C2, trade approval and portfolio graphs; state; checkpoints; interrupt/resume | `aegistrade/agentic.py`, `workflow.py`, `c2_portfolio.py`, `langgraph_runtime.py` |
| Agents and prompts | Six-slot prompts, typed hand-offs, validation, self-correction, budgets | `config/agents.json`, `llm_research.py`, `llm_backend.py`, `research_diagnostics.py` |
| Improvement loop | Reflection → human review → frozen playbook; E3 | `reflection.py`, `lessons.py`, `memory.py`, `portfolio_memory.py` |
| RAG evaluation | Recall@5, MRR, nDCG; **RAGAS** saved-run evaluation | `evaluation/run_rag_eval.py`, `run_ragas_eval.py`, `ragas_service.py` |

## 2. Your 60-second explanation

> "I built the agent layer. The C2 graph in LangGraph is a supervisor with three specialists. The market agent reads indicators and dated company evidence. The strategy agent reads the code route and retrieves policy passages. An independent critic re-checks everything. Each agent can only call its allowed read-only MCP tools and must return Pydantic-typed JSON. Code validates every hand-off: the route must match the code, and citations must be IDs we actually retrieved. Failures get a targeted correction, with one more graph-level replan, and the whole case shares a budget of 8 LLM calls. RAG is hybrid: BM25 plus MiniLM embeddings fused with reciprocal rank fusion and re-ranked by a cross-encoder. Recall@5 reaches 0.96 after query rewriting. We grade answer grounding with RAGAS faithfulness, context precision, context recall and noise sensitivity on saved runs, published to Grafana. Lessons from failures only reach the agents after a human approves them and the playbook is frozen."

## 3. Concepts you must know cold

### 3.1 LangGraph vocabulary
- **StateGraph(TypedDict)**: the shared state (for C2: `plan, market, strategy, critic, status, correction_required, correction_feedback, correction_count`).
- **Node**: a function that returns a partial state update. **Edge**: fixed transition. **Conditional edge**: a router function chooses the next node (for example `after_strategy_validation` → `replan` or `critic`).
- **START/END**: entry and exit.
- **Checkpointer**: `SqliteSaver`/async saver keyed by `thread_id` and `checkpoint_ns`. It saves the state after every step, so a run can resume after a crash or a human pause.
- **`interrupt(payload)`** pauses the graph and returns the payload to the caller. **`Command(resume=value)`** continues it. The interrupted node re-runs from its start on resume, so it **must not cause side effects before `interrupt()`**.
- **Why LangGraph instead of a plain loop?** Explicit, inspectable control flow; durable checkpoints; native human-in-the-loop; bounded cycles (replan loop); a mermaid export for documentation (`c2_graph_mermaid()`).

### 3.2 C2 vs C1 vs C0
- **C0**: deterministic code route, no LLM. A reference only.
- **C1**: one agent with all four read tools, the same validation, no LLM critic. Up to 4 turns.
- **C2**: plan → market → strategy → validate_strategy ⇄ replan (once) → critic → deterministic final guard. 3 turns per specialist. 8 shared calls.
- **The comparison is fair:** same model, temperature 0, same tools and evidence, same 8-call ceiling. Cost and latency are reported, not just accuracy.

### 3.3 Agent tool permissions (`config/agents.json`)

| Role | Required tools | Optional |
|---|---|---|
| market | market_snapshot, company_evidence | search_dated_web |
| strategy | search_policy, check_strategy | – |
| critic | check_strategy, search_policy, company_evidence | search_dated_web |
| single (C1) | all four | search_dated_web |

### 3.4 MCP servers
`market_server` (list_symbols, get_daily_bar, assess_case), `strategy_server` (evaluate_regime, check_case_strategy), `knowledge_server` (search_policy, get_policy), `risk_server` (validate_simulated_buy, policy_summary), `records_server` (approved_lessons, simulated_order_status), `action_server` (order_status, submit_simulated_order). Research agents only connect to market, strategy and knowledge, all read-only. Writes exist only in the action server, behind the approval token. Children start as stdio processes with **no API keys in their environment**, or over HTTP in Docker.

### 3.5 RAG pipeline
Query → **rewrite** (alias expansion, original kept) → **BM25** + **dense** (MiniLM-L6-v2 in Chroma/Qdrant; TF-IDF in offline mode) → **RRF** score Σ 1/(60 + rank) → top 12 (date `as_of` filter, required IDs pinned) → **cross-encoder** rerank (ms-marco-MiniLM-L6-v2) → top k with id, title, source, date and corpus SHA-256.
- **Why hybrid?** BM25 catches exact terms like "ATR" and "POL-07". Embeddings catch paraphrases like "stop-loss distance". RRF fuses the ranks without calibrating scores.
- **Why a cross-encoder?** It reads the query and passage together, which is more accurate than comparing independent embeddings. It is expensive, so it only runs on the top candidates.
- **Why pin POL-72?** It holds the workflow rules for evidence and adverse exits. It is a rule, not the answer.

### 3.6 RAGAS (you must explain this)
- Samples come from **saved C2 runs**: one per successful `search_policy` call. `user_input` is the agent's query, `response` is the final action, strategy, explanation and critic reason, and `reference` is the expected strategy, regime and blocked flag.
- **Faithfulness** (higher is better) judges claims against **all** observed evidence. **Hallucination rate = 1 − faithfulness.** **Context precision** and **context recall** (higher is better) judge that call's ≤5 policy passages against the reference. **Noise sensitivity** (lower is better) measures errors induced by irrelevant context. **Recall@5** is ID-based on the 101 labelled benchmark queries.
- Judge: OpenRouter `gpt-4.1-mini` through `ragas.llms.llm_factory`, or the Codex CLI. Evenly spaced sampling, at most 50 samples. Consent and a reviewer token are required. Results go to `ragas_evaluation.json`, then the Prometheus `aegis_ragas_score{source,run_id,metric}` gauge, then Grafana.
- **Limitations:** thin reference; judge bias; the proxy hallucination rate is not a verified error rate; Recall@5 comes from the benchmark, not the run's traces; no retained RAGAS report yet (run one before the viva and quote its run ID).

### 3.7 Improvement loop (Reflexion with a human gate)
Failure → `reflection` prompt writes one conditional lesson `{topic, lesson, applies_when}` → PENDING → human approves or rejects → playbook frozen with a hash → retrieved as context. Lessons cannot change risk limits or authorize orders (POL-13). E3 measures C2 with and without lessons.

## 4. Numbers to remember
- Corpus: **87 passages** (78 project policy, 9 external reference), 52 sources.
- Retrieval (101 queries): offline Recall@5 **0.901** → neural **0.941** → neural + rewrite **0.960** (MRR 0.882, nDCG 0.901). Source: `reports/rag_initial_20261118.json`.
- Budgets: **8** LLM calls/case, **16** tool calls, **42,000** context chars. Token caps per role: market 650, strategy 450, critic 300, single 750.
- Model: `openai/gpt-4.1-mini`, temperature 0, via OpenRouter.

## 5. Likely viva questions with answers

**Q1. Draw the C2 LangGraph and explain each node.**
A: START → plan (supervisor writes objective, steps and budget) → market (MarketJudgement with company assessment; an insufficient or adverse result raises ResearchStop) → strategy (StrategyJudgement with route, action, citations, explanation) → validate_strategy (code check: route, citations, action). If there is a problem and no correction has been used yet → replan → strategy again. Otherwise → critic (CriticJudgement accept/reason) → END. Then the deterministic final guard decides `guard_pass`.

**Q2. Where is the "agentic" part if code decides the route?**
A: The agents decide *which evidence to gather*, interpret unstructured company filings and news, judge company risk (SUFFICIENT, LIMITED, REVIEW_REQUIRED, INSUFFICIENT_EVIDENCE), retrieve and cite policy, write the explanation, and the critic can veto. Those are judgement tasks where an LLM adds value. Hard numeric decisions stay in code because they must be exact and auditable.

**Q3. How do you stop hallucinated citations?**
A: Every `search_policy` result ID is recorded. The strategy's top-level citations must be a non-empty subset of those observed IDs and include at least one project-policy ID. Otherwise validation fails with `POLICY_CITATION_UNSUPPORTED` and the agent gets the exact allowed IDs to correct with. Company citations must be readable document IDs from the dated pack.

**Q4. What happens when an agent keeps failing?**
A: Each specialist has a bounded number of turns and the case shares 8 calls. When the budget or turns are exhausted, the case fails closed with a typed diagnostic such as `CONTEXT_BUDGET_EXCEEDED` or `OUTPUT_SCHEMA_INVALID`. Blocked means no trade.

**Q5. Explain `interrupt()` and resume, and the side-effect rule.**
A: `interrupt` saves the state through the checkpointer and returns the payload (the order and hash) to the API/UI. The human posts a decision, and the API calls `graph.invoke(Command(resume=reply), config)` with the same `thread_id`. LangGraph re-executes the interrupted node from its beginning. That is why the approval token is created only after the reply, and nothing is written before `interrupt`.

**Q6. Why MCP instead of plain Python function calls?**
A: MCP gives typed, discoverable tool contracts, process isolation (servers run as separate processes without secrets), and the same tools over stdio locally or HTTP in Docker. It separates read tools from the one write tool and lets the tool layer be tested on its own (`tests/test_mcp_contracts.py`).

**Q7. What is RRF and why k = 60?**
A: Reciprocal rank fusion scores each document Σ 1/(k + rank) across the rankers. k = 60 is the standard constant from the original RRF paper. It dampens the influence of top ranks so that neither ranker dominates, and it needs no score normalisation.

**Q8. What did query rewriting improve, and was the test fair?**
A: Neural Recall@5 went from 0.941 to 0.960 and MRR from 0.867 to 0.882 on 101 queries. Corpus, models, reranker and store were held fixed, so only the query-side rewrite changed.

**Q9. Explain faithfulness vs context precision vs context recall vs noise sensitivity.**
A: Faithfulness asks whether the answer's claims are supported by the evidence (generation quality). Context precision asks whether the relevant passages are ranked high (retrieval ranking). Context recall asks whether the retrieved passages contain what the reference needs (retrieval coverage). Noise sensitivity asks whether irrelevant passages caused wrong claims (robustness), and lower is better.

**Q10. Why does faithfulness use more contexts than precision and recall?**
A: The final answer relies on market data, company evidence and the strategy check as well as policy. Judging faithfulness only against policy passages would wrongly flag grounded claims as hallucinations. Retrieval metrics must judge only what the retriever returned for that query.

**Q11. Is `1 − faithfulness` your hallucination rate?**
A: It is an *unsupported-evidence proxy*. An LLM judge decides which claims are supported, the judge can be wrong, and missing tool evidence also lowers it. A true hallucination rate needs human verification of claims.

**Q12. How does memory work, and how do you stop it learning bad lessons?**
A: Short-term memory is the checkpointed graph state. Long-term memory is the reviewed lesson playbook. Lessons are only drafts until a human approves them. The playbook is frozen (immutable, hashed), rejected lessons are never retrieved, and lessons cannot change risk rules or contain answers.

**Q13. How do you defend against prompt injection?**
A: A regex scanner runs on queries, tool observations and model outputs. Untrusted text is labelled as data. Tools are role-limited and read-only. Citation and route validation means injected text cannot change the decision. The final guard and human approval remain. E2 measures this with 32 attacks and 10 clean cases. The scanner caught 30 of 32 with 0 false blocks.

**Q14. Why does C2 cost more than C1, and is it worth it?**
A: C2 needs three agents' prompts and an extra critic call within the same 8-call cap. The benefit is the independent critic and separation of duties. E1 measures task success, cost and latency together. Quote the retained run IDs. If C2 is not better on a metric, say so.

## 6. Mandatory questions your team must answer (your share)
1. Draw the LangGraph (C2, plus the trade approval graph) and explain state, nodes, edges and checkpoints.
2. What is RAG here: corpus, chunking/IDs, retrieval method, reranking, evaluation numbers?
3. What are the MCP tools, and how are permissions enforced?
4. How do agents hand off, and how are outputs validated and corrected?
5. What is RAGAS, which metrics do you use, and what are their limitations?
6. How does the improvement loop (memory/reflection) work, and how is it governed?
