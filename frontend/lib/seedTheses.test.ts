import { describe, expect, it } from "vitest";
import { seedThesisPresets } from "./seedTheses";

describe("seed thesis presets", () => {
  it("provides a varied set of ready-to-use theses", () => {
    expect(seedThesisPresets.length).toBeGreaterThanOrEqual(10);
    expect(new Set(seedThesisPresets.map((preset) => preset.topic)).size).toBeGreaterThanOrEqual(5);
  });

  it("uses unique identifiers and thesis text", () => {
    expect(new Set(seedThesisPresets.map((preset) => preset.id)).size).toBe(seedThesisPresets.length);
    expect(new Set(seedThesisPresets.map((preset) => preset.thesis)).size).toBe(seedThesisPresets.length);
  });

  it("keeps every preset concise enough for the seed control", () => {
    for (const preset of seedThesisPresets) {
      expect(preset.label.length).toBeLessThanOrEqual(32);
      expect(preset.thesis.length).toBeLessThanOrEqual(140);
    }
  });
});
