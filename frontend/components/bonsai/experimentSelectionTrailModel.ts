import type { BonsaiExperiment, BonsaiSearchSuggestion, BonsaiTree } from "@/lib/types";
import { topScoreTieCount } from "./policyTies";

export type ExperimentSelectionTrailItem = {
  kind: "step" | "active" | "next_choice";
  nodeId: string;
  stepNumber: number;
  depth: number;
  thesis: string;
  priority: number | null;
  tiedTopCount: number;
};

type TrailExperiment = Pick<BonsaiExperiment, "trace" | "next_choice" | "active_selection" | "status">;
type TrailTree = Pick<BonsaiTree, "nodes">;

export function buildExperimentSelectionTrail(
  experiment: TrailExperiment,
  tree: TrailTree | null,
): ExperimentSelectionTrailItem[] {
  const nodesById = new Map(tree?.nodes.map((node) => [node.node_id, node]) ?? []);
  const items = experiment.trace.flatMap<ExperimentSelectionTrailItem>((step) => {
    const nodeId = step.selection.node_id;
    if (!nodeId) {
      return [];
    }
    const node = nodesById.get(nodeId);
    return [{
      kind: "step",
      nodeId,
      stepNumber: step.step_index,
      depth: node?.depth ?? candidateDepth(step.selection, nodeId),
      thesis: node?.thesis ?? nodeId,
      priority: step.selection.priority_score,
      tiedTopCount: topScoreTieCount(step.selection),
    }];
  });

  const running = experiment.status !== "complete" && experiment.status !== "failed";
  const active = running ? experiment.active_selection : null;
  const selection = active ?? experiment.next_choice;
  if (!selection?.node_id || items.some(item => item.nodeId === selection.node_id)) {
    return items;
  }

  const node = nodesById.get(selection.node_id);
  items.push({
    kind: active ? "active" : "next_choice",
    nodeId: selection.node_id,
    stepNumber: (experiment.trace.at(-1)?.step_index ?? 0) + 1,
    depth: node?.depth ?? candidateDepth(selection, selection.node_id),
    thesis: node?.thesis ?? selection.node_id,
    priority: selection.priority_score,
    tiedTopCount: topScoreTieCount(selection),
  });
  return items;
}

export function policyStepByNodeId(
  experiment: Pick<BonsaiExperiment, "trace"> | null,
): ReadonlyMap<string, number> {
  const steps = new Map<string, number>();
  for (const step of experiment?.trace ?? []) {
    if (step.selection.node_id) {
      steps.set(step.selection.node_id, step.step_index);
    }
  }
  return steps;
}

export function nextChoiceStepNumber(
  experiment: Pick<BonsaiExperiment, "trace" | "next_choice"> | null,
): number | undefined {
  if (!experiment?.next_choice?.node_id) {
    return undefined;
  }
  return (experiment.trace.at(-1)?.step_index ?? 0) + 1;
}

function candidateDepth(
  selection: BonsaiSearchSuggestion,
  nodeId: string,
): number {
  return selection.ranked_candidates.find((candidate) => candidate.node_id === nodeId)?.depth ?? 0;
}
