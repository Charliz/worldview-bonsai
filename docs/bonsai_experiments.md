# Reproducible Bonsai Experiments

The Bonsai benchmark runs the same fixed seed theses through multiple search policies under the same node budget. It records raw trees and traces, then calculates aggregate policy metrics across repeated runs.

The benchmark uses the existing experiment API. It does not contain a second generator, evaluator, retrieval pipeline, or policy implementation.

Benchmark version 6 uses the shared six-candidate growth pipeline. The trace records the ranked eligible parents at every step; `next_choice` shows where the policy would go after budget exhaustion without growing another node. Start a new benchmark rather than resuming an older run.

## Current Policies

`master_survivor` means both characters kept the node. Each may support it or remain undecided. After the seed, only unexpanded branches kept by both are eligible for automatic growth.

| Policy | Selection behavior | What remains eligible |
| --- | --- | --- |
| `breadth_first` | Selects the shallowest unexpanded branch kept by both. | Other survivors at that depth, followed by deeper survivors. |
| `tension_first` | Re-ranks the full set of eligible branches after every expansion using the alignment gap, branch novelty, and corpus resonance. | Every lower-ranked unexpanded branch kept by both. |
| `consensus_first` | Re-ranks the full set of eligible branches using the lower of the two alignment scores, branch novelty, and corpus resonance. | Every lower-ranked unexpanded branch kept by both. |
| `greedy_tension` | Uses the same ranking as Tension First, but considers only children of the branch it just grew. | Only children kept by both characters. If none are eligible, it stops, even if other branches elsewhere in the tree could still grow. |

Tension First and Consensus First are **best-first frontier searches**. They select one node per growth step, but do not discard its siblings. A lower-ranked sibling may be expanded later if it becomes the highest-ranked available candidate while budget remains.

Greedy Tension is a **single-lineage search**. It uses the same priority formula as Tension First, but after choosing a node it considers only that node's children kept by both characters. It never returns to siblings. If the chosen lineage dies, the experiment stops with `lineage_exhausted`, even when other eligible branches remain elsewhere in the tree.

Greedy Tension remains outside the original three-policy baseline so that baseline stays reproducible. Include it explicitly when recording a new comparison.

## Evaluator Calibration

Calibration, persona validation, and the evaluator trials call inference directly.
For those scripts only, start the backend with the loopback-only research override
from the repository root:

```sh
docker compose -f docker-compose.minimal.yaml -f docker-compose.research.yaml up -d --build
```

The normal quickstart does not expose inference to the host. Return to the
quickstart command after running the scripts to remove the port binding.

Calibration version 12 diagnoses one stance per NPC
(`support`, `undecided`, `oppose`) rather than the superseded six rule scores.
The cases include casual claims, reported views, constrained agency, unsupported
historical assertions, and empty or irrelevant retrieval. Expectations are fixed
before running the model. They are reference judgments, not an objective answer key.
Matching a fixture does not establish general accuracy.

The historical cases separate unverified claims from faulty reasoning. The two
historical reform claims are test inputs, not verified historical facts. With no
supporting evidence supplied, their expected stance remains `undecided`.

Version 12 also checks descriptions of manipulation, conditional loss of agency,
and influence without total denial. These explicit boundary cases complement,
but do not replace, review of the less explicit theses saved in smoke benchmarks.
Evaluator input does not include debate-position labels; generation and the UI
retain the `supports`, `challenges`, and `qualifies` positions.

Keep these former inputs for manual reasoning review, not strict uncertainty checks:
- Cambridge: "Because every student at Cambridge in 1842 passed exactly the same examination, those results prove that access was equal."
- Heidelberg: "Because every Heidelberg student in 1841 freely chose every course, this proves that the institution guaranteed independent learning."

An NPC can question those conclusions independently of whether the historical
premises are true. They therefore do not have a fixed expected uncertainty verdict.

From `gateway_service/`:

```bash
poetry run python ../scripts/run_evaluator_calibration.py --output ../benchmarks/results/worldview-calibration.json
```

This makes one evaluator request per case and saves judgments for manual review. Use a new output
filename for each comparison. Inspect reasons and quoted bases as well as verdicts.
Support is +1, undecided 0, opposition -1. Only opposition prunes; undecided is
eligible, not endorsed. A missing or mismatched definite quote is corrected to
undecided and recorded as a grounding correction.

The report separates three outcomes:
- `PASS`: matches the expected judgment without a quote correction.
- `REVIEW`: a valid judgment differs from the expectation, or a quote was corrected.
- `ERROR`: execution failed or the response violated the evaluation contract.

