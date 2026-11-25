import type { Edge } from "@xyflow/react";
import type { BonsaiTree } from "@/lib/types";
import type { BonsaiFlowNode } from "./BonsaiNode";
import { growthIsActive } from "./growthProgress";

// These are view-only nodes. Their IDs and dimensions are reused by the committed batch.
export function growthPlaceholders(tree: BonsaiTree, hidden: ReadonlySet<string>): {
  nodes: BonsaiFlowNode[];
  edges: Edge[];
} {
  const operation = tree.growth_operation;
  const parent = tree.nodes.find((node) => node.node_id === operation?.parent_id);
  if (!operation || !growthIsActive(operation) || !parent) return { nodes: [], edges: [] };
  const ids = operation.node_ids.filter((id) => !tree.nodes.some((node) => node.node_id === id));
  return {
    nodes: ids.map((id) => ({
      id, type: "bonsai", position: { x: 0, y: 0 },
      hidden: hidden.has(parent.node_id), selectable: false, focusable: false,
      data: {
        thesis: "", depth: parent.depth + 1, isRoot: false, status: "pending",
        evaluationsResolved: false, pruningStatus: "", suggested: false,
        loading: operation.status === "generating" ? "Generating branches..." : "Evaluating worldviews...",
      },
    })),
    edges: ids.map((id) => ({
      id: `${parent.node_id}-${id}`, source: parent.node_id, target: id,
      hidden: hidden.has(parent.node_id),
      animated: true,
      style: { stroke: "#a1a1a6", strokeWidth: 1.5, strokeDasharray: "4 5" },
    })),
  };
}
