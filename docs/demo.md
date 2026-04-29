## End-to-end Demo

### Prerequisites

- Repo-root `.env` exists and contains a valid `ADMIN_KEY`.
- Minimal local stack is running (`postgres`, `redis`, `inference_service`, `gateway_service`).
- Retrieval indexes are built:
  - `packs/cambridge_1820_1914/index/chunks.json`
  - `packs/heidelberg_1840_1914/index/chunks.json`
- NPC/prompt configs live in `packs/_shared/npc_profiles.yaml` and `packs/_shared/prompt_profiles.yaml`
- Gateway is reachable at `http://localhost:8001`.
- The arena API is action-driven: `start`, `continue`, `counterfactual`, `reset`.
- A debate can start from a curated artifact, a user-provided source passage, or just a topic; the response returns the `artifact_id` to reuse for later actions.

Set admin header value from `.env`:

```bash
ADMIN_KEY_VALUE=$(grep '^ADMIN_KEY=' .env | cut -d= -f2-)
```

Think of `/arena/respond` as a round controller:

- `start` opens the debate thread
- `continue` advances it by one round
- `counterfactual` redirects it with a hypothetical scenario
- `reset` clears artifact-scoped debate state

### 1) Health and packs

```bash
curl -sS http://localhost:8001/health
curl -sS http://localhost:8001/packs
```

Expected result:

- `/health` returns `{"status":"ok"}`
- `/packs` returns enabled pack IDs (for example `cambridge_1820_1914`, `heidelberg_1840_1914`)

### 2) Create session

- Exactly 2 distinct enabled NPC IDs are required. If omitted, defaults to `["cambridge","heidelberg"]`.

```bash
SESSION_JSON=$(curl -sS -X POST http://localhost:8001/sessions \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"npc_ids":["cambridge","heidelberg"]}')

SESSION_ID=$(echo "$SESSION_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
echo "$SESSION_ID"
```

Expected result:

- Response includes a non-empty `session_id` and `npc_ids`
- The session is now locked to exactly two NPCs

### 3) Optional: list curated artifacts

```bash
ARTIFACTS_JSON=$(curl -sS -X GET "http://localhost:8001/sessions/${SESSION_ID}/artifacts" \
  -H "Authorization: ${ADMIN_KEY_VALUE}")

echo "$ARTIFACTS_JSON"
```

Expected result:

- Response contains artifact list scoped to packs of the session’s selected NPCs.

Optional robustness step: select the first artifact ID from the listed artifacts.

```bash
ARTIFACT_ID=$(echo "$ARTIFACTS_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["artifacts"][0]["id"])')
echo "$ARTIFACT_ID"
```

If you prefer a fixed known artifact, you can use:

```bash
ARTIFACT_ID="cambridge_built_for_the_few"
```

### 4) Start debate round

`start` can use one of three inputs:

- curated `artifact_id`
- `user_artifact`
- no artifact, in which case the system creates a virtual topic artifact from `user_message`

Always store the returned `artifact_id`; use it for `continue`, `counterfactual`, and `reset`.

Simplest path: start from a topic only.

```bash
START_JSON=$(curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "action":"start",
    "user_message":"Debate whether strict discipline improves education."
  }')

ARTIFACT_ID=$(echo "$START_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["artifact_id"])')
echo "$ARTIFACT_ID"
echo "$START_JSON"
```

Optional path: start from a user-provided source passage.

```bash
START_JSON=$(curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "action":"start",
    "user_message":"Debate this passage as evidence about university discipline.",
    "user_artifact":{
      "title":"User source passage",
      "text":"Paste a short source passage here.",
      "tags":["education"],
      "source_label":"user note"
    }
  }')

ARTIFACT_ID=$(echo "$START_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["artifact_id"])')
echo "$ARTIFACT_ID"
echo "$START_JSON"
```

Curated artifact path:

```bash
START_JSON=$(curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"action\":\"start\",
    \"user_message\":\"Debate whether strict discipline improves education.\"
  }")

ARTIFACT_ID=$(echo "$START_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["artifact_id"])')
echo "$ARTIFACT_ID"
echo "$START_JSON"
```

Expected result:

- Response includes `npc_turns` with exactly 2 entries
- The first NPC opens the round from the user’s question
- The second NPC replies to the first NPC
- `status` becomes `awaiting_user`
- `round_index` becomes `1`
- `needs_clarification` is `false`

### 5) Continue the debate

Use the `ARTIFACT_ID` returned by `start`.

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"action\":\"continue\"
  }"
```

Expected result:

- Response includes 2 new NPC turns
- `round_index` increases
- No new user text is provided here
- The first NPC answers the previous round’s second NPC, then the second NPC replies

### 6) Counterfactual intervention (same session/artifact)

Use the `ARTIFACT_ID` returned by `start`.

Counterfactual retrieval is handled internally. The user only provides the hypothetical; the backend builds the retrieval query from the counterfactual, active artifact/topic, and NPC profile context.

First turn: user asks a counterfactual with a modern term. Clarification is expected.

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"action\":\"counterfactual\",
    \"user_message\":\"What if students had smartphones?\"
  }"
```

Expected result:

- `needs_clarification=true`
- `npc_turns` contains 2 clarification-focused turns
- `status` becomes `awaiting_clarification`
- analysis fields remain `null`:
  - `first_order_effects`
  - `second_order_effects`
  - `failure_point`
  - `plausibility_score`

Second turn: user provides a functional description instead of the modern label. Full counterfactual analysis is expected.

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"action\":\"counterfactual\",
    \"user_message\":\"Assume a fast written long-distance communication network available to many households.\"
  }"
```

Expected result:

- `needs_clarification=false`
- system runs a full two-NPC counterfactual round
- response includes moderator synthesis plus populated analysis fields:
  - `first_order_effects`
  - `second_order_effects`
  - `failure_point`
  - `plausibility_score`

Fallback behavior:

- if the second counterfactual turn is still unclear, the moderator applies one neutral functional translation and the analysis proceeds.

### 7) Reset the artifact thread

Use the `ARTIFACT_ID` returned by `start`.

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"action\":\"reset\"
  }"
```

Expected result:

- Response confirms reset
- No NPC debate round is generated
- Artifact-scoped dialogue history and counters are cleared
- A new `start` action is required to begin again

### 8) Optional helper script

The helper script performs the same explicit flow above:

```bash
./scripts/demo_worldview_lab.sh
```

