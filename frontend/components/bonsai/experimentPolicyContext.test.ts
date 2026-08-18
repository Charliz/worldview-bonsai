import { describe, expect, it } from "vitest";
import type { BonsaiExperiment, BonsaiSearchSuggestion } from "@/lib/types";
import { policyContextForNode, priorityFormula } from "./experimentPolicyContext";

function suggestion(
  nodeId: string | null,
  priority: number | null,
  candidates: Array<[string, number | null]>,
): BonsaiSearchSuggestion {
  return {
    tree_id: "tree",
    policy: "greedy_tension",
    node_id: nodeId,
    frontier_size: candidates.length,
    priority_score: priority,
    components: null,
    ranked_candidates: candidates.map(([candidateId, candidatePriority]) => ({
      node_id: candidateId,
      depth: 1,
      priority_score: candidatePriority,
      components: null,
    })),
    reason: "Controlled ranking.",
  };
}

function experiment(): Pick<BonsaiExperiment, "policy" | "trace" | "next_choice"> {
  return {
    policy: "greedy_tension",
    trace: [
      {
        step_index: 1,
        selection: suggestion("root", null, [["root", null]]),
        created_node_ids: ["selected", "candidate", "pruned"],
        created_nodes: [],
        tree_metrics: {} as never,
      },
      {
        step_index: 2,
        selection: suggestion("selected", 0.7, [
          ["selected", 0.7],
          ["candidate", 0.5],
        ]),
        created_node_ids: ["next-choice", "next-choice-alt", "rejected"],
        created_nodes: [],
        tree_metrics: {} as never,
      },
    ],
    next_choice: suggestion("next-choice", 0.8, [
      ["next-choice", 0.8],
      ["next-choice-alt", 0.6],
    ]),
  };
}

describe("experiment node policy context", () => {
  it("distinguishes selected, candidate, next-choice, and unranked nodes", () => {
    const run = experiment();

    expect(policyContextForNode(run, "selected")).toMatchObject({
      priority: 0.7,
      status: "selected",
    });
    expect(policyContextForNode(run, "candidate")).toMatchObject({
      priority: 0.5,
      status: "candidate",
    });
    expect(policyContextForNode(run, "next-choice")).toMatchObject({
      priority: 0.8,
      status: "next_choice",
    });
    expect(policyContextForNode(run, "next-choice-alt")).toMatchObject({
      priority: 0.6,
      status: "candidate",
    });
    expect(policyContextForNode(run, "pruned")).toMatchObject({
      priority: null,
      status: "not_ranked",
    });
  });

  it("explains each policy's actual ranking rule", () => {
    expect(priorityFormula("greedy_tension").lines[0]).toContain("alignment gap");
    expect(priorityFormula("consensus_first").lines[0]).toContain("shared alignment");
    expect(priorityFormula("breadth_first").note).toBe("No numeric priority.");
  });
});
