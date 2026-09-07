# Reproducible Bonsai Experiments

The Bonsai benchmark runs the same fixed seed theses through multiple search policies under the same node budget. It records raw trees and traces, then calculates aggregate policy metrics across repeated runs.

The benchmark uses the existing experiment API. It does not contain a second generator, evaluator, retrieval pipeline, or policy implementation.

Benchmark output schema version 4 records the complete ranked candidate set at every growth step and the policy's next choice after budget exhaustion. This makes a policy decision auditable: the trace shows actual expansions, while `next_choice` shows where the policy would go next without growing another node.

## Current Policies

| Policy | Selection behavior | What remains eligible |
| --- | --- | --- |
| `breadth_first` | Selects the shallowest unexpanded Master survivor. | Other survivors at that depth, followed by deeper survivors. |
| `tension_first` | Re-ranks the complete Master frontier after every expansion using tension, Branch Novelty, and corpus resonance. | Every lower-ranked unexpanded Master survivor. |
| `consensus_first` | Re-ranks the complete Master frontier using balanced support, Branch Novelty, and corpus resonance. | Every lower-ranked unexpanded Master survivor. |
| `greedy_tension` | Selects the highest-priority Master child of the branch chosen in the previous step. | Only surviving children in that one lineage. |

Tension First and Consensus First are **best-first frontier searches**. They select one node per growth step, but do not discard its siblings. A lower-ranked sibling may be expanded later if it becomes the highest-ranked available candidate while budget remains.

Greedy Tension is a **single-lineage search**. It uses the same priority formula as Tension First, but after choosing a node it considers only that node's Master-surviving children. It never returns to siblings. If the chosen lineage dies, the experiment stops with `lineage_exhausted`, even when other Master branches remain elsewhere in the tree.

Greedy Tension remains outside the original three-policy baseline so that baseline stays reproducible. Include it explicitly when recording a new comparison.

## Evaluator Calibration

Before recording a baseline, run the fixed symmetric calibration against the live model:

```bash
cd gateway_service
poetry run python ../scripts/run_evaluator_calibration.py
```

Calibration version 4 makes 20 evaluator calls. It preserves the original 14 cases: one clear support and one clear contradiction for each rule, plus one neutral case per agent. The six additions check general academic wording, a practical goal without historical direction, and two hypothetical arguments evaluated by both agents: material incentives as sufficient causes and ethical commitments as an independent motive.

Support, contradiction, and targeted boundary scores are matched exactly. The original all-neutral cases still accept any non-negative scores and a `keep` decision, while reporting the observed scores. New boundary cases assert only their listed rule scores and omit `expected_decision`; other rules may legitimately change the overall decision. The paired arguments test each philosophy on the same text without requiring the agents to disagree on every argument.

The loader validates coverage: every rule needs positive and negative cases, and each agent needs at least one all-neutral case. Additional cases are allowed. Calibration uses the production prompts, structured output schema, and backend decision parser, but deliberately omits retrieval snippets so it measures rule interpretation rather than corpus coverage. The hypothetical arguments are not claims about verified historical events.

To keep the current-model results before changing evaluator prompts, run from the repo root:

```bash
mkdir -p benchmarks/results
set -o pipefail
gateway_service/.venv/bin/python scripts/run_evaluator_calibration.py \
  | tee benchmarks/results/calibration-v4-before.log
```

Use a different log filename for subsequent runs. Record the active model and sampling settings from `http://localhost:8002/metadata` and the prompt fingerprint (`shasum -a 256 gateway_service/app/worldview/bonsai_prompts.py`) alongside the log when comparing prompt changes. A failing new boundary case is useful diagnostic evidence; inspect its reasoning before changing the prompt or the expected score.

Every case should pass before a baseline is recorded. This is a consistency check, not a prune quota: the evaluator is never told to target a particular prune or disagreement rate.

### PR 12: Sharper Philosophical Evaluation

Evaluator rules distinguish an actual philosophical commitment from vocabulary that merely sounds compatible:

- Cambridge requires relevant retrieved observations or a specific observable test for empirical support. Missing evidence alone is neutral. A reasoned counterargument can be logical; abstract terms can be precise when their meaning and relationship are delimited.
- Heidelberg requires an explained relationship to a wider whole, purposeful historical development rather than any useful outcome, and an independent role for agency or meaning rather than an ethical label on a material explanation. Local scope, contingency, and material constraints alone are not violations.
- Each rule is scored independently. Reasons put the decisive justification first, within the existing 15-word limit. An implicit conflict can earn `-1`, but evaluators must not invent commitments the candidate does not make.

