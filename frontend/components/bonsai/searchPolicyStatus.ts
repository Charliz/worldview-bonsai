import type { BonsaiSearchPolicy, BonsaiSearchSuggestion } from "@/lib/types";
import { topScoreTieCount } from "./policyTies";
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
  const priorityScore = suggestion.priority_score;
  if (priorityScore === null) {
    return summary;
  }
  const tiedTopCount = topScoreTieCount(suggestion);
  if (tiedTopCount > 1) {
    return `${searchPolicyName(suggestion.policy)} · ${tiedTopCount} branches tied at policy score ${priorityScore.toFixed(2)} · tree order resolved the suggestion`;
  }
  return `${summary} · policy score ${priorityScore.toFixed(2)}`;
}
