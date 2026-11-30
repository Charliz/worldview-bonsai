# Project Bonsai

Project Bonsai, formerly Worldview Lab, is a local-first MVP for a visual Tree of Thoughts experiment. The user acts as a Cultivator: they plant a seed thesis, grow selected nodes into child branches, and apply two historical worldview evaluators to prune the tree.

The project builds on the **Nebius NPC Factory template (GPLv3)** and keeps the useful local infrastructure: FastAPI gateway, model-facing inference service, Docker Compose workflow, curated source packs, and deterministic BM25 retrieval.

## Core Idea

- **Bonsai Engine**: state-machine orchestration for a node-based Tree of Thoughts.
- **Cultivator Loop**: the user chooses one visible node and manually triggers `Grow`.
- **Cultivator Candidate Pool**: Grow prepares six candidates, evaluates them, and selects one developing, one challenging, and one boundary argument. The three children stay pending until Apply Worldviews; their evaluations are reused. Automated experiments retain the existing three-child eager-evaluation flow.
- **Worldview Pruning**: Cambridge and Heidelberg each return a structured stance and explanation, and the UI reveals survivors or stumps only when the user clicks `Apply Worldviews`.
- **Worldview Lenses**: non-destructive toggles hide rejected nodes with cascading descendant visibility.
- **Worldview Map**: each revealed thesis with both scores is plotted by Cambridge alignment (horizontal) and Heidelberg alignment (vertical). The diagonal marks equal scores; diamonds mark different keep/prune decisions. Select a point to read both explanations in the Inspector.
- **Policy Experiments**: Breadth, Tension, Consensus, and Greedy Tension can grow separate trees under the same node budget.
- **Reproducible Benchmark**: fixed seeds, repeated runs, raw traces, aggregate metrics, and configuration fingerprints support controlled policy comparisons.
- **Competing Arguments**: each growth develops supporting, challenging, and qualifying positions, guided by shared NPC worldview profiles.
- **Parent-Aware Branch Novelty**: each node is compared with both its parent and its closest sibling, making repeated branches measurable.

This is not a chatbot. Product state must flow through Bonsai nodes and edges, not linear message history.

For checks against reviewed reference labels using the current Cultivator profiles,
see [Persona validation](docs/persona_validation.md). One runner handles both
single-NPC datasets and shared trade-offs. Saved benchmark reports remain local
and unchanged.

The [NPC principle study](docs/npc_principles_study.md) ranks 30 candidate
principles and selects [eight weighted principles per NPC](docs/npc_principle_weights.md).
Evaluators now return compact principle ratings alongside their overall stance
in the same request. The backend stores `worldview_alignment` as
`0.5 + (supported_weight - opposed_weight) / 2`, plus `principle_coverage` and
the `principle_annotation` containing eight ratings and explicit redundancy groups.
Individual principle ratings do not require quotes or evidence references.
Ratings use an ID-to-number map, for example `"readings": {"P01": 1, "P02": 0, ...}`:
`1` supports, `0` not addressed, `-1` opposes. All eight IDs are required.
NPC explanations are requested as one sentence of at most 25 words.
Each NPC batch shares the parent and unique source snippets once, with candidate-specific
snippet references and retrieval scores. Responses request compact JSON and the shortest
decisive stance quote (ideally 8-15 words); the existing 40-word validation limit remains.
The overall stance still has its existing quote check. Explicitly redundant ratings count
once; no addressed principles means no alignment score. Stance still controls
pruning: only `oppose` prunes. The Inspector shows stance separately from weighted
worldview alignment. Policies use the stored alignment scores without more model calls:

- Tension and Greedy Tension: `0.60 * abs(Cambridge - Heidelberg) + 0.25 * novelty + 0.15 * resonance`.
- Consensus: `0.60 * min(Cambridge, Heidelberg) + 0.25 * novelty + 0.15 * resonance`.
- Breadth: shallowest eligible node, then tree order; no numeric priority.

Automatic policies still expand only unexpanded Master survivors. Missing alignment
from either NPC leaves priority unscored: scored branches rank first, then unscored
branches follow depth and tree order. Greedy Tension stays within its active parent's
children. Numeric ties use depth then tree order (tree order within Greedy siblings).
Tree tension statistics use the same 0-1 alignment gap, excluding missing pairs.
Experiment priorities and their formula inputs are captured when ranked; the Inspector
labels selected snapshots "Priority when selected" instead of recalculating history.

Rebuild the gateway and start a new tree after this response-schema change.
There is no migration for old evaluations. The formula, catalogue, and annotation
instructions are shared by live evaluation and the offline trial.

