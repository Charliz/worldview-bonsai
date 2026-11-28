import { describe, expect, it } from "vitest";
import type { AgentEvaluation, BonsaiNode, BonsaiTree } from "@/lib/types";
import {
  batchHasResolvedEvaluations,
  displayStatusForNode,
  evaluationBatchProgress,
  nodeHasResolvedEvaluations,
  nodeEvaluationIsInProgress,
  pruningStatusForNode,
} from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { overlappingGroups, worldviewMapData } from "./worldviewMapData";

const noLenses: LensState = {
  cambridge: false,
  heidelberg: false,
  intersection: false,
};

const masterLens: LensState = {
  cambridge: false,
  heidelberg: false,
  intersection: true,
};

function evaluation(
  agentId: "cambridge" | "heidelberg",
  decision: "keep" | "prune",
): AgentEvaluation {
  return {
    agent_id: agentId,
    decision,
    alignment_score: decision === "keep" ? 1 : -1,
    worldview_alignment: null, principle_coverage: 0,
    principle_annotation: { redundancies: [], readings:
      (agentId === "cambridge" ? ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]
        : ["P09", "P10", "P11", "P12", "P05", "P13", "P14", "P15"])
        .reduce<Record<string, 0>>((readings, id) => ({ ...readings, [id]: 0 }), {}) },
    stance: decision === "prune" ? "oppose" : "support",
    candidate_basis: "Claim",
    grounding_corrected: false,
    corpus_resonance: 0.5,
    reason: `${agentId} ${decision}`,
  };
}

function node({
  nodeId,
  parentId,
  depth,
  cambridge,
  heidelberg,
  childrenIds = [],
}: {
  nodeId: string;
  parentId: string | null;
  depth: number;
  cambridge?: "keep" | "prune";
  heidelberg?: "keep" | "prune";
  childrenIds?: string[];
}): BonsaiNode {
  return {
    node_id: nodeId,
    parent_id: parentId,
    thesis: nodeId,
    debate_position: parentId === null ? null : "supports",
    new_contribution: parentId === null ? null : `New contribution for ${nodeId}`,
    bm25_keywords: [],
    depth,
    children_ids: childrenIds,
    evaluations: {
      cambridge: cambridge ? evaluation("cambridge", cambridge) : null,
      heidelberg: heidelberg ? evaluation("heidelberg", heidelberg) : null,
    },
  };
}

function tree(nodes: BonsaiNode[]): BonsaiTree {
  return {
    tree_id: "tree",
    session_id: "session",
    root_node_id: "root",
    nodes,
    edges: nodes.flatMap((item) => (
      item.parent_id ? [{ source: item.parent_id, target: item.node_id }] : []
    )),
    evaluation_status: "complete",
    evaluation_errors: [],
  };
}

describe("worldview map", () => {
  const root = node({ nodeId: "root", parentId: null, depth: 0 });
  function scored(id: string, x: number | null, y: number | null, decision: "keep" | "prune" = "keep") {
    const child = node({ nodeId: id, parentId: "root", depth: 1, cambridge: "keep", heidelberg: decision });
    child.evaluations.cambridge!.worldview_alignment = x;
    child.evaluations.heidelberg!.worldview_alignment = y;
    return child;
  }

  it("uses reported scores as coordinates and decisions, not scores, to mark splits", () => {
    const data = tree([root, scored("a", 0, 0.5), scored("b", 0, 0.5, "prune"), scored("c", 0, 0.50001)]);
    const result = worldviewMapData(data, noLenses, new Set(["root", "a", "b", "c"]));
    expect(result.plotted).toBe(3);
    expect(result.groups).toHaveLength(2);
    expect(result.groups[0]).toMatchObject({ x: 0, y: 0.5, entries: [{ id: "a", split: false }, { id: "b", split: true }] });
  });

  it("never plots the seed, unrevealed scores, missing scores, or branches hidden by the lens", () => {
    const data = tree([root, scored("a", 0.5, 1), scored("b", 0.6, null), scored("c", 1, 0, "prune")]);
    const revealed = new Set(["root", "b", "c"]);
    expect(worldviewMapData(data, masterLens, revealed)).toEqual({ groups: [], plotted: 0, total: 1 });
    expect(worldviewMapData(data, noLenses, revealed)).toMatchObject({ plotted: 1, total: 2 });
  });

  it("offers nearby theses together only when their rendered targets overlap", () => {
    const nodes = [root, scored("a", 0.5, 0.5), scored("b", 0.55, 0.54), scored("c", 0.5, 0.8)];
    const { groups } = worldviewMapData(tree(nodes), noLenses, new Set(nodes.map(n => n.node_id)));
    expect(overlappingGroups(groups, groups[0], { width: 300, height: 300 }, 24)).toEqual(groups.slice(0, 2));
    expect(overlappingGroups(groups, groups[0], { width: 600, height: 600 }, 24)).toEqual([groups[0]]);
  });
});

