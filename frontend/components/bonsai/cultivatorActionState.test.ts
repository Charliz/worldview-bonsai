import { describe, expect, it } from "vitest";
import { cultivatorActionState } from "./cultivatorActionState";

const base = {
  canGrow: false,
  canApply: false,
  isSeedSelected: false,
  isSprouting: false,
  isApplying: false,
  evaluationProgress: null,
  evaluationFailed: false,
};

describe("cultivatorActionState", () => {
  it("offers growth for a selected Kept leaf", () => {
    expect(cultivatorActionState({ ...base, canGrow: true })).toMatchObject({
      command: "grow",
      label: "Grow branch",
      disabled: false,
    });
  });

  it("describes the unscored root as a seed", () => {
    expect(
      cultivatorActionState({ ...base, canGrow: true, isSeedSelected: true }).status,
    ).toBe("Seed is ready to grow");
  });

  it("separates sprouting from evaluator progress", () => {
    expect(cultivatorActionState({ ...base, isSprouting: true }).label).toBe("Preparing branches...");
    expect(
      cultivatorActionState({
        ...base,
        evaluationProgress: { completed: 1, total: 3 },
      }).label,
    ).toBe("Evaluating 1/3");
  });

  it("offers Apply only when the whole batch is ready", () => {
    expect(
      cultivatorActionState({
        ...base,
        canApply: true,
        evaluationProgress: { completed: 3, total: 3 },
      }),
    ).toMatchObject({ command: "apply", label: "Apply worldviews", disabled: false });
  });
});
