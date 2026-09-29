# Historical Experiment: Paired Evaluation

This trial predates the current Cultivator profiles and batch evaluator. Its
configuration and commands are retained for historical reference, not as the
current validation workflow. See [persona validation](persona_validation.md).

This is an isolated experiment, not a production rollout. Production generation,
personas, evaluation, pruning, API contracts, and UI are unchanged. Do not rebuild
the gateway or inference service just to run this script against an already running
inference service. No new model or infrastructure dependency is introduced.

## Persona contract

`benchmarks/paired_evaluator_trial.json` is the trial's single source of truth.
Cambridge prioritizes shared standards, demonstrated competence, and accountable
judgment, accepting some constraints on choice. Heidelberg prioritizes self-directed
development and agency, accepting less uniform outcomes. Neither is required to
reject everything the other supports. Neither rejects casual language, intuition,
institutions, or constraints just because they are mentioned.

These are fictionalized priorities informed by the existing sources, not claims
about every historical student or a comprehensive history of either institution:
- `packs/cambridge_1820_1914/artifacts/cambridge_built_for_the_few.yaml`: examination
  rigor and selection, including the source's criticism of effects on average learners.
- `packs/heidelberg_1840_1914/artifacts/heidelberg_dangerous_freedom.yaml`: freedom,
  self-development, and the acknowledged risk of failure.

Support means agreement with a claim's priorities; opposition means conflict with
that claim, not condemnation of its subject matter. Undecided means an absent,
mixed, or unresolved relationship. Descriptive or conditional phrasing does not
automatically imply neutrality: it may still make a philosophical commitment.
Describing coercion is not advocating coercion. A challenge to the parent is valid.

## Comparison

There are 12 fixed theses. Five are copied unchanged, with parent, node provenance,
and keywords, from the original smoke benchmark. They do not need the ignored raw
benchmark file to run. The rest cover two explicit trade-offs, shared support,
shared opposition, neutrality, and two casual versions of the trade-offs.

Both agents evaluate every thesis: 24 isolated requests versus 12 paired requests,
36 total calls in a first pass. All agents are eligible in this trial; upstream
skipping and production orchestration are outside this trial's scope.

Both variants use the same revised profiles and judgment rules. The isolated
variant sees only its own profile/context; the paired variant sees both, explicitly
labeled. This measures the combined effect of joint context and paired output,
not an isolated effect of JSON formatting. BM25 retrieval runs once per case/agent;
both variants reuse the same excerpts. No role label is sent to either evaluator.

The runner uses the normal inference client and backend quote validation. It saves
contract, fingerprints, model/sampling metadata, exact requests, raw replies, parsed
judgments, corrections, and request durations. Both modes use the same 2,000-token
limit; an inadequate paired budget is a failed trial, not silently retried.

Calls are sequential for bounded diagnostics; request-time sums are not comparable
to the current parallel production wall time. Fewer requests do not prove lower
cost or latency. No provider token-cost estimate is claimed by this runner.

## Exact workflow

From the repository root, enter the gateway environment:

```bash
cd gateway_service
```

1. Optional local verification (no model calls):

```bash
poetry run python -m unittest discover -s tests -p test_paired_evaluator_trial.py
poetry run python ../scripts/run_paired_evaluator_trial.py
```

The runner defaults to dry-run: it retrieves context and saves the planned requests,
but does not contact the inference service. Inspect that report before spending calls.

2. Run the first live comparison, with your intended model already configured:

```bash
poetry run python ../scripts/run_paired_evaluator_trial.py --run --output ../benchmarks/results/persona-paired-trial-1.json
```

This makes at most 36 model calls and stops on the first inference, truncation, or
schema error. Outputs are never overwritten; use a new filename if one exists.
The inference URL defaults to `http://localhost:8002`; `INFERENCE_SERVICE_URL` and
`WORLDVIEW_HTTP_TIMEOUT_SECONDS` can override connection settings.

3. Review `summary` AND each judgment's reason. Share the saved result for review.
Do not automatically run confirmation. The script's `review_reasons_before_confirmation`
is only a numeric precheck, not an acceptance verdict. Require:
- Clear description/endorsement and influence/denial errors absent on the original cases.
- Opposition, shared agreement, neutrality, and casual-language controls correct.
- Trade-off disagreement explained by genuine different priorities, not invented claims.
- No unmatched quote silently counted as a pass, even if corrected to expected undecided.
- A reason to prefer pairing over isolated evaluation; if both are equally sound,
  weigh request reduction against measured latency/cost and integration complexity.

The apprenticeship case is explicitly advisory because disagreement is philosophically
debatable. Its expected outcomes are still reported, not silently changed or dropped.
No target rate of disagreement, pruning, or minority shared-support is imposed.

4. Only after a passing first run AND manual approval, repeat unchanged once:

```bash
poetry run python ../scripts/run_paired_evaluator_trial.py --run --confirm-from ../benchmarks/results/persona-paired-trial-1.json --review-approved --output ../benchmarks/results/persona-paired-trial-confirmation.json
```

Confirmation reuses saved requests and rejects changed runtime, code, contract, or
indexes. It cannot be chained from another confirmation. Stop after this repeat:
at most 72 calls across the two passes. A failed first pass gets no repeat or tuning
within this PR. Do not reinterpret failure as permission to rewrite the fixed cases.

5. If the quality improvement repeats, approve PR 2 production integration, followed
by PR 3 UI framing and generation validation. If not, retain current production and
record no-go. A small selected fixture set does not establish general accuracy,
tree diversity, or historical truth. No automatic rollout is performed.
