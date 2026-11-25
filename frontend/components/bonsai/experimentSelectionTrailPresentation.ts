import type { BonsaiSearchPolicy } from "@/lib/types";
import type { ExperimentSelectionTrailItem } from "./experimentSelectionTrailModel";
import { searchPolicyName } from "./searchPolicyLabels";

export function trailMarkerCaption(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  if (item.kind !== "next_choice" && item.depth === 0) {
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
    : `Priority ${item.priority.toFixed(3)}`;
}

export function trailMarkerTooltip(
  item: ExperimentSelectionTrailItem,
  policy: BonsaiSearchPolicy,
): string {
  const policyName = searchPolicyName(policy);
  if (item.kind === "active") {
    return `Growing at step ${item.stepNumber}. ${policyStepTooltip(policyName, item.stepNumber, item.depth === 0, item.tiedTopCount)}`;
  }
  if (item.kind === "next_choice") {
    return policyNextChoiceTooltip(
      policyName,
      item.stepNumber,
      item.tiedTopCount,
    );
  }
  return policyStepTooltip(
    policyName,
    item.stepNumber,
    item.depth === 0,
    item.tiedTopCount,
  );
}

export function policyStepTooltip(
  policyName: string,
  stepNumber: number,
  isSeed: boolean,
  tiedTopCount = 1,
): string {
  if (isSeed) {
    return "The seed grows first.";
  }
  if (tiedTopCount > 1) {
    return `Selected by ${policyName} at step ${stepNumber} after a ${tiedTopCount}-branch score tie; tree order resolved the tie.`;
  }
  return `Selected by ${policyName} at step ${stepNumber}.`;
}

export function policyNextChoiceTooltip(
  policyName: string,
  stepNumber: number,
  tiedTopCount = 1,
): string {
  if (tiedTopCount > 1) {
    return `Recommended next by ${policyName} at step ${stepNumber} after a ${tiedTopCount}-branch score tie; tree order resolved the tie.`;
  }
  return `Recommended next by ${policyName} at step ${stepNumber}. Not grown.`;
}
