import type { BonsaiSearchPolicy } from "@/lib/types";
import type { ExperimentSelectionTrailItem } from "./experimentSelectionTrailModel";
import { searchPolicyName } from "./searchPolicyLabels";

export function trailMarkerCaption(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  if (item.kind === "step" && item.depth === 0) {
    return "Start";
  }
  if (policy === "breadth_first") {
    return "Level order";
  }
  return item.priority === null ? "Not scored" : `Score ${item.priority.toFixed(2)}`;
}

export function trailMarkerTooltip(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  if (item.kind === "next_choice") {
    return `Next choice by ${searchPolicyName(policy)} · not grown`;
  }
  if (item.depth === 0) {
    return "The seed grows first.";
  }
  return `Selected by ${searchPolicyName(policy)} at step ${item.stepNumber}.`;
}

export function trailCaptionTooltip(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  if (item.kind === "step" && item.depth === 0) {
    return "The seed grows first.";
  }
  if (policy === "breadth_first") {
    return "Traverses the tree level by level, from the root downward.";
  }
  return item.priority === null
    ? "No policy score was calculated."
    : "Used to rank eligible branches.";
}