The Generator, retrieval, schemas, policy formulas, and backend decision rules are unchanged: any `-1` prunes, all-neutral scores keep, and only the backend assigns upstream `skipped` states. This is not a guarantee of philosophical correctness; inspect live reasons as well as calibration scores.

Keep calibration version 4 and the pre-change artifacts fixed. After rebuilding the gateway, compare a root-only run using the same model settings and seeds:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml up -d --build --no-deps gateway_service
python3 scripts/run_bonsai_benchmark.py \
  --policies breadth_first --node-budget 3 --repeats 1 \
  --run-label after-pr12-final --yes
```

The rebuild assumes the other services are already running and leaves their configuration unchanged. The benchmark makes at most 70 LLM calls across ten seeds. Compare rule scores and representative reasons, not a desired pruning rate. Fresh generation can vary even with identical settings, so the fixed calibration is the controlled text comparison; this small run is an integration check, not a policy benchmark. Generator changes and the full multi-policy comparison belong to PR 13.

#### Validation Recorded On 2026-09-07

- `poetry run python -m unittest discover -s tests` from `gateway_service`: 123 tests passed. This includes both agents keeping all-neutral scores and pruning when any individual rule is negative. Error-path log messages during these tests are intentional.
- Fixed calibration: 20/20 cases passed, versus 19/20 before PR 12. The previously failing practical-goal case now receives `Teleological_Purpose=0`. Case texts and expectations were not changed for PR 12.
- Four additional out-of-fixture checks: 3/4 passed. Mixed material/ethical motives, a systemic but reductionist account, and local contingency met their targeted expectations. A valid countercondition was correctly kept, but Cambridge still assigned empirical `+1` instead of `0`, mistaking a conditional explanation for a test. The expected score was not relaxed.
- Final root-only benchmark: 10/10 complete, zero failures, 30 children, 70 LLM calls. Model: Nebius `Qwen/Qwen3-30B-A3B-Instruct-2507`, temperature `0`, top-p `1`. All saved benchmark fingerprints match the pre-change run except the prompt file; the Generator functions within that file are unchanged.

| Measure | Before PR 12 | Final PR 12 run |
| --- | ---: | ---: |
| Cambridge empirical `+1` | 23/30 | 12/30 |
| Cambridge logical `+1` | 29/30 | 30/30 |
| Cambridge semantic `+1` | 30/30 | 29/30 |
| Heidelberg systemic `+1` | 30/30 | 28/30 |
| Heidelberg teleological `+1` | 30/30 | 20/30 |
| Heidelberg anti-reductionism `+1` | 30/30 | 29/30 |
| Kept by both agents | 29/30 | 30/30 |

These results show more neutral scoring, not a resolved over-approval problem. No child was pruned in the final generated sample. Reason inspection still found Heidelberg inferring historical purpose from ordinary consequences and Cambridge being generous about semantic precision. Passing the fixed targeted checks does not validate every other score in those cases or generalize to all generated prose. Do not interpret this small fresh-generation comparison as proof of better philosophical accuracy or tune toward an arbitrary prune quota.

Local, ignored validation artifacts under `benchmarks/results/`:

- Before: `20260907T101538Z_before-pr12/{raw,summary}.json` (preserved).
- Final: `20260907T110039Z_after-pr12-final/{raw,summary}.json`.
- Calibration reasons: `pr12-calibration-20260907-verified.log`.
- Additional checks: `pr12-transfer-checks.py` and `pr12-transfer-20260907-final.log`.

Final prompt SHA-256: `41a91f0d4b17d09194c1fbc2c4446ae2ee05190cb46f570d2053c8d5a88a9d2a`. Calibration fixture SHA-256: `0b299bfa358d20b1d30ebaf3ad79da8fde2b731f956df8a10bffff5e14390873`. Earlier trial artifacts remain separate and do not represent the final rubric.

## Fixed Inputs

`benchmarks/bonsai_seeds.json` contains ten versioned, historically translatable seed theses. The file is frozen benchmark input: editing it changes its SHA-256 fingerprint and creates a different benchmark condition.

Every policy receives:

- the same selected seeds;
- the same node budget;
- the same repetition count;
- the same model and runtime configuration.

LLM output can vary, so one run is useful for smoke testing but not for drawing policy-level conclusions. Use at least three repetitions for a baseline.

## Prerequisites

Start a gateway image containing the experiment endpoints:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml up -d --build gateway_service
```

