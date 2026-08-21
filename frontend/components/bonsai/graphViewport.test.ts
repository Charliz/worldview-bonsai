import { describe, expect, it } from "vitest";
import { focusViewportForNode } from "./graphViewport";

const baseInput = {
  nodePosition: { x: 200, y: 100 },
  nodeWidth: 280,
  nodeHeight: 132,
  viewportWidth: 1000,
  viewportHeight: 600,
  zoom: 0.5,
};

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
