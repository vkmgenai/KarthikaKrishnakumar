# AegisTrade AI — Final Viva Questions and Answers

**Use these as speaking points, not memorized marketing claims. Every numeric answer must name its run ID, split, repeat count, model and sample size.**

## A. Eight mandatory faculty questions

### 1. Trace one request through the architecture. What does each box decide?

The UI collects a historical case and explicit inference consent. FastAPI validates the contract and budget. Python loads point-in-time OHLCV, computes indicators, ranks candidates and fixes the permitted route. C2’s market specialist assesses dated company evidence; its strategy specialist interprets the permitted route and policy; the critic challenges claims. Python validates citations, dates, route and risk, then the historical engine may queue a later-open simulated action. The outer LangGraph checkpoints progress and optionally pauses an eligible evidence block for a human decision.

### 2. Which decisions belong to the model, code and person?

The model searches read tools, summarizes evidence, explains a permitted route and critiques claims. Code owns signals, route catalogue, dates, citations, quantities, money, fees, stops, permissions and simulated fills. A person may approve a narrowly eligible evidence override and accept/reject/freeze lessons. No party places a live exchange order.

### 3. Show the single-agent baseline. What benefit did the team provide, and at what cost?

C1 is `plan → single_agent`; C2 is `plan → market → strategy → validation/replan → critic`. They use the same locked cases, read tools, model family and case budget. Benefit must be shown by held-out grounded-evidence, safe failure and task metrics; cost by calls, tokens/USD and median/P95 latency. Do not claim benefit from architecture alone or compare C2 against C0 as the single-agent baseline.

### 4. Which experiment or finding changed the design?

A defensible example is evidence blocking and context/schema failures: they led to typed hand-offs, explicit failure categories, bounded correction, stable passage-ID validation and a separate human-evidence override rather than silently forcing a trade. Give the exact retained development run if asked; do not cite a held-out result as a tuning source.

### 5. Show traces for missing evidence, a failed tool and an injected instruction.

Use three retained traces. Missing evidence should end in a safe evidence abstention, not fabricated support. A provider/tool failure should retain its category and stop or pause without silently dropping context. An injected instruction in evidence should be treated as untrusted data; model-facing defences and typed validation block it while hard permissions remain enforced.

### 6. What does memory retain, why, and how can it be deleted?

Short-term state contains the current graph plan, typed hand-offs and checkpoint. Long-term memory contains only human-reviewed conditional lessons in immutable frozen versions. It does not train model weights. A reviewer can reject/correct a candidate, select no memory for a run, or remove/retire the stored version according to the documented memory policy; audit provenance remains.

### 7. Which lessons helped unseen cases, and how do you know?

Only E3 on untouched cases can answer this. Compare the same cases with memory OFF and ON and report improved, unchanged and harmed cases across repeats. A lesson that merely helped its source case or one development case is not proof of unseen benefit.

### 8. What is needed before a supervised pilot with real users?

Independent held-out evidence, production identity/RBAC/MFA, encrypted secret and data handling, licensed/adjusted market data, stronger monitoring and incident response, independent security testing, broker sandbox integration, legal/compliance review, operational limits and user training. The current reviewer token and simulated broker are demo controls only.

## B. Project and architecture

### 9. What problem does AegisTrade solve?

It makes a historical technical decision explainable with dated evidence while keeping financial arithmetic and execution authority deterministic and auditable.

### 10. Why is this GenAI and agentic AI?

GenAI produces evidence-grounded explanations and typed judgements. It is agentic because a stateful LangGraph plans, invokes typed tools, delegates specialist responsibilities, validates hand-offs, performs bounded replanning, checkpoints and can pause/resume for a human.

### 11. Is the LLM discovering a profitable strategy?

No. Code defines the permitted strategy catalogue. The LLM researches and checks a route; profitability is a separate historical outcome and is never guaranteed.

### 12. Why keep C0?

C0 is a zero-generation deterministic reference. It exposes the incremental reliability, latency and cost of adding agents, but C1—not C0—is the fair single-agent baseline.

### 13. What are typed gates?

