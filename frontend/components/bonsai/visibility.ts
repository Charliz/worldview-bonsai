import type { BonsaiNode, BonsaiTree, EvaluationReceipt } from "@/lib/types";

export type LensState = {
  cambridge: boolean;
  heidelberg: boolean;
  intersection: boolean;
};

type Agent = "cambridge" | "heidelberg";

function receiptFor(node: BonsaiNode, agent: Agent): EvaluationReceipt | null | undefined {
  return node.evaluations?.[agent];
}

function isRejected(receipt: EvaluationReceipt | null | undefined): boolean {
  return receipt?.action === "prune" || receipt?.action === "skipped";
}

function isKept(receipt: EvaluationReceipt | null | undefined): boolean {
  return receipt?.action === "keep";
}

export function shouldHideNode(node: BonsaiNode, tree: BonsaiTree, lenses: LensState): boolean {
  if (node.node_id === tree.root_node_id) {
    return false;
  }

  const cambridge = receiptFor(node, "cambridge");
  const heidelberg = receiptFor(node, "heidelberg");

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

export function computeHiddenNodeIds(tree: BonsaiTree, lenses: LensState): Set<string> {
  const byParent = new Map<string, BonsaiNode[]>();
  for (const node of tree.nodes) {
    if (!node.parent_id) {
      continue;
    }
    byParent.set(node.parent_id, [...(byParent.get(node.parent_id) ?? []), node]);
  }

  const hidden = new Set<string>();
  const visit = (node: BonsaiNode, parentHidden: boolean) => {
    const hiddenHere = parentHidden || shouldHideNode(node, tree, lenses);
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
