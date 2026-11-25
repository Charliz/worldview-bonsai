import { describe, expect, it } from "vitest";
import { focusViewportForNode, viewportForGrowthBatch } from "./graphViewport";

const baseInput = {
  nodePosition: { x: 200, y: 100 },
  nodeWidth: 280,
  nodeHeight: 132,
  viewportWidth: 1000,
  viewportHeight: 600,
  zoom: 0.5,
};

describe("following experiment growth", () => {
  const view = { x: 0, y: 0, zoom: 1 };
  const canvas = { width: 800, height: 500 };
  const batch = { x: 100, y: 300, width: 600, height: 200 };

  it("leaves a fully visible batch in place, including at the boundary", () => {
    expect(viewportForGrowthBatch(batch, view, canvas)).toBeNull();
  });

  it("pans only the axis that needs room", () => {
    expect(viewportForGrowthBatch({ ...batch, y: 400 }, view, canvas))
      .toEqual({ x: 0, y: -120, zoom: 1 });
  });

  it("zooms out only enough for a batch wider than the canvas", () => {
    expect(viewportForGrowthBatch({ ...batch, x: 0, width: 1520 }, view, canvas))
      .toEqual({ x: 20, y: 0, zoom: 0.5 });
  });

  it("ignores a canvas without dimensions", () => {
    expect(viewportForGrowthBatch(batch, view, { width: 0, height: 0 })).toBeNull();
  });
});

describe("graph viewport focus", () => {
  it("preserves zoom and places the root near the upper quarter", () => {
    expect(focusViewportForNode({ ...baseInput, nodeDepth: 0 })).toEqual({
      x: 330,
      y: 67,
      zoom: 0.5,
    });
  });

  it("places deeper nodes lower to retain parent context", () => {
    expect(focusViewportForNode({ ...baseInput, nodeDepth: 3 })).toEqual({
      x: 330,
      y: 157,
      zoom: 0.5,
    });
  });
});
