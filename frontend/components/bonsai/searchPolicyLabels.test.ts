import { describe, expect, it } from "vitest";
import { searchPolicyName, searchPolicyShortName } from "./searchPolicyLabels";

describe("search policy labels", () => {
  it("uses canonical full names", () => {
    expect(searchPolicyName("breadth_first")).toBe("Breadth First");
    expect(searchPolicyName("tension_first")).toBe("Tension First");
    expect(searchPolicyName("consensus_first")).toBe("Consensus First");
    expect(searchPolicyName("greedy_tension")).toBe("Greedy Tension");
  });

  it("provides compact button names", () => {
    expect(searchPolicyShortName("consensus_first")).toBe("Consensus");
    expect(searchPolicyShortName("greedy_tension")).toBe("Greedy");
  });
});
