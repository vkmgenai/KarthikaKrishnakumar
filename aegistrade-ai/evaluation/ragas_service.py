"""Run RAGAS on saved AegisTrade C2, multi-agent, or capstone run artifacts."""
from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from aegistrade.corpus import corpus_info
from aegistrade.knowledge import PolicyRetriever
from evaluation.run_ragas_eval import _evaluate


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
        })
    return rows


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
            outputs.append({"output": output, "snapshot": output.get("snapshot", {}), "expected": {}, "case_id": path.stem})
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
            if output.get("config") != "C2":
                continue
            outputs.append({"output": output, "snapshot": output.get("snapshot", {}), "expected": {},
                            "case_id": output.get("case_id", "case")})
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
            if output.get("config") != "C2" and not variant.startswith("C2:"):
                continue
            if output.get("corpus_sha256"):
                corpus_hashes.add(output["corpus_sha256"])
            outputs.append({"output": output, "snapshot": row.get("snapshot", {}),
                            "expected": row.get("expected", {}),
                            "case_id": f"{row.get('case_id', 'case')}-r{row.get('repeat', 1)}-{variant}"})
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
                    if mode and mode != "exact_id":
                        modes.add(mode)
        samples.extend(_trace_samples(output, row["snapshot"], row["expected"], row["case_id"]))

    if not samples:
        raise ValueError("This saved run contains no usable C2 search_policy traces and expected strategy labels")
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


def evaluate_saved_run(source: str, run_id: str, max_examples: int, *, api_key: str, model: str,
                       base_url: str | None = None, data_dir: str | Path = "data") -> dict:
    """Evaluate a bounded, evenly spaced sample of a saved run and its pinned index."""
    samples, mode, corpus_hash = _saved_outputs(source, run_id, Path(data_dir))
    if not 1 <= max_examples <= 50:
        raise ValueError("max_examples must be between 1 and 50")
    population = len(samples)
    if population > max_examples:
        samples = [samples[(i * population) // max_examples] for i in range(max_examples)]
    scores = asyncio.run(_evaluate(samples, model, api_key, base_url, include_recall_at_5=False))
    recall_at_5, benchmark_count = asyncio.run(_benchmark_recall_at_5(mode))
    scores["recall_at_5"] = round(recall_at_5, 6)
    return {
        "source": source,
        "run_id": run_id,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "examples": len(samples),
        "available_trace_examples": population,
        "retrieval_benchmark_queries": benchmark_count,
        "retrieval_mode": mode,
        "corpus_sha256": corpus_hash,
        "metrics": scores,
        "label_note": "Faithfulness and noise sensitivity compare saved C2 answers against all successful policy, market, company, dated-web, and strategy-check observations captured in the run. Context precision/recall use the per-query policy retrieval passages and the run's expected strategy labels. The derived unsupported-evidence rate (1 - faithfulness) is not a verified factual-error rate; missing or failed evidence calls cannot support a claim. Recall@5 uses the labeled retrieval development set and the run's current corpus/retrieval mode; labels are author-mapped and pending independent review.",
    }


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
        from app.capstone_ledger import report_path
        return report_path(run_id).parent / "ragas_evaluation.json"
    if source == "manual":
        if not run_id or len(run_id) > 80 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in run_id):
            raise ValueError("Invalid manual evaluation ID")
        return base / "ragas_evaluations" / "manual" / f"{run_id}.json"
    raise ValueError("Unknown RAGAS source")
