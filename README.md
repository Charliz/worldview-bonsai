# Project Bonsai

Project Bonsai, formerly Worldview Lab, is a local-first MVP for a visual Tree of Thoughts experiment. The user acts as a Cultivator: they plant a seed thesis, grow selected nodes into child branches, and apply two historical worldview evaluators to prune the tree.

The project builds on the **Nebius NPC Factory template (GPLv3)** and keeps the useful local infrastructure: FastAPI gateway, model-facing inference service, Docker Compose workflow, curated source packs, and deterministic BM25 retrieval.

## Core Idea

- **Bonsai Engine**: state-machine orchestration for a node-based Tree of Thoughts.
- **Cultivator Loop**: the user chooses one visible node and manually triggers `Grow`.
- **Eager Evaluation**: generated children render as pending while Cambridge and Heidelberg evaluate them in the background.
- **Worldview Pruning**: Cambridge and Heidelberg each return strict JSON AgentEvaluation objects, and the UI reveals survivors or stumps only when the user clicks `Apply Worldviews`.
- **Worldview Lenses**: non-destructive toggles hide rejected nodes with cascading descendant visibility.
- **Policy Experiments**: Breadth, Tension, Consensus, and Greedy Tension can grow separate trees under the same node budget.
- **Reproducible Benchmark**: fixed seeds, repeated runs, raw traces, aggregate metrics, and configuration fingerprints support controlled policy comparisons.
- **Structured Branch Roles**: every growth produces one new mechanism, one consequence, and one countercondition instead of three paraphrases.
- **Parent-Aware Branch Novelty**: each node is compared with both its parent and its closest sibling, making repeated branches measurable.

This is not a chatbot. Product state must flow through Bonsai nodes and edges, not linear message history.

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

AgentEvaluation objects are stored as permanent node data:

```json
{
  "cambridge": {
    "agent_id": "cambridge",
    "decision": "keep",
    "rule": "Logical_Sequencing",
    "evidence_snippet": null,
    "reason": "The claim follows cautiously from the retrieved context."
  },
  "heidelberg": {
    "agent_id": "heidelberg",
    "decision": "prune",
    "rule": "Anti_Reductionism",
    "evidence_snippet": null,
    "reason": "It reduces social formation to material mechanism."
  }
}
```

`skipped` is assigned only by the backend when an upstream parent was already pruned for that agent.

Grow responses include a generator status:

```json
{
  "status": "success",
  "error_message": null,
  "created_node_ids": ["node_..."]
}
```

If the seed relies on unmappable post-1950 digital technology, `status` may be `anachronism_error`, `created_node_ids` will be empty, and the root thesis remains unchanged.

## Retrieval

Retrieval goes through `RetrievalStore`; the current implementation is deterministic BM25 using `rank_bm25` over prebuilt chunk caches:

- `packs/cambridge_1820_1914/index/chunks.json`
- `packs/heidelberg_1840_1914/index/chunks.json`

For Bonsai evaluation, BM25 first retrieves broader raw chunks. Generated child nodes carry `bm25_keywords` translated into 19th-century terminology, and the backend uses those keywords for historical search instead of the raw display text. The Bonsai retrieval layer then extracts and ranks short source snippets from those chunks before the evaluator sees them. Agents return `AgentEvaluation.evidence_snippet` only when the source snippet directly supports or refutes the candidate thesis; otherwise `evidence_snippet` should be `null`.

Cambridge and Heidelberg evaluators are grounded in their own packs. The retrieval abstraction is intentionally preserved for a later RAPTOR or semantic retrieval backend.

Generated nodes are analytical theses, not verified historical records. The generator is instructed to avoid invented quotations, dates, statistics, named people, documented cases, and precise events. Evaluators use retrieved snippets for empirical grounding and must not repeat unsupported historical details as established facts.

Each successful Generator response contains exactly one `mechanism`, one `consequence`, and one `countercondition` branch. Every child also identifies its `new_contribution` before expressing the complete thesis. This structured contract makes distinct reasoning directions explicit without adding another model call.

Branch Novelty combines two deterministic lexical measurements:

```text
Branch Novelty = sqrt(Parent Divergence x Sibling Divergence)
```

Parent Divergence measures difference from the immediate parent. Sibling Divergence measures difference from the most similar sibling. The tree analysis also reports average and minimum parent-child divergence so repeated reasoning can be tracked across benchmark runs.

## Local Run

1. Create a local env file:

```bash
cp .env.example .env
```

1. Set required values in `.env`:

- `ADMIN_KEY`
- `OPENAI_API_KEY` or `CLIENT_NAME=nebius` plus `NEBIUS_API_KEY`
- optional `MODEL_NAME`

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
