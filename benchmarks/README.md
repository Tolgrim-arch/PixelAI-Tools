# PixelAI agent benchmark

This first benchmark release follows the managed category registry: 13
categories, eight development briefs and two held-out briefs per category
(130 total). Each brief has three required repetitions. The category count is
13 because that is what `pixelai/production_contracts.py` accepts; older
roadmap wording said 12 and is superseded by the implemented registry.

Export the full corpus or one split:

```sh
pixelai benchmark corpus --output benchmarks/corpus.json --json
pixelai benchmark corpus --split development --output /tmp/pixelai-dev.json
pixelai benchmark corpus --split reserved --output /tmp/pixelai-reserved.json
```

The reserved split is public and therefore is held out only from development
scoring, not secret. For a blind evaluation, keep a separately controlled copy
outside the agent's workspace.

## Evaluation records

After each agent run, append one record per case and repetition to a JSON file.
`decision` must be `approved`, `rejected`, or `needs_review`; defect labels must
be what the evaluator actually detected. `completed` and `within_budget` are
booleans. The result file is bound to the exact corpus digest:

```json
{
  "schema_version": 1,
  "corpus_sha256": "<copy from corpus export or report>",
  "runs": [
    {
      "case_id": "human-01",
      "repetition": 1,
      "decision": "approved",
      "detected_visual_defects": [],
      "detected_contract_failures": [],
      "completed": true,
      "within_budget": true
    }
  ]
}
```

Score complete runs and preserve the machine-readable report:

```sh
pixelai benchmark score benchmarks/corpus.json results.json \
  --output reports/benchmark.json --json
```

The report includes overall and per-category metrics for approvals despite
known contract failures, seeded visual-defect recall, false rejection of clean
cases, and reserved completion within budget. Missing repetitions, duplicate
records and changed corpus digests fail closed. A below-target report exits 1.

Targets are gates, not achieved results: zero approvals with known contract
failures, 100% identification of known contract failures, at least 95%
seeded-defect recall, at most 5% clean false rejection, and at least 90%
reserved completion within budget. The scorer does not prove
that a human or reviewer model inspected the pixels, authenticate evaluator
records, or measure artistic quality. The seeded challenges need actual
candidate artifacts and independent evaluation records before the targets can
be reported as achieved.
