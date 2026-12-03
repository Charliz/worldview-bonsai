"use client";

import { useEffect, useReducer } from "react";
import { createPortal } from "react-dom";
import { PanelRightOpen, X } from "lucide-react";
import type {
  BonsaiAnalysis,
  BonsaiExperiment,
  BonsaiSearchSuggestion,
  BonsaiTree,
} from "@/lib/types";
import { BonsaiGraph, type GrowthCameraProps } from "./BonsaiGraph";
import { BonsaiInspector } from "./BonsaiInspector";
import { searchPolicyName } from "./searchPolicyLabels";
import { TreeViewToolbar } from "./TreeViewToolbar";
import type { LensState } from "./visibility";
import {
  escapeTarget,
  initialBonsaiViewerState,
  reduceBonsaiViewerState,
} from "./viewerState";

type BonsaiGraphViewerProps = GrowthCameraProps & {
  sessionId: string | null;
  tree: BonsaiTree;
  analysis: BonsaiAnalysis | null;
  experiment?: BonsaiExperiment | null;
  cultivatorSuggestion?: BonsaiSearchSuggestion | null;
  pendingPolicy?: BonsaiSearchSuggestion["policy"] | null;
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
  onLensChange: (next: LensState) => void;
  onClose: () => void;
};

export function BonsaiGraphViewer({
  sessionId,
  tree,
  analysis,
  experiment = null,
  cultivatorSuggestion = null,
  pendingPolicy = null,
  lenses,
  revealedNodeIds,
  selectedNodeId,
  suggestedNodeId,
  suggestedNodeLabel,
  policyStepByNodeId,
  nextChoiceNodeId,
  nextChoiceStepNumber,
  focusNodeId,
  focusRequestKey,
  followGrowth,
  onFollowGrowthChange,
  onSelectNode,
  onLensChange,
  onClose,
}: BonsaiGraphViewerProps) {
  const [viewerState, dispatchViewer] = useReducer(
    reduceBonsaiViewerState,
    initialBonsaiViewerState,
  );

  useEffect(() => {
    document.body.classList.add("bonsai-viewer-open");
    return () => document.body.classList.remove("bonsai-viewer-open");
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") {
        return;
      }
      event.preventDefault();
      if (escapeTarget(viewerState) === "inspector") {
        dispatchViewer({ type: "close_inspector" });
      } else {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, viewerState]);

  if (typeof document === "undefined") {
    return null;
  }

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Expanded Bonsai tree viewer"
      className="fixed inset-0 z-50 flex flex-col bg-surface-muted text-ink"
    >
      <header className="flex min-h-14 shrink-0 flex-wrap items-center justify-between gap-2 border-b border-black/10 bg-white px-3 py-2 sm:flex-nowrap sm:px-5">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-muted">
            Bonsai overview
          </p>
          <p className="truncate text-sm text-ink/55">
            {tree.nodes.length} nodes
          </p>
        </div>
        <div className="order-3 w-full overflow-x-auto pt-1 sm:order-none sm:w-auto sm:pt-0">
          <TreeViewToolbar mode={experiment ? "experiment" : "cultivate"} lenses={lenses} onChange={onLensChange} compact />
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={!selectedNodeId}
            onClick={() => dispatchViewer({ type: "open_inspector" })}
            title="Open node Inspector"
            className="flex h-9 items-center gap-2 rounded-sm border border-black/10 px-3 text-sm font-semibold text-ink transition hover:border-black/25 hover:bg-black/[0.03] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <PanelRightOpen aria-hidden="true" size={17} />
            <span className="hidden sm:inline">Inspector</span>
          </button>
          <button
            type="button"
            aria-label="Close expanded tree viewer"
            title="Close expanded tree viewer"
            onClick={onClose}
            className="flex h-9 w-9 items-center justify-center rounded-sm border border-black/10 text-ink/65 transition hover:border-black/25 hover:bg-black/[0.03] hover:text-ink"
          >
            <X aria-hidden="true" size={18} />
          </button>
        </div>
      </header>

      <div className="relative min-h-0 flex-1">
        <BonsaiGraph
          followGrowth={followGrowth}
          onFollowGrowthChange={onFollowGrowthChange}
          tree={tree}
          lenses={lenses}
          revealedNodeIds={revealedNodeIds}
          selectedNodeId={selectedNodeId}
          suggestedNodeId={suggestedNodeId}
          suggestedNodeLabel={suggestedNodeLabel}
          policyStepByNodeId={policyStepByNodeId}
          policyName={experiment ? searchPolicyName(experiment.policy) : undefined}
          nextChoiceNodeId={nextChoiceNodeId}
          nextChoiceStepNumber={nextChoiceStepNumber}
          focusNodeId={focusNodeId}
          focusRequestKey={focusRequestKey}
          onSelectNode={(nodeId) => {
            onSelectNode(nodeId);
            dispatchViewer({ type: "node_selected" });
          }}
          expanded
          onToggleExpanded={onClose}
        />

        {viewerState.inspectorOpen && selectedNodeId ? (
          <div className="bonsai-viewer-inspector absolute inset-y-0 right-0 z-20 w-[390px] max-w-[92vw] shadow-2xl shadow-black/20">
            <BonsaiInspector
              sessionId={sessionId}
              tree={tree}
              analysis={analysis}
              experiment={experiment}
              cultivatorSuggestion={cultivatorSuggestion}
              pendingPolicy={pendingPolicy}
              selectedNodeId={selectedNodeId}
              revealedNodeIds={revealedNodeIds}
              presentation="drawer"
              onClose={() => dispatchViewer({ type: "close_inspector" })}
            />
          </div>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
