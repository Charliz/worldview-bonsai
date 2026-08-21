import dagre from "dagre";
import type { Edge, Node } from "@xyflow/react";

export const BONSAI_NODE_WIDTH = 280;
export const BONSAI_NODE_HEIGHT = 132;

export function layoutGraph<NodeType extends Node>(
  nodes: NodeType[],
  edges: Edge[],
): { nodes: NodeType[]; edges: Edge[] } {
  const graph = new dagre.graphlib.Graph();
  graph.setDefaultEdgeLabel(() => ({}));
  graph.setGraph({
    rankdir: "TB",
    nodesep: 56,
    ranksep: 92,
    marginx: 32,
    marginy: 32,
  });

  for (const node of nodes.filter((item) => !item.hidden)) {
    graph.setNode(node.id, { width: BONSAI_NODE_WIDTH, height: BONSAI_NODE_HEIGHT });
  }
  for (const edge of edges.filter((item) => !item.hidden)) {
    graph.setEdge(edge.source, edge.target);
  }

  dagre.layout(graph);

  return {
    nodes: nodes.map((node) => {
      const position = graph.node(node.id);
      if (!position) {
        return node;
      }
      return {
        ...node,
        position: {
          x: position.x - BONSAI_NODE_WIDTH / 2,
          y: position.y - BONSAI_NODE_HEIGHT / 2,
        },
      };
    }),
    edges,
  };
}
