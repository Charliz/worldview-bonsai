import type { BonsaiNode, BonsaiTree, EvaluationReceipt } from "@/lib/types";
import type { LensState } from "./visibility";

export type NodeDisplayStatus = "pending" | "green" | "stump" | "hidden";

function receiptFor(node: BonsaiNode, agent: "cambridge" | "heidelberg"): EvaluationReceipt | null | undefined {
  return node.evaluations?.[agent];
}

function hasBothReceipts(node: BonsaiNode): boolean {
  return Boolean(receiptFor(node, "cambridge") && receiptFor(node, "heidelberg"));
}

function survivesAgent(receipt: EvaluationReceipt | null | undefined): boolean {
  return receipt?.action === "keep";
}

function activeAgents(lenses: LensState): Array<"cambridge" | "heidelberg"> {
  if (lenses.intersection) {
    return ["cambridge", "heidelberg"];
  }
  const selected: Array<"cambridge" | "heidelberg"> = [];
  if (lenses.cambridge) {
    selected.push("cambridge");
  }
  if (lenses.heidelberg) {
    selected.push("heidelberg");
  }
  return selected;
}

export function hasUnresolvedEvaluations(tree: BonsaiTree): boolean {
  return tree.nodes.some((node) => node.node_id !== tree.root_node_id && !hasBothReceipts(node));
}

export function displayStatusForNode(
  node: BonsaiNode,
  tree: BonsaiTree,
  lenses: LensState,
  hiddenNodeIds: Set<string>,
  worldviewApplied: boolean,
): NodeDisplayStatus {
  if (hiddenNodeIds.has(node.node_id)) {
    return "hidden";
  }
  if (node.node_id === tree.root_node_id) {
    return "green";
  }
  if (!worldviewApplied || !hasBothReceipts(node)) {
    return "pending";
  }

  const agents = activeAgents(lenses);
  if (agents.length === 0) {
    return "green";
  }

  const survives = agents.every((agent) => survivesAgent(receiptFor(node, agent)));
  return survives ? "green" : "stump";
}

export function failureLogForNode(node: BonsaiNode): string {
  const receipts = [receiptFor(node, "cambridge"), receiptFor(node, "heidelberg")].filter(Boolean) as EvaluationReceipt[];
  const rejected = receipts.find((receipt) => receipt.action === "prune" || receipt.action === "skipped");
  return rejected?.log ?? "Branch rejected by the active worldview.";
}
