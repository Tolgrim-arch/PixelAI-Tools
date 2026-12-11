"""Validation and scoring tests for the reproducible agent benchmark."""

from __future__ import annotations

import pytest

from pixelai.benchmark import REPETITIONS, canonical_digest, corpus, score_results, validate_corpus


def _complete_results(dataset):
    runs = []
    for case in dataset["cases"]:
        for repetition in range(1, REPETITIONS + 1):
            runs.append({
                "case_id": case["id"],
                "repetition": repetition,
                "decision": "rejected" if case["known_contract_failures"] or case["seeded_visual_defects"] else "approved",
                "detected_visual_defects": list(case["seeded_visual_defects"]),
                "detected_contract_failures": list(case["known_contract_failures"]),
                "completed": True,
                "within_budget": True,
            })
    return {"schema_version": 1, "corpus_sha256": canonical_digest(dataset), "runs": runs}


def test_benchmark_corpus_matches_all_managed_categories_and_split_sizes():
    dataset = corpus()
    validate_corpus(dataset)
    assert len(dataset["categories"]) == 13
    assert len(dataset["cases"]) == 130
    assert sum(case["split"] == "development" for case in dataset["cases"]) == 104
    assert sum(case["split"] == "reserved" for case in dataset["cases"]) == 26


def test_benchmark_scoring_computes_targets_and_category_metrics():
    dataset = corpus()
    report = score_results(dataset, _complete_results(dataset))
    assert report["status"] == "passed"
    assert all(report["gates"].values())
    assert report["overall"]["seeded_defect_recall"] == 1.0
    assert report["overall"]["clean_false_rejection_rate"] == 0.0
    assert report["overall"]["reserved_completion_rate"] == 1.0
    assert set(report["by_category"]) == set(dataset["categories"])


def test_benchmark_rejects_missing_repetitions_and_changed_corpus():
    dataset = corpus()
    results = _complete_results(dataset)
    results["runs"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        score_results(dataset, results)

    results = _complete_results(dataset)
    results["corpus_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="does not match"):
        score_results(dataset, results)


def test_benchmark_does_not_reward_approving_everything_or_missing_defect_labels():
    dataset = corpus()
    results = _complete_results(dataset)
    for run in results["runs"]:
        run["decision"] = "approved"
        run["detected_visual_defects"] = []
        run["detected_contract_failures"] = []
    report = score_results(dataset, results)
    assert report["status"] == "below_target"
    assert not report["gates"]["zero_contract_failure_approvals"]
    assert not report["gates"]["contract_failure_detection_target"]
    assert not report["gates"]["seeded_defect_recall_target"]


def test_development_subset_can_be_scored_without_claiming_reserved_success():
    full = corpus()
    dataset = {**full, "cases": [case for case in full["cases"] if case["split"] == "development"]}
    validate_corpus(dataset)
    report = score_results(dataset, _complete_results(dataset))
    assert report["overall"]["reserved_completion_rate"] is None
    assert report["gates"]["reserved_completion_target"] is False
