import type { BonsaiNode, BonsaiTree, AgentEvaluation } from "@/lib/types";
import type { LensState } from "./visibility";

export type NodeDisplayStatus = "pending" | "green" | "stump" | "hidden";
export type EvaluationBatchProgress = {
  completed: number;
  total: number;
};

function evaluationFor(node: BonsaiNode, agent: "cambridge" | "heidelberg"): AgentEvaluation | null | undefined {
  return node.evaluations?.[agent];
}

export function nodeHasResolvedEvaluations(node: BonsaiNode): boolean {
  return Boolean(evaluationFor(node, "cambridge") && evaluationFor(node, "heidelberg"));
}

export function nodeEvaluationIsInProgress(
  node: BonsaiNode,
  evaluationStatus: BonsaiTree["evaluation_status"],
): boolean {
  return evaluationStatus === "evaluating" && !nodeHasResolvedEvaluations(node);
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
  // The unfiltered view still shows the Master result as green or stump.
  return selected.length > 0 ? selected : ["cambridge", "heidelberg"];
}

export function batchHasResolvedEvaluations(tree: BonsaiTree, nodeIds: readonly string[]): boolean {
  const progress = evaluationBatchProgress(tree, nodeIds);
  return progress.total > 0 && progress.completed === progress.total;
}

export function evaluationBatchProgress(
  tree: BonsaiTree,
  nodeIds: readonly string[],
): EvaluationBatchProgress {
  const nodesById = new Map(tree.nodes.map((node) => [node.node_id, node]));
  const completed = nodeIds.filter((nodeId) => {
    const node = nodesById.get(nodeId);
    return node ? nodeHasResolvedEvaluations(node) : false;
  }).length;
  return { completed, total: nodeIds.length };
}

export function displayStatusForNode(
  node: BonsaiNode,
  tree: BonsaiTree,
  lenses: LensState,
  hiddenNodeIds: Set<string>,
  revealedNodeIds: ReadonlySet<string>,
): NodeDisplayStatus {
  if (hiddenNodeIds.has(node.node_id)) {
    return "hidden";
  }
  if (node.node_id === tree.root_node_id) {
    return "green";
  }
  if (!revealedNodeIds.has(node.node_id) || !nodeHasResolvedEvaluations(node)) {
    return "pending";
  }

  const agents = activeAgents(lenses);
  if (agents.length === 0) {
    return "green";
  }

  const survives = agents.every((agent) => survivesAgent(evaluationFor(node, agent)));
  return survives ? "green" : "stump";
}

export function pruningStatusForNode(node: BonsaiNode, lenses: LensState): string {
  const agents = activeAgents(lenses);
  const opposed = agents.filter((agent) => evaluationFor(node, agent)?.decision === "prune");
  const skipped = agents.filter((agent) => evaluationFor(node, agent)?.decision === "skipped");
  const relevant = opposed.length > 0 ? opposed : skipped;
  if (relevant.length === 0) return "Pruned";
  const who = relevant.length === 2
    ? "both NPCs"
    : relevant[0] === "cambridge" ? "Cambridge" : "Heidelberg";
  return opposed.length > 0 ? `Opposed by ${who}` : `Pruned upstream by ${who}`;
}
