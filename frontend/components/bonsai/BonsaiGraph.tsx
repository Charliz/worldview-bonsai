"use client";

import { useEffect, useMemo, useRef } from "react";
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
import {
  failureLogForNode,
  displayStatusForNode,
  nodeEvaluationIsInProgress,
  nodeHasResolvedEvaluations,
} from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { focusViewportForNode } from "./graphViewport";
import {
  BONSAI_NODE_HEIGHT,
  BONSAI_NODE_WIDTH,
  layoutGraph,
} from "./layout";
import { BonsaiNode, type BonsaiFlowNode } from "./BonsaiNode";
import { BonsaiGraphControls } from "./BonsaiGraphControls";

type BonsaiGraphProps = {
  tree: BonsaiTree;
  lenses: LensState;
  revealedNodeIds: ReadonlySet<string>;
  selectedNodeId: string | null;
  suggestedNodeId: string | null;
  suggestedNodeLabel?: string;
  policyStepByNodeId?: ReadonlyMap<string, number>;
  nextChoiceNodeId?: string | null;
  nextChoiceStepNumber?: number;
  focusNodeId?: string | null;
  focusRequestKey?: number;
  onSelectNode: (nodeId: string) => void;
  expanded?: boolean;
  onToggleExpanded?: () => void;
};

const nodeTypes: NodeTypes = {
  bonsai: BonsaiNode,
};
const emptyPolicySteps = new Map<string, number>();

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
  policyStepByNodeId = emptyPolicySteps,
  nextChoiceNodeId = null,
  nextChoiceStepNumber,
  focusNodeId = null,
  focusRequestKey = 0,
  onSelectNode,
  expanded = false,
  onToggleExpanded,
}: BonsaiGraphProps) {
  const graph = useMemo(() => {
    const hidden = computeHiddenNodeIds(tree, lenses, revealedNodeIds);
    const treeNodesById = new Map(tree.nodes.map((node) => [node.node_id, node]));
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
            isRoot: node.node_id === tree.root_node_id,
            status,
            evaluationsResolved: nodeHasResolvedEvaluations(node),
            failureLog: failureLogForNode(node),
            suggested: suggestedNodeId === node.node_id,
            suggestionLabel: suggestedNodeId === node.node_id ? suggestedNodeLabel : undefined,
            policyStep: policyStepByNodeId.get(node.node_id),
            nextChoiceStep:
              nextChoiceNodeId === node.node_id ? nextChoiceStepNumber : undefined,
          },
        };
      });
    const edges: Edge[] = tree.edges.map((edge) => {
      const targetNode = treeNodesById.get(edge.target);
      return {
        id: `${edge.source}-${edge.target}`,
        source: edge.source,
        target: edge.target,
        hidden: hidden.has(edge.source) || hidden.has(edge.target),
        animated: targetNode
          ? nodeEvaluationIsInProgress(targetNode, tree.evaluation_status)
          : false,
        style: { stroke: "#78906c", strokeWidth: 2 },
      };
    });
    return layoutGraph(nodes, edges);
  }, [
    lenses,
    nextChoiceNodeId,
    nextChoiceStepNumber,
    policyStepByNodeId,
    revealedNodeIds,
    selectedNodeId,
    suggestedNodeId,
    suggestedNodeLabel,
    tree,
  ]);
  const { fitView, getViewport, setViewport, zoomIn, zoomOut } = useReactFlow();
  const graphNodesRef = useRef(graph.nodes);
  const graphContainerRef = useRef<HTMLDivElement>(null);
  const layoutSignature = graph.nodes
    .map((node) => `${node.id}:${node.hidden ? "hidden" : "visible"}`)
    .join("|");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      void fitView({ padding: expanded ? 0.12 : 0.2, duration: 300 });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [expanded, fitView, layoutSignature]);

  useEffect(() => {
    graphNodesRef.current = graph.nodes;
  }, [graph.nodes]);

  useEffect(() => {
    if (!focusNodeId) {
      return;
    }
    const target = graphNodesRef.current.find(
      (node) => node.id === focusNodeId && !node.hidden,
    );
    if (!target) {
      return;
    }
    const container = graphContainerRef.current;
    if (!container) {
      return;
    }
    const frame = window.requestAnimationFrame(() => {
      const bounds = container.getBoundingClientRect();
      if (bounds.width === 0 || bounds.height === 0) {
        return;
      }
      const viewport = focusViewportForNode({
        nodePosition: target.position,
        nodeWidth: BONSAI_NODE_WIDTH,
        nodeHeight: BONSAI_NODE_HEIGHT,
        nodeDepth: target.data.depth,
        viewportWidth: bounds.width,
        viewportHeight: bounds.height,
        zoom: getViewport().zoom,
      });
      void setViewport(viewport, { duration: 250 });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [focusNodeId, focusRequestKey, getViewport, setViewport]);

  const fitEntireTree = () => {
    void fitView({ padding: expanded ? 0.12 : 0.2, duration: 300 });
  };

  return (
    <div
      ref={graphContainerRef}
      className={[
        "relative overflow-hidden bg-[#f7f6f0]",
        expanded
          ? "h-full min-h-0"
          : "h-[clamp(520px,62vh,760px)] rounded-md border border-black/10",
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
