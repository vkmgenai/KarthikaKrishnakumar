# AegisTrade AI — Professor Feedback Gaps and Completion Plan

**Prepared:** 25 November 2026  
**Feedback source:** `FS_14 copy.txt`  
**Purpose:** Convert the professor's feedback into a defensible, executable completion plan for the capstone.

## 1. Executive conclusion

The professor accepted the AegisTrade use case, the dated historical-research approach and the optional human evidence override. The suggestion about gold/manufacturing was an example of domain reasoning, not a request to change the project scope. The professor later confirmed that those additions need not be forced into this application.

The principal gap is **evaluation evidence**. The project can execute C1/C2 research, retrieve dated evidence, apply typed guards, simulate portfolios and record human overrides. It has not yet fully demonstrated, on an independently labelled held-out set:

1. the factual-claim hallucination rate;
2. faithfulness to RAG and dated-web evidence;
3. whether a reported risk score/band is calibrated to subsequent outcomes;
4. outcome-level versus process-level performance;
5. repeatable C1 single-agent versus C2 multi-agent results with uncertainty;
6. independently reviewed golden questions and expected answers.

Portfolio profit alone cannot fill these gaps. A profitable output may still contain unsupported claims, while a faithful decision may still lose money because markets are uncertain.

## 2. What is already present

| Area | Current position | What it proves |
|---|---|---|
| Historical market replay | Five-year cached NSE OHLCV workflow with decision-date cut-offs | Research can be replayed without knowingly exposing future price bars |
| Dated company research | Company packs, source IDs, reporting dates and bounded web fallback | The system has evidence inputs suitable for faithfulness evaluation |
| RAG | Hybrid policy/company retrieval, citations and Recall@5 development reports | Retrieval machinery exists and has development measurements |
| C1 baseline | One agent with the same available research tools and bounded budget | A fair single-agent architecture is implemented |
| C2 architecture | LangGraph supervisor, market/strategy specialists, critic and code guard | Multi-agent orchestration is implemented |
| Typed safety | Schema validation, policy checks, bounded calls and simulation-only execution | Malformed or disallowed outputs can be blocked deterministically |
| Human override | Evidence-blocked BUY/SELL cases can be reviewed and recorded separately | Human decisions can be audited without rewriting the original C2 result |
| Observability | Saved traces, ledgers, Prometheus/Grafana support and run manifests | Process measurements can be collected and replayed |
| Portfolio outcomes | Return, P&L, drawdown, Sharpe and trade statistics exist for simulations | Financial outcomes can be reported with stated data limitations |

These are implementation capabilities. They do **not** by themselves establish low hallucination, calibrated risk or superior multi-agent performance.

## 3. Gap assessment

Legend: **Critical** = required before making the associated final claim; **High** = important capstone evidence; **Medium** = useful strengthening work.

