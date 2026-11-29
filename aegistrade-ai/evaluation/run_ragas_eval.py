"""Score captured AegisTrade RAG traces and publish aggregate metrics to Prometheus.

Input is JSONL. Each row must contain: id, user_input, response, reference,
retrieved_contexts (ordered strings), retrieved_context_ids (same order), and
reference_context_ids (human-reviewed relevant passage IDs).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx

METRICS = ("faithfulness", "hallucination_rate", "recall_at_5", "context_precision", "context_recall", "noise_sensitivity")


def _load_project_env() -> None:
    """Load simple KEY=VALUE entries from the local ignored .env without printing them."""
    path = Path(__file__).resolve().parents[1] / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _read_cases(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError("Input JSONL contains no evaluation cases")
    required = {"id", "user_input", "response", "reference", "retrieved_contexts", "retrieved_context_ids", "reference_context_ids"}
    seen: set[str] = set()
    for row in rows:
        missing = required - row.keys()
        if missing:
            raise ValueError(f"Case {row.get('id', '<unknown>')} is missing: {', '.join(sorted(missing))}")
        if row["id"] in seen:
            raise ValueError(f"Duplicate case id: {row['id']}")
        seen.add(row["id"])
        contexts, context_ids = row["retrieved_contexts"], row["retrieved_context_ids"]
        if not isinstance(contexts, list) or not isinstance(context_ids, list) or len(contexts) != len(context_ids):
            raise ValueError(f"Case {row['id']} needs matching ordered retrieved_contexts and retrieved_context_ids")
        if len(context_ids) != 5:
            raise ValueError(f"Case {row['id']} has {len(context_ids)} results; Recall@5 requires exactly five ranked results")
        if not isinstance(row["reference_context_ids"], list) or not row["reference_context_ids"]:
            raise ValueError(f"Case {row['id']} needs at least one human-reviewed reference_context_id")
        for field in ("user_input", "response", "reference"):
            if not isinstance(row[field], str) or not row[field].strip():
                raise ValueError(f"Case {row['id']} needs a non-empty {field}")
    return rows


async def _evaluate(rows: list[dict], model: str, api_key: str | None, base_url: str | None,
                    *, include_recall_at_5: bool = True,
                    backend: str = "openrouter") -> dict[str, float]:
    from ragas.metrics.collections import ContextPrecision, ContextRecall, Faithfulness, NoiseSensitivity
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextRecall

    try:
        max_output_tokens = int(os.getenv("AEGIS_RAGAS_MAX_OUTPUT_TOKENS", "4096"))
    except ValueError as exc:
        raise ValueError("AEGIS_RAGAS_MAX_OUTPUT_TOKENS must be an integer") from exc
    if not 1024 <= max_output_tokens <= 32768:
        raise ValueError("AEGIS_RAGAS_MAX_OUTPUT_TOKENS must be between 1024 and 32768")
    if backend == "codex_cli":
        from evaluation.codex_ragas_llm import CodexRagasLLM
        judge = CodexRagasLLM(model=model, max_tokens=max_output_tokens)
    elif backend == "openrouter":
        if not api_key:
            raise ValueError("An OpenRouter API key is required for the RAGAS judge")
        from openai import AsyncOpenAI
        from ragas.llms import llm_factory
        client = AsyncOpenAI(api_key=api_key, base_url=base_url or None, timeout=120.0, max_retries=2)
        judge = llm_factory(model, provider="openai", client=client, max_tokens=max_output_tokens)
    else:
        raise ValueError("AEGIS_RAGAS_BACKEND must be openrouter or codex_cli")
    faithfulness = Faithfulness(llm=judge)
    context_precision = ContextPrecision(llm=judge)
    context_recall = ContextRecall(llm=judge)
    noise_sensitivity = NoiseSensitivity(llm=judge)
    recall_at_5 = IDBasedContextRecall()
    score_names = ["faithfulness", "context_precision", "context_recall", "noise_sensitivity"]
    if include_recall_at_5:
        score_names.append("recall_at_5")
    sums = {name: 0.0 for name in score_names}

    for row in rows:
        contexts = row["retrieved_contexts"]
        grounding_contexts = row.get("faithfulness_contexts", contexts)
        common = {"user_input": row["user_input"], "retrieved_contexts": contexts}
        jobs = [
            faithfulness.ascore(user_input=row["user_input"], retrieved_contexts=grounding_contexts,
                                response=row["response"]),
            context_precision.ascore(**common, reference=row["reference"]),
            context_recall.ascore(**common, reference=row["reference"]),
            noise_sensitivity.ascore(user_input=row["user_input"], retrieved_contexts=grounding_contexts,
                                     response=row["response"], reference=row["reference"]),
        ]
        if include_recall_at_5:
            jobs.append(recall_at_5.single_turn_ascore(SingleTurnSample(
                retrieved_context_ids=row["retrieved_context_ids"][:5],
                reference_context_ids=row["reference_context_ids"],
            )))
        scored = await asyncio.gather(*jobs)
        for name, score in zip(score_names, scored):
            value = getattr(score, "value", score)
            if value is None:
                raise RuntimeError(f"RAGAS returned no {name} score for case {row['id']}")
            sums[name] += float(value)

    averages = {name: round(total / len(rows), 6) for name, total in sums.items()}
    if "faithfulness" in averages:
        averages["hallucination_rate"] = round(1.0 - averages["faithfulness"], 6)
    return averages


def main() -> None:
    _load_project_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSONL of captured query/answer/context traces with reviewed references")
    parser.add_argument("--output", type=Path, default=Path("reports/ragas_latest.json"))
    parser.add_argument("--api-url", default=os.getenv("AEGIS_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--source", choices=("c2_portfolio", "multiagent", "capstone", "manual"), default="manual")
    parser.add_argument("--run-id", default=None, help="Saved simulation ID; generated automatically for manual JSONL runs")
    parser.add_argument("--no-publish", action="store_true", help="Write the report only; do not publish it to the API / Grafana")
    args = parser.parse_args()

    rows = _read_cases(args.input)
    backend = os.getenv("AEGIS_RAGAS_BACKEND", "openrouter")
    api_key = os.getenv("AEGIS_RAGAS_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    if backend == "openrouter" and not api_key:
        raise SystemExit("Set AEGIS_RAGAS_API_KEY or OPENROUTER_API_KEY for the RAGAS judge")
    model = (os.getenv("AEGIS_RAGAS_CODEX_MODEL") or os.getenv("AEGIS_CODEX_MODEL", "codex-default")
             if backend == "codex_cli" else
             os.getenv("AEGIS_RAGAS_MODEL") or os.getenv("OPENROUTER_MODEL", "openai/gpt-4.1-mini"))
    base_url = os.getenv("AEGIS_RAGAS_BASE_URL", "https://openrouter.ai/api/v1")
    scores = asyncio.run(_evaluate(rows, model, api_key, base_url, backend=backend))
    import uuid
    report = {
        "source": args.source,
        "run_id": args.run_id or uuid.uuid4().hex,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "judge_backend": backend,
        "examples": len(rows),
        "metrics": scores,
        "label_note": "Recall@5 uses provided reviewed passage IDs; RAGAS judge metrics use provided responses and reference answers.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not args.no_publish:
        token = os.getenv("AEGIS_REVIEWER_TOKEN")
        if not token:
            raise SystemExit("Set AEGIS_REVIEWER_TOKEN in .env or the environment to publish metrics to Grafana")
        response = httpx.post(f"{args.api_url.rstrip('/')}/evaluation/ragas", json=report,
                              headers={"X-Reviewer-Token": token}, timeout=15.0)
        response.raise_for_status()
        print(f"Published {len(rows)} examples to {args.api_url.rstrip('/')}/evaluation/ragas")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