The runner reads `ADMIN_KEY` and `MODEL_NAME` from the environment or the repo-root `.env`. It never writes those values to output.

## Inspect The Cost First

```bash
python3 scripts/run_bonsai_benchmark.py --dry-run
```

Dry-run mode makes no HTTP or LLM calls. It prints the number of experiments and the maximum generator, evaluator, and total LLM calls. Runs can finish early when no eligible frontier remains. Master-only experiments grow parents both agents kept, so upstream-skipped calls are normally zero; that optimization applies to single-worldview cultivation.

The documented full baseline with ten seeds, three policies, three repetitions, and budget 12 contains 90 experiments and can make up to 2,520 LLM calls. Check the dry-run output before approving it.

## One-Seed Smoke Run

```bash
python3 scripts/run_bonsai_benchmark.py \
  --seed-id education_judgment \
  --policies tension_first \
  --node-budget 3 \
  --repeats 1 \
  --run-label smoke \
  --yes
```

## Baseline Run

```bash
python3 scripts/run_bonsai_benchmark.py \
  --policies breadth_first tension_first consensus_first \
  --node-budget 12 \
  --repeats 3 \
  --run-label baseline \
  --yes
```

Without `--yes`, an interactive terminal asks for confirmation. Non-interactive execution requires `--yes`.

The runner asks the live inference service for its provider, model, and sampling configuration before starting. Bonsai defaults to explicit `temperature=0` and `top_p=1` so a baseline does not depend on changing provider defaults. Override them with `LLM_TEMPERATURE` and `LLM_TOP_P` only when intentionally creating a new benchmark condition. `--model MODEL` is an optional assertion: the run stops if the active model is different. It does not change the model running inside Docker.

Useful controls:

- `--seed-id ID` selects one seed and can be repeated.
- `--policies POLICY ...` accepts a configurable policy list.
- `--node-budget N` requires a positive multiple of three.
- `--experiment-timeout-seconds N` limits each experiment.
- `--output-dir PATH` changes the generated-results location.
- `--model MODEL` verifies the live model name before the first experiment.

The API remains the source of truth for supported policy names. Include `greedy_tension` explicitly when comparing single-lineage search with the original baseline policies.

## Results

Each invocation writes an untracked directory:

```text
benchmarks/results/<UTC timestamp>_<optional label>/
├── raw.json
└── summary.json
```

`raw.json` contains every experiment response, final tree, replayable selection trace, failure, and run condition.

`summary.json` groups results by policy and reports:

- completed and failed run counts;
- incomplete run counts while a checkpoint still contains active work;
- experiment status counts;
- budget-exhausted, frontier-exhausted, and lineage-exhausted counts when present;
- means for every numeric tree metric;
- sample standard deviations when at least two completed samples exist.

Both policy and seed/policy summaries also contain `rule_score_distributions`, calculated directly from saved trees. For each agent and observed rule it reports `sample_count`, `counts`, and `percentages` keyed by `"-1"`, `"0"`, and `"1"`. Percentages use a 0-100 scale. For example, counts of 1, 1, and 2 correspond to 25%, 25%, and 50% across four observations.

These are pooled observations, not averages of per-run percentages: larger trees contribute more evaluations. Only completed runs are included. All generated nodes with completed agent evaluations contribute, including unexpanded leaves and pruned nodes. Roots, pending and skipped evaluations, failed/incomplete runs, and previous failed attempts are excluded. Missing trees or rule scores provide no observations; an empty agent object means no scores were available, not zero-valued scores. Existing means and benchmark schema version 4 remain unchanged; the diagnostic field is additive.

A high `+1` percentage alone does not prove an evaluator is wrong. Inspect representative reasons and realistic calibration cases alongside prune rates, disagreement, and tension. There is no target score distribution.

Existing raw results can be analyzed without running any models or replacing the saved baseline. From the repo root:

