# Worldview Bonsai

**What changes when two worldviews start from the same idea?**

Worldview Bonsai turns a seed idea into a tree of arguments. Two historically inspired characters, Cambridge and Heidelberg, read the same theses through different priorities. Switch between their views to see which lines of thought each keeps open.

[Explore four recorded experiments](https://charliz.github.io/worldview-bonsai/) without an API key, or [run Bonsai locally](#quickstart) to grow a tree from your own seed.

## How Two Worldviews Shape a Branch

In a tree about work as a moral virtue, one branch made this argument:

> In times of scarcity or external threat, a culture may justifiably elevate productive labor as a moral imperative, making ambition serve collective endurance. In such cases, the devaluation of quieter contributions reflects a temporary prioritization, not a permanent dismissal.

**Cambridge · Undecided**

> The claim treats devaluation of quieter contributions as a justified temporary priority during crises, but I need to know whether this prioritization still respects reasoned inquiry and common standards.

**Heidelberg · Oppose**

> Elevating productive labor as a moral imperative justifies devaluing quieter, meaningful contributions, which undermines independent judgment and cultural depth.

![Consensus First tree with the selected branch outlined and its thesis and both NPC decisions visible in the Inspector](bonsai-consensus-example-cropped.png)

*Cambridge left the question open; Heidelberg opposed it. Consensus First expands only branches kept by both, so this branch was not eligible for further growth.*

**An evaluator’s judgment changes which arguments get explored next.**

## So, why build it?

I first read the [Tree of Thoughts](https://arxiv.org/abs/2305.10601) paper while taking Nebius Academy's LLM Engineering Essentials course. It explores how a model can consider several paths toward a solution and judge which ones are worth following. I was curious about the judgment itself: **if two evaluators start with the same idea but value different things, how does that change what gets explored?**

I built Worldview Bonsai to make that question visible. Cambridge and Heidelberg read the same arguments through different historical worldviews. Where one sees a question worth pursuing, the other may see a reason to stop. In Experiment mode, the search policy chooses among the branches both have kept. There’s no single answer to find. The tree is a record of how those judgments shaped the search.

## Explore Bonsai

- **Cultivate:** choose a branch yourself. You could grow the branch above to explore what standards might satisfy Cambridge, even though Heidelberg has stopped following it.
- **Experiment:** let a search policy choose among branches both characters kept. Follow the growth sequence to see why a branch was selected, then open the Worldview map to compare the characters’ judgments.

### Choose a Search Policy

In Experiment mode, the policy picks which branch to grow next. All four policies consider only branches that both characters kept and that haven’t grown children yet. They differ in where they look and what they favor.

| Policy | How it chooses the next branch |
| --- | --- |
| **Breadth First** | Starts with branches closest to the seed. It explores across the tree before going deeper. |
| **Tension First** | At each step, considers every unexpanded branch in the entire tree that both characters kept. It favors branches with a larger gap between the two alignment scores. |
| **Consensus First** | At each step, considers every unexpanded branch in the entire tree that both characters kept. It favors branches where both alignment scores are high. The policy uses the lower of the two scores, so a high score from one character can’t make up for a low score from the other. |
| **Greedy Tension** | Uses the same ranking as Tension First, but looks only at children of the branch it just grew. If none can grow, it stops rather than returning to a sibling. |

For the three alignment-based policies, branch novelty and corpus resonance also contribute to the ranking. See the [policy reference](docs/bonsai_experiments.md#current-policies) for details.

[Run locally with your own seed](#quickstart).

## Quickstart

You’ll need Docker with Compose, Node.js 22 with npm, and an API key from a supported model provider. Run the following from the repository root.

```sh
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

1. Run `openssl rand -hex 32` and set `ADMIN_KEY` in `.env` to its output. For the default OpenAI setup, set `OPENAI_API_KEY` and keep `MODEL_NAME=gpt-4o-mini`. To use another provider, set `CLIENT_NAME` and the matching key below, plus a model ID available from that provider.
2. In `frontend/.env.local`, set `NEXT_PUBLIC_ADMIN_KEY` to the same local `ADMIN_KEY`. Leave `NEXT_PUBLIC_GATEWAY_URL` as `http://localhost:8001`.

| Provider | `CLIENT_NAME` | API key variable |
| --- | --- | --- |
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Nebius Token Factory | `nebius` | `NEBIUS_API_KEY` |
| DeepInfra | `deepinfra` | `DEEPINFRA_API_KEY` |
| OpenRouter | `openrouter` | `OPENROUTER_API_KEY` |

Keep both env files out of git. The frontend admin key is visible to the browser: use this setup locally and keep model provider keys in the root `.env` only.

For a remote development machine, keep the services on loopback and forward the UI and gateway over SSH: `ssh -N -L 3000:127.0.0.1:3000 -L 8001:127.0.0.1:8001 user@host`. Open `http://localhost:3000` on your own computer. For a public demo, publish only static recordings and a viewer without keys or a live gateway connection.

Start the backend and confirm the gateway responds:

```sh
docker compose -f docker-compose.minimal.yaml up -d --build
curl -fsS http://localhost:8001/health
```

If the health check fails just after startup, wait a moment and retry. If it still fails, run `docker compose -f docker-compose.minimal.yaml logs --tail=80 gateway_service inference_service`. To confirm the active model, run `docker compose -f docker-compose.minimal.yaml exec inference_service python -c "from urllib.request import urlopen; print(urlopen('http://localhost:8000/metadata').read().decode())"`.

Upgrading an older Bonsai install? The gateway and inference service no longer need Redis or PostgreSQL. After saving any active trees you want to keep, add `--remove-orphans` to the startup command to remove containers left over from the old setup. No volumes need to be deleted.

Start the frontend:

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). In **Cultivate**, plant a custom seed such as “Working hard should pay off.” Select the seed and click **Grow**. When the three children are ready, click **Apply Worldviews** and select a child to read both decisions. Grow uses the configured model and can incur charges.

## How Bonsai Works

Each time a branch grows, Bonsai generates and evaluates six possible next arguments in the background. It selects three to show: one that develops the parent’s idea, one that challenges it, and one that explores when it holds or breaks down. Only those three become nodes in the tree and count toward its disagreement rate.

Two judgments about each thesis serve different purposes:

- **Stance determines pruning.** Each character decides separately whether to keep exploring a branch. **Support** and **Undecided** keep it open for that character; **Oppose** closes it for that character. In Cultivate, you can still grow the branch if the other character kept it. Experiment grows only branches both kept.
- **Alignment helps guide search.** Each character’s score reflects how the thesis relates to their [weighted principles](docs/npc_principle_weights.md). Among eligible branches, Tension favors a larger gap between the two scores; Consensus favors stronger alignment with both.

**Worldview map**

Each data point represents a thesis. Its position shows alignment with Cambridge’s principles (horizontal axis) and Heidelberg’s principles (vertical axis). And the shape shows what they decided: a **circle** means both kept the branch or both pruned it; a **diamond** means one kept it and the other pruned it.

Two scores can be close because they summarize alignment across several principles. The keep/prune decision is a separate judgment about the thesis as a whole, not a cutoff on the score.

The source packs in `packs/` provide historical context through BM25 retrieval. Indexes are included, so nothing needs rebuilding for a first run. After changing sources, install the gateway dependencies with `poetry install` in `gateway_service/`, then run `poetry run python ../scripts/rebuild_indexes.py` there and restart the gateway. Tree and session state live in memory and reset when the gateway restarts.

## Evaluate and Reproduce

- [Reproducible experiments](docs/bonsai_experiments.md): compare policies, run evaluator calibration, and interpret the results.
- [Persona validation](docs/persona_validation.md): evaluate NPC judgments against reviewed examples.
- [Local smoke test](docs/local-smoke-test.md): verify the asynchronous Grow API or check the UI manually.
- [Gateway API reference](http://localhost:8001/docs): inspect the OpenAPI schema while the backend is running.
- [Frontend development](frontend/README.md): run frontend tests, type checks, and builds.

For the gateway unit tests, run `poetry run python -m unittest discover -s tests` from `gateway_service/`. A benchmark dry run (`python3 scripts/run_bonsai_benchmark.py --dry-run` from the root) prints the plan and call budget without contacting the model.

## Attribution & License

Worldview Bonsai was built on the Nebius NPC Factory template. Bonsai adds the branching engine, Cultivator workflow, policy experiments, and Worldview map. The project remains licensed under [GPLv3](LICENSE).