The [bounded principle evaluator trial](docs/npc_principles_study.md#bounded-evaluator-trial)
is offline by default. `--run` makes at most 24 calls and saves annotation
comparisons, scores, and timing under `benchmarks/results/`.

### Testing Candidate-Pool Growth

Rebuild the gateway from the repository root:

```bash
docker compose -f docker-compose.minimal.yaml up -d --build gateway_service
```

In Cultivate, start a new tree. Grow returns immediately with a background operation.
Three loading branches show generation and evaluation progress while the existing
tree stays visible. Edges animate during preparation and become solid when the
selected children appear. Node colors stay neutral until Apply Worldviews.
The viewer fits once when the loading branches appear;
after that, your zoom and pan are preserved through completion, failure, and Apply
Worldviews. Fit Entire Tree remains available when you need it.
Click Apply Worldviews to reveal decisions, then grow a kept leaf for two or
three levels. Compare the Cambridge and Heidelberg lenses. Experiment mode and
its search policies are unchanged; its older profiles are not directly comparable
with the new Cultivator profiles yet.

Each successful expansion uses one generation plus two concurrent NPC batch
requests (three calls total, or two when only one NPC follows the parent). Each NPC
judges all six candidates independently, with per-candidate context and quote checks.
The batch output budget is 4,000 tokens for six short judgments. There are no automatic retries
for this flow. Failed preparation leaves the branch unexpanded and retryable;
retrying starts a new paid attempt. Repeated requests while a batch is running reuse
that operation. Progress shows which NPC is evaluating or complete, not simulated
per-candidate progress. A malformed batch leaves the tree unchanged and retryable.
LLM call metrics include discarded candidates
and failed attempts. Disagreement and pruning metrics describe visible nodes only.

The full pool, evaluations, selection, selected-node mapping, and generation/evaluation
durations (`generation_seconds`, `evaluation_seconds`, and per-NPC `agent_seconds`) are retained in
`candidate_pool_runs` on the tree GET response for development review. These records
are in-memory like the rest of the tree and disappear when the gateway restarts.
Cultivator uses the validated profiles in
`gateway_service/app/worldview/cultivator_profiles.json` and the existing BM25
retrieval/evaluation pipeline. Evaluations can receive retrieved historical context;
role labels are not sent to evaluators.

## Components

- **gateway_service**
  FastAPI app for sessions, Bonsai tree state, grow/evaluation orchestration, retrieval, flavor reads, auth, metrics, and middleware.
- **inference_service**
  FastAPI service that forwards structured model requests to OpenAI or Nebius-compatible APIs.
- **frontend**
  Next.js UI using React Flow and dagre for a visual DAG.
- **packs/**
  Curated Cambridge and Heidelberg source packs with prebuilt BM25 chunk indexes.
- **postgres + redis**
  Included in the local stack. Bonsai tree state is currently in-memory for the MVP.

## API

Public MVP endpoints:

- `GET /health`
- `GET /packs`
- `POST /sessions`
- `GET /sessions/{session_id}/artifacts`
- `POST /sessions/{session_id}/bonsai/trees`
- `GET /sessions/{session_id}/bonsai/trees/{tree_id}`
- `POST /sessions/{session_id}/bonsai/trees/{tree_id}/nodes/{node_id}/grow`
- `GET /sessions/{session_id}/bonsai/trees/{tree_id}/analysis`
- `GET /sessions/{session_id}/bonsai/trees/{tree_id}/analysis/suggestion`
- `POST /sessions/{session_id}/bonsai/experiments`
- `GET /sessions/{session_id}/bonsai/experiments/{experiment_id}`
- `POST /sessions/{session_id}/bonsai/trees/{tree_id}/nodes/{node_id}/flavor`

Create a tree:

```json
{
  "seed_thesis": "A society reveals itself through how it educates citizens."
}
```

Agent evaluations are stored as permanent node data. The model returns only
`stance`, `candidate_basis`, and `reason`; the backend derives the other fields:

```json
{
  "agent_id": "cambridge",
  "decision": "keep",
  "stance": "undecided",
  "candidate_basis": "",
  "grounding_corrected": false,
  "alignment_score": 0,
  "corpus_resonance": 0,
  "reason": "This claim does not establish a position on intellectual inquiry."
}
```

Support maps to +1, undecided to 0, and opposition to -1. Only opposition prunes.
A kept branch is not necessarily endorsed. `skipped` is assigned only by the
backend after an upstream rejection; it has no stance, alignment, or resonance.
The backend verifies that a definite stance quotes the candidate, and converts
missing or mismatched quotes to undecided with `grounding_corrected=true`.
This checks attribution, not philosophical correctness.

Cultivator Grow returns HTTP 202 with the tree and a `growth_operation`:

```json
{
  "growth_operation": {
    "operation_id": "...",
    "parent_id": "node_parent",
    "node_ids": ["node_a", "node_b", "node_c"],
    "status": "generating",
    "completed": 0,
    "total": 2,
    "agent_status": {},
    "error": null
  }
}
```

Poll the tree GET endpoint for `generating`, `evaluating`, `complete`, or `failed`.
The reserved node IDs become real nodes only on success. Failed operations include
an error and leave the existing tree intact. No additional worker or queue service
is required; operations share the gateway's existing in-memory lifetime. A gateway
restart loses both the tree and its operation. Automated experiments retain their
existing generator status and anachronism handling.

## Retrieval

Retrieval goes through `RetrievalStore`; the current implementation is deterministic BM25 using `rank_bm25` over prebuilt chunk caches:

- `packs/cambridge_1820_1914/index/chunks.json`
- `packs/heidelberg_1840_1914/index/chunks.json`

BM25 retrieves context using generated keywords, then selects relevant snippets.
The existing pipeline is unchanged. Empty retrieval is acceptable. A loosely
related passage must never be treated as proof, and absence of evidence is not opposition.

Stable NPC profiles in `bonsai_prompts.py` guide both generation and evaluation.
They are interpretive characters informed by the curated Cambridge examination
and Heidelberg student-freedom artifacts, not representatives of every historical thinker.
Retrieved text supports specific details; it does not redefine these commitments.
When a judgment depends on an unresolved factual claim, the evaluator is instructed
to remain undecided. Analytical arguments do not need a matching historical example.

The Generator receives the original seed and immediate parent. Each success returns
one `supports`, one `challenges`, and one `qualifies` child, with plain text,
a distinct `new_contribution`, and keywords. It must not invent facts, assign
branches to NPCs, or target a pruning rate. Modern topics use explicit historical
analogies when possible. There is no mandatory mechanism/consequence classification.

Branch Novelty combines two deterministic lexical measurements:

```text
Branch Novelty = sqrt(Parent Divergence x Sibling Divergence)
```

Parent Divergence measures difference from the immediate parent. Sibling Divergence measures difference from the most similar sibling. The tree analysis also reports average and minimum parent-child divergence as lexical diagnostics. Different words do not prove different reasoning.

## Local Run

1. Create a local env file:

```bash
cp .env.example .env
```

1. Set required values in `.env`:

- `ADMIN_KEY`
- `OPENAI_API_KEY`, or a provider-specific key for Nebius (`CLIENT_NAME=nebius`, `NEBIUS_API_KEY`) or DeepInfra
- optional `MODEL_NAME`

For DeepInfra, set these values in the repository-root `.env`. Generation and evaluation use the same model:

```dotenv
CLIENT_NAME=deepinfra
DEEPINFRA_API_KEY=your-deepinfra-api-key
MODEL_NAME=Qwen/Qwen3-235B-A22B-Instruct-2507
LLM_REASONING_EFFORT=
```

Apply the settings with `docker compose -f docker-compose.minimal.yaml up -d --build inference_service`.
Check the configured provider and model with `curl -fsS http://localhost:8002/metadata`.

1. Rebuild retrieval indexes:

```bash
python3 scripts/rebuild_indexes.py
```

1. Start the minimal stack:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml up -d --build
```

1. Verify services:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml ps
```

1. Run the frontend:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

## Smoke Test

See `docs/demo.md` or run:

```bash
scripts/demo_worldview_lab.sh
```

The script creates a session, plants a Bonsai seed thesis, grows the root node, and polls the tree until eager evaluation resolves.

## Reproducible Benchmarks

Inspect the benchmark matrix and maximum LLM-call count without contacting the gateway:

```bash
python3 scripts/run_bonsai_benchmark.py --dry-run
```

Run a small API smoke benchmark:

```bash
python3 scripts/run_bonsai_benchmark.py \
  --seed-id education_judgment \
  --policies tension_first \
  --node-budget 3 \
  --repeats 1 \
  --run-label smoke \
  --yes
```

Generated results are written under ignored `benchmarks/results/`. See [docs/bonsai_experiments.md](docs/bonsai_experiments.md) for the full baseline protocol, policy semantics, output fields, and cost warning.

After validating the original baseline, compare global and single-lineage tension search under matched conditions:

```bash
python3 scripts/run_bonsai_benchmark.py \
  --policies tension_first greedy_tension \
  --node-budget 12 \
  --repeats 3 \
  --run-label tension-comparison \
  --yes
```

## Validation

```bash
python3 scripts/rebuild_indexes.py
python3 scripts/run_bonsai_benchmark.py --dry-run
cd gateway_service && poetry run python -m unittest discover -s tests
cd frontend && npm run typecheck && npm run lint
```

## Limitations

- Bonsai state is in-memory and resets on gateway restart.
- Generation and evaluation depend on the configured inference provider.
- React Flow visualization is an MVP DAG view, not a full experiment analytics dashboard.
- Flavor text is manually triggered from the inspector and never blocks grow/evaluation.

## Attribution & License

This project is built on top of the Nebius NPC Factory template and remains under GPLv3.

- License: see [LICENSE](LICENSE)
