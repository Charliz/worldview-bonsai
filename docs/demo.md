## Project Bonsai End-to-End Demo

### Prerequisites

- Repo-root `.env` exists and contains a placeholder-free local `ADMIN_KEY`.
- Minimal local stack is running: `postgres`, `redis`, `inference_service`, `gateway_service`.
- Retrieval indexes are built:
  - `packs/cambridge_1820_1914/index/chunks.json`
  - `packs/heidelberg_1840_1914/index/chunks.json`
- Gateway is reachable at `http://localhost:8001`.

Set the admin header value from `.env`:

```bash
ADMIN_KEY_VALUE=$(grep '^ADMIN_KEY=' .env | cut -d= -f2-)
```

### 1. Health And Packs

```bash
curl -sS http://localhost:8001/health
curl -sS http://localhost:8001/packs
```

Expected:

- `/health` returns `{"status":"ok"}`
- `/packs` includes `cambridge_1820_1914` and `heidelberg_1840_1914`

### 2. Create Session

```bash
SESSION_JSON=$(curl -sS -X POST http://localhost:8001/sessions \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"npc_ids":["cambridge","heidelberg"]}')

SESSION_ID=$(echo "$SESSION_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
echo "$SESSION_ID"
```

Expected:

- Response includes a non-empty `session_id`.
- `npc_ids` is `["cambridge","heidelberg"]`.

### 3. Create Bonsai Tree

```bash
TREE_JSON=$(curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/bonsai/trees" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"seed_thesis":"A society reveals itself through how it educates citizens."}')

TREE_ID=$(echo "$TREE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tree_id"])')
ROOT_ID=$(echo "$TREE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["root_node_id"])')
echo "$TREE_ID"
echo "$ROOT_ID"
```

Expected:

- Response contains one root node.
- `evaluation_status` is `idle`.

### 4. Grow Root Node

```bash
GROW_JSON=$(curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}/nodes/${ROOT_ID}/grow" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json")

echo "$GROW_JSON"
```

Expected:

- Response contains `created_node_ids`.
- Response `status` is `success`, or `anachronism_error` with no created nodes if the seed needs reframing.
- New child nodes have `evaluations.cambridge=null` and `evaluations.heidelberg=null`.
- `evaluation_status` is usually `evaluating`.

### 5. Poll Until Eager Evaluation Resolves

```bash
for _ in 1 2 3 4 5 6 7 8 9 10; do
  TREE_JSON=$(curl -sS -X GET "http://localhost:8001/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}" \
    -H "Authorization: ${ADMIN_KEY_VALUE}")
  STATUS=$(echo "$TREE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["evaluation_status"])')
  echo "evaluation_status=${STATUS}"
  if [ "$STATUS" != "evaluating" ]; then
    break
  fi
  sleep 2
done

echo "$TREE_JSON"
```

Expected:

- Final status is `complete` or `failed`.
- On `complete`, child nodes contain strict JSON AgentEvaluation objects for both agents.
- Generated child nodes carry 19th-century `bm25_keywords`; BM25 retrieves raw chunks from those keywords, Bonsai selects short source snippets, and empty or weak matches are acceptable. Inspect the stance and reason; missing historical support must not be presented as verified fact.
- On upstream pruning, descendants may receive `skipped` for that agent without an LLM call.

### 6. Optional Flavor Read

```bash
NODE_ID=$(echo "$GROW_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["created_node_ids"][0])')

curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}/nodes/${NODE_ID}/flavor" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json"
```

Expected:

- Response includes `cambridge`, `heidelberg`, and `moderator`.
- This request does not change tree state.

### 7. Frontend Smoke

```bash
cd frontend
npm run dev
```

Open `http://localhost:3000`.

Expected:

- Planting a seed creates the root node.
- Selecting a green node and clicking `Grow` adds pending child nodes.
- `Apply Worldviews` remains disabled while background evaluation is unresolved.
- After evaluation completes, applying worldviews turns survivors green and rejected branches into gray stumps.
- Cambridge, Heidelberg, and Master Bonsai lenses hide rejected branches with cascading descendant visibility.

### 8. Experiment And Benchmark Smoke

In the frontend, switch from `Cultivate` to `Experiment`, choose a ready-made seed, select a policy, set a node budget, and run the experiment. The progress view separates Sprouting from Evaluating and records every selected branch. Greedy Tension follows one selected lineage and reports `Lineage exhausted` if that line has no Master-surviving child. When the budget is exhausted, the graph marks the next policy choice without growing it; click any node to see its Priority and Policy status in the Inspector.

The Inspector reports Parent Divergence, Sibling Divergence, and their combined Branch Novelty for each generated node. Expand the tree metrics to see average and minimum parent-child divergence for the complete run. Low values identify branches that may be repeating earlier reasoning.

Each growth creates one mechanism, one consequence, and one countercondition branch. The siblings also take supporting, challenging, and qualifying positions on one shared claim. Branch roles and debate positions are independent, and both are retained with the concise `new_contribution` in the tree API and benchmark output without adding another LLM call.

Before running a scripted benchmark, inspect its size and maximum LLM-call count:

```bash
python3 scripts/run_bonsai_benchmark.py --dry-run \
  --seed-id education_judgment \
  --policies breadth_first tension_first consensus_first \
  --node-budget 3
```

This dry run does not contact the gateway. See `docs/bonsai_experiments.md` for the one-seed API smoke command and complete repeated-run protocol.

To compare global Tension First with lineage-bound Greedy Tension, pass both policies with the same seed, budget, and repetition count.
