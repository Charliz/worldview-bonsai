import { describe, expect, it } from "vitest";
import type {
  BonsaiExperiment,
  BonsaiNode,
  BonsaiNodeMetrics,
  BonsaiSearchPolicy,
  BonsaiSearchSuggestion,
} from "@/lib/types";
import {
  policyRankingForExperiment,
  policyRankingForSuggestion,
  policyScoreFormula,
} from "./policyRanking";

function suggestion(
  nodeId: string | null,
  priority: number | null,
  candidates: Array<[string, number | null]>,
  policy: BonsaiSearchPolicy = "greedy_tension",
): BonsaiSearchSuggestion {
  return {
    tree_id: "tree",
    policy,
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

function node(nodeId: string, childrenIds: string[] = []): BonsaiNode {
  return {
    node_id: nodeId,
    parent_id: "root",
    thesis: nodeId,
    bm25_keywords: [],
    depth: 1,
    children_ids: childrenIds,
    evaluations: { cambridge: null, heidelberg: null },
  };
}

function metrics(
  nodeId: string,
  masterSurvivor = true,
): BonsaiNodeMetrics {
  return {
    node_id: nodeId,
    cambridge_alignment: 1,
    heidelberg_alignment: 0.75,
    alignment_gap: 0.25,
    worldview_tension: 0.125,
    novelty: 0.8,
    corpus_resonance: 0.4,
    master_survivor: masterSurvivor,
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

describe("node policy ranking", () => {
  it("distinguishes experiment selections, candidates, and unranked nodes", () => {
    const run = experiment();

    expect(policyRankingForExperiment(run, "selected")).toMatchObject({
      score: 0.7,
      status: "selected",
    });
    expect(policyRankingForExperiment(run, "candidate")).toMatchObject({
      score: 0.5,
      status: "candidate",
    });
    expect(policyRankingForExperiment(run, "next-choice")).toMatchObject({
      score: 0.8,
      status: "next_choice",
    });
    expect(policyRankingForExperiment(run, "next-choice-alt")).toMatchObject({
      score: 0.6,
      status: "candidate",
    });
    expect(policyRankingForExperiment(run, "pruned")).toMatchObject({
      score: null,
      status: "not_ranked",
    });
  });

  it("distinguishes Cultivator suggestions, available nodes, and ineligible nodes", () => {
    const ranking = suggestion("suggested", 0.7, [
      ["suggested", 0.7],
      ["candidate", 0.5],
    ]);

    expect(policyRankingForSuggestion(ranking, node("suggested"), metrics("suggested"))).toMatchObject({
      score: 0.7,
      status: "suggested",
    });
    expect(policyRankingForSuggestion(ranking, node("candidate"), metrics("candidate"))).toMatchObject({
      score: 0.5,
      status: "available",
    });
    expect(policyRankingForSuggestion(ranking, node("ineligible"), metrics("ineligible", false))).toMatchObject({
      score: null,
      status: "not_eligible",
    });
  });

  it("calculates current policy scores for expanded Master nodes", () => {
    const expanded = node("expanded", ["child"]);
    const nodeMetrics = metrics("expanded");

    expect(policyRankingForSuggestion(
      suggestion("other", 0.4, [["other", 0.4]], "tension_first"),
      expanded,
      nodeMetrics,
    )).toMatchObject({ score: 0.41, status: "expanded" });
    expect(policyRankingForSuggestion(
      suggestion("other", 0.4, [["other", 0.4]], "consensus_first"),
      expanded,
      nodeMetrics,
    )).toMatchObject({ score: 0.71, status: "expanded" });
  });

  it("does not invent a numeric Breadth score for expanded nodes", () => {
    expect(policyRankingForSuggestion(
      suggestion("other", null, [["other", null]], "breadth_first"),
      node("expanded", ["child"]),
      metrics("expanded"),
    )).toMatchObject({ score: null, status: "expanded" });
  });

  it("explains each policy's actual ranking rule", () => {
    expect(policyScoreFormula("greedy_tension").lines[0]).toContain("alignment gap");
    expect(policyScoreFormula("consensus_first").lines[0]).toContain("shared alignment");
    expect(policyScoreFormula("breadth_first").note).toBe("No numeric score.");
  });
});
