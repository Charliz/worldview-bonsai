import { describe, expect, it } from "vitest";
import { isValidNodeBudget, stepNodeBudget } from "./nodeBudget";

describe("experiment node budget", () => {
  it.each([3, 6, 12, 60])("accepts the valid budget %s", (budget) => {
    expect(isValidNodeBudget(budget)).toBe(true);
  });

  it.each([0, 4, 7.5, 63])("rejects the invalid budget %s", (budget) => {
    expect(isValidNodeBudget(budget)).toBe(false);
  });

  it("steps by one three-child growth and never drops below three", () => {
    expect(stepNodeBudget(12, -1)).toBe(9);
    expect(stepNodeBudget(3, -1)).toBe(3);
    expect(stepNodeBudget(3, 1)).toBe(6);
    expect(stepNodeBudget(60, 1)).toBe(60);
  });
});
