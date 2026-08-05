"use client";

import type { BonsaiAnalysis, BonsaiNode, BonsaiNodeMetrics, BonsaiTree } from "@/lib/types";
import { AgentEvaluationView } from "./AgentEvaluationView";
import { FlavorPanel } from "./FlavorPanel";
import { NodeMetricsView } from "./NodeMetricsView";

type BonsaiInspectorProps = {
  sessionId: string | null;
  tree: BonsaiTree | null;
  analysis: BonsaiAnalysis | null;
  selectedNodeId: string | null;
  revealedNodeIds: ReadonlySet<string>;
};

export function BonsaiInspector({
  sessionId,
  tree,
  analysis,
  selectedNodeId,
  revealedNodeIds,
}: BonsaiInspectorProps) {
  const node = tree && selectedNodeId ? tree.nodes.find((item) => item.node_id === selectedNodeId) : null;
  const nodeMetrics = analysis?.node_metrics.find((item) => item.node_id === selectedNodeId) ?? null;
  const isRevealed = Boolean(
    node && (node.node_id === tree?.root_node_id || revealedNodeIds.has(node.node_id)),
  );

  return (
    <aside className="flex h-full min-h-[520px] flex-col gap-4 overflow-y-auto border-l border-black/10 bg-white/75 p-4">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Inspector</p>
        <h2 className="mt-2 font-display text-2xl leading-tight text-ink">Node analysis</h2>
      </div>

      {node ? (
        <InspectorBody
          sessionId={sessionId}
          tree={tree}
          node={node}
          nodeMetrics={nodeMetrics}
          isRevealed={isRevealed}
        />
      ) : (
        <p className="text-sm leading-6 text-ink/60">Select a visible node to inspect its metrics and evaluations.</p>
      )}
    </aside>
  );
}

function InspectorBody({
  sessionId,
  tree,
  node,
  nodeMetrics,
  isRevealed,
}: {
  sessionId: string | null;
  tree: BonsaiTree | null;
  node: BonsaiNode;
  nodeMetrics: BonsaiNodeMetrics | null;
  isRevealed: boolean;
}) {
  const evaluationsComplete = Boolean(
    node.evaluations?.cambridge && node.evaluations?.heidelberg,
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-md border border-black/10 bg-[#f7f6f0] p-3">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Node thesis</p>
        <p className="mt-2 text-sm leading-6 text-ink">{node.thesis}</p>
      </div>

      {!isRevealed ? (
        <p className="rounded-md border border-stone-300 bg-stone-50 p-3 text-sm leading-6 text-ink/65">
          {evaluationsComplete
            ? "Agent evaluations complete. Apply Worldviews to reveal the result."
            : "Cambridge and Heidelberg are evaluating this branch."}
        </p>
      ) : (
        <>
          <NodeMetricsView metrics={nodeMetrics} isRoot={!node.parent_id} />

          {node.parent_id ? (
            <>
              <AgentEvaluationView agentName="Cambridge" evaluation={node.evaluations?.cambridge} />
              <AgentEvaluationView agentName="Heidelberg" evaluation={node.evaluations?.heidelberg} />
            </>
          ) : (
            <p className="rounded-md border border-emerald-700/20 bg-emerald-50 p-3 text-sm leading-6 text-emerald-900">
              Root thesis planted by the Cultivator.
            </p>
          )}

          <FlavorPanel sessionId={sessionId} treeId={tree?.tree_id ?? null} nodeId={node.node_id} />
        </>
      )}
    </div>
  );
}
