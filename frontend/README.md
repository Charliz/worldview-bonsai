# Project Bonsai Frontend

Next.js UI for the Bonsai Tree experiment. Cultivate mode provides ready-made or custom seed theses, a React Flow DAG, Grow/Apply controls, worldview lenses, and inspector AgentEvaluation views. Experiment mode runs a selected policy under a fixed node budget and preserves completed results for comparison.

Stance-based AgentEvaluation data comes from backend Bonsai evaluation. Generated child nodes carry historical `bm25_keywords`; BM25 retrieves raw chunks from those keywords, the Bonsai retrieval layer selects short source snippets, and the inspector shows each NPC stance, reason, and quoted candidate basis. Retrieved context supports historical details; missing context is acceptable.

## Local Setup

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The local-only admin key is read from `NEXT_PUBLIC_ADMIN_KEY` for MVP development. Keep real secrets out of git and use placeholders in tracked env examples.

## Experiment Mode

Experiment mode supports Breadth, Tension, Consensus, and Greedy Tension policies. It displays Sprouting and Evaluating separately, highlights each policy-selected branch, and marks the next choice that would be expanded if the budget continued. The Node Inspector shows each node's experiment priority and whether it was selected, ranked as a candidate, marked as the next choice, or not ranked.

For repeated scripted comparisons outside the UI, see [`docs/bonsai_experiments.md`](../docs/bonsai_experiments.md).

## Validation

```bash
npm run typecheck
npm run lint
npm test
npm run build
```