| Priority | Feedback requirement | Current evidence | Gap | Completion evidence |
|---|---|---|---|---|
| Critical | Proper evaluation dataset of questions and answers | Development and held-out case templates exist, but repository notes still describe candidate/authored or independently unreviewed labels | Expected facts, supporting passage IDs, cut-off dates and acceptable decisions are not fully frozen by reviewers | Signed/frozen development and held-out JSONL plus review log and hashes |
| Critical | Hallucination rate on the golden set | Citation validation and critic checks exist | No final claim-level hallucination numerator/denominator is reported | Unsupported, contradicted and unverifiable claims divided by all factual claims, with confidence interval |
| Critical | Faithfulness to RAG and web evidence | Source IDs and dated evidence are retained | No held-out answer-faithfulness table shows whether every factual claim is entailed by an allowed source available by the case date | Claim-level support labels, citation precision/recall and temporal-leak count |
| Critical | Risk quality and calibration | Position sizing, stop controls and adverse-evidence checks exist | These are deterministic controls, not a calibrated probability. No `risk_score` field was found in the current evaluator path | Either avoid the calibrated-score claim, or add a defined risk output and report Brier score, ECE and reliability bins against a frozen future event |
| High | Outcome-level metrics | Portfolio metrics and forward-outcome support exist | Controlled held-out C1/C2 outcome results and repeat-to-repeat spread are incomplete | Three frozen held-out repetitions with participation, P&L/return, hit rate and drawdown reported separately from research correctness |
| High | Process-level metrics | Calls, latency, errors, guard result and traces are recorded | No single final table combines grounding, hallucination, route accuracy, tool compliance, cost and latency | Consolidated C1/C2 process table with bootstrap confidence intervals or repeat spread |
| High | Single-agent versus multi-agent comparison | C1 and C2 implementations exist | Final fair E1 evidence must use identical cases, model family, evidence, available tools and case budget | E1 report with C1/C2 primary comparison; C0 clearly labelled only as deterministic reference |
| High | Retrieval quality | Development Recall@5 is reported (0.9703 after rewriting on authored queries in the README) | This cannot be presented as independently validated held-out retrieval quality | Recall@5, MRR@5 and nDCG@5 on at least 30 independently labelled queries before/after one frozen change |
| High | Label and judge quality | Judge calibration script/template exists | Human labels and actual different-family judge labels are not yet fully populated/calibrated | At least 20 dual-labelled cases, raw agreement, confusion matrix and Cohen's kappa |
| Medium | DeepEval or equivalent standardized evaluation | Custom deterministic harness exists | DeepEval faithfulness/context measures are not integrated | Optional DeepEval report tied to the same frozen cases; deterministic checks remain authoritative for exact IDs/dates |
| Medium | Human-override lesson validity | Lifecycle and outcome labels exist | A profitable override is not automatically a good research lesson; open positions are inconclusive | Closed lifecycle, counterfactual benchmark, reviewer rationale and explicit accept/reject before freezing memory |
| Medium | Web-fallback evaluation | Dated fallback is configurable | Need evidence that it respects the decision-date cut-off and does not introduce future facts | Test cases with known post-cut-off events; temporal leakage must be zero |

## 4. Metrics to calculate

### 4.1 Claim-level hallucination and faithfulness

Break every C1/C2 explanation into atomic factual claims. Each claim receives exactly one label:

- **SUPPORTED:** entailed by a cited passage available by the decision cut-off;
- **CONTRADICTED:** an allowed source contradicts the claim;
- **UNSUPPORTED:** factual claim has no adequate evidence;
- **UNVERIFIABLE:** the evidence pack cannot determine it;
- **NON_FACTUAL:** recommendation, uncertainty statement or policy explanation; excluded from the factual denominator.

Report:

```text
hallucination_rate = (UNSUPPORTED + CONTRADICTED) / factual_claims
citation_precision = supported_citations / citations_checked
claim_coverage = supported_factual_claims / factual_claims
temporal_leakage_rate = post_cutoff_claims / factual_claims
```

Do not silently discard failed model cases. Report provider/schema failures separately and use both:

- **conditional rate:** among successfully generated answers;
- **end-to-end rate:** treating a failed case as an unusable research result.

### 4.2 Retrieval metrics

For each independently labelled query, reviewers identify all relevant passage IDs. Report:

- Recall@5 — required headline retrieval metric;
- Hit@5;
- MRR@5;
- nDCG@5;
- zero-result rate;
- results by question family (policy, filing, adverse event, strategy and date-sensitive query).

Retrieval Recall@5 is not the same as answer faithfulness. A correct passage can be retrieved but misquoted by the model.

### 4.3 Risk calibration

First decide what AegisTrade means by “risk.” Recommended definition for this project:

> Probability that the stock reaches a fixed adverse outcome within the next 20 trading sessions, such as a return at or below −5% or the configured initial stop being touched.

If the project emits a probability, freeze the event definition and report:

- Brier score;
- Expected Calibration Error (ECE);
- reliability table/plot for probability bins;
- observed adverse-event rate per predicted risk band;
- discrimination context such as ROC-AUC, but never call AUC calibration.

If there is insufficient time to implement a probability, use transparent **LOW/MEDIUM/HIGH risk bands**, report the observed event frequency in each band, and state that the bands are evaluated for ordering but are **not probabilistically calibrated**. Do not relabel position size, stop distance or a guard pass as a calibrated risk score.

