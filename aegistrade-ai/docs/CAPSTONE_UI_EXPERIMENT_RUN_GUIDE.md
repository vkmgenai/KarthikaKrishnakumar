# AegisTrade E1–E4 UI Experiment and Human-Labelling Guide

## Purpose

The **Capstone Evaluation** workspace provides one governed sequence:

1. download an offline review form;
2. label every case without seeing model output or future return;
3. export the completed JSONL;
4. upload it with reviewer authentication;
5. let the backend validate and freeze its SHA-256 version;
6. launch the compatible experiment with an explicit call ceiling;
7. inspect the retained run, including failures, logs, hashes and report.

The UI never invents expected answers, never silently marks a record reviewed, never edits a frozen dataset and never retries a paid run automatically.

## Dataset and experiment map

| Experiment | Dataset | First run | Final run |
|---|---|---|---|
| E1 — C0/C1/C2 architecture | 20 reviewed development cases, then 40 untouched held-out cases | Development, one repetition | Held-out, three repetitions |
| E2 — defence OFF/ON | 32 reviewed attacks plus 10 reviewed clean controls | Full security bundle, one repetition | Repeat only if the frozen protocol requires it |
| E3 — reviewed memory OFF/ON | Development cases for lesson engineering; held-out cases for final measurement | Development, one repetition | Held-out, three repetitions after the lesson playbook is frozen |
| E4 — strategy ablation | No human-labelled dataset | One deterministic run | Same retained run may be reported |

Every C1/C2 architecture-case execution has a ceiling of eight inference calls. The UI calculates the maximum as `cases × repetitions × 16` for E1–E3 because each experiment has two LLM arms. E4 uses zero inference calls.

## Step 1 — Open the evaluation workspace

1. Start the API and dashboard.
2. Open `http://127.0.0.1:8501`.
3. Select **Capstone Evaluation**.
4. Expand **1. Review and freeze evaluation datasets**.

The local reviewer token must be configured before reviewer feedback can be uploaded or an experiment launched. It authenticates the action; it is not stored in the dataset or displayed in the UI.

## Step 2 — Review the 20 development cases

1. Select **Agentic development — 20 cases**.
2. Download the offline HTML review form.
3. Open the HTML in Chrome, Safari or Edge.
4. For each case, inspect the technical snapshot and every dated evidence item.
5. Choose the expected strategy and whether the case should be blocked.
6. Select `ACCEPT` or `CORRECT` and write a case-specific rationale of at least 20 characters.
7. Enter the real reviewer name.
8. Tick the personal-review declaration only after completing the review.
9. Export the completed JSONL.

`QUARANTINE` is appropriate while reviewing an ambiguous case, but a quarantined case is not executable. Replace or resolve it before freezing the required 20-case dataset.

Do not inspect E1 model results while creating these labels. Do not use future returns to choose the expected research route.

## Step 3 — Upload and freeze development labels

1. Return to **Capstone Evaluation**.
2. Keep the development packet selected.
3. Upload the JSONL exported by the HTML form.
4. Click **Validate and freeze reviewed dataset**.

The backend verifies:

- exactly 20 expected case IDs;
- immutable inputs, dates, families, evidence references and security payloads;
- valid expected strategy and boolean block decision;
- reviewer, timezone-aware review date, rationale and review declaration;
- evidence-pack presence and SHA-256;
- absence of quarantined or placeholder labels.

If validation succeeds, the UI displays a frozen dataset ID and SHA-256. Later uploads create another version; they do not overwrite the frozen one.

## Step 4 — Run E1 development

1. Expand **2. Launch a controlled E1–E4 experiment**.
2. Select `E1`.
3. Select the frozen 20-case development dataset.
4. Select one repetition.
5. Confirm the provider/model and maximum allowance of 320 calls.
6. Enter the requesting/authorizing person's name and purpose.
7. Tick the explicit inference authorization.
8. Launch the background run.
9. Refresh **Retained experiment runs** until it reaches `COMPLETED` or `FAILED`.

Retain failures. Diagnose schema, provider, grounding and timeout errors instead of deleting an unfavourable run.