Saved results retain the expected case, returned evaluation, `status`, `mismatches`,
`errors`, and `grounding_corrected`. Quote corrections remain visible even when the
corrected stance matches the expectation; they are not evidence of sound reasoning.
Exit code 0 means technical completion, including runs with `REVIEW` outcomes.
Exit code 1 means a configuration or technical failure. Review the summary, not
just the exit code. Deterministic scoring, pruning, and schema tests remain strict.

For a controlled comparison on saved arguments, prepare a calibration-format JSON
with the saved parent/child text and fixed expected stances; pass it with `--file`.
Include all three stances for each NPC. This evaluates existing text without
regenerating a tree. Use it for focused diagnosis, not repeated prompt tuning until
every subjective expectation matches. Preserve the original expectations and results.

Run local checks first:

```bash
poetry run python -m unittest discover -s tests
```

Then, from the repository root, rebuild the gateway after updating the contract:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml up -d --build --no-deps gateway_service
```

Restart the frontend after frontend changes. When changing the API contract, create
a new tree and benchmark run; this pre-release MVP does not migrate older contracts.

In both modes an expansion generates six candidates in one call, evaluates them
with one batch request per active NPC, and publishes three children. Only the
published children count toward the node budget. An NPC that
pruned a branch skips its descendants; automated policies consider only branches
kept by both. There is no pruning quota.

## Bounded MVP Acceptance

After local tests pass, run one small check with a fixed model and node budget:
- Three fixed seeds using one policy, one repetition, and 12 generated nodes per tree.
- Two casual seeds entered in Cultivator, with at most two expansions each, such as
  "School should help people think for themselves" and "Working hard should pay off."

Review completed runs for readable, meaningfully different branches; understandable
NPC interpretations; and visible differences between worldview lenses where the ideas
warrant them. Inspect a few support, undecided, and oppose judgments, not every sentence.
Check that pruning follows the returned stance, upstream skips preserve connected
trees, and growth stops for the recorded budget or eligibility reason.
Check zoom, selection, Apply Worldviews, and the expanded viewer without state loss.

Record pruning, disagreement, shared survival, depth, stop reasons, and latency/call
counts as observations, not quotas. A debatable interpretation alone is not a launch
blocker; broken contracts, state loss, or repeated invented claims need attention.
Live checks incur model calls and are separate from local tests.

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

Dry-run mode makes no HTTP or LLM calls. It prints the number of experiments and the maximum generator, evaluator, and total LLM calls. Runs can finish early when no eligible frontier remains. Experiments grow parents both characters kept, so upstream-skipped calls are normally zero; that optimization applies to single-worldview cultivation.

The documented full baseline with ten seeds, three policies, three repetitions, and budget 12 contains 90 experiments and can make up to 1,080 LLM calls. Use the dry run to check the call budget before starting.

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

Both policy and seed/policy summaries include `stance_distributions`: counts of
support, undecided, and oppose, plus `grounding_corrections`. Only completed
evaluations in completed runs count; roots, skipped, and pending nodes do not.
An empty sample is not a neutral vote. Inspect these alongside pruning and actual
reasons, rather than targeting a fixed distribution.

### Lexical Diagnostics

```text
Branch Novelty = sqrt(Parent Divergence x Sibling Divergence)
```

Parent Divergence is the lexical difference between a child and its immediate parent. Sibling Divergence is the difference from its most similar sibling. `average_parent_child_divergence` describes typical vertical development across a tree, while `minimum_parent_child_divergence` exposes its closest parent-child pair. The root is excluded from these two tree-level aggregates.

Generated branches are analytical theses rather than verified historical records. The generator is instructed not to invent quotations, dates, statistics, named people, documented cases, or precise events. Retrieved snippets remain the evaluators' source of empirical grounding.

Every expansion has three siblings taking `supports`, `challenges`, and `qualifies` positions on one shared claim. The Generator records each child's debate position and concise `new_contribution` with its thesis. These describe its intended addition to the discussion; lexical divergence alone does not prove that its reasoning is new.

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

In addition to tree metrics, the benchmark reports:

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

The raw traces show whether best-first Tension spreads expansions across siblings while Greedy Tension concentrates growth along one lineage. Maximum depth reached by a branch kept by both, tension metrics, survivor counts, stop reasons, budget utilization, and LLM calls provide the first quantitative comparison without inventing a single opaque “richness” score.
