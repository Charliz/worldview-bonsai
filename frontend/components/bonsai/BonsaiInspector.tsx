"use client";

import { X } from "lucide-react";
import type {
  BonsaiAnalysis,
  BonsaiExperiment,
  BonsaiNode,
  BonsaiNodeMetrics,
  BonsaiSearchSuggestion,
  BonsaiTree,
} from "@/lib/types";
import { AgentEvaluationView } from "./AgentEvaluationView";
import { FlavorPanel } from "./FlavorPanel";
import { NodeMetricsView } from "./NodeMetricsView";
import { PolicyRankingView } from "./PolicyRankingView";
import {
  policyRankingForExperiment,
  policyRankingForSuggestion,
  type PolicyRankingContext,
} from "./policyRanking";

type BonsaiInspectorProps = {
  sessionId: string | null;
  tree: BonsaiTree | null;
  analysis: BonsaiAnalysis | null;
  selectedNodeId: string | null;
  revealedNodeIds: ReadonlySet<string>;
  experiment?: BonsaiExperiment | null;
  cultivatorSuggestion?: BonsaiSearchSuggestion | null;
  presentation?: "panel" | "drawer";
  onClose?: () => void;
};

export function BonsaiInspector({
  sessionId,
  tree,
  analysis,
  selectedNodeId,
  revealedNodeIds,
  experiment = null,
  cultivatorSuggestion = null,
  presentation = "panel",
  onClose,
}: BonsaiInspectorProps) {
  const node = tree && selectedNodeId ? tree.nodes.find((item) => item.node_id === selectedNodeId) : null;
  const nodeMetrics = analysis?.node_metrics.find((item) => item.node_id === selectedNodeId) ?? null;
  const policyContext = node
    ? policyContextForSelectedNode(experiment, cultivatorSuggestion, node, nodeMetrics)
    : null;
  const isRevealed = Boolean(
    node && (node.node_id === tree?.root_node_id || revealedNodeIds.has(node.node_id)),
  );

  return (
    <aside
      className={[
        "flex h-full flex-col gap-4 overflow-y-auto border-l border-black/10 bg-white/95 p-4",
        presentation === "panel" ? "min-h-[520px]" : "min-h-0",
      ].join(" ")}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Inspector</p>
          <h2 className="mt-2 font-display text-2xl leading-tight text-ink">Node analysis</h2>
        </div>
        {presentation === "drawer" && onClose ? (
          <button
            type="button"
            aria-label="Close Inspector"
            title="Close Inspector"
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-sm border border-black/10 text-ink/60 transition hover:border-black/25 hover:bg-black/[0.03] hover:text-ink"
          >
            <X aria-hidden="true" size={18} />
          </button>
        ) : null}
      </div>

      {node ? (
        <InspectorBody
          sessionId={sessionId}
          tree={tree}
          node={node}
          nodeMetrics={nodeMetrics}
          policyContext={policyContext}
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
  policyContext,
  isRevealed,
}: {
  sessionId: string | null;
  tree: BonsaiTree | null;
  node: BonsaiNode;
  nodeMetrics: BonsaiNodeMetrics | null;
  policyContext: PolicyRankingContext | null;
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
          {policyContext ? <PolicyRankingView context={policyContext} /> : null}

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

function policyContextForSelectedNode(
  experiment: BonsaiExperiment | null,
  cultivatorSuggestion: BonsaiSearchSuggestion | null,
  node: BonsaiNode,
  nodeMetrics: BonsaiNodeMetrics | null,
): PolicyRankingContext | null {
  if (experiment) {
    return policyRankingForExperiment(experiment, node.node_id);
  }
  if (cultivatorSuggestion) {
    return policyRankingForSuggestion(cultivatorSuggestion, node, nodeMetrics);
  }
  return null;
}
