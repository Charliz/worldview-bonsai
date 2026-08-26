import { describe, expect, it } from "vitest";
import type { BonsaiSearchSuggestion } from "@/lib/types";
import { suggestionStatus } from "./searchPolicyStatus";

function status(suggestion: BonsaiSearchSuggestion | null): string {
  return suggestionStatus({
    suggestion,
    isLoading: false,
    isWaitingForEvaluation: false,
    isAwaitingReveal: false,
  });
}

describe("Growth Guide status", () => {
  it("does not describe a missing local result as an empty frontier", () => {
    expect(status(null)).toBe("Branch ranking unavailable");
  });

  it("reports an empty frontier only when the backend returns one", () => {
    expect(status({
      tree_id: "tree",
      policy: "tension_first",
      node_id: null,
      frontier_size: 0,
      priority_score: null,
      components: null,
      ranked_candidates: [],
      reason: "No unexpanded Master Bonsai branches are available.",
    })).toBe("No unexpanded Master survivor available");
  });
});
