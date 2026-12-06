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
    return `${policyName} is ranking eligible branches`;
  }
  if (!suggestion) {
    return `${policyName} suggestion unavailable`;
  }
  if (!suggestion.node_id) {
    return `${policyName} · no unexpanded branch kept by both`;
  }
  const branchCount = suggestion.frontier_size;
  const branchLabel = branchCount === 1 ? "branch" : "branches";
  const summary = `${searchPolicyName(suggestion.policy)} suggestion · ${branchCount} eligible ${branchLabel} kept by both`;
  const priorityScore = suggestion.priority_score;
  if (priorityScore === null) {
    return summary;
  }
  const tiedTopCount = topScoreTieCount(suggestion);
  if (tiedTopCount > 1) {
    return `${searchPolicyName(suggestion.policy)} · ${tiedTopCount} branches tied at priority ${priorityScore.toFixed(3)} · tree order resolved the suggestion`;
  }
  return `${summary} · priority ${priorityScore.toFixed(3)}`;
}
