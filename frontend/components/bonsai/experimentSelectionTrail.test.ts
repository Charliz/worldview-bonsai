import { describe, expect, it } from "vitest";
import type { BonsaiExperiment, BonsaiTree } from "@/lib/types";
import {
  buildExperimentSelectionTrail,
  nextChoiceStepNumber,
  policyStepByNodeId,
} from "./experimentSelectionTrailModel";
import {
  trailMarkerCaption,
  trailMarkerTooltip,
} from "./experimentSelectionTrailPresentation";

function experiment(): BonsaiExperiment {
  const selection = (nodeId: string, priority: number | null) => ({
    tree_id: "tree",
    policy: "greedy_tension" as const,
    node_id: nodeId,
    frontier_size: 2,
    priority_score: priority,
    components: null,
    ranked_candidates: [
      { node_id: nodeId, depth: nodeId === "root" ? 0 : 1, priority_score: priority, components: null },
      { node_id: "other", depth: 1, priority_score: 0.2, components: null },
    ],
    reason: "Highest priority branch.",
  });
  const metrics = { master_survivor_count: 4 } as BonsaiExperiment["trace"][number]["tree_metrics"];

  return {
    experiment_id: "experiment",
    session_id: "session",
    tree_id: "tree",
    seed_thesis: "Seed",
    policy: "greedy_tension",
    node_budget: 6,
    status: "complete",
    generated_node_count: 6,
    active_selection: null,
    trace: [
      {
        step_index: 1,
        selection: selection("root", null),
        created_node_ids: ["chosen", "other", "third"],
        created_nodes: [],
        tree_metrics: metrics,
      },
      {
        step_index: 2,
        selection: selection("chosen", 0.72),
        created_node_ids: ["leaf", "leaf-2", "leaf-3"],
        created_nodes: [],
        tree_metrics: metrics,
      },
    ],
    next_choice: selection("leaf", 0.81),
    final_analysis: null,
    stop_reason: "budget_exhausted",
    error: null,
  };
}

const tree = {
  nodes: [
    { node_id: "root", thesis: "Original seed", depth: 0 },
    { node_id: "chosen", thesis: "Expanded branch", depth: 1 },
    { node_id: "leaf", thesis: "Next branch", depth: 2 },
  ],
} as BonsaiTree;

describe("experiment selection trail", () => {
  it("keeps a single marker with the same number as a live selection enters the trace", () => {
    const run = experiment();
    const step = run.trace.pop()!;
    run.status = "evaluating";
    run.active_selection = step.selection;
    const live = buildExperimentSelectionTrail(run, tree);
    expect(live).toHaveLength(2);
    expect(live[1]).toMatchObject({ kind: "active", nodeId: "chosen", stepNumber: 2, priority: 0.72 });
    run.trace.push(step);
    const settled = buildExperimentSelectionTrail(run, tree);
    expect(settled).toHaveLength(2);
    expect(settled[1]).toEqual({ ...live[1], kind: "step" });
  });

  it("maps expansions and appends the unexpanded next choice", () => {
    const items = buildExperimentSelectionTrail(experiment(), tree);

    expect(items.map(({ kind, nodeId, stepNumber }) => ({ kind, nodeId, stepNumber }))).toEqual([
      { kind: "step", nodeId: "root", stepNumber: 1 },
      { kind: "step", nodeId: "chosen", stepNumber: 2 },
      { kind: "next_choice", nodeId: "leaf", stepNumber: 3 },
    ]);
    expect(items.at(-1)).toMatchObject({
      thesis: "Next branch",
      depth: 2,
      priority: 0.81,
    });
    expect(nextChoiceStepNumber(experiment())).toBe(3);
  });

  it("presents starts, scores, Breadth ordering, and next choices clearly", () => {
    const items = buildExperimentSelectionTrail(experiment(), tree);
    expect(trailMarkerCaption(items[0]!, "greedy_tension")).toBe("Start");
    expect(trailMarkerCaption(items[1]!, "greedy_tension")).toBe("Priority 0.720");
    expect(trailMarkerCaption(items[1]!, "breadth_first")).toBe("Level order");
    expect(trailMarkerTooltip(items[1]!, "greedy_tension")).toBe(
      "Selected by Greedy Tension at step 2.",
    );
    expect(trailMarkerTooltip(items[2]!, "greedy_tension")).toBe(
      "Recommended next by Greedy Tension at step 3. Not grown.",
    );
  });

  it("marks score ties and explains deterministic selection", () => {
    const run = experiment();
    const tiedSelection = run.trace[1]!.selection;
    tiedSelection.ranked_candidates[1] = {
      ...tiedSelection.ranked_candidates[1]!,
      priority_score: tiedSelection.priority_score,
    };
    const tiedNextChoice = run.next_choice!;
    tiedNextChoice.ranked_candidates[1] = {
      ...tiedNextChoice.ranked_candidates[1]!,
      priority_score: tiedNextChoice.priority_score,
    };
    const items = buildExperimentSelectionTrail(run, tree);

    expect(trailMarkerCaption(items[1]!, "greedy_tension")).toBe("Tie · 0.720");
    expect(trailMarkerTooltip(items[1]!, "greedy_tension")).toBe(
      "Selected by Greedy Tension at step 2 after a 2-branch score tie; tree order resolved the tie.",
    );
    expect(trailMarkerTooltip(items[2]!, "greedy_tension")).toBe(
      "Recommended next by Greedy Tension at step 3 after a 2-branch score tie; tree order resolved the tie.",
    );
  });

  it("indexes only nodes that were actually expanded", () => {
    expect([...policyStepByNodeId(experiment())]).toEqual([
      ["root", 1],
      ["chosen", 2],
    ]);
  });

  it("does not invent a final selection when the experiment has no next choice", () => {
    const run = { ...experiment(), next_choice: null };

    expect(nextChoiceStepNumber(run)).toBeUndefined();
    expect(buildExperimentSelectionTrail(run, tree)).toHaveLength(2);
  });
});