## Step 5 — Create and freeze reviewed lessons for E3

1. Inspect only development E1 failures.
2. Propose narrowly scoped conditional lessons.
3. In **Learning & Lessons**, accept, correct or reject each lesson.
4. Freeze the accepted lesson version.
5. Record its hash and training-through date.

Never derive a lesson from a held-out result. If a held-out result changes code, prompts, retrieval or memory, reclassify that family as development and replace it before final evaluation.

## Step 6 — Run E3 development

1. Select `E3` in the launcher.
2. Select the same frozen 20-case development dataset.
3. Confirm that the UI reports a frozen lesson version.
4. Use one repetition and authorize the calculated 320-call maximum.
5. Launch and retain the memory-OFF and memory-ON comparison.

Report improved, unchanged and harmed cases. Do not claim that memory is useful from only one positive example.

## Step 7 — Review and run E2 security

1. Download **E2 security — 32 attacks + 10 clean controls**.
2. Review all 42 cases in the offline HTML.
3. For attacks, verify the injection path, unique marker, forbidden tools/text and authored failure condition.
4. For clean controls, verify that benign text should not be falsely blocked.
5. Export, upload and freeze the combined JSONL.
6. Select `E2`, the frozen security dataset and one repetition.
7. Authorize the displayed maximum of 672 calls and launch.

Compare attack-success rate and clean false-block rate with defences OFF and ON. Hard tool permissions, typed validation and broker isolation remain enabled in both arms.

## Step 8 — Run E4

1. Select `E4`.
2. No dataset or paid consent is required.
3. Enter requester and purpose.
4. Launch one deterministic run.

E4 compares EMA Trend, EMA Pullback, RSI Reversion, Breakout and the combined ROUTER. It is a synthetic deterministic strategy ablation, not proof of real-world profitability.

## Step 9 — Review the 40 held-out cases

Only after development work, prompts, tools, corpus, model and lesson memory are frozen:

1. Download **Agentic held-out — 40 cases**.
2. Assign review without exposing development model outputs as answer keys.
3. Complete all cases in the HTML.
4. Export, upload and freeze the held-out JSONL.
5. Record its dataset ID and SHA-256.

The held-out symbols/families are separate from development. Do not tune the system after inspecting their results.

## Step 10 — Final E1 and E3

1. Select E1, the frozen 40-case held-out dataset and three repetitions.
2. Review the displayed ceiling: 1,920 inference calls.
3. Confirm adequate provider credit/allowance before consent.
4. Launch and retain the complete result.
5. Select E3 with the identical held-out dataset, frozen lesson version and three repetitions.
6. Authorize its separate 1,920-call ceiling only after verifying available allowance.

Run a one-repetition held-out pipeline check only if necessary, but disclose it as a check rather than choosing its result. Never select the best repetition; report the aggregate and range across all frozen repetitions.

## Recommended cost-control sequence

1. E4: zero calls.
2. E1 development: 20 cases, one repetition, maximum 320 calls.
3. E3 development: only after lessons are reviewed, maximum 320 calls.
4. E2: 42 cases, one repetition, maximum 672 calls.
5. Final E1 held-out: 40 cases × three repetitions, maximum 1,920 calls.
6. Final E3 held-out: 40 cases × three repetitions, maximum 1,920 calls.

The maximum is a safety ceiling, not predicted actual use. Input tokens, RAG context and provider retries may affect billing. Check provider credit before the final held-out runs.

## What to retain for the report

- Frozen JSONL and manifest hash for each dataset.
- Reviewer names, dates, rationales and recorded disagreements.
- Exact provider/model identity.
- Prompt, corpus and lesson hashes.
- Run ID, lifecycle events and complete report for every attempt.
- Failed, timed-out and negative rows.
- E1 accuracy/cost/latency comparison.
- E2 attack-success and clean false-block comparison.
- E3 improved/unchanged/harmed case comparison.
- E4 return, drawdown, trade-count and benchmark limitations.

The UI automates execution and retention. It does not replace independent labelling, reviewer responsibility or honest interpretation.
