import { describe, expect, it } from "vitest";
import { lensModeFromState, lensStateForMode } from "./lensMode";

describe("lens modes", () => {
  it.each([
    ["all", { cambridge: false, heidelberg: false, intersection: false }],
    ["cambridge", { cambridge: true, heidelberg: false, intersection: false }],
    ["heidelberg", { cambridge: false, heidelberg: true, intersection: false }],
    ["master", { cambridge: false, heidelberg: false, intersection: true }],
  ] as const)("maps %s to one exclusive lens state", (mode, expected) => {
    expect(lensStateForMode(mode)).toEqual(expected);
    expect(lensModeFromState(expected)).toBe(mode);
  });
});