describe("Bonsai reveal state", () => {
  it("names the opposing NPCs within the active lens", () => {
    const branch = node({ nodeId: "child", parentId: "root", depth: 1,
      cambridge: "prune", heidelberg: "prune" });
    expect(pruningStatusForNode(branch, noLenses)).toBe("Opposed by both NPCs");
    expect(pruningStatusForNode(branch, masterLens)).toBe("Opposed by both NPCs");
    expect(pruningStatusForNode(branch, { ...noLenses, cambridge: true })).toBe("Opposed by Cambridge");
    expect(pruningStatusForNode(branch, { ...noLenses, heidelberg: true })).toBe("Opposed by Heidelberg");
    branch.evaluations.cambridge = evaluation("cambridge", "keep");
    expect(pruningStatusForNode(branch, noLenses)).toBe("Opposed by Heidelberg");
    branch.evaluations.cambridge = evaluation("cambridge", "prune");
    branch.evaluations.heidelberg = evaluation("heidelberg", "keep");
    expect(pruningStatusForNode(branch, noLenses)).toBe("Opposed by Cambridge");
  });

  it("does not call a skipped evaluation direct opposition", () => {
    const branch = node({ nodeId: "child", parentId: "root", depth: 1, heidelberg: "keep" });
    branch.evaluations.cambridge = {
      ...evaluation("cambridge", "keep"), decision: "skipped", stance: null,
      alignment_score: null, candidate_basis: "", principle_annotation: null,
      principle_coverage: null, corpus_resonance: null,
    };
    expect(pruningStatusForNode(branch, noLenses)).toBe("Pruned upstream by Cambridge");
    branch.evaluations.heidelberg = evaluation("heidelberg", "prune");
    expect(pruningStatusForNode(branch, noLenses)).toBe("Opposed by Heidelberg");
  });

  it("reports evaluation progress for the current growth batch", () => {
    const bonsai = tree([
      node({ nodeId: "root", parentId: null, depth: 0 }),
      node({
        nodeId: "complete",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
        heidelberg: "keep",
      }),
      node({
        nodeId: "evaluating",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
      }),
    ]);

    expect(evaluationBatchProgress(bonsai, ["complete", "evaluating"])).toEqual({
      completed: 1,
      total: 2,
    });
  });

  it("animates evaluation only for unresolved nodes", () => {
    const resolved = node({
      nodeId: "resolved",
      parentId: "root",
      depth: 1,
      cambridge: "keep",
      heidelberg: "keep",
    });
    const unresolved = node({
      nodeId: "unresolved",
      parentId: "root",
      depth: 1,
      cambridge: "keep",
    });

    expect(nodeEvaluationIsInProgress(resolved, "evaluating")).toBe(false);
    expect(nodeEvaluationIsInProgress(unresolved, "evaluating")).toBe(true);
    expect(nodeEvaluationIsInProgress(unresolved, "failed")).toBe(false);
  });

  it("keeps a resolved new batch pending while older nodes remain revealed", () => {
    const bonsai = tree([
      node({ nodeId: "root", parentId: null, depth: 0, childrenIds: ["old"] }),
      node({
        nodeId: "old",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
        heidelberg: "keep",
        childrenIds: ["new"],
      }),
      node({
        nodeId: "new",
        parentId: "old",
        depth: 2,
        cambridge: "keep",
        heidelberg: "prune",
      }),
    ]);
    const revealed = new Set(["root", "old"]);
    const hidden = computeHiddenNodeIds(bonsai, noLenses, revealed);

    expect(batchHasResolvedEvaluations(bonsai, ["new"])).toBe(true);
    expect(nodeHasResolvedEvaluations(bonsai.nodes[2])).toBe(true);
    expect(nodeEvaluationIsInProgress(bonsai.nodes[2], "complete")).toBe(false);
    expect(displayStatusForNode(bonsai.nodes[1], bonsai, noLenses, hidden, revealed)).toBe("green");
    expect(displayStatusForNode(bonsai.nodes[2], bonsai, noLenses, hidden, revealed)).toBe("pending");
  });

  it("does not let an active lens hide an evaluated but unrevealed node", () => {
    const bonsai = tree([
      node({ nodeId: "root", parentId: null, depth: 0, childrenIds: ["new"] }),
      node({
        nodeId: "new",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
        heidelberg: "prune",
      }),
    ]);
    const revealed = new Set(["root"]);
    const hidden = computeHiddenNodeIds(bonsai, masterLens, revealed);

    expect(hidden.has("new")).toBe(false);
    expect(displayStatusForNode(bonsai.nodes[1], bonsai, masterLens, hidden, revealed)).toBe("pending");
  });

  it("reveals rejection as a stump before a lens hides its branch", () => {
    const bonsai = tree([
      node({ nodeId: "root", parentId: null, depth: 0, childrenIds: ["rejected"] }),
      node({
        nodeId: "rejected",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
        heidelberg: "prune",
        childrenIds: ["descendant"],
      }),
      node({ nodeId: "descendant", parentId: "rejected", depth: 2 }),
    ]);
    const revealed = new Set(["root", "rejected"]);
    const unfilteredHidden = computeHiddenNodeIds(bonsai, noLenses, revealed);

    expect(
      displayStatusForNode(bonsai.nodes[1], bonsai, noLenses, unfilteredHidden, revealed),
    ).toBe("stump");

    const masterHidden = computeHiddenNodeIds(bonsai, masterLens, revealed);
    expect(masterHidden).toEqual(new Set(["rejected", "descendant"]));
  });

  it("lets the Cambridge lens restore a Cambridge-kept branch", () => {
    const bonsai = tree([
      node({ nodeId: "root", parentId: null, depth: 0, childrenIds: ["contested"] }),
      node({
        nodeId: "contested",
        parentId: "root",
        depth: 1,
        cambridge: "keep",
        heidelberg: "prune",
      }),
    ]);
    const revealed = new Set(["root", "contested"]);
    const cambridgeLens: LensState = {
      cambridge: true,
      heidelberg: false,
      intersection: false,
    };
    const hidden = computeHiddenNodeIds(bonsai, cambridgeLens, revealed);

    expect(hidden.has("contested")).toBe(false);
    expect(
      displayStatusForNode(bonsai.nodes[1], bonsai, cambridgeLens, hidden, revealed),
    ).toBe("green");
  });
});
