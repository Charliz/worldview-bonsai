"use client";

import { useEffect, useMemo } from "react";
import {
  Background,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type NodeTypes,
} from "@xyflow/react";
import type { BonsaiTree } from "@/lib/types";
import { failureLogForNode, displayStatusForNode } from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { layoutGraph } from "./layout";
import { BonsaiNode, type BonsaiFlowNode } from "./BonsaiNode";
import { BonsaiGraphControls } from "./BonsaiGraphControls";

type BonsaiGraphProps = {
  tree: BonsaiTree;
  lenses: LensState;
  revealedNodeIds: ReadonlySet<string>;
  selectedNodeId: string | null;
  suggestedNodeId: string | null;
  suggestedNodeLabel?: string;
  onSelectNode: (nodeId: string) => void;
  expanded?: boolean;
  onToggleExpanded?: () => void;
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
  suggestedNodeLabel,
  onSelectNode,
  expanded = false,
  onToggleExpanded,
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
            suggestionLabel: suggestedNodeId === node.node_id ? suggestedNodeLabel : undefined,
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
  }, [lenses, revealedNodeIds, selectedNodeId, suggestedNodeId, suggestedNodeLabel, tree]);
  const { fitView, zoomIn, zoomOut } = useReactFlow();
  const layoutSignature = graph.nodes
    .map((node) => `${node.id}:${node.hidden ? "hidden" : "visible"}`)
    .join("|");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      void fitView({ padding: expanded ? 0.12 : 0.2, duration: 300 });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [expanded, fitView, layoutSignature]);

  const fitEntireTree = () => {
    void fitView({ padding: expanded ? 0.12 : 0.2, duration: 300 });
  };

  return (
    <div
      className={[
        "relative h-full overflow-hidden bg-[#f7f6f0]",
        expanded ? "min-h-0" : "min-h-[520px] rounded-md border border-black/10",
      ].join(" ")}
    >
      <ReactFlow
        nodes={graph.nodes}
        edges={graph.edges}
        nodeTypes={nodeTypes}
        nodesDraggable={false}
        nodesConnectable={false}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.1}
        maxZoom={2}
        onNodeClick={(_, node) => onSelectNode(node.id)}
      >
        <Background color="#c9c9bd" gap={22} />
        <MiniMap pannable zoomable nodeStrokeWidth={3} />
        <BonsaiGraphControls
          expanded={expanded}
          onFit={fitEntireTree}
          onZoomIn={() => void zoomIn({ duration: 200 })}
          onZoomOut={() => void zoomOut({ duration: 200 })}
          onToggleExpanded={onToggleExpanded}
        />
      </ReactFlow>
    </div>
  );
}