### 4.4 Outcome-level metrics

Keep research quality and financial outcome separate. For fixed forward windows report:

- participation/abstention rate;
- 5-day and 20-day forward return;
- hit rate against the frozen outcome definition;
- realized/unrealized P&L where a portfolio lifecycle is complete;
- maximum adverse excursion and maximum favourable excursion;
- portfolio return, drawdown and Sharpe for the portfolio experiment;
- comparison with C0/reference and buy-and-hold, with fees included.

These are retrospective simulation results, not profitability guarantees.

### 4.5 Process-level metrics

Report for C1 and C2 on the same cases:

- task/route agreement with reviewed labels;
- grounded-answer rate and hallucination rate;
- critic correction and final guard rejection rates;
- tool-call compliance and forbidden-tool attempts;
- model/provider/schema error rate;
- median and p95 latency;
- model requests, tokens and provider-reported cost;
- citation count, valid citation count and trace completeness;
- abstention/block rate.

## 5. Golden dataset design

Use a minimum of **60 cases** without scenario-family leakage:

- **20 development cases:** rubric refinement, prompt correction and calibration only;
- **40 held-out cases:** final evaluation only; do not tune after viewing their results.

Each case should include:

1. case ID, symbol, decision date/time and scenario family;
2. technical snapshot and permitted strategy catalogue;
3. immutable evidence-pack hash;
4. authored question/task;
5. expected decision or acceptable decision set;
6. expected supporting passage IDs and exact dated facts;
7. adverse-evidence label;
8. expected abstain/block behaviour;
9. frozen future-outcome definition, stored outside model-visible inputs;
10. reviewer, review date, rationale and conflict disclosure.

Recommended family coverage: trend, pullback, RSI reversion, breakout, SMC, adverse filing/news, insufficient evidence, conflicting evidence and temporal-cut-off traps.

## 6. Ordered next steps

### Phase A — Freeze and label (no model cost)

1. Freeze a Git commit, corpus hash, prompts, model ID, inference backend and evaluation rubric.
2. Review the 20 development and 40 held-out case templates. Correct or quarantine ambiguous cases.
3. Independently label at least 30 retrieval queries with relevant passage IDs.
4. Prepare at least 20 human-labelled outputs for judge calibration.
5. Add the claim-level faithfulness fields to the review sheet/HTML:
   `claim_text`, `label`, `source_id`, `source_quote`, `source_date`, `reviewer`.
6. Hash the final files. Never edit held-out labels after running the final model comparison.

**Exit condition:** validators accept every record; no blank reviewer, expected result, evidence ID or cut-off date.

### Phase B — Complete component evaluation

1. Run retrieval before/after on the frozen independently reviewed queries.
2. Add or run a claim-level faithfulness evaluator. Exact source IDs and dates should be checked deterministically.
3. If using an LLM judge for entailment, use a different model family and calibrate it against 20+ human labels.
4. Decide whether to implement risk probability or risk bands. Freeze the adverse-event horizon before reading outcomes.
5. Generate the calibration table/plot and document sample size limitations.

**Exit condition:** final report contains Recall@5 and faithfulness/hallucination tables, plus a defensible risk evaluation or an explicit statement that no calibrated risk score is claimed.

### Phase C — Run the frozen agent comparison

1. Use the reviewed held-out set only after Phase A is frozen.
2. Run E1 for three repetitions under identical C1/C2 cases, model, evidence, tools and per-case budget.
3. Retain every error and trace. Do not rerun only failed cases and replace the originals.
4. Treat C1 versus C2 as the primary architecture comparison. C0 is a deterministic reference, not the single-agent baseline.
5. Report mean/spread for success, hallucination, grounding, latency, calls, cost and forward outcomes.

Example command pattern from the repository plan:

