import type { BonsaiTree } from "@/lib/types";

export function policyTrailEdgeIds(
  tree: Pick<BonsaiTree, "nodes">,
  policyStepByNodeId: ReadonlyMap<string, number>,
): ReadonlySet<string> {
  const edgeIds = new Set<string>();
  for (const node of tree.nodes) {
    if (node.parent_id && policyStepByNodeId.has(node.node_id)) {
      edgeIds.add(`${node.parent_id}-${node.node_id}`);
    }
  }
  return edgeIds;
}
