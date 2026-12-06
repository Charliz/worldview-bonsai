import { describe, expect, it } from "vitest";
import type { BonsaiSearchSuggestion } from "@/lib/types";
import { suggestionStatus } from "./searchPolicyStatus";

function status(suggestion: BonsaiSearchSuggestion | null): string {
  return suggestionStatus({
    policy: "tension_first",
    suggestion,
    isLoading: false,
    isWaitingForEvaluation: false,
    isAwaitingReveal: false,
  });
}

describe("Cultivator search policy status", () => {
  it("does not describe a missing local result as an empty frontier", () => {
    expect(status(null)).toBe("Tension First suggestion unavailable");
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
      reason: "No unexpanded branches kept by both characters are available.",
    })).toBe("Tension First · no unexpanded branch kept by both");
  });

  it("names the policy, frontier size, and policy score", () => {
    expect(status({
      tree_id: "tree",
      policy: "tension_first",
      node_id: "node",
      frontier_size: 3,
      priority_score: 0.42,
      components: null,
      ranked_candidates: [],
      reason: "Highest policy score.",
    })).toBe("Tension First suggestion · 3 eligible branches kept by both · priority 0.420");
  });

  it("explains when creation order resolves an equal top score", () => {
    expect(status({
      tree_id: "tree",
      policy: "tension_first",
      node_id: "first",
      frontier_size: 3,
      priority_score: 0.438,
      components: null,
      ranked_candidates: [
        { node_id: "first", depth: 2, priority_score: 0.438, components: null },
        { node_id: "second", depth: 2, priority_score: 0.438, components: null },
        { node_id: "third", depth: 2, priority_score: 0.3, components: null },
      ],
      reason: "Equal top scores use creation order.",
    })).toBe(
      "Tension First · 2 branches tied at priority 0.438 · tree order resolved the suggestion",
    );
  });
});
