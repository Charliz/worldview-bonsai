"use client";

import type { BonsaiNode, BonsaiTree } from "@/lib/types";
import { AgentEvaluationView } from "./AgentEvaluationView";
import { FlavorPanel } from "./FlavorPanel";

type BonsaiInspectorProps = {
  sessionId: string | null;
  tree: BonsaiTree | null;
  selectedNodeId: string | null;
};

export function BonsaiInspector({ sessionId, tree, selectedNodeId }: BonsaiInspectorProps) {
  const node = tree && selectedNodeId ? tree.nodes.find((item) => item.node_id === selectedNodeId) : null;

  return (
    <aside className="flex h-full min-h-[520px] flex-col gap-4 border-l border-black/10 bg-white/75 p-4">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Inspector</p>
        <h2 className="mt-2 font-display text-2xl leading-tight text-ink">Agent evaluations</h2>
      </div>

      {node ? (
        <InspectorBody sessionId={sessionId} tree={tree} node={node} />
      ) : (
        <p className="text-sm leading-6 text-ink/60">Select a visible node to inspect its agent evaluations.</p>
      )}
    </aside>
  );
}

function InspectorBody({
  sessionId,
  tree,
  node,
}: {
  sessionId: string | null;
  tree: BonsaiTree | null;
  node: BonsaiNode;
}) {
  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-md border border-black/10 bg-[#f7f6f0] p-3">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Node thesis</p>
        <p className="mt-2 text-sm leading-6 text-ink">{node.thesis}</p>
      </div>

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
    </div>
  );
}
