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
  policyAnalysisExplanation,
  policyScoreCalculation,
  policyPriorityLabel,
} from "./policyRanking";

const scoreComponents = {
  alignment_gap: 0.333333,
  shared_alignment: 0.666667,
  novelty: 0.96,
  corpus_resonance: 0,
};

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
    components: scoreComponents,
    ranked_candidates: candidates.map(([candidateId, candidatePriority]) => ({
      node_id: candidateId,
      depth: 1,
      priority_score: candidatePriority,
      components: scoreComponents,
    })),
    reason: "Controlled ranking.",
  };
}

function node(nodeId: string, childrenIds: string[] = []): BonsaiNode {
  return {
    node_id: nodeId,
    parent_id: "root",
    thesis: nodeId,
    debate_position: "supports",
    new_contribution: `New contribution for ${nodeId}`,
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
    parent_divergence: 0.9,
    sibling_divergence: 0.72,
    novelty: 0.8,
    corpus_resonance: 0.4,
    master_survivor: masterSurvivor,
  };
}

function experiment(): Pick<
  BonsaiExperiment,
  "policy" | "trace" | "active_selection" | "next_choice"
> {
  return {
    policy: "greedy_tension",
    active_selection: null,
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
  it("keeps historical priorities and formula inputs frozen", () => {
    const run = experiment();
    run.next_choice = suggestion("selected", 0.9, [["selected", 0.9]]);
    run.next_choice.components = { ...scoreComponents, alignment_gap: 0.8 };
    const selected = policyRankingForExperiment(run, "selected");
    expect(selected).toMatchObject({ score: 0.7, snapshot: "selected", components: scoreComponents });
    expect(selected.selection).toBe(run.trace[1].selection);
    expect(policyRankingForExperiment(run, "candidate").selection).toBeUndefined();
    expect(policyPriorityLabel(selected)).toBe("Priority when selected");
    expect(policyPriorityLabel(policyRankingForExperiment(run, "candidate"))).toBe("Priority when ranked");
  });

  it("keeps missing priorities distinct from a valid zero", () => {
    const ranking = suggestion("suggested", null, [["suggested", null]]);
    ranking.components = null;
    ranking.ranked_candidates[0]!.components = null;
    const unscored = policyRankingForSuggestion(ranking, node("suggested"), metrics("suggested"));
    expect(unscored.score).toBeNull();
    expect(policyScoreCalculation(unscored)).toBeNull();
    const expanded = policyRankingForSuggestion(ranking, node("expanded", ["child"]), {
      ...metrics("expanded"), heidelberg_alignment: null, alignment_gap: null,
    });
    expect(expanded).toMatchObject({ score: null, components: null, status: "expanded" });
    const zero = policyRankingForSuggestion(suggestion("zero", 0, [["zero", 0]]), node("zero"), metrics("zero"));
    expect(zero.score).toBe(0);
    expect(policyScoreCalculation(zero)).not.toBeNull();
    expect(policyPriorityLabel(zero)).toBe("Greedy Tension priority");
    expect(policyPriorityLabel({ ...zero, policy: "consensus_first" })).toBe("Consensus priority");
    expect(policyPriorityLabel({ ...zero, policy: "tension_first" })).toBe("Tension priority");
    expect(policyPriorityLabel({ ...zero, policy: "breadth_first" })).toBe("Traversal");
  });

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

  it("uses the active ranking snapshot while the current growth step is running", () => {
    const run = {
      ...experiment(),
      active_selection: suggestion("active", 0.9, [
        ["active", 0.9],
        ["active-candidate", 0.65],
      ]),
    };

    expect(policyRankingForExperiment(run, "active")).toMatchObject({
      score: 0.9,
      status: "selected",
    });
    expect(policyRankingForExperiment(run, "active-candidate")).toMatchObject({
      score: 0.65,
      status: "candidate",
    });
  });

  it("explains experiment ties for selected, alternative, and next-choice nodes", () => {
    const tiedSelection = suggestion("selected", 0.7, [
      ["selected", 0.7],
      ["candidate", 0.7],
    ]);
    const run = {
      ...experiment(),
      trace: [{
        step_index: 1,
        selection: tiedSelection,
        created_node_ids: [],
        created_nodes: [],
        tree_metrics: {} as never,
      }],
      next_choice: suggestion("next-choice", 0.8, [
        ["next-choice", 0.8],
        ["next-choice-alt", 0.8],
      ]),
    };

    expect(policyRankingForExperiment(run, "selected")).toMatchObject({
      score: 0.7,
      status: "selected_tie",
    });
    expect(policyRankingForExperiment(run, "candidate")).toMatchObject({
      score: 0.7,
      status: "tied_best",
    });
    expect(policyRankingForExperiment(run, "next-choice")).toMatchObject({
      score: 0.8,
      status: "next_choice_tie",
    });
    expect(policyRankingForExperiment(run, "next-choice-alt")).toMatchObject({
      score: 0.8,
      status: "tied_best",
    });
  });

  it("preserves active Breadth statuses without inventing numeric scores", () => {
    const run = {
      ...experiment(),
      policy: "breadth_first" as const,
      active_selection: suggestion("active", null, [
        ["active", null],
        ["active-candidate", null],
      ], "breadth_first"),
    };

    expect(policyRankingForExperiment(run, "active")).toMatchObject({
      score: null,
      status: "selected",
    });
    expect(policyRankingForExperiment(run, "active-candidate")).toMatchObject({
      score: null,
      status: "candidate",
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

  it("reports equal top scores as an explicit deterministic tie", () => {
    const ranking = suggestion("suggested", 0.438, [
      ["suggested", 0.438],
      ["also-best", 0.438],
      ["lower", 0.3],
    ], "tension_first");

    expect(policyRankingForSuggestion(
      ranking,
      node("suggested"),
      metrics("suggested"),
    )).toMatchObject({ score: 0.438, status: "suggested_tie" });
    expect(policyRankingForSuggestion(
      ranking,
      node("also-best"),
      metrics("also-best"),
    )).toMatchObject({ score: 0.438, status: "tied_best" });
    expect(policyRankingForSuggestion(
      ranking,
      node("lower"),
      metrics("lower"),
    )).toMatchObject({ score: 0.3, status: "available" });
  });

  it("shows the inspected node's values in its policy calculation", () => {
    const ranking = policyRankingForSuggestion(
      suggestion("suggested", 0.438, [["suggested", 0.438]], "tension_first"),
      node("suggested"),
      metrics("suggested"),
    );

    expect(policyScoreCalculation(ranking)).toEqual([
      "0.60 × 0.333",
      "+ 0.25 × 0.960",
      "+ 0.15 × 0.000",
      "= 0.438",
    ]);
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
    for (const policy of ["tension_first", "greedy_tension", "consensus_first"] as const) {
      const lines = policyAnalysisExplanation(policy).lines;
      expect(lines[1]).toContain("branch novelty");
      expect(lines.every((line) => line === line.toLowerCase())).toBe(true);
    }
    expect(policyAnalysisExplanation("greedy_tension").lines[0]).toContain("alignment gap");
    expect(policyAnalysisExplanation("consensus_first").lines[0]).toContain("shared alignment");
    expect(policyAnalysisExplanation("breadth_first")).toEqual({
      title: "Breadth First traversal",
      lines: ["Traverses the tree level by level, from the root downward."],
      presentation: "prose",
    });
  });
});
