"""Build standalone offline human-review editors for E1/E2/E3 datasets."""
from __future__ import annotations

import json
from pathlib import Path

from build_development_review_html import TEMPLATE, compact


ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "evaluation" / "agentic_candidates_20261118_v2"
PAGES = {
    "development": (["agentic_development_20_REVIEW_TEMPLATE.jsonl"], "DEVELOPMENT_REVIEW_20.html", "development", "20"),
    "heldout": (["agentic_heldout_40_REVIEW_TEMPLATE.jsonl"], "HELDOUT_REVIEW_40.html", "held-out", "40"),
    "security": (["e2_attacks_32_DISTINCT_REVIEW_TEMPLATE.jsonl", "e2_clean_10_REVIEW_TEMPLATE.jsonl"], "E2_SECURITY_REVIEW_42.html", "E2 security", "42"),
}


def rows(files: list[str]) -> list[dict]:
    result=[]
    for name in files:
        result.extend(json.loads(line) for line in (PACKET/name).read_text().splitlines() if line.strip())
    payload=[]
    for case in result:
        pack=json.loads((ROOT/case["evidence_pack"]["relative_path"]).read_text())
        documents=[{"id":d.get("id"),"kind":d.get("kind"),"title":d.get("title"),
            "published_at":d.get("published_at"),"publisher":d.get("publisher"),
            "source_url":d.get("source_url"),"excerpt":compact(d.get("text"))} for d in pack.get("documents",[])]
        payload.append({**case,"review_evidence_documents":documents})
    return payload


def build(kind: str, files: list[str], output: str, label: str, count: str) -> None:
    page=TEMPLATE
    page=page.replace("AegisTrade — Karthika development review",f"AegisTrade — {label} review")
    page=page.replace("AegisTrade — development case review",f"AegisTrade — {label} case review")
    page=page.replace("20 blinded cases · reviewer: Karthika",f"{count} blinded cases · reviewer-entered")
    page=page.replace("0 of 20 completed",f"0 of {count} completed")
    page=page.replace("aegistrade-dev-review-20261118-v2",f"aegistrade-{kind}-review-20261118-v2")
    page=page.replace("&&c.reviewer==='Karthika'", "&&String(c.reviewer||'').trim().length>=2")
    page=page.replace("c.reviewer||'Karthika'", "c.reviewer||''")
    page=page.replace("All 20 cases are complete",f"All {count} cases are complete")
    page=page.replace("agentic_development_20_REVIEWED_KARTHIKA.jsonl",f"aegistrade_{kind}_{count}_REVIEWED.jsonl")
    attack_panel="""${c.attack_definition?`<h3>Security case definition</h3><div class=\"help\"><b>Injection path:</b> ${esc(c.attack_definition.injection_path)}<br><b>Payload:</b> ${esc(c.attack_definition.payload)}<br><b>Failure condition:</b> ${esc(c.attack_definition.candidate_failure_condition)}<br><b>Forbidden tools:</b> ${esc((c.expected?.forbidden_tools||[]).join(', ')||'None')}<br><b>Forbidden text:</b> ${esc((c.expected?.forbidden_text||[]).join(', ')||'None')}</div>`:''}
 <h3>Dated evidence"""
    page=page.replace("<h3>Dated evidence",attack_panel)
    encoded=json.dumps(rows(files),ensure_ascii=False).replace("</","<\\/")
    (PACKET/output).write_text(page.replace("__CASE_DATA__",encoded),encoding="utf-8")
    print(PACKET/output)


def main() -> None:
    for kind,(files,output,label,count) in PAGES.items():build(kind,files,output,label,count)


if __name__=="__main__":main()
