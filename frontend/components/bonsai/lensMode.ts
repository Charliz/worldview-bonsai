import type { LensState } from "./visibility";

export type LensMode = "all" | "cambridge" | "heidelberg" | "master";

export function lensStateForMode(mode: LensMode): LensState {
  return {
    cambridge: mode === "cambridge",
    heidelberg: mode === "heidelberg",
    intersection: mode === "master",
  };
}

export function lensModeFromState(lenses: LensState): LensMode {
  if (lenses.intersection) {
    return "master";
  }
  if (lenses.cambridge) {
    return "cambridge";
  }
  if (lenses.heidelberg) {
    return "heidelberg";
  }
  return "all";
}
