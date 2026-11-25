import { describe, expect, it } from "vitest";
import { nodeStateLabel, nodeTooltipLabel } from "./nodePresentation";

const tooltipDefaults = {
  status: "green" as const,
  isRoot: false,
  evaluationsResolved: true,
  pruningStatus: "Opposed by both NPCs",
  suggested: false,
};

describe("Bonsai node presentation", () => {
  it("shows pruning status rather than a policy annotation for pruned nodes", () => {
    expect(nodeTooltipLabel({
      ...tooltipDefaults, status: "stump", policyStep: 2, policyName: "Tension First",
    })).toBe("Opposed by both NPCs");
  });
  it("uses clear evaluation-state labels", () => {
    expect(nodeStateLabel("green", true)).toBe("Seed");
    expect(nodeStateLabel("green", false)).toBe("Kept");
    expect(nodeStateLabel("stump", false)).toBe("Pruned");
  });

  it("distinguishes evaluating from ready pending nodes", () => {
    expect(nodeTooltipLabel({
      ...tooltipDefaults,
      status: "pending",
      evaluationsResolved: false,
    })).toBe("Agent evaluations in progress");
    expect(nodeTooltipLabel({
      ...tooltipDefaults,
      status: "pending",
      evaluationsResolved: true,
    })).toBe("Agent evaluations complete");
  });

  it("uses the supplied search-policy annotation", () => {
    expect(nodeTooltipLabel({
      ...tooltipDefaults,
      suggested: true,
      suggestionLabel: "Suggested by Consensus First",
    })).toBe("Suggested by Consensus First");
  });

  it("distinguishes selected steps from an ungrown next choice", () => {
    expect(nodeTooltipLabel({
      ...tooltipDefaults,
      policyStep: 2,
      policyName: "Tension First",
    })).toBe("Selected by Tension First at step 2.");
    expect(nodeTooltipLabel({
      ...tooltipDefaults,
      nextChoiceStep: 3,
    })).toBe("Next choice at step 3 · not grown");
  });
});