```bash
python3 -c 'import json, sys; from scripts.run_bonsai_benchmark import aggregate_results; runs = json.load(open(sys.argv[1]))["runs"]; print(json.dumps({policy: summary["rule_score_distributions"] for policy, summary in aggregate_results(runs).items()}, indent=2))' \
  benchmarks/results/<run-directory>/raw.json
```

The tree metrics include each agent's direct prune rate and their final-decision disagreement rate. Evaluations skipped because an upstream parent was pruned are excluded from these rates.

Branch Novelty measures whether a node develops beyond both its parent and its siblings:

```text
Branch Novelty = sqrt(Parent Divergence x Sibling Divergence)
```

Parent Divergence is the lexical difference between a child and its immediate parent. Sibling Divergence is the difference from its most similar sibling. `average_parent_child_divergence` describes typical vertical development across a tree, while `minimum_parent_child_divergence` exposes its closest parent-child pair. The root is excluded from these two tree-level aggregates.

Generated branches are analytical theses rather than verified historical records. The generator is instructed not to invent quotations, dates, statistics, named people, documented cases, or precise events. Retrieved snippets remain the evaluators' source of empirical grounding.

Every expansion has three structured reasoning roles: a `mechanism` adds a new causal factor, a `consequence` adds a new downstream effect, and a `countercondition` identifies when the parent claim may weaken or fail. The Generator records each branch's concise `new_contribution` with its thesis, making the intended difference available in raw experiment and benchmark output.

Failed runs remain visible but are excluded from numeric means. A sample standard deviation is `null` when only one completed sample exists.

The runner creates both files before the first experiment and replaces them atomically after an experiment starts and after it finishes. An interruption therefore leaves valid JSON containing the completed prefix and, when available, the in-flight experiment ID.

Resume an interrupted run with the original arguments and result directory:

```bash
python3 scripts/run_bonsai_benchmark.py \
  --policies breadth_first tension_first consensus_first \
  --node-budget 12 \
  --repeats 3 \
  --resume benchmarks/results/<run-directory> \
  --yes
```

Completed experiments are skipped. An in-flight experiment is polled if the gateway still holds it; if an in-memory session was lost after a gateway restart, the unfinished case is recreated. Terminal failures remain recorded unless `--retry-failed` is supplied. Retried cases retain a compact attempt history, including the failed attempt's duration and known LLM calls. Resume is rejected when the seed selection, policies, budget, model runtime, or content fingerprints differ.

In addition to tree metrics, schema version 4 reports:

- duration and actual generator/evaluator call counts per experiment;
- average selected tension and priority;
- the percentage of scored selections whose tension was zero;
- expansions by tree depth;
- generated-node budget utilization;
- next-choice priority, alignment gap, agent alignments, and depth in a separate section;
- aggregates by policy and by seed/policy.

Next-choice values do not change selected-node counts, expansion averages, budget utilization, or LLM-call counts. The next-choice node was ranked but never expanded. All evaluated leaves still contribute normally to final tree metrics.

## Reproducibility Metadata

Every result records:

- UTC timestamp and benchmark schema version;
- model name, policies, budget, and repetitions;
- Git commit and whether the worktree had uncommitted changes;
- seed-set SHA-256 fingerprint;
- prompt SHA-256 fingerprint;
- Bonsai engine and metrics implementation fingerprints;
- search-policy implementation SHA-256 fingerprint;
- retrieval implementation and configuration fingerprints;
- Cambridge and Heidelberg BM25 index fingerprints;
- the provider's active model and whether sampling values are explicit or provider defaults.

Matching fingerprints mean those exact file contents were identical. A dirty-worktree flag warns that the Git commit alone is not enough to reconstruct the run.

## Comparing Greedy Tension

Preserve the first baseline directory. Compare Tension First and Greedy Tension with the same seeds, model, budget, and repetitions:

```bash
python3 scripts/run_bonsai_benchmark.py \
  --policies tension_first greedy_tension \
  --node-budget 12 \
  --repeats 3 \
  --run-label tension-comparison \
  --yes
```

The raw traces show whether best-first Tension spreads expansions across siblings while Greedy Tension concentrates growth along one lineage. Maximum Master depth, tension metrics, survivor counts, stop reasons, budget utilization, and LLM calls provide the first quantitative comparison without inventing a single opaque “richness” score.
