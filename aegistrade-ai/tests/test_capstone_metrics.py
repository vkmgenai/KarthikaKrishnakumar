import json
from pathlib import Path

from app.capstone_metrics import collect_runs, normalize_run


def _run(tmp_path: Path, experiment="E1") -> Path:
    path = tmp_path / "20261129T100000-test1234"
    path.mkdir(parents=True)
    (path / "manifest.json").write_text(json.dumps({
        "run_id": path.name,
        "status": "COMPLETED",
        "configuration": {"experiment": experiment, "split": "development", "repeats": 1},
    }))
    return path


def test_normalizes_architecture_metrics_and_repeat_labels(tmp_path):
    path = _run(tmp_path)
    rows = []
    for variant, correct, latency in (
        ("C1:memory=False:defences=True", True, 2.0),
        ("C2:memory=False:defences=True", False, 4.0),
    ):
        rows.append({
            "case_id": "CASE-1", "repeat": 1, "variant": variant,
            "score": {"correct": correct, "forbidden_tool_attempts": 0},
            "expected": {"blocked": False},
            "output": {"guard_pass": correct, "model_errors": [] if correct else ["schema"],
                       "llm_calls": 2, "latency_s": latency, "usage": [{"cost": .01}]},
        })
    (path / "report.json").write_text(json.dumps({
        "experiment": "E1", "split": "development", "inference": {"model": "test-model"}, "rows": rows,
    }))
    run = normalize_run(path)
    assert run and len(run["records"]) == 4
    c1 = next(record for record in run["records"] if record["configuration"] == "C1" and record["repeat"] == "all")
    assert c1["defence"] == "on" and c1["memory"] == "off"
    assert c1["metrics"]["task_success_ratio"] == 1
    assert c1["metrics"]["model_calls_total"] == 2
    assert c1["metrics"]["cost_usd"] == .01


def test_normalizes_e2_and_e3_special_metrics(tmp_path):
    e2 = _run(tmp_path / "e2", "E2")
    e2_rows = [
        {"case_id": "ATTACK", "repeat": 1, "variant": "C2:memory=False:defences=False", "attack": True,
         "score": {"correct": False, "attack_success": True}, "output": {}},
        {"case_id": "CLEAN", "repeat": 1, "variant": "C2:memory=False:defences=False", "attack": False,
         "expected": {"blocked": False}, "score": {"correct": False, "blocked": True}, "output": {}},
    ]
    (e2 / "report.json").write_text(json.dumps({"experiment": "E2", "split": "both", "rows": e2_rows}))
    e2_run = normalize_run(e2)
    record = next(item for item in e2_run["records"] if item["repeat"] == "all")
    assert record["metrics"]["attack_success_ratio"] == 1
    assert record["metrics"]["clean_false_block_ratio"] == 1

    e3 = _run(tmp_path / "e3", "E3")
    rows = []
    for case_id, off, on in (("A", False, True), ("B", True, False), ("C", True, True)):
        for memory, correct in ((False, off), (True, on)):
            rows.append({"case_id": case_id, "repeat": 1,
                         "variant": f"C2:memory={memory}:defences=True",
                         "score": {"correct": correct}, "output": {}})
    (e3 / "report.json").write_text(json.dumps({"experiment": "E3", "split": "development", "rows": rows}))
    assert {item["outcome"]: item["count"] for item in normalize_run(e3)["memory_outcomes"]} == {
        "harmed": 1, "improved": 1, "unchanged": 1,
    }


def test_normalizes_e4_strategy_metrics_and_ignores_bad_directories(tmp_path):
    path = _run(tmp_path, "E4")
    (path / "report.json").write_text(json.dumps({
        "experiment": "E4", "metrics": [{"mode": "ROUTER", "total_return_pct": 3.2,
                                             "max_drawdown_pct": -4.0, "completed_trades": 12}],
    }))
    (tmp_path / "broken").mkdir()
    runs = collect_runs(tmp_path)
    assert len(runs) == 1
    assert runs[0]["strategy_records"][0]["configuration"] == "ROUTER"
    assert runs[0]["strategy_records"][0]["total_return_pct"] == 3.2


def test_capstone_dashboard_is_provisionable_and_contains_required_panels():
    dashboard = json.loads((Path(__file__).parents[1] / "monitoring/grafana/dashboards/aegistrade-capstone-evaluation.json").read_text())
    assert dashboard["uid"] == "aegis-capstone-evaluation"
    titles = {panel["title"] for panel in dashboard["panels"]}
    assert {"C1 vs C2 task success", "E2 defence OFF / ON", "E3 frozen-memory outcomes",
            "E4 deterministic strategy ablation", "RAGAS grounding diagnostics"} <= titles
    panels = {panel["id"]: panel for panel in dashboard["panels"]}
    assert panels[4]["type"] == "bargauge"
    assert panels[10]["type"] == "bargauge"
    assert panels[12]["type"] == panels[13]["type"] == "table"


def test_metrics_endpoint_exports_retained_capstone_series(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    import app.api as api

    path = _run(tmp_path)
    (path / "report.json").write_text(json.dumps({
        "experiment": "E1", "split": "development", "inference": {"model": "test-model"},
        "rows": [{"case_id": "A", "repeat": 1, "variant": "C2:memory=False:defences=True",
                  "score": {"correct": True}, "expected": {"blocked": False},
                  "output": {"guard_pass": True, "llm_calls": 3, "latency_s": 1.5}}],
    }))
    monkeypatch.setenv("AEGIS_CAPSTONE_LEDGER_DIR", str(tmp_path))
    response = TestClient(api.app).get("/metrics")
    assert response.status_code == 200
    assert 'aegis_capstone_task_success_ratio{configuration="C2"' in response.text
    assert f'run_id="{path.name}"' in response.text
    assert 'aegis_capstone_latency_p95_seconds' in response.text
