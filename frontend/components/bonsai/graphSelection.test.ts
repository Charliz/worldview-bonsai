import { describe, expect, it } from "vitest";
import type { BonsaiTree } from "@/lib/types";
import { policyTrailEdgeIds } from "./graphSelection";

const tree = {
  nodes: [
    { node_id: "root", parent_id: null },
    { node_id: "a", parent_id: "root" },
    { node_id: "b", parent_id: "root" },
    { node_id: "a-1", parent_id: "a" },
  ],
} as BonsaiTree;

describe("policy graph trail", () => {
  it("returns incoming edges for policy-selected nodes", () => {
    const steps = new Map([
      ["root", 1],
      ["a", 2],
      ["b", 3],
      ["a-1", 4],
    ]);

    expect([...policyTrailEdgeIds(tree, steps)]).toEqual([
      "root-a",
      "root-b",
      "a-a-1",
    ]);
  });

  it("does not derive a trail from the inspected node", () => {
    expect(policyTrailEdgeIds(tree, new Map([["root", 1]])).size).toBe(0);
    expect(policyTrailEdgeIds(tree, new Map()).size).toBe(0);
  });
});