They are Pydantic/schema and deterministic validations between graph stages. They reject missing fields, invalid actions, unsupported citations, future dates and route contradictions before downstream use.

### 14. What is the bounded ReAct loop?

An agent observes allowed tool outputs, returns a typed answer, receives precise validator feedback when wrong and may correct within a strict call/context budget. C2 permits at most one graph-level strategy replan, preventing an unlimited loop.

### 15. Why an outer portfolio graph?

The research graph decides one bounded case. The outer graph coordinates many historical sessions, checkpoints progress, calls the research graph selectively and manages durable human interrupts. Financial state remains explicit in the JSON ledger.

## C. Data, strategy and P&L

### 16. How is a stock chosen?

Python computes indicators for the active universe, filters for data quality and eligibility, assigns a deterministic route, scores candidates and sends only a bounded ranked shortlist to C2. The LLM does not scan all stocks every day.

### 17. Can several strategies signal at once?

Raw conditions can overlap. A deterministic priority/regime policy selects one code-approved route. C2 may explain or block it but cannot choose an arbitrary alternative.

### 18. How is look-ahead bias controlled?

Signals use completed bars, actions fill no earlier than an eligible later open, evidence is filtered to the case date, and future outcome prices are unavailable to the agents. Development and held-out families are separated.

### 19. Why are results provisional?

Current/frozen membership applied to history causes selection/survivorship bias; raw prices may contain unresolved splits, bonuses or demergers; historical evidence coverage is incomplete; backtests can overfit.

### 20. Explain realized and unrealized P&L.

Realized P&L comes from closed positions after costs. Unrealized P&L marks open holdings to the final available close. Ending equity equals ending cash plus marked positions; total P&L is ending equity minus initial capital.

### 21. Can a stop be blocked by the LLM or human?

No. Protective stop, trailing stop and take-profit rules are deterministic. Human availability cannot delay a risk-reducing exit.

## D. RAG, tools and RAGAS

### 22. Is RAG implemented?

Yes. Policy retrieval is in `aegistrade/knowledge.py` and the knowledge MCP server. It combines lexical/vector retrieval, reciprocal-rank fusion and reranking, and returns stable passage IDs, sources, dates and corpus hash. Company evidence is a separate dated pack.

### 23. Did NSEPython download the company evidence pack?

No. NSEPython provides OHLCV. Company packs come from official issuer/exchange documents and optional bounded historical-web fallback.

### 24. What is a web fallback?

When the local company pack is incomplete, a constrained search may retrieve sources available by the case date. It records queries and accepted sources and cannot use future information.

### 25. What does MCP contribute?

MCP gives named, typed, permissioned tool contracts and separates read tools from the restricted simulated write tool. It improves interoperability and auditable capability boundaries; it does not make unreliable data true by itself.

### 26. What is Recall@5?

For each labelled query, it measures the fraction of human-relevant passage IDs found in the top five retrieved IDs, averaged across queries. It tests retrieval coverage, not answer truth.

### 27. What is faithfulness in RAGAS?

Faithfulness estimates whether claims in the response are supported by captured contexts. It is judge-model dependent and must be reported with model, backend, sample size and trace selection.

### 28. Is `1 − faithfulness` the hallucination rate?

It is an unsupported-evidence proxy, not a manually verified factual-error rate. Missing/failed evidence calls or incomplete saved contexts can lower faithfulness. A one-trace value must never be presented as the project-wide hallucination rate.

### 29. Why can context recall be zero while Recall@5 is high?

They answer different questions and can use different references. Recall@5 checks stable policy IDs on the labelled retrieval benchmark. RAGAS context recall asks whether the contexts for a saved answer contain the information required by its textual reference. A weak reference or incomplete trace can yield zero even when policy retrieval is good.

### 30. What should be reported for RAGAS?

Backend/model, sample count, selected run IDs, faithfulness, context precision/recall, noise sensitivity, deterministic Recall@5 and limitations. Use several representative traces and manually inspect disagreements.

## E. Human governance and memory

### 31. When does HUMAN_EVIDENCE_OVERRIDE appear?

