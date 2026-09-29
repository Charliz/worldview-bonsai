import { describe, expect, it } from "vitest";
import type { BonsaiTree } from "../../lib/types";
import type { BonsaiFlowNode } from "./BonsaiNode";
import { growthPlaceholders } from "./growthPlaceholders";
import { growthIsActive, growthProgressLabel } from "./growthProgress";
import { layoutGraph } from "./layout";

function fixture(): BonsaiTree {
  return {
    tree_id: "tree", session_id: "s", root_node_id: "root", evaluation_status: "idle", evaluation_errors: [],
    nodes: [{ node_id: "root", parent_id: null, thesis: "Seed", depth: 0, children_ids: [],
      debate_position: null, new_contribution: null, bm25_keywords: [], evaluations: {} }],
    edges: [],
    growth_operation: { operation_id: "op", parent_id: "root", node_ids: ["a", "b", "c"],
      status: "generating", completed: 0, total: 2, error: null, agent_status: {} },
  };
}

describe("background growth presentation", () => {
  it("adds three non-selectable placeholders without changing the real tree", () => {
    const tree = fixture();
    const view = growthPlaceholders(tree, new Set());
    expect(view.nodes.map((n) => n.id)).toEqual(["a", "b", "c"]);
    expect(view.nodes.every((n) => n.selectable === false && n.focusable === false)).toBe(true);
    expect(view.edges.every((e) => e.source === "root" && e.style?.strokeDasharray)).toBe(true);
    expect(view.edges.every((e) => e.animated)).toBe(true);
    expect(tree.nodes).toHaveLength(1);
    expect(tree.nodes[0].children_ids).toEqual([]);
  });

  it("updates real progress without changing IDs or layout", () => {
    const tree = fixture();
    const before = growthPlaceholders(tree, new Set());
    tree.growth_operation!.status = "evaluating";
    tree.growth_operation!.completed = 1;
    tree.growth_operation!.agent_status = { cambridge: "complete", heidelberg: "evaluating" };
    const after = growthPlaceholders(tree, new Set());
    expect(after.nodes[0].data.loading).toBe("Evaluating worldviews...");
    expect(growthProgressLabel(tree.growth_operation)).toBe("Cambridge complete · Heidelberg evaluating");
    expect(after.edges.every((edge) => edge.animated && edge.style?.strokeDasharray)).toBe(true);
    expect(layoutGraph(before.nodes, before.edges).nodes.map((n) => n.position))
      .toEqual(layoutGraph(after.nodes, after.edges).nodes.map((n) => n.position));
    expect(after.nodes.map((n) => n.id)).toEqual(before.nodes.map((n) => n.id));
  });

  it("uses identical geometry when placeholders become real nodes", () => {
    const view = growthPlaceholders(fixture(), new Set());
    const root: BonsaiFlowNode = { ...view.nodes[0], id: "root", data: { ...view.nodes[0].data, depth: 0 } };
    const before = layoutGraph([root, ...view.nodes], view.edges);
    const after = layoutGraph([root, ...view.nodes.map((node) => ({ ...node,
      selectable: true, data: { ...node.data, loading: undefined, thesis: "Selected thesis" },
    }))], view.edges);
    expect(after.nodes.map((n) => [n.id, n.position])).toEqual(before.nodes.map((n) => [n.id, n.position]));
  });

  it.each(["complete", "failed"] as const)("removes placeholders on %s", (status) => {
    const tree = fixture();
    tree.growth_operation!.status = status;
    expect(growthIsActive(tree.growth_operation)).toBe(false);
    expect(growthPlaceholders(tree, new Set())).toEqual({ nodes: [], edges: [] });
  });

  it("respects hidden parents and does not duplicate committed IDs", () => {
    const tree = fixture();
    expect(growthPlaceholders(tree, new Set(["root"])).nodes.every((n) => n.hidden)).toBe(true);
    tree.nodes.push({ ...tree.nodes[0], node_id: "a", parent_id: "root" });
    expect(growthPlaceholders(tree, new Set()).nodes.map((n) => n.id)).toEqual(["b", "c"]);
  });

  it("leaves experiments unchanged and counts only active evaluators", () => {
    const tree = fixture();
    tree.growth_operation!.status = "evaluating";
    tree.growth_operation!.total = 1;
    tree.growth_operation!.completed = 1;
    tree.growth_operation!.agent_status = { cambridge: "complete", heidelberg: "skipped" };
    expect(growthProgressLabel(tree.growth_operation)).toBe("Cambridge complete");
    tree.growth_operation = null;
    expect(growthPlaceholders(tree, new Set()).nodes).toEqual([]);
    expect(growthIsActive(undefined)).toBe(false);
  });
});
