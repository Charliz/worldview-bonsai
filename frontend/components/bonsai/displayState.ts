import type { BonsaiNode, BonsaiTree, AgentEvaluation } from "@/lib/types";
import type { LensState } from "./visibility";

export type NodeDisplayStatus = "pending" | "green" | "stump" | "hidden";

function evaluationFor(node: BonsaiNode, agent: "cambridge" | "heidelberg"): AgentEvaluation | null | undefined {
  return node.evaluations?.[agent];
}

function hasBothEvaluations(node: BonsaiNode): boolean {
  return Boolean(evaluationFor(node, "cambridge") && evaluationFor(node, "heidelberg"));
}

function survivesAgent(evaluation: AgentEvaluation | null | undefined): boolean {
  return evaluation?.decision === "keep";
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
  return tree.nodes.some((node) => node.node_id !== tree.root_node_id && !hasBothEvaluations(node));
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
  if (!worldviewApplied || !hasBothEvaluations(node)) {
    return "pending";
  }

  const agents = activeAgents(lenses);
  if (agents.length === 0) {
    return "green";
  }

  const survives = agents.every((agent) => survivesAgent(evaluationFor(node, agent)));
  return survives ? "green" : "stump";
}

export function failureLogForNode(node: BonsaiNode): string {
  const evaluations = [evaluationFor(node, "cambridge"), evaluationFor(node, "heidelberg")].filter(Boolean) as AgentEvaluation[];
  const rejected = evaluations.find((evaluation) => evaluation.decision === "prune" || evaluation.decision === "skipped");
  return rejected?.reason ?? "Branch rejected by the active worldview.";
}
