## End-to-end Demo

### Prerequisites

- Repo-root `.env` exists and contains a valid `ADMIN_KEY`.
- Minimal local stack is running (`postgres`, `redis`, `inference_service`, `gateway_service`).
- Retrieval indexes are built:
  - `packs/cambridge_1820_1914/index/chunks.json`
  - `packs/heidelberg_1840_1914/index/chunks.json`
- NPC/prompt configs live in `packs/_shared/npc_profiles.yaml` and `packs/_shared/prompt_profiles.yaml`
- Gateway is reachable at `http://localhost:8001`.

Set admin header value from `.env`:

```bash
ADMIN_KEY_VALUE=$(grep '^ADMIN_KEY=' .env | cut -d= -f2-)
```

### 1) Health and packs

```bash
curl -sS http://localhost:8001/health
curl -sS http://localhost:8001/packs
```

Expected result:

- `/health` returns `{"status":"ok"}`
- `/packs` returns enabled pack IDs (for example `cambridge_1820_1914`, `heidelberg_1840_1914`)

### 2) Create session

- Exactly 2 distinct enabled NPC IDs are required. If omitted, defaults to ["cambridge","heidelberg"].

```bash
SESSION_JSON=$(curl -sS -X POST http://localhost:8001/sessions \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"npc_ids":["cambridge","heidelberg"]}')

SESSION_ID=$(echo "$SESSION_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
echo "$SESSION_ID"
```

Expected result:

- Response includes a non-empty `session_id` and `npc_ids` (IDs come from npc_profiles.yaml).

### 3) List artifacts

```bash
ARTIFACTS_JSON=$(curl -sS -X GET "http://localhost:8001/sessions/${SESSION_ID}/artifacts" \
  -H "Authorization: ${ADMIN_KEY_VALUE}")

echo "$ARTIFACTS_JSON"
```

Expected result:

- Response contains artifact list scoped to packs of the session’s selected NPCs.

Optional robustness step (select first artifact ID from listed artifacts):

```bash
ARTIFACT_ID=$(echo "$ARTIFACTS_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["artifacts"][0]["id"])')
echo "$ARTIFACT_ID"
```

If you prefer a fixed known artifact, you can use:

```bash
ARTIFACT_ID="cambridge_built_for_the_few"
```

### 4) Debate call

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"user_message\":\"Debate whether strict discipline improves education.\",
    \"mode\":\"debate\"
  }"
```

Expected result:

- Response includes `npc_turns` (2 entries) and `moderator`.
- `needs_clarification` is `false` in normal debate mode.

### 5) Counterfactual clarification flow (same session/artifact)

First turn - user asks a counterfactual with a modern term (clarification expected):

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"user_message\":\"What if students had smartphones?\",
    \"mode\":\"counterfactual\"
  }"
```

Expected result:

- `needs_clarification=true`
- `npc_turns` messages are clarification-focused (not full analysis)
- Moderator confirms clarification is required before analysis.
- analysis fields remain `null` (`first_order_effects`, `second_order_effects`, `failure_point`, `plausibility_score`)

Second turn - user provides a functional description instead of modern naming (analysis expected):

```bash
curl -sS -X POST "http://localhost:8001/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d "{
    \"artifact_id\":\"${ARTIFACT_ID}\",
    \"user_message\":\"Assume a fast written long-distance communication network available to many households.\",
    \"mode\":\"counterfactual\"
  }"
```

Expected result:

- `needs_clarification=false`
- system runs full counterfactual analysis and returns two NPC turns + moderator synthesis + populated analysis fields.
- analysis fields (`first_order_effects`, `second_order_effects`, `failure_point`, `plausibility_score`)
- **Fallback:** if second turn is still unclear, moderator adds one neutral functional translation, then analysis proceeds.

### 6) Optional helper script

The helper script performs the same explicit flow above:

```bash
./scripts/demo_worldview_lab.sh
```

