"use client";

import { useMemo } from "react";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  type Edge,
  type NodeTypes,
} from "@xyflow/react";
import type { BonsaiTree } from "@/lib/types";
import { failureLogForNode, displayStatusForNode } from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { layoutGraph } from "./layout";
import { BonsaiNode, type BonsaiFlowNode } from "./BonsaiNode";

type BonsaiGraphProps = {
  tree: BonsaiTree;
  lenses: LensState;
  revealedNodeIds: ReadonlySet<string>;
  selectedNodeId: string | null;
  suggestedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
};

const nodeTypes: NodeTypes = {
  bonsai: BonsaiNode,
};

export function BonsaiGraph(props: BonsaiGraphProps) {
  return (
    <ReactFlowProvider>
      <BonsaiGraphInner {...props} />
    </ReactFlowProvider>
  );
}

function BonsaiGraphInner({
  tree,
  lenses,
  revealedNodeIds,
  selectedNodeId,
  suggestedNodeId,
  onSelectNode,
}: BonsaiGraphProps) {
  const graph = useMemo(() => {
    const hidden = computeHiddenNodeIds(tree, lenses, revealedNodeIds);
    const nodes: BonsaiFlowNode[] = tree.nodes
      .map((node) => {
        const status = displayStatusForNode(node, tree, lenses, hidden, revealedNodeIds);
        return {
          id: node.node_id,
          type: "bonsai",
          position: { x: 0, y: 0 },
          hidden: status === "hidden",
          selected: selectedNodeId === node.node_id,
          data: {
            thesis: node.thesis,
            depth: node.depth,
            status,
            failureLog: failureLogForNode(node),
            suggested: suggestedNodeId === node.node_id,
          },
        };
      });
    const edges: Edge[] = tree.edges.map((edge) => ({
      id: `${edge.source}-${edge.target}`,
      source: edge.source,
      target: edge.target,
      hidden: hidden.has(edge.source) || hidden.has(edge.target),
      animated: tree.evaluation_status === "evaluating",
      style: { stroke: "#78906c", strokeWidth: 2 },
    }));
    return layoutGraph(nodes, edges);
  }, [lenses, revealedNodeIds, selectedNodeId, suggestedNodeId, tree]);

  return (
    <div className="h-full min-h-[520px] overflow-hidden rounded-md border border-black/10 bg-[#f7f6f0]">
      <ReactFlow
        nodes={graph.nodes}
        edges={graph.edges}
        nodeTypes={nodeTypes}
        nodesDraggable={false}
        nodesConnectable={false}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        onNodeClick={(_, node) => onSelectNode(node.id)}
      >
        <Background color="#c9c9bd" gap={22} />
        <Controls showInteractive={false} />
        <MiniMap pannable zoomable nodeStrokeWidth={3} />
      </ReactFlow>
    </div>
  );
}
