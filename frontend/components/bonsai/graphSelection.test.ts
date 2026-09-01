import { describe, expect, it } from "vitest";
import type { BonsaiTree } from "@/lib/types";
import { selectedPathEdgeIds } from "./graphSelection";

const tree = {
  nodes: [
    { node_id: "root", parent_id: null },
    { node_id: "a", parent_id: "root" },
    { node_id: "b", parent_id: "root" },
    { node_id: "a-1", parent_id: "a" },
  ],
} as BonsaiTree;

describe("selected graph path", () => {
  it("returns only the ancestry edges for the inspected node", () => {
    expect([...selectedPathEdgeIds(tree, "a-1")]).toEqual([
      "a-a-1",
      "root-a",
    ]);
  });

  it("returns no highlighted path for the root or a missing selection", () => {
    expect(selectedPathEdgeIds(tree, "root").size).toBe(0);
    expect(selectedPathEdgeIds(tree, null).size).toBe(0);
  });
});
