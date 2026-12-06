# Persona Validation

Use one runner to check the current Cultivator profiles against reference labels.
The labels and source-backed review documents remain unchanged. These are
regression checks on known examples, not fresh tests or live accuracy measurements.

## Offline Check

Run from `gateway_service/`:

```bash
poetry run python ../scripts/run_persona_validation.py
```

This validates the default 12 shared theses (24 NPC judgments) without contacting
any service. No model calls happen unless you explicitly add `--run`.

## Model Check

Start inference with the [research override](bonsai_experiments.md#evaluator-calibration), then use a new output filename:

```bash
poetry run python ../scripts/run_persona_validation.py --run --output ../benchmarks/results/persona-regression-1.json
```

This makes 24 sequential evaluator calls, without automatic retries or generation.
It does not alter any tree or report already saved. Unapproved datasets cannot run.
The report records the actual model settings, current profiles and prompts,
individual explanations, accuracy by NPC, quote corrections, and false prunes.
Completed results are saved during the run, including when it is interrupted.

The runner uses `gateway_service/app/worldview/cultivator_profiles.json`, not the
historical profile copies or prompt hashes in the datasets. Those snapshots remain
as provenance. Changing a current prompt no longer breaks offline product tests.

These checks evaluate one thesis at a time with no retrieval, using the current
shared evaluator instructions. Cultivate and Experiment both use the same
six-candidate growth pipeline. These checks do not test batch selection or
measure Grow latency. For a full expansion, use the [local smoke test](local-smoke-test.md).

## Reference Datasets

Choose a dataset with `--file`; add `--run --output ...` only for a paid run:

```bash
poetry run python ../scripts/run_persona_validation.py --file ../benchmarks/cambridge_development.json
poetry run python ../scripts/run_persona_validation.py --file ../benchmarks/heidelberg_development.json
```

| Dataset | NPC judgments | Purpose |
| --- | ---: | --- |
| `npc_tradeoff_comparison.json` | 24 | Both NPCs on 12 shared trade-offs |
| `cambridge_development.json` | 50 | Broad Cambridge cases |
| `cambridge_evaluation.json` | 20 | Reviewed Cambridge evaluation cases |
| `heidelberg_development.json` | 50 | Broad Heidelberg cases |
| `heidelberg_evaluation.json` | 20 | First reviewed Heidelberg evaluation set |
| `heidelberg_evaluation_2.json` | 20 | Second reviewed Heidelberg evaluation set |
| `heidelberg_choice_regression.json` | 20 | Historical profile retest of the second set |
| `heidelberg_tradeoffs_2.json` | 12 | Heidelberg recognition and choice trade-offs |

Do not combine overlapping sets and count them as independent evidence. Start with
the shared trade-offs; use larger sets only when the changed behavior warrants it.
The former 90% development / 80% evaluation targets are historical goals, not a
claim of general model accuracy. Exit status indicates technical completion;
review disagreements and false prunes in the report rather than tuning forever.

Source evidence remains in [Cambridge](cambridge_persona_review.md),
[Heidelberg](heidelberg_persona_review.md), and [their contrasts](npc_persona_contrasts.md).
The dataset tables document the reference labels and their rationales.
