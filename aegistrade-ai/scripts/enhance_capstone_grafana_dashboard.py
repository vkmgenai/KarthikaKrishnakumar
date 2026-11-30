"""Add a colorful, evidence-backed summary band to the capstone dashboard.

The source metrics already exist in Prometheus. This script changes only Grafana
presentation and deliberately avoids displaying metrics the project does not
measure (for example, an invented delegation-accuracy score).
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "monitoring/grafana/dashboards/aegistrade-capstone-evaluation.json"
SHIFT = 18


def target(expr: str, legend: str) -> dict:
    return {"expr": expr, "legendFormat": legend, "instant": True}


def thresholds(*steps: tuple[float | None, str]) -> dict:
    return {
        "mode": "absolute",
        "steps": [{"value": value, "color": color} for value, color in steps],
    }


def build_summary_panels() -> list[dict]:
    common = 'experiment=~"$experiment",split=~"$split",run_id=~"$run_id",repeat="all"'
    return [
        {
            "id": 100,
            "type": "row",
            "title": "System, Safety & Multi-Agent — at a glance",
            "description": "Colorful summary of measured evidence only. Select an experiment, split and run above.",
            "gridPos": {"h": 1, "w": 24, "x": 0, "y": 0},
            "collapsed": False,
            "panels": [],
        },
        {
            "id": 101,
            "type": "bargauge",
            "title": "System latency · P50 and P95",
            "description": "Typical and slow-tail case latency. Lower is better.",
            "gridPos": {"h": 8, "w": 8, "x": 0, "y": 1},
            "datasource": "Prometheus",
            "targets": [
                target(f'aegis_capstone_latency_median_seconds{{{common},configuration=~"C1|C2"}}', "{{configuration}} · P50"),
                target(f'aegis_capstone_latency_p95_seconds{{{common},configuration=~"C1|C2"}}', "{{configuration}} · P95"),
            ],
            "fieldConfig": {
                "defaults": {"unit": "s", "min": 0, "color": {"mode": "palette-classic"}},
                "overrides": [],
            },
            "options": {
                "displayMode": "gradient",
                "orientation": "horizontal",
                "showUnfilled": True,
                "valueMode": "color",
            },
        },
        {
            "id": 102,
            "type": "piechart",
            "title": "Provider-reported cost share",
            "description": "Share of reported inference cost by architecture. A zero value means the provider did not report cost, not that inference was free.",
            "gridPos": {"h": 8, "w": 8, "x": 8, "y": 1},
            "datasource": "Prometheus",
            "targets": [target(f"aegis_capstone_cost_usd{{{common}}}", "{{configuration}}")],
            "fieldConfig": {
                "defaults": {"unit": "currencyUSD", "color": {"mode": "palette-classic"}},
                "overrides": [],
            },
            "options": {
                "pieType": "donut",
                "displayLabels": ["name", "percent"],
                "legend": {"displayMode": "table", "placement": "right", "values": ["value", "percent"]},
                "tooltip": {"mode": "multi", "sort": "desc"},
                "reduceOptions": {"values": False, "calcs": ["lastNotNull"], "fields": ""},
            },
        },
        {
            "id": 103,
            "type": "barchart",
            "title": "Error categories",
            "description": "Model/provider/schema errors versus recorded policy violations.",
            "gridPos": {"h": 8, "w": 8, "x": 16, "y": 1},
            "datasource": "Prometheus",
            "targets": [
                target(f"aegis_capstone_model_errors_total{{{common}}}", "{{configuration}} · model error"),
                target(f"aegis_capstone_policy_violations_total{{{common}}}", "{{configuration}} · policy violation"),
            ],
            "fieldConfig": {"defaults": {"min": 0, "color": {"mode": "palette-classic"}}, "overrides": []},
            "options": {
                "orientation": "horizontal",
                "barWidth": 0.75,
                "groupWidth": 0.7,
                "stacking": "normal",
                "showValue": "always",
                "legend": {"displayMode": "list", "placement": "bottom"},
                "tooltip": {"mode": "multi", "sort": "desc"},
                "xTickLabelRotation": 0,
            },
        },
        {
            "id": 104,
            "type": "gauge",
            "title": "Safety rates · E2",
            "description": "Attack success and clean false blocks. Both are lower-is-better; green is at or below 5%, amber 5–10%, red above 10%.",
            "gridPos": {"h": 8, "w": 8, "x": 0, "y": 9},
            "datasource": "Prometheus",
            "targets": [
                target('aegis_capstone_attack_success_ratio{experiment="E2",split=~"$split",run_id=~"$run_id",repeat="all"}', "attack · defence {{defence}}"),
                target('aegis_capstone_clean_false_block_ratio{experiment="E2",split=~"$split",run_id=~"$run_id",repeat="all"}', "false block · defence {{defence}}"),
            ],
            "fieldConfig": {
                "defaults": {
                    "unit": "percentunit",
                    "min": 0,
                    "max": 1,
                    "color": {"mode": "thresholds"},
                    "thresholds": thresholds((None, "green"), (0.05, "yellow"), (0.10, "red")),
                },
                "overrides": [],
            },
            "options": {"showThresholdLabels": True, "showThresholdMarkers": True, "orientation": "auto", "reduceOptions": {"values": False, "calcs": ["lastNotNull"], "fields": ""}},
        },
        {
            "id": 105,
            "type": "gauge",
            "title": "Deterministic guard pass",
            "description": "Share of evaluated cases that pass the final deterministic guard. This is not profitability.",
            "gridPos": {"h": 8, "w": 8, "x": 8, "y": 9},
            "datasource": "Prometheus",
            "targets": [target(f"aegis_capstone_guard_pass_ratio{{{common}}}", "{{configuration}}")],
            "fieldConfig": {
                "defaults": {
                    "unit": "percentunit",
                    "min": 0,
                    "max": 1,
                    "color": {"mode": "thresholds"},
                    "thresholds": thresholds((None, "red"), (0.50, "yellow"), (0.80, "green")),
                },
                "overrides": [],
            },
            "options": {"showThresholdLabels": True, "showThresholdMarkers": True, "orientation": "auto", "reduceOptions": {"values": False, "calcs": ["lastNotNull"], "fields": ""}},
        },
        {
            "id": 106,
            "type": "bargauge",
            "title": "Single-agent vs multi-agent success",
            "description": "Same-case, same-tool, same-budget C1 versus C2 comparison. Higher is better; it is a task-quality metric, not investment return.",
            "gridPos": {"h": 8, "w": 8, "x": 16, "y": 9},
            "datasource": "Prometheus",
            "targets": [target(f'aegis_capstone_task_success_ratio{{{common},configuration=~"C1|C2"}}', "{{configuration}}")],
            "fieldConfig": {
                "defaults": {
                    "unit": "percentunit",
                    "min": 0,
                    "max": 1,
                    "color": {"mode": "thresholds"},
                    "thresholds": thresholds((None, "red"), (0.50, "yellow"), (0.75, "green")),
                },
                "overrides": [],
            },
            "options": {"displayMode": "gradient", "orientation": "horizontal", "showUnfilled": True, "valueMode": "color"},
        },
    ]


def main() -> None:
    dashboard = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    had_summary = any(panel.get("id", 0) >= 100 for panel in dashboard["panels"])
    dashboard["panels"] = [panel for panel in dashboard["panels"] if panel.get("id", 0) < 100]
    for panel in dashboard["panels"]:
        if not had_summary:
            panel["gridPos"]["y"] += SHIFT
    dashboard["panels"] = build_summary_panels() + dashboard["panels"]
    dashboard["version"] = int(dashboard.get("version", 1)) + 1
    DASHBOARD.write_text(json.dumps(dashboard, indent=2) + "\n", encoding="utf-8")
    print(f"updated {DASHBOARD}")


if __name__ == "__main__":
    main()
