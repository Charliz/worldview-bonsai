import type { BonsaiSearchSuggestion } from "@/lib/types";

export function suggestionStatus({
  suggestion,
  isLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
}: {
  suggestion: BonsaiSearchSuggestion | null;
  isLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
}): string {
  if (isWaitingForEvaluation) {
    return "Waiting for agent evaluations";
  }
  if (isAwaitingReveal) {
    return "Apply worldviews to continue";
  }
  if (isLoading) {
    return "Ranking the Master frontier";
  }
  if (!suggestion) {
    return "Branch ranking unavailable";
  }
  if (!suggestion.node_id) {
    return "No unexpanded Master survivor available";
  }
  if (suggestion.priority_score === null) {
    return "Suggested branch highlighted";
  }
  return `Suggested branch highlighted | priority ${suggestion.priority_score.toFixed(2)}`;
}
