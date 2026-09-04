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

The calibration makes 14 evaluator calls: one clear support and one clear contradiction for each Cambridge and Heidelberg rule, plus one neutral case per agent. Support and contradiction scores are matched exactly. Neutral cases pass with any non-negative scores and a `keep` decision, while still reporting the observed scores. It uses the production prompts, structured output schema, and backend decision parser, but deliberately omits retrieval snippets so it measures rule interpretation rather than corpus coverage.

Every case should pass before a baseline is recorded. This is a consistency check, not a prune quota: the evaluator is never told to target a particular prune or disagreement rate.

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

Dry-run mode makes no HTTP or LLM calls. It prints the number of experiments and the maximum generator, evaluator, and total LLM calls. Actual evaluator calls may be lower because upstream pruning skips work.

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
