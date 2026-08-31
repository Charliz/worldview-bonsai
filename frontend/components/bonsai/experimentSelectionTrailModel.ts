import type { BonsaiExperiment, BonsaiSearchSuggestion, BonsaiTree } from "@/lib/types";
import { topScoreTieCount } from "./policyTies";

export type ExperimentSelectionTrailItem = {
  kind: "step" | "next_choice";
  nodeId: string;
  stepNumber: number;
  depth: number;
  thesis: string;
  priority: number | null;
  tiedTopCount: number;
};

type TrailExperiment = Pick<BonsaiExperiment, "trace" | "next_choice">;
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

  const nextChoice = experiment.next_choice;
  if (!nextChoice?.node_id) {
    return items;
  }

  const node = nodesById.get(nextChoice.node_id);
  items.push({
    kind: "next_choice",
    nodeId: nextChoice.node_id,
    stepNumber: nextChoiceStepNumber(experiment) ?? items.length + 1,
    depth: node?.depth ?? candidateDepth(nextChoice, nextChoice.node_id),
    thesis: node?.thesis ?? nextChoice.node_id,
    priority: nextChoice.priority_score,
    tiedTopCount: topScoreTieCount(nextChoice),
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
