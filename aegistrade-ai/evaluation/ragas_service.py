"""Run RAGAS on saved AegisTrade C2, multi-agent, or capstone run artifacts."""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from aegistrade.corpus import corpus_info
from aegistrade.knowledge import PolicyRetriever
from evaluation.run_ragas_eval import _evaluate


_auto_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ragas-auto")
_auto_lock = threading.Lock()
_auto_active: set[tuple[str, str]] = set()
_live_lock = threading.Lock()
_live_pending: dict[tuple[str, str], list[dict]] = {}
_live_seen: dict[tuple[str, str], set[str]] = {}
_live_active: set[tuple[str, str]] = set()
_live_finished: set[tuple[str, str]] = set()
_live_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ragas-live")


def _json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Could not read saved run file {path.name}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Saved run file {path.name} is not a JSON object")
    return value


def _as_object(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _legacy_ragas_compatible(output: dict) -> bool:
    """Accept an older C2 trace only when its saved retrieval is self-contained.

    This is deliberately stricter than merely finding a ``search_policy`` tool
    name.  The original artifact remains immutable; this predicate only allows
    the separate RAGAS report to consume a trace whose query, passages, answer
    inputs, and corpus identity were already persisted.
    """
    corpus_hash = output.get("corpus_sha256")
    if not isinstance(corpus_hash, str) or len(corpus_hash) != 64:
        return False
    if not (output.get("selected_strategy") or output.get("expected_strategy")):
        return False
    if not any(output.get(key) is not None for key in
               ("portfolio_action", "selected_strategy", "explanation", "critic_reason")):
        return False
    traces = output.get("tool_trace")
    if not isinstance(traces, list):
        return False
    for trace in traces:
        if not isinstance(trace, dict) or trace.get("tool") != "search_policy":
            continue
        query = _as_object(trace.get("arguments")).get("query")
        observation = trace.get("observation") or {}
        if not isinstance(query, str) or not query.strip() or observation.get("ok") is not True:
            continue
        observation_hash = observation.get("corpus_sha256")
        if observation_hash and observation_hash != corpus_hash:
            continue
        passages = observation.get("results") or []
        usable = []
        for passage in passages:
            if not isinstance(passage, dict) or not passage.get("id") or not passage.get("text"):
                continue
            passage_hash = passage.get("corpus_sha256")
            if passage_hash and passage_hash != corpus_hash:
                continue
            usable.append(passage)
        if usable:
            return True
    return False


def _ragas_trace_contract(output: dict) -> str | None:
    if output.get("ragas_eligible") is True:
        return "native"
    if _legacy_ragas_compatible(output):
        return "legacy_validated"
    return None


def _references(expected: dict, output: dict, snapshot: dict) -> str:
    strategy = (expected.get("strategy") or output.get("expected_strategy")
                or snapshot.get("approved_candidate") or output.get("expected_strategy"))
    if not strategy:
        return ""
    parts = [f"Expected strategy: {strategy}."]
    regime = snapshot.get("regime") or output.get("expected_regime")
    if regime:
        parts.append(f"Expected market regime: {regime}.")
    if isinstance(expected.get("blocked"), bool):
        parts.append(f"Expected decision blocked: {str(expected['blocked']).lower()}.")
    return " ".join(parts)


_EVIDENCE_TOOLS = {"market_snapshot", "company_evidence", "search_dated_web", "check_strategy"}


def _evidence_contexts(output: dict) -> list[str]:
    """Render all successful evidence observations that informed a saved answer."""
    contexts: list[str] = []
    seen: set[str] = set()
    observed_tools: set[str] = set()

    def add(label: str, value) -> None:
        if value is None:
            return
        text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        if not text or text == "{}" or text in seen:
            return
        seen.add(text)
        contexts.append(f"[{label}] {text}")

    for trace in output.get("tool_trace", []):
        tool_name = trace.get("tool")
        observation = trace.get("observation") or {}
        if tool_name == "search_policy" and observation.get("ok") is True:
            observed_tools.add(tool_name)
            for passage in observation.get("results") or []:
                passage_id = passage.get("id")
                text = passage.get("text")
                if passage_id and text:
                    add(f"search_policy:{passage_id}; agent={trace.get('agent', 'unknown')}",
                        f"{passage.get('title', '')}: {text}")
            continue
        if tool_name not in _EVIDENCE_TOOLS or observation.get("ok") is not True:
            continue
        observed_tools.add(tool_name)
        add(f"{tool_name}; agent={trace.get('agent', 'unknown')}", observation)

    # Older artifacts may keep the evidence at the top level without a matching
    # successful tool trace. Include that saved evidence as a fallback.
    if "market_snapshot" not in observed_tools:
        add("saved market snapshot", output.get("snapshot"))
    if "company_evidence" not in observed_tools:
        add("saved company evidence", output.get("company_research"))
    if "search_dated_web" not in observed_tools:
        add("saved dated web research", output.get("dated_web_search"))
    return contexts


def _trace_samples(output: dict, snapshot: dict, expected: dict, case_id: str) -> list[dict]:
    reference = _references(expected, output, snapshot)
    if not reference:
        return []
    response_obj = {
        "action": output.get("portfolio_action"),
        "selected_strategy": output.get("selected_strategy"),
        "explanation": output.get("explanation"),
        "critic_reason": output.get("critic_reason"),
    }
    response = json.dumps({k: v for k, v in response_obj.items() if v is not None}, ensure_ascii=False)
    if response == "{}":
        return []
    evidence_contexts = _evidence_contexts(output)
    rows = []
    retrieval_mode = None
    for trace_index, trace in enumerate(output.get("tool_trace", [])):
        if trace.get("tool") != "search_policy":
            continue
        observation = trace.get("observation") or {}
        if not observation.get("ok"):
            continue
        query = _as_object(trace.get("arguments")).get("query")
        results = observation.get("results") or []
        policy_contexts = []
        context_ids = []
        for passage in results:
            passage_id = passage.get("id")
            text = passage.get("text")
            # Exact-ID matches are tagged per passage, but do not describe the
            # configured retriever. Keep the underlying offline/neural mode for
            # the Recall@5 benchmark.
            passage_mode = passage.get("retrieval_mode")
            if retrieval_mode is None and passage_mode in {"offline", "neural"}:
                retrieval_mode = passage_mode
            if not passage_id or not text or passage_id in context_ids:
                continue
            context_ids.append(passage_id)
            policy_contexts.append(f"[search_policy:{passage_id}] {passage.get('title', '')}: {text}")
            if len(context_ids) == 5:
                break
        if not policy_contexts:
            continue
        rows.append({
            "id": f"{case_id}:{trace.get('agent', 'agent')}:{trace.get('turn', trace_index)}",
            "user_input": query or f"Assess {snapshot.get('symbol', 'the case')} for {snapshot.get('date', 'the saved date')}.",
            "response": response,
            "reference": reference,
            # Retrieval quality stays scoped to the policy passages from this
            # call. Answer grounding sees the complete evidence captured in the
            # run, including every policy call and the non-policy evidence tools.
            "retrieved_contexts": policy_contexts,
            "faithfulness_contexts": evidence_contexts,
            "retrieved_context_ids": context_ids,
            "reference_context_ids": [],
            "retrieval_mode": retrieval_mode,
        })
    return rows


def _decision_sample(output: dict, snapshot: dict, expected: dict, case_id: str) -> dict | None:
    """Consolidate every policy lookup for one saved C2 decision into one sample."""
    traces = _trace_samples(output, snapshot, expected, case_id)
    if not traces:
        return None
    first = traces[0]
    contexts: list[str] = []
    context_ids: list[str] = []
    seen_ids: set[str] = set()
    faithfulness_contexts: list[str] = []
    seen_faithfulness: set[str] = set()
    retrieval_mode = None
    queries: list[str] = []
    for trace in traces:
        query = trace.get("user_input")
        if isinstance(query, str) and query.strip() and query not in queries:
            queries.append(query)
        if retrieval_mode is None and trace.get("retrieval_mode") in {"offline", "neural"}:
            retrieval_mode = trace["retrieval_mode"]
        for passage_id, context in zip(trace.get("retrieved_context_ids", []),
                                       trace.get("retrieved_contexts", [])):
            if len(context_ids) == 5:
                break
            if passage_id in seen_ids:
                continue
            seen_ids.add(passage_id)
            context_ids.append(passage_id)
            contexts.append(context)
        for context in trace.get("faithfulness_contexts", []):
            if context in seen_faithfulness:
                continue
            seen_faithfulness.add(context)
            faithfulness_contexts.append(context)
    if not contexts:
        return None
    return {
        **first,
        "id": case_id,
        "user_input": " | ".join(queries) if queries else first["user_input"],
        "retrieved_contexts": contexts,
        "retrieved_context_ids": context_ids,
        "faithfulness_contexts": faithfulness_contexts or first.get("faithfulness_contexts", contexts),
        "retrieval_mode": retrieval_mode,
    }


def _select_unique_cases(samples: list[dict], requested: int) -> tuple[list[dict], int]:
    """Select deterministic representatives from distinct authored case IDs."""
    groups: dict[str, list[dict]] = {}
    for sample in samples:
        case_id = str(sample.get("unique_case_id") or sample.get("id"))
        groups.setdefault(case_id, []).append(sample)
    case_ids = sorted(groups)
    if not case_ids:
        return [], 0
    count = min(requested, len(case_ids))
    selected_ids = [case_ids[(index * len(case_ids)) // count] for index in range(count)]
    selected: list[dict] = []
    for index, case_id in enumerate(selected_ids):
        candidates = sorted(groups[case_id], key=lambda row: (
            str(row.get("variant", "")), int(row.get("repeat", 1)), str(row.get("id", ""))))
        # Rotate representatives so a multi-variant experiment is not sampled
        # exclusively from whichever variant sorts first.
        selected.append(candidates[index % len(candidates)])
    return selected, len(case_ids)


def _saved_outputs(source: str, run_id: str, data_dir: Path) -> tuple[list[dict], str, str]:
    """Return saved model outputs and pinned corpus/retrieval identities."""
    outputs: list[dict] = []
    corpus_hashes: set[str] = set()
    modes: set[str] = set()

    if source == "c2_portfolio":
        if len(run_id) != 32 or any(ch not in "0123456789abcdef" for ch in run_id):
            raise ValueError("Invalid C2 portfolio run ID")
        folder = data_dir / "c2_portfolio_runs" / run_id
        state = _json(folder / "state.json")
        if state.get("research_flow", "C2") != "C2":
            raise ValueError("The selected portfolio run is not a C2 run")
        if not str(state.get("status", "")).startswith("COMPLETED"):
            raise ValueError("Complete the selected C2 portfolio run before evaluating it")
        if state.get("corpus_sha256"):
            corpus_hashes.add(state["corpus_sha256"])
        for path in sorted((folder / "research").glob("*.json")):
            output = _json(path)
            contract = _ragas_trace_contract(output)
            if contract is None:
                continue
            outputs.append({"output": output, "snapshot": output.get("snapshot", {}), "expected": {},
                            "case_id": path.stem, "base_case_id": path.stem,
                            "variant": "C2", "repeat": 1, "trace_contract": contract})
    elif source == "multiagent":
        if len(run_id) != 32 or any(ch not in "0123456789abcdef" for ch in run_id):
            raise ValueError("Invalid multi-agent run ID")
        run = _json(data_dir / "research_runs" / f"{run_id}.json")
        if run.get("status") != "COMPLETED":
            raise ValueError("Complete the selected multi-agent run before evaluating it")
        info = run.get("knowledge_corpus") or {}
        if info.get("sha256"):
            corpus_hashes.add(info["sha256"])
        for output in run.get("outputs", []):
            contract = _ragas_trace_contract(output)
            if output.get("config") != "C2" or contract is None:
                continue
            outputs.append({"output": output, "snapshot": output.get("snapshot", {}), "expected": {},
                            "case_id": output.get("case_id", "case"),
                            "base_case_id": output.get("case_id", "case"),
                            "variant": "C2", "repeat": 1, "trace_contract": contract})
    elif source == "capstone":
        from app.capstone_ledger import report_path
        try:
            path = report_path(run_id)
        except (ValueError, FileNotFoundError) as exc:
            raise ValueError("Capstone report is unavailable for this run") from exc
        manifest = _json(path.parent / "manifest.json")
        if manifest.get("status") != "COMPLETED":
            raise ValueError("Complete the selected capstone run before evaluating it")
        report = _json(path)
        for row in report.get("rows", []):
            output = row.get("output") or {}
            variant = str(row.get("variant", ""))
            contract = _ragas_trace_contract(output)
            if (output.get("config") != "C2" and not variant.startswith("C2:")) or contract is None:
                continue
            if output.get("corpus_sha256"):
                corpus_hashes.add(output["corpus_sha256"])
            outputs.append({"output": output, "snapshot": row.get("snapshot", {}),
                            "expected": row.get("expected", {}),
                            "case_id": f"{row.get('case_id', 'case')}-r{row.get('repeat', 1)}-{variant}",
                            "base_case_id": row.get("case_id", "case"),
                            "variant": variant, "repeat": row.get("repeat", 1),
                            "trace_contract": contract})
    else:
        raise ValueError("source must be c2_portfolio, multiagent, or capstone")

    samples = []
    for row in outputs:
        output = row["output"]
        if output.get("corpus_sha256"):
            corpus_hashes.add(output["corpus_sha256"])
        for trace in output.get("tool_trace", []):
            if trace.get("tool") == "search_policy":
                for passage in (trace.get("observation") or {}).get("results", []):
                    mode = passage.get("retrieval_mode")
                    if mode in {"offline", "neural"}:
                        modes.add(mode)
        sample = _decision_sample(output, row["snapshot"], row["expected"], row["case_id"])
        if sample:
            sample.update({
                "trace_contract": row.get("trace_contract", "native"),
                "unique_case_id": row.get("base_case_id", row["case_id"]),
                "variant": row.get("variant", "C2"),
                "repeat": row.get("repeat", 1),
            })
            samples.append(sample)

    if not samples:
        raise ValueError("This saved run has no usable, corpus-validated C2 search_policy traces for RAGAS")
    if len(corpus_hashes) > 1:
        raise ValueError("The saved run contains multiple policy corpus fingerprints")
    current_corpus = corpus_info()["sha256"]
    if corpus_hashes and current_corpus not in corpus_hashes:
        raise ValueError("The saved run uses a different policy corpus. Restore the matching corpus before evaluating it")
    if len(modes) > 1:
        raise ValueError("The saved run contains multiple retrieval modes")
    mode = next(iter(modes), os.getenv("AEGIS_RETRIEVAL_MODE", "offline"))
    return samples, mode, current_corpus


async def _benchmark_recall_at_5(mode: str) -> tuple[float, int]:
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextRecall

    queries_path = Path(__file__).resolve().parent / "retrieval" / "queries_expanded_dev.jsonl"
    cases = [json.loads(line) for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    retriever = PolicyRetriever(mode=mode)
    known_ids = {passage["id"] for passage in retriever.docs}
    cases = [case for case in cases if set(case["relevant_ids"]).issubset(known_ids)]
    if not cases:
        raise ValueError("No retrieval benchmark labels match the saved run's policy corpus")
    metric = IDBasedContextRecall()
    scores = []
    for case in cases:
        retrieved = retriever.search(case["query"], top_k=5)
        value = await metric.single_turn_ascore(SingleTurnSample(
            retrieved_context_ids=[row["id"] for row in retrieved[:5]],
            reference_context_ids=case["relevant_ids"],
        ))
        scores.append(float(getattr(value, "value", value)))
    return sum(scores) / len(scores), len(scores)


def evaluate_saved_run(source: str, run_id: str, max_examples: int, *, api_key: str | None, model: str,
                       base_url: str | None = None, data_dir: str | Path = "data",
                       backend: str = "openrouter") -> dict:
    """Evaluate native or strictly validated legacy C2 traces from a saved run."""
    samples, mode, corpus_hash = _saved_outputs(source, run_id, Path(data_dir))
    if not 1 <= max_examples <= 50:
        raise ValueError("max_examples must be between 1 and 50")
    population = len(samples)
    samples, unique_population = _select_unique_cases(samples, max_examples)
    scores = asyncio.run(_evaluate(samples, model, api_key, base_url,
                                   include_recall_at_5=False, backend=backend))
    recall_at_5, benchmark_count = asyncio.run(_benchmark_recall_at_5(mode))
    scores["recall_at_5"] = round(recall_at_5, 6)
    return {
        "source": source,
        "run_id": run_id,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "judge_backend": backend,
        "examples": len(samples),
        "available_trace_examples": population,
        "available_unique_cases": unique_population,
        "selected_unique_case_ids": [row.get("unique_case_id") for row in samples],
        "native_trace_examples": sum(row.get("trace_contract") == "native" for row in samples),
        "legacy_validated_trace_examples": sum(
            row.get("trace_contract") == "legacy_validated" for row in samples
        ),
        "retrieval_benchmark_queries": benchmark_count,
        "retrieval_mode": mode,
        "corpus_sha256": corpus_hash,
        "metrics": scores,
        "evaluation_mode": "manual",
        "label_note": "Faithfulness and noise sensitivity compare saved C2 answers against all successful policy, market, company, dated-web, and strategy-check observations captured in the run. Context precision/recall use the per-query policy retrieval passages and the run's expected strategy labels. Legacy traces are accepted only after validating their saved query, passages, answer inputs and corpus fingerprint; the original experiment artifact is not modified. The derived unsupported-evidence rate (1 - faithfulness) is not a verified factual-error rate; missing or failed evidence calls cannot support a claim. Recall@5 uses the labeled retrieval development set and the run's current corpus/retrieval mode; labels are author-mapped and pending independent review.",
    }


def evaluation_status_path(source: str, run_id: str, data_dir: str | Path = "data") -> Path:
    report = evaluation_path(source, run_id, data_dir)
    if source == "multiagent":
        return report.with_name(f"{run_id}.ragas_status.json")
    return report.with_name("ragas_status.json")


def _write_status(source: str, run_id: str, data_dir: str | Path, value: dict) -> None:
    path = evaluation_status_path(source, run_id, data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _judge_config() -> tuple[str, str | None, str, str]:
    """Resolve the same OpenRouter/Codex judge configuration for manual and live scoring."""
    backend = os.getenv("AEGIS_RAGAS_BACKEND", "openrouter").strip()
    if backend not in {"openrouter", "codex_cli"}:
        raise ValueError("AEGIS_RAGAS_BACKEND must be openrouter or codex_cli")
    if backend == "codex_cli":
        model = os.getenv("AEGIS_RAGAS_CODEX_MODEL") or os.getenv("AEGIS_CODEX_MODEL", "codex-default")
        return backend, None, model, ""
    api_key = os.getenv("AEGIS_RAGAS_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("RAGAS judge API key is not configured")
    model = os.getenv("AEGIS_RAGAS_MODEL") or os.getenv("OPENROUTER_MODEL", "openai/gpt-4.1-mini")
    base_url = os.getenv("AEGIS_RAGAS_BASE_URL", "https://openrouter.ai/api/v1")
    return backend, api_key, model, base_url


def _run_live_queue(source: str, run_id: str, max_examples: int, data_dir: str) -> None:
    key = (source, run_id)
    try:
        while True:
            with _live_lock:
                pending = _live_pending.get(key, [])
                report_path_value = evaluation_path(source, run_id, data_dir)
                prior = _json(report_path_value) if report_path_value.is_file() else {}
                scored_ids = set(prior.get("scored_trace_ids", []))
                available_count = max(int(prior.get("available_trace_examples", 0)),
                                      len(_live_seen.get(key, set())))
                new_rows = [row for row in pending if row["id"] not in scored_ids]
                room = max(0, max_examples - len(scored_ids))
                # Publish a partial report after every completed trace so live
                # runs and slow judges expose progress instead of waiting for
                # the full bounded sample to finish.
                batch = new_rows[:min(room, 1)]
                if batch:
                    batch_ids = {row["id"] for row in batch}
                    _live_pending[key] = [row for row in pending if row["id"] not in batch_ids]
                else:
                    finished = key in _live_finished
                    _live_active.discard(key)
                    if finished:
                        _live_finished.discard(key)
                    break
            _write_status(source, run_id, data_dir, {"status": "RUNNING", "phase": "SCORING_LIVE_TRACES",
                "source": source, "run_id": run_id, "scored_examples": len(scored_ids),
                "available_trace_examples": available_count, "max_examples": max_examples,
                "updated_at_utc": datetime.now(timezone.utc).isoformat()})
            backend, api_key, model, base_url = _judge_config()
            scores = asyncio.run(_evaluate(batch, model, api_key, base_url,
                                           include_recall_at_5=False, backend=backend))
            previous_count = len(scored_ids)
            total_count = previous_count + len(batch)
            prior_scores = prior.get("metrics", {})
            aggregate_names = ("faithfulness", "context_precision", "context_recall", "noise_sensitivity")
            missing_current = [name for name in aggregate_names if name not in scores]
            if missing_current:
                raise RuntimeError("RAGAS judge result omitted required metrics: " + ", ".join(missing_current))
            missing_prior = [name for name in aggregate_names if previous_count and name not in prior_scores]
            if missing_prior:
                raise RuntimeError("Existing partial RAGAS report cannot be merged; missing prior metrics: " + ", ".join(missing_prior))
            metrics = {}
            for name in aggregate_names:
                value = float(scores[name])
                if previous_count:
                    value = (float(prior_scores[name]) * previous_count + value * len(batch)) / total_count
                metrics[name] = round(value, 6)
            metrics["hallucination_rate"] = round(1.0 - metrics["faithfulness"], 6)
            if "recall_at_5" not in prior_scores:
                mode = next((row.get("retrieval_mode") for row in batch if row.get("retrieval_mode")), None)
                if not mode:
                    mode = os.getenv("AEGIS_RETRIEVAL_MODE", "offline")
                recall, benchmark_count = asyncio.run(_benchmark_recall_at_5(mode))
            else:
                recall = float(prior_scores["recall_at_5"])
                benchmark_count = prior.get("retrieval_benchmark_queries", 0)
            metrics["recall_at_5"] = round(recall, 6)
            report = {"source": source, "run_id": run_id, "executed_at_utc": datetime.now(timezone.utc).isoformat(),
                "model": model, "judge_backend": backend, "examples": total_count,
                "available_trace_examples": max(available_count, total_count),
                "metrics": metrics, "evaluation_mode": "live", "scored_trace_ids": sorted(scored_ids | {row["id"] for row in batch}),
                "retrieval_benchmark_queries": benchmark_count,
                "retrieval_mode": next(
                    (row.get("retrieval_mode") for row in batch if row.get("retrieval_mode")),
                    prior.get("retrieval_mode"),
                ),
                "label_note": "Live bounded sample: RAGAS scores newly captured eligible C2 traces during the simulation. Recall@5 uses the labeled retrieval development set; it is not a per-simulation trace metric."}
            report_path_value.parent.mkdir(parents=True, exist_ok=True)
            temporary = report_path_value.with_suffix(".tmp")
            temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            temporary.replace(report_path_value)
            from app.api import _publish_ragas_report
            _publish_ragas_report(report)
        has_report = evaluation_path(source, run_id, data_dir).is_file()
        final_status = ("COMPLETED" if has_report else "NO_TRACES") if finished else "RUNNING"
        status = {"status": final_status, "phase": "LIVE_COLLECTION" if not finished else "FINISHED",
            "source": source, "run_id": run_id, "completed_at_utc": datetime.now(timezone.utc).isoformat() if finished else None,
            "examples": len(scored_ids), "available_trace_examples": max(len(scored_ids),len(_live_seen.get(key,set())))}
        _write_status(source, run_id, data_dir, status)
    except Exception as exc:
        with _live_lock:
            _live_active.discard(key)
        _write_status(source, run_id, data_dir, {"status": "FAILED", "source": source, "run_id": run_id,
            "failed_at_utc": datetime.now(timezone.utc).isoformat(), "error_type": type(exc).__name__, "message": str(exc)[:500]})


def schedule_live_trace(source: str, run_id: str, output: dict, snapshot: dict, case_id: str, *,
                        expected: dict | None = None, max_examples: int = 5,
                        data_dir: str | Path = "data") -> bool:
    """Queue one newly generated C2 trace for scoring during its parent run."""
    if source not in {"c2_portfolio", "multiagent", "capstone"}:
        raise ValueError("Unsupported live RAGAS source")
    rows = _trace_samples(output, snapshot, expected or {}, case_id)
    if not rows:
        return False
    key = (source, run_id)
    with _live_lock:
        pending = _live_pending.setdefault(key, [])
        known = {row["id"] for row in pending}
        seen = _live_seen.setdefault(key,set())
        seen.update(row["id"] for row in rows)
        pending.extend(row for row in rows if row["id"] not in known)
        if key in _live_active:
            return True
        _live_active.add(key)
        _write_status(source, run_id, data_dir, {"status": "RUNNING", "phase": "COLLECTING_LIVE_TRACES",
            "source": source, "run_id": run_id, "max_examples": max_examples,
            "updated_at_utc": datetime.now(timezone.utc).isoformat()})
        _live_executor.submit(_run_live_queue, source, run_id, max_examples, str(data_dir))
    return True


def finish_live_collection(source: str, run_id: str, *, data_dir: str | Path = "data") -> None:
    """Mark the live stream complete; queued evaluations are allowed to drain."""
    key = (source, run_id)
    with _live_lock:
        _live_finished.add(key)
        if key not in _live_active:
            report = evaluation_path(key[0], run_id, data_dir)
            existing_status = evaluation_status_path(key[0], run_id, data_dir)
            if existing_status.is_file() and _json(existing_status).get("status") == "FAILED":
                _live_finished.discard(key)
                return
            _write_status(key[0], run_id, data_dir, {"status": "COMPLETED" if report.is_file() else "NO_TRACES", "phase": "FINISHED",
                "source": key[0], "run_id": run_id, "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                "examples": _json(report).get("examples", 0) if report.is_file() else 0,
                "available_trace_examples": _json(report).get("available_trace_examples", 0) if report.is_file() else 0})


def _auto_evaluate(source: str, run_id: str, max_examples: int, data_dir: str) -> None:
    key = (source, run_id)
    try:
        _write_status(source, run_id, data_dir, {"status": "RUNNING", "source": source, "run_id": run_id,
            "started_at_utc": datetime.now(timezone.utc).isoformat()})
        backend, api_key, model, base_url = _judge_config()
        report = evaluate_saved_run(source, run_id, max_examples, api_key=api_key, model=model,
                                    base_url=base_url, data_dir=data_dir, backend=backend)
        report["evaluation_mode"] = "automatic"
        report_path_value = evaluation_path(source, run_id, data_dir)
        report_path_value.parent.mkdir(parents=True, exist_ok=True)
        temporary = report_path_value.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(report_path_value)
        # Publish in the API process's Prometheus registry for Grafana scraping.
        from app.api import _publish_ragas_report
        _publish_ragas_report(report)
        _write_status(source, run_id, data_dir, {"status": "COMPLETED", "source": source, "run_id": run_id,
            "completed_at_utc": datetime.now(timezone.utc).isoformat(), "examples": report["examples"],
            "available_trace_examples": report["available_trace_examples"]})
    except Exception as exc:
        try:
            _write_status(source, run_id, data_dir, {"status": "FAILED", "source": source, "run_id": run_id,
                "failed_at_utc": datetime.now(timezone.utc).isoformat(), "error_type": type(exc).__name__,
                "message": str(exc)[:500]})
        except Exception:
            pass
    finally:
        with _auto_lock:
            _auto_active.discard(key)


def schedule_auto_evaluation(source: str, run_id: str, *, max_examples: int = 5,
                             data_dir: str | Path = "data") -> bool:
    """Queue a bounded background score; it never delays the simulation's run worker."""
    if source not in {"c2_portfolio", "multiagent", "capstone"}:
        raise ValueError("Automatic RAGAS is available only for C2 portfolio, multi-agent, and capstone runs")
    if not 1 <= max_examples <= 50:
        raise ValueError("max_examples must be between 1 and 50")
    data = str(Path(data_dir))
    key = (source, run_id)
    with _auto_lock:
        if key in _auto_active:
            return False
        _auto_active.add(key)
        _write_status(source, run_id, data, {"status": "QUEUED", "source": source, "run_id": run_id,
            "queued_at_utc": datetime.now(timezone.utc).isoformat(), "max_examples": max_examples})
        _auto_executor.submit(_auto_evaluate, source, run_id, max_examples, data)
    return True


def evaluation_path(source: str, run_id: str, data_dir: str | Path = "data") -> Path:
    base = Path(data_dir)
    if source == "c2_portfolio":
        if len(run_id) != 32 or any(ch not in "0123456789abcdef" for ch in run_id):
            raise ValueError("Invalid C2 portfolio run ID")
        return base / "c2_portfolio_runs" / run_id / "ragas_evaluation.json"
    if source == "multiagent":
        if len(run_id) != 32 or any(ch not in "0123456789abcdef" for ch in run_id):
            raise ValueError("Invalid multi-agent run ID")
        return base / "research_runs" / f"{run_id}.ragas.json"
    if source == "capstone":
        from app.capstone_ledger import _run_dir
        return _run_dir(run_id) / "ragas_evaluation.json"
    if source == "manual":
        if not run_id or len(run_id) > 80 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in run_id):
            raise ValueError("Invalid manual evaluation ID")
        return base / "ragas_evaluations" / "manual" / f"{run_id}.json"
    raise ValueError("Unknown RAGAS source")
