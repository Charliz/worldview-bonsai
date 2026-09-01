import type { BonsaiTree } from "@/lib/types";

export function selectedPathEdgeIds(
  tree: Pick<BonsaiTree, "nodes">,
  selectedNodeId: string | null,
): ReadonlySet<string> {
  if (!selectedNodeId) {
    return new Set();
  }
  const nodesById = new Map(tree.nodes.map((node) => [node.node_id, node]));
  const edgeIds = new Set<string>();
  const visited = new Set<string>();
  let current = nodesById.get(selectedNodeId);

  while (current?.parent_id && !visited.has(current.node_id)) {
    visited.add(current.node_id);
    edgeIds.add(`${current.parent_id}-${current.node_id}`);
    current = nodesById.get(current.parent_id);
  }
  return edgeIds;
}
