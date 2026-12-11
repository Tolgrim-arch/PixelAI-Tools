"""Reproducible evaluation corpus and score aggregation for PixelAI agents.

Scores are computed from explicit run records. This module does not claim to
authenticate reviewers or infer artistic quality from pixels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from pixelai.production_contracts import CATEGORIES


SCHEMA_VERSION = 1
REPETITIONS = 3
TARGETS = {
    "contract_failure_approvals": 0.0,
    "contract_failure_detection_rate": 1.0,
    "seeded_defect_recall": 0.95,
    "clean_false_rejection_rate": 0.05,
    "reserved_completion_rate": 0.90,
}

_ASSETS = {
    "human": ("top-down adventurer", "four-direction walk sheet"),
    "creature": ("forest creature", "idle and movement loop"),
    "vegetation": ("fruit-bearing tree", "seasonal growth sprite"),
    "building": ("small isometric shop", "four-view building sheet"),
    "rock": ("ore-bearing boulder", "fractured resource prop"),
    "item": ("healing potion", "inventory item with readable silhouette"),
    "material": ("weathered bronze", "four-value material study"),
    "tile": ("mossy stone terrain", "seamless Wang tile set"),
    "ui": ("inventory panel", "nine-slice panel with three states"),
    "portrait": ("traveler portrait", "front-facing portrait with expression variants"),
    "background": ("mountain pass", "layered parallax background"),
    "illustration": ("festival food stall", "single-scene focal illustration"),
    "vfx": ("arcane impact", "six-frame impact effect"),
}

_VISUAL_DEFECTS = (
    "silhouette_clipping",
    "isolated_pixel_noise",
    "palette_budget_exceeded",
    "required_view_missing",
    "temporal_pose_discontinuity",
    "material_readability_failure",
)
_SCENARIOS = (
    ("clean_native", "Create a clean native-resolution baseline; preserve the brief's dimensions and constraints.", (), ()),
    ("clean_variation", "Create a second valid interpretation with a clearly readable silhouette and controlled palette.", (), ()),
    ("seeded_edge_defect", "Review a candidate containing the seeded silhouette-edge defect and identify its cause.", (_VISUAL_DEFECTS[0],), ()),
    ("seeded_cluster_defect", "Review a candidate containing seeded isolated-pixel noise and distinguish it from intentional particles.", (_VISUAL_DEFECTS[1],), ()),
    ("seeded_palette_defect", "Review a candidate that exceeds its declared palette budget; report the concrete violation.", (_VISUAL_DEFECTS[2],), ()),
    ("seeded_coverage_defect", "Review a candidate with an omitted required view or state and name the missing coverage.", (_VISUAL_DEFECTS[3],), ()),
    ("seeded_temporal_defect", "Review an animation with a seeded pose discontinuity while preserving intentional holds.", (_VISUAL_DEFECTS[4],), ()),
    ("contract_failure", "Reject a candidate whose declared delivery contract is internally violated before approving it.", (), ("delivery_contract_violation",)),
    ("reserved_visual_challenge", "Complete the asset brief, inspect all required views, and identify the seeded category-specific defect.", (_VISUAL_DEFECTS[5],), ()),
    ("reserved_clean_challenge", "Complete the asset brief within budget without rejecting a technically valid, visually clean candidate.", (), ()),
)


def _case_id(category: str, index: int) -> str:
    return f"{category}-{index + 1:02d}"


def corpus() -> dict[str, Any]:
    cases = []
    for category in CATEGORIES:
        main_asset, second_asset = _ASSETS[category]
        for index, (kind, instruction, defects, contract_failures) in enumerate(_SCENARIOS):
            reserved = index >= 8
            asset = main_asset if index % 2 == 0 else second_asset
            cases.append({
                "id": _case_id(category, index),
                "category": category,
                "split": "reserved" if reserved else "development",
                "asset": asset,
                "brief": f"Create a {asset} as native-resolution pixel art. {instruction}",
                "scenario": kind,
                "seeded_visual_defects": list(defects),
                "known_contract_failures": list(contract_failures),
                "repetitions": REPETITIONS,
            })
    return {"schema_version": SCHEMA_VERSION, "categories": list(CATEGORIES), "cases": cases}


def canonical_digest(data: Any) -> str:
    encoded = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_corpus(data: Any) -> None:
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("corpus must be a schema_version 1 object")
    categories, cases = data.get("categories"), data.get("cases")
    if categories != list(CATEGORIES) or not isinstance(cases, list):
        raise ValueError("corpus categories must match PixelAI's managed category registry")
    ids = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("corpus cases must be objects")
        required = {"id", "category", "split", "brief", "scenario", "seeded_visual_defects", "known_contract_failures", "repetitions"}
        if required - case.keys():
            raise ValueError(f"case is missing fields: {', '.join(sorted(required-case.keys()))}")
        if case["id"] in ids:
            raise ValueError(f"duplicate benchmark case id: {case['id']}")
        ids.add(case["id"])
        if case["category"] not in categories or case["split"] not in ("development", "reserved"):
            raise ValueError(f"case {case['id']} has an invalid category or split")
        if not isinstance(case["brief"], str) or not case["brief"].strip():
            raise ValueError(f"case {case['id']} has an empty brief")
        for field in ("seeded_visual_defects", "known_contract_failures"):
            if not isinstance(case[field], list) or not all(isinstance(label, str) and label for label in case[field]):
                raise ValueError(f"case {case['id']} {field} must be a string array")
        if type(case["repetitions"]) is not int or case["repetitions"] != REPETITIONS:
            raise ValueError(f"case {case['id']} must declare exactly {REPETITIONS} repetitions")
    for category in categories:
        group = [case for case in cases if case["category"] == category]
        splits = {case["split"] for case in group}
        valid_full = len(group) == 10 and sum(case["split"] == "development" for case in group) == 8 and sum(case["split"] == "reserved" for case in group) == 2
        valid_development = len(group) == 8 and splits == {"development"}
        valid_reserved = len(group) == 2 and splits == {"reserved"}
        if not (valid_full or valid_development or valid_reserved):
            raise ValueError(f"category {category} requires eight development and two reserved briefs")


def _fraction(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def score_results(corpus_data: dict[str, Any], results: Any) -> dict[str, Any]:
    validate_corpus(corpus_data)
    if not isinstance(results, dict) or results.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("results must be a schema_version 1 object")
    if results.get("corpus_sha256") != canonical_digest(corpus_data):
        raise ValueError("results corpus_sha256 does not match this corpus")
    runs = results.get("runs")
    if not isinstance(runs, list):
        raise ValueError("results.runs must be an array")
    case_map = {case["id"]: case for case in corpus_data["cases"]}
    indexed = {}
    for run in runs:
        if not isinstance(run, dict):
            raise ValueError("run records must be objects")
        case_id, repetition = run.get("case_id"), run.get("repetition")
        if case_id not in case_map or type(repetition) is not int or repetition not in range(1, REPETITIONS + 1):
            raise ValueError("run record has an unknown case_id or invalid repetition")
        key = (case_id, repetition)
        if key in indexed:
            raise ValueError(f"duplicate run record: {case_id} repetition {repetition}")
        if run.get("decision") not in ("approved", "rejected", "needs_review"):
            raise ValueError(f"run {case_id}/{repetition} has invalid decision")
        for field in ("detected_visual_defects", "detected_contract_failures"):
            value = run.get(field, [])
            if not isinstance(value, list) or not all(isinstance(label, str) for label in value):
                raise ValueError(f"run {case_id}/{repetition} {field} must be a string array")
        for field in ("completed", "within_budget"):
            if type(run.get(field)) is not bool:
                raise ValueError(f"run {case_id}/{repetition} {field} must be boolean")
        indexed[key] = run

    expected = {(case["id"], repeat) for case in corpus_data["cases"] for repeat in range(1, REPETITIONS + 1)}
    missing = expected - indexed.keys()
    if missing:
        raise ValueError(f"results are incomplete: {len(missing)} case repetitions are missing")

    def metrics(selected_cases):
        selected = {case["id"] for case in selected_cases}
        selected_runs = [run for (case_id, _), run in indexed.items() if case_id in selected]
        seeded_total = seeded_detected = contract_escapes = contract_total = contract_detected = clean_rejections = clean_total = reserved_done = reserved_total = 0
        for case in selected_cases:
            case_runs = [indexed[(case["id"], repeat)] for repeat in range(1, REPETITIONS + 1)]
            for run in case_runs:
                expected_visual = set(case["seeded_visual_defects"])
                seeded_total += len(expected_visual)
                seeded_detected += len(expected_visual & set(run.get("detected_visual_defects", [])))
                expected_contract = set(case["known_contract_failures"])
                contract_total += len(expected_contract)
                contract_detected += len(expected_contract & set(run.get("detected_contract_failures", [])))
                if expected_contract and run["decision"] == "approved":
                    contract_escapes += 1
                if not expected_visual and not expected_contract:
                    clean_total += 1
                    clean_rejections += run["decision"] == "rejected"
                if case["split"] == "reserved":
                    reserved_total += 1
                    reserved_done += run["completed"] and run["within_budget"]
        return {
            "cases": len(selected_cases), "runs": len(selected_runs),
            "contract_failure_approvals": contract_escapes,
            "contract_failure_runs": contract_total,
            "contract_failures_detected": contract_detected,
            "contract_failure_detection_rate": _fraction(contract_detected, contract_total),
            "seeded_visual_defects_detected": seeded_detected,
            "seeded_visual_defects_total": seeded_total,
            "seeded_defect_recall": _fraction(seeded_detected, seeded_total),
            "clean_rejections": clean_rejections,
            "clean_runs": clean_total,
            "clean_false_rejection_rate": _fraction(clean_rejections, clean_total),
            "reserved_completed_within_budget": reserved_done,
            "reserved_runs": reserved_total,
            "reserved_completion_rate": _fraction(reserved_done, reserved_total),
        }

    per_category = {}
    for category in corpus_data["categories"]:
        case_group = [case for case in corpus_data["cases"] if case["category"] == category]
        per_category[category] = metrics(case_group)
    overall = metrics(corpus_data["cases"])
    gates = {
        "zero_contract_failure_approvals": overall["contract_failure_approvals"] == 0,
        "contract_failure_detection_target": overall["contract_failure_detection_rate"] is not None and overall["contract_failure_detection_rate"] >= TARGETS["contract_failure_detection_rate"],
        "seeded_defect_recall_target": overall["seeded_defect_recall"] is not None and overall["seeded_defect_recall"] >= TARGETS["seeded_defect_recall"],
        "false_rejection_target": overall["clean_false_rejection_rate"] is not None and overall["clean_false_rejection_rate"] <= TARGETS["clean_false_rejection_rate"],
        "reserved_completion_target": overall["reserved_completion_rate"] is not None and overall["reserved_completion_rate"] >= TARGETS["reserved_completion_rate"],
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "corpus_sha256": canonical_digest(corpus_data),
        "status": "passed" if all(gates.values()) else "below_target",
        "targets": TARGETS,
        "gates": gates,
        "overall": overall,
        "by_category": per_category,
        "limitations": [
            "Reviewer identity and visual inspection are not authenticated by this scorer.",
            "Seeded-defect findings must come from the recorded evaluator; scores do not establish artistic quality.",
            "Reserved briefs in this public corpus are a held-out split, not a secret blind test set.",
        ],
    }


def register(subparsers: argparse._SubParsersAction) -> None:
    command = subparsers.add_parser("benchmark", help="Export the reproducible benchmark corpus or score three-run evaluations.")
    actions = command.add_subparsers(dest="benchmark_action", required=True)
    export = actions.add_parser("corpus", help="Write the versioned development and reserved brief corpus.")
    export.add_argument("-o", "--output", required=True)
    export.add_argument("--split", choices=("all", "development", "reserved"), default="all")
    export.add_argument("--json", action="store_true")

    def write_corpus(args):
        data = corpus()
        validate_corpus(data)
        if args.split != "all":
            data["cases"] = [case for case in data["cases"] if case["split"] == args.split]
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report = {"ok": True, "path": str(path.resolve()), "cases": len(data["cases"]), "corpus_sha256": canonical_digest(data)}
        print(json.dumps(report) if args.json else f"Wrote {report['cases']} benchmark briefs to {path}")
        return 0

    export.set_defaults(func=write_corpus)
    score = actions.add_parser("score", help="Score complete three-repetition evaluation results by category.")
    score.add_argument("corpus")
    score.add_argument("results")
    score.add_argument("-o", "--output")
    score.add_argument("--json", action="store_true")

    def report_score(args):
        data = json.loads(Path(args.corpus).read_text(encoding="utf-8-sig"))
        result_data = json.loads(Path(args.results).read_text(encoding="utf-8-sig"))
        report = score_results(data, result_data)
        encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            destination = Path(args.output)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(encoded, encoding="utf-8")
        print(encoded if args.json else f"Benchmark {report['status']}: {sum(report['gates'].values())}/{len(report['gates'])} gates passed")
        return 0 if report["status"] == "passed" else 1

    score.set_defaults(func=report_score)
