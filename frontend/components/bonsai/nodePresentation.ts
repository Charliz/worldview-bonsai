import type { NodeDisplayStatus } from "./displayState";

export function nodeStateLabel(
  status: NodeDisplayStatus,
  isRoot: boolean,
): string {
  if (isRoot) {
    return "Seed";
  }
  const labels: Record<NodeDisplayStatus, string> = {
    pending: "Pending",
    green: "Kept",
    stump: "Pruned",
    hidden: "Hidden",
  };
  return labels[status];
}

export function nodeTooltipLabel({
  status,
  isRoot,
  evaluationsResolved,
  failureLog,
  suggested,
  suggestionLabel,
  policyStep,
  nextChoiceStep,
}: {
  status: NodeDisplayStatus;
  isRoot: boolean;
  evaluationsResolved: boolean;
  failureLog: string;
  suggested: boolean;
  suggestionLabel?: string;
  policyStep?: number;
  nextChoiceStep?: number;
}): string {
  if (status === "stump") {
    return failureLog;
  }
  if (nextChoiceStep !== undefined) {
    return suggestionLabel ?? `Next choice at step ${nextChoiceStep} · not grown`;
  }
  if (policyStep !== undefined) {
    return `Selected at step ${policyStep}`;
  }
  if (suggested) {
    return suggestionLabel ?? "Suggested by the active search policy";
  }
  if (status === "pending") {
    return evaluationsResolved
      ? "Agent evaluations complete"
      : "Agent evaluations in progress";
  }
  return nodeStateLabel(status, isRoot);
}
