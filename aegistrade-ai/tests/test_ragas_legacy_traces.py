import json

import evaluation.ragas_service as service


CORPUS = "a" * 64


def legacy_output(*, corpus=CORPUS, query="EMA trend policy", passage_text="Use EMA trend."):
    return {
        "config": "C2",
        "corpus_sha256": corpus,
        "selected_strategy": "EMA_TREND",
        "expected_strategy": "EMA_TREND",
        "portfolio_action": "ENTER",
        "explanation": "The saved evidence supports EMA trend.",
        "tool_trace": [{
            "tool": "search_policy",
            "agent": "strategy",
            "arguments": json.dumps({"query": query}),
            "observation": {
                "ok": True,
                "corpus_sha256": corpus,
                "results": [{
                    "id": "POL-1",
                    "title": "Trend policy",
                    "text": passage_text,
                    "retrieval_mode": "offline",
                    "corpus_sha256": corpus,
                }],
            },
        }],
    }


def test_legacy_trace_requires_self_contained_matching_retrieval():
    output = legacy_output()
    assert service._legacy_ragas_compatible(output) is True
    assert service._ragas_trace_contract(output) == "legacy_validated"
    output["ragas_eligible"] = True
    assert service._ragas_trace_contract(output) == "native"

    assert service._legacy_ragas_compatible(legacy_output(query="")) is False
    assert service._legacy_ragas_compatible(legacy_output(passage_text="")) is False
    mismatched = legacy_output()
    mismatched["tool_trace"][0]["observation"]["corpus_sha256"] = "b" * 64
    assert service._legacy_ragas_compatible(mismatched) is False


def test_saved_capstone_accepts_validated_legacy_trace_without_mutating_report(monkeypatch, tmp_path):
    run_id = "20261127T130302-ff680282"
    folder = tmp_path / "capstone_runs" / run_id
    folder.mkdir(parents=True)
    original = legacy_output()
    (folder / "manifest.json").write_text(json.dumps({"status": "COMPLETED"}))
    report = {
        "rows": [{
            "case_id": "DEV-1",
            "repeat": 1,
            "variant": "C2:memory=False:defences=True",
            "snapshot": {"symbol": "TEST", "date": "2023-01-02"},
            "expected": {"strategy": "EMA_TREND", "blocked": False},
            "output": original,
        }],
    }
    report_path = folder / "report.json"
    report_path.write_text(json.dumps(report))
    before = report_path.read_bytes()
    monkeypatch.setenv("AEGIS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(service, "corpus_info", lambda: {"sha256": CORPUS})

    samples, mode, corpus = service._saved_outputs("capstone", run_id, tmp_path)

    assert len(samples) == 1
    assert samples[0]["trace_contract"] == "legacy_validated"
    assert mode == "offline"
    assert corpus == CORPUS
    assert report_path.read_bytes() == before


def test_decision_sample_consolidates_agent_policy_calls_and_deduplicates_passages():
    output = legacy_output()
    second = json.loads(json.dumps(output["tool_trace"][0]))
    second["agent"] = "critic"
    second["arguments"] = json.dumps({"query": "EMA evidence rule"})
    second["observation"]["results"] = [
        second["observation"]["results"][0],
        {"id": "POL-2", "title": "Evidence", "text": "Use dated evidence.",
         "retrieval_mode": "offline", "corpus_sha256": CORPUS},
    ]
    output["tool_trace"].append(second)

    sample = service._decision_sample(
        output, {"symbol": "TEST"}, {"strategy": "EMA_TREND"}, "CASE-r1-C2"
    )

    assert sample is not None
    assert sample["retrieved_context_ids"] == ["POL-1", "POL-2"]
    assert sample["user_input"] == "EMA trend policy | EMA evidence rule"


def test_unique_case_selection_never_spends_two_slots_on_same_case():
    samples = []
    for case_id in ("CASE-A", "CASE-B", "CASE-C"):
        for variant in ("memory=False", "memory=True"):
            samples.append({
                "id": f"{case_id}-{variant}", "unique_case_id": case_id,
                "variant": variant, "repeat": 1,
            })

    selected, population = service._select_unique_cases(samples, 3)

    assert population == 3
    assert len(selected) == 3
    assert {row["unique_case_id"] for row in selected} == {"CASE-A", "CASE-B", "CASE-C"}
