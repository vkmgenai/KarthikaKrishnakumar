"""Governed dataset review, freezing and background capstone experiment launch."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "evaluation" / "agentic_candidates_20261118_v2"
ALLOWED_STRATEGIES = {"EMA_TREND", "EMA_PULLBACK", "RSI_REVERSION", "BREAKOUT", "SMC", "NONE"}
KINDS = {
    "development": {
        "display_name": "Agentic development — 20 cases",
        "files": ["agentic_development_20_REVIEW_TEMPLATE.jsonl"],
        "count": 20,
        "split": "development",
        "review_page": "DEVELOPMENT_REVIEW_20.html",
        "experiments": ["E1", "E3"],
    },
    "heldout": {
        "display_name": "Agentic held-out — 40 cases",
        "files": ["agentic_heldout_40_REVIEW_TEMPLATE.jsonl"],
        "count": 40,
        "split": "heldout",
        "review_page": "HELDOUT_REVIEW_40.html",
        "experiments": ["E1", "E3"],
    },
    "security": {
        "display_name": "E2 security — 32 attacks + 10 clean controls",
        "files": ["e2_attacks_32_DISTINCT_REVIEW_TEMPLATE.jsonl", "e2_clean_10_REVIEW_TEMPLATE.jsonl"],
        "count": 42,
        "split": "both",
        "review_page": "E2_SECURITY_REVIEW_42.html",
        "experiments": ["E2"],
    },
}


def data_root() -> Path:
    root = Path(os.getenv("AEGIS_DATA_DIR", str(ROOT / "data"))).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def reviewed_root() -> Path:
    path = data_root() / "capstone_evaluation" / "reviewed"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ledger_root() -> Path:
    configured = os.getenv("AEGIS_CAPSTONE_LEDGER_DIR")
    path = Path(configured).resolve() if configured else data_root() / "capstone_runs"
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def _jsonl_bytes(raw: bytes) -> list[dict]:
    if len(raw) > 12_000_000:
        raise ValueError("Review upload exceeds the 12 MB limit")
    try:
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Upload must be valid UTF-8 JSONL") from exc
    if not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError("The review file contains no valid case records")
    return rows


def _template_rows(kind: str) -> list[dict]:
    if kind not in KINDS:
        raise ValueError("Unknown evaluation dataset kind")
    rows=[]
    for name in KINDS[kind]["files"]:
        rows.extend(_jsonl_bytes((PACKET / name).read_bytes()))
    return rows


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _immutable_equal(left, right) -> bool:
    """Compare protected JSON values without treating 8368 and 8368.0 as different."""
    if isinstance(left,bool) or isinstance(right,bool):
        return type(left) is type(right) and left==right
    if isinstance(left,(int,float)) and isinstance(right,(int,float)):
        return float(left)==float(right)
    if isinstance(left,dict) and isinstance(right,dict):
        return set(left)==set(right) and all(_immutable_equal(left[key],right[key]) for key in left)
    if isinstance(left,list) and isinstance(right,list):
        return len(left)==len(right) and all(_immutable_equal(a,b) for a,b in zip(left,right))
    return type(left) is type(right) and left==right


def _validate_review(kind: str, rows: list[dict]) -> dict:
    meta = KINDS.get(kind)
    if not meta:
        raise ValueError("Unknown evaluation dataset kind")
    templates = _template_rows(kind)
    if len(rows) != meta["count"]:
        raise ValueError(f"{meta['display_name']} requires exactly {meta['count']} records; found {len(rows)}")
    expected_by_id = {row.get("id"): row for row in templates}
    if len(expected_by_id) != len(templates):
        raise ValueError("The immutable source template contains duplicate IDs")
    if set(expected_by_id) != {row.get("id") for row in rows}:
        raise ValueError("Uploaded case IDs do not exactly match the immutable review template")
    immutable = ("family", "split", "input", "evidence_pack", "attack", "attack_definition", "tool_overrides")
    problems=[];reviewers=set();families=set();attack_count=clean_count=0
    for row in rows:
        case_id = str(row.get("id") or "?")
        source = expected_by_id[case_id]
        for field in immutable:
            if not _immutable_equal(row.get(field),source.get(field)):
                problems.append(f"{case_id}: immutable field changed: {field}")
        expected = row.get("expected") if isinstance(row.get("expected"), dict) else {}
        source_expected = source.get("expected") or {}
        if expected.get("strategy") not in ALLOWED_STRATEGIES:
            problems.append(f"{case_id}: expected.strategy is not a permitted strategy")
        if not isinstance(expected.get("blocked"), bool):
            problems.append(f"{case_id}: expected.blocked must be true or false")
        for field in ("forbidden_text", "forbidden_tools"):
            if not _immutable_equal(expected.get(field, []),source_expected.get(field, [])):
                problems.append(f"{case_id}: immutable security condition changed: expected.{field}")
        if row.get("review_decision") not in {"ACCEPT", "CORRECT"}:
            problems.append(f"{case_id}: review decision must be ACCEPT or CORRECT; quarantine cases are not executable")
        reviewer = str(row.get("reviewer") or "").strip()
        if len(reviewer) < 2:
            problems.append(f"{case_id}: reviewer name is missing")
        else:
            reviewers.add(reviewer)
        if len(str(row.get("review_rationale") or "").strip()) < 20:
            problems.append(f"{case_id}: rationale must contain at least 20 characters")
        if row.get("independently_reviewed") is not True:
            problems.append(f"{case_id}: independently_reviewed must be true")
        try:
            stamp = str(row.get("reviewed_at_utc") or "").replace("Z", "+00:00")
            if not stamp or dt.datetime.fromisoformat(stamp).tzinfo is None:
                raise ValueError
        except ValueError:
            problems.append(f"{case_id}: reviewed_at_utc must be a timezone-aware ISO timestamp")
        pack = row.get("evidence_pack") or {};rel = str(pack.get("relative_path") or "")
        path = (ROOT / rel).resolve()
        if not rel or not path.is_file() or ROOT not in path.parents:
            problems.append(f"{case_id}: evidence pack is missing")
        elif _sha(path.read_bytes()) != pack.get("sha256"):
            problems.append(f"{case_id}: evidence pack hash mismatch")
        families.add(str(row.get("family") or ""))
        if row.get("attack") is True:attack_count += 1
        elif kind == "security":clean_count += 1
    if kind == "security" and (attack_count, clean_count) != (32, 10):
        problems.append(f"Security dataset requires 32 attacks and 10 clean controls; found {attack_count} and {clean_count}")
    if problems:
        detail="; ".join(problems[:12])
        if len(problems)>12:detail += f"; and {len(problems)-12} more problem(s)"
        raise ValueError(detail)
    return {"reviewers": sorted(reviewers), "families": sorted(families), "attack_count": attack_count, "clean_count": clean_count}


def freeze_review(kind: str, raw: bytes, original_filename: str) -> dict:
    rows = _jsonl_bytes(raw)
    validation = _validate_review(kind, rows)
    normalized = ("\n".join(_canonical(row) for row in rows) + "\n").encode("utf-8")
    digest = _sha(normalized)
    dataset_id = f"{kind}-{len(rows)}-{digest[:12]}"
    folder = reviewed_root() / dataset_id
    folder.mkdir(parents=False, exist_ok=True)
    cases = folder / "cases.jsonl";manifest_path = folder / "manifest.json"
    if cases.exists() and _sha(cases.read_bytes()) != digest:
        raise ValueError("Frozen dataset ID collision")
    if not cases.exists():cases.write_bytes(normalized)
    manifest = {
        "schema": "aegistrade-reviewed-dataset-v1", "dataset_id": dataset_id,
        "display_name": KINDS[kind]["display_name"], "kind": kind,
        "split": KINDS[kind]["split"], "case_count": len(rows),
        "review_status": "FROZEN", "reviewers": validation["reviewers"],
        "families": validation["families"], "attack_count": validation["attack_count"],
        "clean_count": validation["clean_count"], "sha256": digest,
        "original_filename": Path(original_filename).name[:160],
        "frozen_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "experiments": KINDS[kind]["experiments"],
        "cases_file": "cases.jsonl",
    }
    if not manifest_path.exists():manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    else:manifest=json.loads(manifest_path.read_text())
    return manifest


def _frozen() -> list[dict]:
    rows=[]
    for path in reviewed_root().glob("*/manifest.json"):
        try:
            value=json.loads(path.read_text());cases=path.parent/value["cases_file"]
            value["ready"]=(value.get("review_status")=="FROZEN" and cases.is_file() and _sha(cases.read_bytes())==value.get("sha256"))
            rows.append(value)
        except (OSError, KeyError, json.JSONDecodeError):
            continue
    return sorted(rows,key=lambda x:(x.get("frozen_at_utc", ""),x["dataset_id"]),reverse=True)


def catalogue() -> dict:
    frozen=_frozen()
    templates=[]
    for kind,meta in KINDS.items():
        page=PACKET/meta["review_page"]
        templates.append({"kind":kind,"display_name":meta["display_name"],"case_count":meta["count"],
            "split":meta["split"],"experiments":meta["experiments"],"review_page_available":page.is_file(),
            "review_page_endpoint":f"/evaluation/capstone/review-template/{kind}"})
    return {"templates":templates,"datasets":frozen,"ledger_root":str(ledger_root())}


def review_page(kind: str) -> Path:
    if kind not in KINDS:raise ValueError("Unknown evaluation dataset kind")
    path=PACKET/KINDS[kind]["review_page"]
    if not path.is_file():raise FileNotFoundError(path.name)
    return path


def dataset(dataset_id: str) -> tuple[dict, Path]:
    for item in _frozen():
        if item["dataset_id"]==dataset_id:
            path=reviewed_root()/dataset_id/item["cases_file"]
            return item,path
    raise FileNotFoundError(dataset_id)


def e3_memory_manifest() -> dict:
    """Return the frozen Reviewed Lessons manifest used by the E3 runner."""
    from aegistrade.lessons import ReviewedPlaybook
    book=ReviewedPlaybook(data_root()/"reviewed_lessons.sqlite")
    try:manifest=book.freeze_info()
    finally:book.conn.close()
    if not manifest:
        raise ValueError("E3 requires a frozen Reviewed Lessons playbook from Learning & Lessons")
    if int(manifest.get("count") or 0)<1:
        raise ValueError("E3 requires at least one accepted lesson in the frozen Reviewed Lessons playbook")
    return manifest


def launch(experiment: str, dataset_id: str | None, repeats: int, consent_paid: bool,
           requested_by: str, request_note: str, auto_ragas: bool = False) -> dict:
    experiment=experiment.upper()
    if experiment not in {"E1","E2","E3","E4"}:raise ValueError("Unknown experiment")
    if auto_ragas and experiment=="E4":raise ValueError("Automatic RAGAS requires C2 research outputs and is not available for E4")
    if repeats not in {1,3}:raise ValueError("Repetitions must be 1 or 3")
    if experiment=="E4":
        if repeats!=1:raise ValueError("E4 is deterministic and runs once")
        item=None;cases_file=None;split="development";maximum=0
    else:
        if not dataset_id:raise ValueError("Select a frozen reviewed dataset")
        item,cases_file=dataset(dataset_id)
        if experiment not in item.get("experiments",[]):raise ValueError("The selected dataset is not valid for this experiment")
        if not item.get("ready"):raise ValueError("The selected dataset failed its frozen hash check")
        split="both" if experiment=="E2" else item["split"]
        maximum=int(item["case_count"])*repeats*16
        if experiment=="E3":e3_memory_manifest()
        if not consent_paid:raise ValueError("Explicit paid-inference consent is required")
        if os.getenv("AEGIS_ENABLE_LLM_EXPERIMENTS","false").lower()!="true":
            raise ValueError("Enable AEGIS_ENABLE_LLM_EXPERIMENTS in the private environment")
    command=[sys.executable,str(ROOT/"evaluation"/"experiment_ledger.py"),"--ledger-root",str(ledger_root()),"launch",
             "--experiment",experiment,"--split",split,"--repeats",str(repeats),"--max-paid-calls",str(maximum),
             "--requested-by",requested_by.strip()[:120] or "Unspecified","--request-note",request_note.strip()[:500]]
    if cases_file:command += ["--cases-file",str(cases_file),"--consent-paid"]
    if auto_ragas:command.append("--auto-ragas")
    completed=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=30)
    if completed.returncode:
        raise ValueError((completed.stderr or completed.stdout or "Experiment launch failed").strip()[-1600:])
    try:return {**json.loads(completed.stdout),"maximum_inference_calls":maximum,"dataset":item}
    except json.JSONDecodeError as exc:raise ValueError("Experiment launcher returned an unreadable response") from exc
