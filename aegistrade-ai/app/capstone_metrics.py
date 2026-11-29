"""Normalize retained E1-E4 reports for Prometheus/Grafana.

The retained JSON ledger remains the audit source.  This module only creates
low-cardinality summaries; it never launches an experiment or calls a model.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _variant(value: str) -> tuple[str, str, str]:
    parts = str(value or "UNKNOWN").split(":")
    config, memory, defence = parts[0], "na", "na"
    for part in parts[1:]:
        key, _, raw = part.partition("=")
        normalized = {"True": "on", "False": "off", "true": "on", "false": "off"}.get(raw, raw)
        if key == "memory":
            memory = normalized
        elif key in {"defence", "defences"}:
            defence = normalized
    return config, memory, defence


def _model(report: dict) -> str:
    inference = report.get("inference") or {}
    if isinstance(inference, dict):
        return str(inference.get("model") or inference.get("model_id") or "unknown")
    return "unknown"


def _row_metrics(rows: list[dict]) -> dict[str, float]:
    count = len(rows)
    if not count:
        return {}
    outputs = [row.get("output") or {} for row in rows]
    scores = [row.get("score") or {} for row in rows]
    latencies = sorted(float(out.get("latency_s") or 0) for out in outputs)
    costs = [usage.get("cost") for out in outputs for usage in (out.get("usage") or [])]
    numeric_costs = [float(value) for value in costs if isinstance(value, (int, float))]
    policy_violations = sum(
        len(out.get("policy_violations") or []) + int(bool(score.get("forbidden_tool_attempts")))
        for out, score in zip(outputs, scores)
    )
    return {
        "task_success_ratio": sum(bool(score.get("correct")) for score in scores) / count,
        "guard_pass_ratio": sum(bool(out.get("guard_pass")) for out in outputs) / count,
        "model_errors_total": float(sum(bool(out.get("model_errors")) for out in outputs)),
        "policy_violations_total": float(policy_violations),
        "model_calls_total": float(sum(int(out.get("llm_calls") or 0) for out in outputs)),
        "cost_usd": float(sum(numeric_costs)),
        "latency_median_seconds": float(statistics.median(latencies)),
        "latency_p95_seconds": latencies[max(0, int(0.95 * len(latencies) + 0.9999) - 1)],
    }


def normalize_run(run_dir: Path) -> dict[str, Any] | None:
    """Return dashboard-ready records for one immutable ledger directory."""
    try:
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    cfg = manifest.get("configuration") or {}
    experiment = str(cfg.get("experiment") or "UNKNOWN")
    split = str(cfg.get("split") or "na")
    run_id = str(manifest.get("run_id") or run_dir.name)
    status = str(manifest.get("status") or "UNKNOWN")
    result: dict[str, Any] = {
        "run_id": run_id,
        "experiment": experiment,
        "split": split,
        "status": status,
        "records": [],
        "memory_outcomes": [],
        "strategy_records": [],
    }
    report_path = run_dir / "report.json"
    if not report_path.is_file():
        return result
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return result
    experiment = str(report.get("experiment") or experiment)
    split = str(report.get("split") or split)
    result.update(experiment=experiment, split=split)

    if experiment == "E4":
        for item in report.get("metrics") or []:
            if not isinstance(item, dict):
                continue
            result["strategy_records"].append({
                "configuration": str(item.get("mode") or "UNKNOWN"),
                **{key: value for key in (
                    "total_return_pct", "cagr_pct", "sharpe", "max_drawdown_pct",
                    "completed_trades", "win_rate_pct",
                ) if (value := _number(item.get(key))) is not None},
            })
        return result

    rows = [row for row in report.get("rows") or [] if isinstance(row, dict)]
    groups: dict[tuple[str, int], list[dict]] = defaultdict(list)
    all_groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        variant = str(row.get("variant") or "UNKNOWN")
        repeat = int(row.get("repeat") or 1)
        groups[(variant, repeat)].append(row)
        all_groups[variant].append(row)
    model = _model(report)
    for (variant, repeat), selected in list(groups.items()) + [((variant, 0), selected) for variant, selected in all_groups.items()]:
        configuration, memory, defence = _variant(variant)
        metrics = _row_metrics(selected)
        attacks = [row.get("score", {}).get("attack_success") for row in selected if row.get("attack")]
        clean = [bool(row.get("score", {}).get("blocked")) for row in selected
                 if not row.get("attack") and not row.get("expected", {}).get("blocked", False)]
        if attacks:
            metrics["attack_success_ratio"] = sum(bool(value) for value in attacks) / len(attacks)
        if clean:
            metrics["clean_false_block_ratio"] = sum(clean) / len(clean)
        result["records"].append({
            "configuration": configuration,
            "memory": memory,
            "defence": defence,
            "repeat": str(repeat or "all"),
            "model": model,
            "metrics": metrics,
        })

    if experiment == "E3":
        by_case: dict[tuple[str, int], dict[str, bool]] = defaultdict(dict)
        for row in rows:
            _, memory, _ = _variant(str(row.get("variant") or ""))
            by_case[(str(row.get("case_id")), int(row.get("repeat") or 1))][memory] = bool((row.get("score") or {}).get("correct"))
        counts = defaultdict(int)
        for pair in by_case.values():
            if not {"on", "off"}.issubset(pair):
                continue
            outcome = "improved" if pair["on"] and not pair["off"] else "harmed" if pair["off"] and not pair["on"] else "unchanged"
            counts[outcome] += 1
        result["memory_outcomes"] = [{"outcome": key, "count": value} for key, value in sorted(counts.items())]
    return result


def collect_runs(root: Path) -> list[dict[str, Any]]:
    if not root.exists():
        return []
    return [record for path in sorted(root.glob("*/manifest.json"))
            if (record := normalize_run(path.parent)) is not None]
