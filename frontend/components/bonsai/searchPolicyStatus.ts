import type { BonsaiSearchPolicy, BonsaiSearchSuggestion } from "@/lib/types";
import { searchPolicyName } from "./searchPolicyLabels";

export function suggestionStatus({
  policy,
  suggestion,
  isLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
}: {
  policy: BonsaiSearchPolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
}): string {
  const policyName = searchPolicyName(policy);
  if (isWaitingForEvaluation) {
    return "Waiting for agent evaluations";
  }
  if (isAwaitingReveal) {
    return "Apply worldviews to continue";
  }
  if (isLoading) {
    return `${policyName} is ranking the Master frontier`;
  }
  if (!suggestion) {
    return `${policyName} suggestion unavailable`;
  }
  if (!suggestion.node_id) {
    return `${policyName} · no unexpanded Master survivor available`;
  }
  const branchCount = suggestion.frontier_size;
  const branchLabel = branchCount === 1 ? "branch" : "branches";
  const summary = `${searchPolicyName(suggestion.policy)} suggestion · ${branchCount} available Master ${branchLabel}`;
  if (suggestion.priority_score === null) {
    return summary;
  }
  return `${summary} · policy score ${suggestion.priority_score.toFixed(2)}`;
}
