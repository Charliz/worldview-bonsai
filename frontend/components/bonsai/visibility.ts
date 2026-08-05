import type { BonsaiNode, BonsaiTree, AgentEvaluation } from "@/lib/types";

export type LensState = {
  cambridge: boolean;
  heidelberg: boolean;
  intersection: boolean;
};

type Agent = "cambridge" | "heidelberg";

function evaluationFor(node: BonsaiNode, agent: Agent): AgentEvaluation | null | undefined {
  return node.evaluations?.[agent];
}

function isRejected(evaluation: AgentEvaluation | null | undefined): boolean {
  return evaluation?.decision === "prune" || evaluation?.decision === "skipped";
}

function isKept(evaluation: AgentEvaluation | null | undefined): boolean {
  return evaluation?.decision === "keep";
}

export function shouldHideNode(
  node: BonsaiNode,
  tree: BonsaiTree,
  lenses: LensState,
  revealedNodeIds: ReadonlySet<string>,
): boolean {
  if (node.node_id === tree.root_node_id || !revealedNodeIds.has(node.node_id)) {
    return false;
  }

  const cambridge = evaluationFor(node, "cambridge");
  const heidelberg = evaluationFor(node, "heidelberg");

  if (lenses.intersection && cambridge && heidelberg && (!isKept(cambridge) || !isKept(heidelberg))) {
    return true;
  }
  if (lenses.cambridge && isRejected(cambridge)) {
    return true;
  }
  if (lenses.heidelberg && isRejected(heidelberg)) {
    return true;
  }
  return false;
}

export function computeHiddenNodeIds(
  tree: BonsaiTree,
  lenses: LensState,
  revealedNodeIds: ReadonlySet<string>,
): Set<string> {
  const byParent = new Map<string, BonsaiNode[]>();
  for (const node of tree.nodes) {
    if (!node.parent_id) {
      continue;
    }
    byParent.set(node.parent_id, [...(byParent.get(node.parent_id) ?? []), node]);
  }

  const hidden = new Set<string>();
  const visit = (node: BonsaiNode, parentHidden: boolean) => {
    const hiddenHere = parentHidden || shouldHideNode(node, tree, lenses, revealedNodeIds);
    if (hiddenHere) {
      hidden.add(node.node_id);
    }
    for (const child of byParent.get(node.node_id) ?? []) {
      visit(child, hiddenHere);
    }
  };

  const root = tree.nodes.find((node) => node.node_id === tree.root_node_id);
  if (root) {
    visit(root, false);
  }
  return hidden;
}