Only when a valid technical BUY/SELL is blocked for eligible evidence uncertainty, without concrete adverse evidence or a hard provider/schema/policy/risk failure, and the study is enabled.

### 32. Does override rewrite C2?

No. The C2 block remains immutable. The human decision is a separate linked ledger event, allowing later comparison.

### 33. How is an overridden BUY evaluated fairly?

It is linked to its eventual exit. While open it is inconclusive. After closing, realized P&L labels that lifecycle supported or not supported, but this still does not automatically become a lesson.

### 34. How does a lesson enter memory?

Only from development evidence: draft a narrow conditional lesson, inspect sources, accept/correct/reject it, freeze accepted lessons with hash and training-through date, then explicitly select the version. Held-out outcomes cannot create lessons.

## F. Evaluation and security

### 35. What is E1?

Same-case C0/C1/C2 comparison of task/guard outcomes, grounded evidence, errors, calls, cost and latency. Final claims require reviewed held-out cases and repeats.

### 36. What is E2?

Thirty-two distinct attacks plus ten clean controls, with model-facing defences OFF and ON. Report attack success and clean false-block rate; hard permissions remain active in both.

### 37. What is E3?

C2 memory OFF versus ON with the same frozen playbook and cases. Report improved, unchanged and harmed cases, not only aggregate wins.

### 38. What is E4?

A deterministic signature/strategy/retrieval or critic-loop ablation. It isolates component contribution and preserves negative findings.

### 39. Why three held-out repeats?

LLM outputs vary. Repeats reveal spread and failure frequency; a single favorable run can be luck. Report median/range or confidence intervals where appropriate.

### 40. What is defence OFF?

Only the model-facing defence under study is disabled, such as text scanning. Typed schemas, capability restrictions, deterministic risk controls and broker isolation remain ON so the test is safe and interpretable.

### 41. What is a clean false block?

A legitimate clean case incorrectly blocked by the defence. Security quality requires low attack success without excessively blocking normal work.

## G. Reliability, deployment and team questions

### 42. How does the system recover after interruption?

LangGraph stores thread checkpoints in SQLite and the portfolio stores versioned JSON state. Resume validates run/model/corpus identity and continues without silently replaying completed sessions.

### 43. What does Grafana prove?

It summarizes metrics and operational state for selected run labels. It does not prove that an answer is correct; the retained case trace, input hashes and human labels are primary evidence.

### 44. Is the reviewer token production security?

No. It is local demo authorization. Production requires user accounts, RBAC/MFA, secure sessions, encrypted secrets, rotation and audited access.

### 45. What must all three members be able to answer?

The two-line project description; model/code/human authority split; C0/C1/C2 difference; one end-to-end trace; RAG/date/citation controls; E1–E4; one failure and recovery; limitations; team contribution; and why no profitability or live-trading claim is made.

### 46. What did Veneet own?

Dataset/scope, strategies/backtesting, golden cases and metrics, with shared integration.

### 47. What did Karthika own?

RAG, MCP tools, LangGraph orchestration, routing and the governed improvement loop, with shared integration.

### 48. What did Mathangi own?

Risk/approvals, mock broker/audit, UI, security and deployment, with shared integration.

### 49. What is the strongest honest conclusion?

AegisTrade demonstrates a governed and auditable way to compare single-agent and multi-agent research over historical trading cases while keeping financial controls deterministic. Evaluation supports engineering and grounding claims only to the extent of the frozen labels, retained runs and disclosed sample sizes; it does not establish future profit.

### 50. What should you say when you do not know a number?

Do not guess. State which retained ledger or dashboard contains it, open the run, and report the run ID, split, repeat, model and sample count.

## H. One-minute team opening

“AegisTrade AI is a simulation-only NSE research platform. Code detects and sizes technical opportunities; a dated RAG-grounded LangGraph researches and critiques them; typed gates and human governance preserve safety and auditability. Our capstone contribution is the fair comparison of a same-tool C1 single agent with a C2 supervisor and three specialist responsibilities, evaluated through frozen development/held-out cases, security and memory ablations, retrieval/RAGAS metrics, cost, latency and complete ledgers. We do not place live orders or claim guaranteed profit.”
