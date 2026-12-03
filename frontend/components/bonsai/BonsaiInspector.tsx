"use client";

import { useEffect, useState } from "react";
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
import { AgentEvaluationSummary } from "./AgentEvaluationSummary";
import { FlavorPanel } from "./FlavorPanel";
import { InspectorTabs, type InspectorTab } from "./InspectorTabs";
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
  pendingPolicy?: BonsaiSearchSuggestion["policy"] | null;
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
  pendingPolicy = null,
  presentation = "panel",
  onClose,
}: BonsaiInspectorProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("overview");
  const node = tree && selectedNodeId ? tree.nodes.find((item) => item.node_id === selectedNodeId) : null;
  const nodeMetrics = analysis?.node_metrics.find((item) => item.node_id === selectedNodeId) ?? null;
  const policyContext = node
    ? policyContextForSelectedNode(experiment, cultivatorSuggestion, node, nodeMetrics)
    : null;
  const isRevealed = Boolean(
    node && (node.node_id === tree?.root_node_id || revealedNodeIds.has(node.node_id)),
  );

  useEffect(() => {
    setActiveTab("overview");
  }, [selectedNodeId]);

  return (
    <aside
      className={[
        "bonsai-scroll-region flex h-full min-h-0 flex-col gap-4 overflow-y-auto bg-white p-4",
        presentation === "panel" ? "border-l border-separator/70" : "border-t border-separator/70",
        presentation === "panel" ? "min-h-[520px]" : "min-h-0",
      ].join(" ")}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-muted">Inspector</p>
          <h2 className="mt-1 text-xl font-semibold leading-tight text-ink">Node analysis</h2>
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
          showPolicyNote={Boolean(experiment)}
          pendingPolicy={pendingPolicy}
          isRevealed={isRevealed}
          activeTab={activeTab}
          onTabChange={setActiveTab}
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
  showPolicyNote,
  pendingPolicy,
  isRevealed,
  activeTab,
  onTabChange,
}: {
  sessionId: string | null;
  tree: BonsaiTree | null;
  node: BonsaiNode;
  nodeMetrics: BonsaiNodeMetrics | null;
  policyContext: PolicyRankingContext | null;
  showPolicyNote: boolean;
  pendingPolicy: BonsaiSearchSuggestion["policy"] | null;
  isRevealed: boolean;
  activeTab: InspectorTab;
  onTabChange: (tab: InspectorTab) => void;
}) {
  const evaluationsComplete = Boolean(
    node.evaluations?.cambridge && node.evaluations?.heidelberg,
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-md border border-separator/70 bg-surface-muted p-3">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">Node thesis</p>
        <p className="mt-2 text-sm leading-6 text-ink">{node.thesis}</p>
      </div>

      {!isRevealed ? (
        <p className="rounded-md border border-stone-300 bg-stone-50 p-3 text-sm leading-6 text-ink/65">
          {evaluationsComplete
            ? "This node’s evaluations are complete."
            : "Cambridge and Heidelberg are evaluating this node."}
        </p>
      ) : (
        <>
          {node.parent_id ? (
            <InspectorTabs activeTab={activeTab} onChange={onTabChange} />
          ) : null}

          {activeTab === "overview" || !node.parent_id ? (
            <>
              <NodeMetricsView metrics={nodeMetrics} isRoot={!node.parent_id} />
              {policyContext ? <PolicyRankingView context={policyContext} inlineNote={showPolicyNote} /> : pendingPolicy ? <PolicyRankingView pendingPolicy={pendingPolicy} /> : null}
              {node.parent_id ? (
                <section className="border-y border-separator/70 py-3">
                  <h3 className="text-xs font-semibold text-muted">Agent decisions</h3>
                  <div className="mt-3 divide-y divide-black/10">
                    <AgentEvaluationSummary
                      agentName="Cambridge"
                      evaluation={node.evaluations?.cambridge}
                    />
                    <AgentEvaluationSummary
                      agentName="Heidelberg"
                      evaluation={node.evaluations?.heidelberg}
                    />
                  </div>
                </section>
              ) : (
                <p className="rounded-md border border-tree/20 bg-tree-soft p-3 text-sm leading-6 text-tree-dark">
                  Root thesis planted by the Cultivator.
                </p>
              )}
              <FlavorPanel sessionId={sessionId} treeId={tree?.tree_id ?? null} nodeId={node.node_id} />
            </>
          ) : activeTab === "cambridge" ? (
            <AgentEvaluationView agentName="Cambridge" evaluation={node.evaluations?.cambridge} />
          ) : (
            <AgentEvaluationView agentName="Heidelberg" evaluation={node.evaluations?.heidelberg} />
          )}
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
