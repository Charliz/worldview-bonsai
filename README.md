# Worldview Lab

Worldview Lab is a local-first MVP for **historically grounded debate** between two period-locked NPCs.

The user selects a curated historical artifact, starts a debate thread, and then advances the discussion in explicit two-NPC rounds. The system retrieves supporting evidence from each NPC’s own source pack, allowing them to debate the same artifact from different historical perspectives.
It also supports clarification-aware counterfactuals, so users can test how each worldview responds to a hypothetical change without breaking historical immersion.

Worldview Lab builds on the **Nebius NPC Factory template (GPLv3)** and adds the core product and engineering layers: artifact-centered debate, retrieval-backed evidence flow, style-drift scoring, and session-based orchestration.

---

## Why this project

Most historical AI experiences focus on **facts**.  
Worldview Lab focuses on **interpretation**.

The core idea is simple:

> the same artifact can produce different conclusions depending on the assumptions, institutions, and values of the speaker.

This project explores that idea through:

- **shared artifacts as a basis for comparison**
- **separate historical context for each NPC**
- **worldview-sensitive interpretation rather than fact recall**
- **counterfactuals that preserve historical plausibility**

The result is a system that aims to model differences in **worldview**, rather than just differences in factual knowledge.

---

## Core capabilities

- **Artifact-centered debate**  
Each interaction begins from a curated historical artifact that serves as the central object of discussion.
- **NPC-native evidence retrieval**  
Both NPCs discuss the same artifact, but each is grounded in supporting evidence retrieved from its own source pack.
- **Multi-agent historical interpretation**  
Participating NPCs can reach different conclusions from the same artifact by reasoning from different institutional and cultural priors.
- **Round-based debate engine**  
Debates run in explicit two-turn rounds: the first NPC speaks, the second replies, and the user then chooses whether to continue, inject a counterfactual, or reset the artifact thread.
- **Style-drift controls with quality scoring**  
The system detects modern-term leakage and stylistic drift on generated outputs. Candidate reranking can be applied per NPC based on configured generation strategy.
- **Moderator synthesis and steering**  
A moderator summarizes points of agreement, disagreement, and underlying assumptions, then proposes the next user-facing question/counterfactual direction.
- **Clarification-aware counterfactuals**  
Counterfactuals are user interventions inside the same debate thread. When a modern concept appears, the system pauses for clarification before running the next counterfactual round.

---

## Architecture overview

### Main components

- **gateway_service**  
FastAPI application that owns the public API, session handling, artifact loading, retrieval orchestration, prompt assembly, response shaping, and artifact-scoped debate thread state. Sessions require exactly 2 NPCs, and default to Cambridge + Heidelberg when not specified.
- **inference_service**  
FastAPI service responsible for model-facing generation requests.
- **packs/**  
Pack-based content layer containing:
  - artifacts
  - source texts
  - shared taboo terms
  - retrieval configuration
  - prebuilt retrieval indexes
- shared NPC/prompt config files in `packs/_shared/`
- **postgres + redis**  
Included in the local stack. The current MVP uses in-memory state for debate threads and clarification flow; Redis remains the intended path for durable state later.

---

### High-level request flow

1. Client calls `POST /sessions/{id}/arena/respond` with an `action`
2. Gateway resolves the current session, selected NPCs, artifact, and artifact-scoped thread state
3. Gateway validates the requested action (`start`, `continue`, `counterfactual`, `reset`) against thread status and limits
4. For `start`, `continue`, and completed `counterfactual`, gateway builds separate evidence bundles for each NPC:
  - the shared artifact as primary evidence
  - pack-specific supporting chunks as native context
5. Gateway calls `inference_service` to generate exactly two NPC turns in fixed order for the round
6. Gateway computes style drift, runs moderator synthesis, and updates thread state
7. Client receives:
  - the two new NPC turns
  - evidence references
  - moderator output
  - clarification or counterfactual analysis fields when relevant
  - updated thread status and remaining budgets

---

## API

Main endpoints:

- `GET /health`
- `GET /packs`
- `POST /sessions` (session `npc_ids` must exist in `packs/_shared/npc_profiles.yaml`)
- `GET /sessions/{id}/artifacts`
- `POST /sessions/{id}/arena/respond`

Example request:

`POST /sessions/{id}/arena/respond`

```json
{
  "artifact_id": "cambridge_built_for_the_few",
  "action": "start",
  "user_message": "Debate whether strict discipline improves education."
}
```

Arena actions:

- `start`  
Begin a fresh debate on the selected artifact. Requires `user_message`.
- `continue`  
Advance the debate by one more round. Does not accept `user_message`.
- `counterfactual`  
Inject a hypothetical change into the current debate thread. Requires `user_message`.
- `reset`  
Clear artifact-scoped thread state. Does not accept `user_message`.

Responses return:

- `npc_turns`  
Exactly two new NPC turns for `start`, `continue`, and completed `counterfactual` rounds.
- `moderator`  
A lightweight synthesis plus a suggested next move.
- thread state fields such as:
  - `status`
  - `round_index`
  - `max_rounds`
  - `counterfactuals_used`
  - `max_counterfactuals`
  - `remaining_rounds`
  - `remaining_counterfactuals`

For a full walkthrough, see `docs/demo.md`.

---

## Retrieval

Worldview Lab uses a lightweight retrieval pipeline built around **precomputed chunk caches**. Historical source texts are preprocessed into pack-specific chunks and stored as JSON indexes. Retrieval is performed with **BM25Okapi** (via `rank_bm25`) over those chunks, which keeps the system grounded, reproducible, and easy to inspect.

### Evidence model

- The **artifact** is always the primary evidence under discussion.
- Each NPC receives **supporting chunks from its own pack** as native context.
- If retrieval returns no supporting chunks, the system still proceeds using the artifact text alone.

### Retrieval abstraction

Retrieval is accessed through the `RetrievalStore` abstraction so the backend can be replaced later without changing application orchestration.

### Current index locations

- `packs/cambridge_1820_1914/index/chunks.json`
- `packs/heidelberg_1840_1914/index/chunks.json`

## Local Run (Docker Compose, Minimal)

1. Create local env file (do not commit):

```bash
cp .env.example .env
```

1. Set required values in `.env`:

- `ADMIN_KEY` (secret)
- at least one model provider path must be configured for inference_service:`OPENAI_API_KEY` (or `CLIENT_NAME=nebius` + `NEBIUS_API_KEY`)
- optional `MODEL_NAME` (defaults in compose)

1. Rebuild indexes

```bash
python3 scripts/rebuild_indexes.py
```

The runtime debate engine is action-based; no special setup is needed beyond indexes, env, and the minimal compose stack.

1. Start minimal stack:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml up -d --build
```

1. Verify services:

```bash
docker compose --env-file .env -f docker-compose.minimal.yaml ps
```

## Limitations

- Retrieval is keyword BM25 over prebuilt chunk caches, not semantic/hierarchical RAG yet.
- Counterfactual clarification state is in-memory (not persisted across process restarts).
- Debate/thread state is in-memory, so active rounds reset on process restart.
- London judge score is optional and can be `null`.
- Inference model selection is container-level via env (`MODEL_NAME`), not per-request.

## Next Steps

- V2 retrieval upgrade: RAPTOR index/retriever behind existing `RetrievalStore` interface.
- Move counterfactual state to Redis for durability.
- Improve generation robustness and moderation with stricter structured decoding.
- Add frontend/demo UI.

## Attribution & License

This project is built on top of the Nebius NPC Factory template and remains under GPLv3.

- License: see [LICENSE](LICENSE)
