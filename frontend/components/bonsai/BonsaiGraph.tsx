"use client";

import { useEffect, useMemo, useRef } from "react";
import {
  Background,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  getNodesBounds,
  useUpdateNodeInternals,
  type Edge,
  type Node,
  type NodeTypes,
} from "@xyflow/react";
import type { BonsaiTree } from "@/lib/types";
import {
  pruningStatusForNode,
  displayStatusForNode,
  nodeEvaluationIsInProgress,
  nodeHasResolvedEvaluations,
} from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { focusViewportForNode, viewportForGrowthBatch } from "./graphViewport";
import { policyTrailEdgeIds } from "./graphSelection";
import {
  BONSAI_NODE_HEIGHT,
  BONSAI_NODE_WIDTH,
  layoutGraph,
} from "./layout";
import {
  BonsaiNode,
  type BonsaiFlowNode,
  type BonsaiNodeData,
} from "./BonsaiNode";
import { BonsaiGraphControls } from "./BonsaiGraphControls";
import { growthPlaceholders } from "./growthPlaceholders";
import { growthIsActive } from "./growthProgress";

export type GrowthCameraProps = {
  followGrowth?: boolean;
  onFollowGrowthChange?: (enabled: boolean) => void;
};

type BonsaiGraphProps = GrowthCameraProps & {
  tree: BonsaiTree;
  lenses: LensState;
  revealedNodeIds: ReadonlySet<string>;
  selectedNodeId: string | null;
  suggestedNodeId: string | null;
  suggestedNodeLabel?: string;
  policyStepByNodeId?: ReadonlyMap<string, number>;
  policyName?: string;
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
  policyName,
  nextChoiceNodeId = null,
  nextChoiceStepNumber,
  focusNodeId = null,
  focusRequestKey = 0,
  onSelectNode,
  expanded = false,
  followGrowth,
  onFollowGrowthChange,
  onToggleExpanded,
}: BonsaiGraphProps) {
  const graph = useMemo(() => {
    const hidden = computeHiddenNodeIds(tree, lenses, revealedNodeIds);
    const policyTrail = policyTrailEdgeIds(tree, policyStepByNodeId);
    const hasPolicyTrail = policyTrail.size > 0;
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
            pruningStatus: pruningStatusForNode(node, lenses),
            suggested: suggestedNodeId === node.node_id,
            suggestionLabel: suggestedNodeId === node.node_id ? suggestedNodeLabel : undefined,
            policyStep: policyStepByNodeId.get(node.node_id),
            policyName,
            nextChoiceStep:
              nextChoiceNodeId === node.node_id ? nextChoiceStepNumber : undefined,
          },
        };
      });
    const edges: Edge[] = tree.edges.map((edge) => {
      const targetNode = treeNodesById.get(edge.target);
      const edgeId = `${edge.source}-${edge.target}`;
      const onPolicyTrail = policyTrail.has(edgeId);
      const leadsToNextChoice = edge.target === nextChoiceNodeId;
      return {
        id: edgeId,
        source: edge.source,
        target: edge.target,
        hidden: hidden.has(edge.source) || hidden.has(edge.target),
        animated: targetNode
          ? nodeEvaluationIsInProgress(targetNode, tree.evaluation_status)
          : false,
        style: {
          stroke: leadsToNextChoice
            ? "#087f5b"
            : onPolicyTrail
              ? "#087f5b"
              : "#a1a1a6",
          strokeWidth: onPolicyTrail || leadsToNextChoice ? 3 : 1.5,
          strokeDasharray: leadsToNextChoice || (targetNode && !nodeHasResolvedEvaluations(targetNode)) ? "6 5" : undefined,
          opacity: hasPolicyTrail && !onPolicyTrail && !leadsToNextChoice ? 0.5 : 1,
        },
        zIndex: onPolicyTrail || leadsToNextChoice ? 1 : 0,
      };
    });
    const placeholders = growthPlaceholders(tree, hidden);
    return layoutGraph([...nodes, ...placeholders.nodes], [...edges, ...placeholders.edges]);
  }, [
    lenses,
    nextChoiceNodeId,
    nextChoiceStepNumber,
    policyStepByNodeId,
    policyName,
    revealedNodeIds,
    selectedNodeId,
    suggestedNodeId,
    suggestedNodeLabel,
    tree,
  ]);
  const { fitView, fitBounds, getViewport, setViewport, zoomIn, zoomOut } = useReactFlow();
  const updateNodeInternals = useUpdateNodeInternals();
  const graphNodesRef = useRef(graph.nodes);
  const graphContainerRef = useRef<HTMLDivElement>(null);
  const topologySignature = `${graph.nodes.length}:${graph.edges.length}`;
  const previousTopologySignatureRef = useRef(topologySignature);
  const canFitNewTopology = !tree.growth_operation || growthIsActive(tree.growth_operation);
  const presentationSignature = graph.nodes
    .map((node) => `${node.id}:${node.hidden ? "hidden" : node.data.status}`)
    .join("|");
  const previousPresentationSignatureRef = useRef(presentationSignature);

  useEffect(() => {
    if (previousTopologySignatureRef.current === topologySignature) {
      return;
    }
    // Fit once when placeholders extend the tree, never again on completion or failure.
    if (!canFitNewTopology) {
      previousTopologySignatureRef.current = topologySignature;
      return;
    }
    previousTopologySignatureRef.current = topologySignature;
    if (followGrowth !== undefined) {
      const canvas = graphContainerRef.current;
      if (!followGrowth || !canvas) return;
      const previousIds = new Set(graphNodesRef.current.map((node) => node.id));
      const batch = graph.nodes.filter((node) => !node.hidden && !previousIds.has(node.id));
      if (!batch.length) return;
      const bounds = getNodesBounds(batch.map((node) => ({
        ...node, width: BONSAI_NODE_WIDTH, height: BONSAI_NODE_HEIGHT,
      })));
      const next = viewportForGrowthBatch(bounds, getViewport(), canvas.getBoundingClientRect());
      if (next) void setViewport(next, { duration: motionDuration(200) });
      return;
    }
    // Card sizes are fixed by the layout; include new nodes before DOM measurements arrive.
    const bounds = getNodesBounds(graph.nodes.filter((node) => !node.hidden).map((node) => ({
      ...node, width: BONSAI_NODE_WIDTH, height: BONSAI_NODE_HEIGHT,
    })));
    void fitBounds(bounds, { padding: expanded ? 0.12 : 0.2, duration: motionDuration(300) });
  }, [canFitNewTopology, expanded, fitBounds, followGrowth, getViewport, graph.nodes, setViewport, topologySignature]);

  useEffect(() => {
    if (previousPresentationSignatureRef.current === presentationSignature) {
      return;
    }
    previousPresentationSignatureRef.current = presentationSignature;
    updateNodeInternals(
      graph.nodes.filter((node) => !node.hidden).map((node) => node.id),
    );
  }, [graph.nodes, presentationSignature, updateNodeInternals]);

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
      void setViewport(viewport, { duration: motionDuration(250) });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [focusNodeId, focusRequestKey, getViewport, setViewport]);

  const fitEntireTree = () => {
    onFollowGrowthChange?.(false);
    void fitView({ padding: expanded ? 0.12 : 0.2, duration: motionDuration(300) });
  };
  const visibleNodeCount = graph.nodes.filter((node) => !node.hidden).length;

  return (
    <div
      ref={graphContainerRef}
      className={[
        "relative overflow-hidden bg-surface-muted",
        expanded
          ? "h-full min-h-0"
          : "min-h-[520px] flex-1 rounded-md border border-black/10",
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
        onMoveStart={(event) => { if (event) onFollowGrowthChange?.(false); }}
        onNodeClick={(_, node) => { if (!node.data.loading) onSelectNode(node.id); }}
      >
        <Background color="#d2d2d7" gap={22} />
        {visibleNodeCount > 8 ? (
          <MiniMap
            onPointerDownCapture={() => onFollowGrowthChange?.(false)}
            onWheelCapture={() => onFollowGrowthChange?.(false)}
            pannable
            zoomable
            nodeColor={miniMapNodeColor}
            nodeStrokeColor="#1d1d1f"
            nodeStrokeWidth={1}
            maskColor="rgba(29, 29, 31, 0.14)"
            bgColor="#f7f7f9"
            className="!h-24 !w-36 !rounded-md !border !border-black/10 !shadow-md"
          />
        ) : null}
        <BonsaiGraphControls
          expanded={expanded}
          followGrowth={followGrowth}
          onFollowGrowthChange={onFollowGrowthChange}
          onFit={fitEntireTree}
          onZoomIn={() => { onFollowGrowthChange?.(false); void zoomIn({ duration: motionDuration(200) }); }}
          onZoomOut={() => { onFollowGrowthChange?.(false); void zoomOut({ duration: motionDuration(200) }); }}
          onToggleExpanded={onToggleExpanded}
        />
      </ReactFlow>
    </div>
  );
}

function miniMapNodeColor(node: Node): string {
  if (node.selected) {
    return "#0071e3";
  }
  const status = (node.data as BonsaiNodeData | undefined)?.status;
  if (status === "green") {
    return "#087f5b";
  }
  if (status === "stump") {
    return "#8e8e93";
  }
  if (status === "pending") {
    return "#ffffff";
  }
  return "#d2d2d7";
}

function motionDuration(duration: number): number {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : duration;
}
