import { describe, expect, it } from "vitest";
import type { Edge, Node } from "@xyflow/react";
import { layoutGraph } from "./layout";

describe("Bonsai graph layout", () => {
  it("does not let hidden branches create gaps in the visible layout", () => {
    const nodes: Node[] = [
      { id: "root", position: { x: 0, y: 0 }, data: {} },
      { id: "visible", position: { x: 0, y: 0 }, data: {} },
      { id: "hidden", position: { x: 0, y: 0 }, data: {}, hidden: true },
    ];
    const edges: Edge[] = [
      { id: "root-visible", source: "root", target: "visible" },
      { id: "root-hidden", source: "root", target: "hidden", hidden: true },
    ];

    const result = layoutGraph(nodes, edges);
    const root = result.nodes.find((node) => node.id === "root");
    const visible = result.nodes.find((node) => node.id === "visible");
    const hidden = result.nodes.find((node) => node.id === "hidden");

    expect(root?.position.x).toBe(visible?.position.x);
    expect(hidden?.position).toEqual({ x: 0, y: 0 });
  });
});
