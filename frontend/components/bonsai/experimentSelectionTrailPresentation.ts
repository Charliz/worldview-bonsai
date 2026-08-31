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
  if (item.priority === null) {
    return "Not scored";
  }
  return item.tiedTopCount > 1
    ? `Tie · ${item.priority.toFixed(3)}`
    : `Score ${item.priority.toFixed(3)}`;
}

export function trailMarkerTooltip(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  if (item.kind === "next_choice") {
    if (item.tiedTopCount > 1) {
      return `Next choice by ${searchPolicyName(policy)} after a ${item.tiedTopCount}-branch score tie; tree order resolved the tie.`;
    }
    return `Next choice by ${searchPolicyName(policy)} · not grown`;
  }
  if (item.depth === 0) {
    return "The seed grows first.";
  }
  if (item.tiedTopCount > 1) {
    return `Selected by ${searchPolicyName(policy)} at step ${item.stepNumber} after a ${item.tiedTopCount}-branch score tie; tree order resolved the tie.`;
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