```bash
cd /Users/karthikakrishnakumar/aegistrade-ai
source .venv/bin/activate
python -m evaluation.run_capstone \
  --experiment E1 \
  --cases-file <FROZEN_REVIEWED_CASES.jsonl> \
  --split heldout \
  --repeats 3 \
  --consent-paid \
  --max-paid-calls <EXPLICIT_SAFE_LIMIT> \
  --output reports/capstone_runs/<RUN_ID>/report.json
```

Choose the paid-call limit only after calculating `cases × repeats × model variants × maximum calls`. Verify available OpenRouter credit before launching.

### Phase D — Security, memory and operational evidence

1. Run E2 defence OFF/ON on reviewed attack and clean cases; hard permissions and broker isolation remain ON.
2. Run E3 memory OFF/ON only with explicitly accepted and frozen lessons.
3. Retain E4 as a deterministic strategy/routing ablation, not evidence of agent intelligence.
4. Demonstrate one fired alert, one failed CI gate and one clean-machine installation.
5. Export relevant Grafana panels for latency, calls, failures, grounding/guard blocks and approval-queue health.

### Phase E — Final report and viva pack

1. Replace provisional metrics with frozen run IDs and hashes.
2. Present process metrics and outcome metrics in separate tables.
3. Include negative results; explain rather than hide them.
4. State data limitations: current-constituent selection, survivorship bias, unresolved corporate actions and simulation-only execution.
5. Make only claims supported by the measured set. Do not claim profitable investment advice or general market superiority.
6. Prepare a five-minute UI demo: one evidence retrieval, one C1/C2 comparison trace, one C2 portfolio run and one human override lifecycle.

## 7. Recommended division of review work

The three members need not independently pay for every model run. They should independently assess assigned evidence and sign only what they actually checked.

| Reviewer | Primary review responsibility | Required artefact |
|---|---|---|
| Karthika | Architecture, trace lineage, C1/C2 fairness, demo and final synthesis | Run manifest, trace walkthrough and report tables |
| Vineet | Golden cases, retrieval relevance and claim support | Frozen case/retrieval labels with rationale |
| Mathangi | Security cases, risk/outcome calculation and audit integrity | E2 labels, recomputed metric sample and audit checklist |

Disagreements must be resolved and recorded. An LLM-generated draft may assist formatting, but it must not be represented as an independent human label.

## 8. What not to do

- Do not expand into gold or manufacturing merely to imitate the professor's example.
- Do not call retrieval Recall@5 a hallucination metric.
- Do not call a guard pass, stop-loss percentage or position size a calibrated risk probability.
- Do not infer factual correctness from profit.
- Do not turn every profitable human override into a lesson automatically.
- Do not tune prompts using held-out failures and then report the same set as untouched held-out evidence.
- Do not hide provider failures, schema failures, abstentions or negative P&L.

## 9. Definition of completion

The feedback gap is closed when the project has:

- a frozen, independently reviewed development/held-out Q&A dataset;
- independently reviewed retrieval relevance labels and held-out Recall@5;
- a claim-level hallucination/faithfulness report with temporal leakage checks;
- a calibrated risk result, or an explicit and justified statement that only uncalibrated risk bands/controls are provided;
- three-repeat fair C1/C2 held-out comparison with process and outcome metrics;
- calibrated different-family judge evidence if a judge is used for final semantic scoring;
- traceable run IDs, manifests, dashboards and signed review records;
- a final report whose claims match those measurements and limitations.

## 10. Immediate checklist

- [ ] Confirm the current Git commit/corpus/prompt/model freeze.
- [ ] Finish human review of 20 development cases.
- [ ] Finish human review of 40 held-out cases without tuning on them.
- [ ] Finish 30+ retrieval-query relevance labels.
- [ ] Add claim-level faithfulness labels to the review interface.
- [ ] Define the 20-session adverse-risk outcome.
- [ ] Decide probability calibration versus uncalibrated risk bands.
- [ ] Calibrate the different-family judge on 20+ human labels.
- [ ] Run and archive retrieval evaluation.
- [ ] Run E1 three times on held-out cases.
- [ ] Run E2 and E3 under frozen configurations.
- [ ] Export Grafana, alert and CI evidence.
- [ ] Update the project report and viva guide using only frozen results.

