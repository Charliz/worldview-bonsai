"use client";

import type { FormEvent } from "react";
import { useEffect, useMemo, useState } from "react";
import { ApiError, createSession } from "@/lib/api";
import {
  createBonsaiTree,
  getBonsaiAnalysis,
  getBonsaiSearchSuggestion,
  getBonsaiTree,
  growBonsaiNode,
} from "@/lib/bonsaiApi";
import type { BonsaiAnalysis, BonsaiSearchSuggestion, BonsaiTree } from "@/lib/types";
import { BonsaiGraph } from "./BonsaiGraph";
import { BonsaiInspector } from "./BonsaiInspector";
import { BonsaiMetricsPanel } from "./BonsaiMetricsPanel";
import { BonsaiToolbar } from "./BonsaiToolbar";
import { batchHasResolvedEvaluations, displayStatusForNode } from "./displayState";
import type { GrowthGuidePolicy } from "./SearchPolicyControls";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";

const initialLenses: LensState = {
  cambridge: false,
  heidelberg: false,
  intersection: false,
};

export function BonsaiApp() {
  const [seedThesis, setSeedThesis] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [tree, setTree] = useState<BonsaiTree | null>(null);
  const [revealedAnalysis, setRevealedAnalysis] = useState<BonsaiAnalysis | null>(null);
  const [revealedNodeIds, setRevealedNodeIds] = useState<Set<string>>(new Set());
  const [pendingBatchNodeIds, setPendingBatchNodeIds] = useState<string[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [growthGuidePolicy, setGrowthGuidePolicy] = useState<GrowthGuidePolicy>("manual");
  const [suggestion, setSuggestion] = useState<BonsaiSearchSuggestion | null>(null);
  const [lenses, setLenses] = useState<LensState>(initialLenses);
  const [isPlanting, setIsPlanting] = useState(false);
  const [isSprouting, setIsSprouting] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [isGuidanceLoading, setIsGuidanceLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hasPendingBatch = pendingBatchNodeIds.length > 0;
  const pendingBatchResolved = tree
    ? batchHasResolvedEvaluations(tree, pendingBatchNodeIds)
    : false;
  const isWaitingForEvaluation = Boolean(
    tree &&
      hasPendingBatch &&
      (tree.evaluation_status === "evaluating" || !pendingBatchResolved),
  );

  useEffect(() => {
    if (!sessionId || !tree || tree.evaluation_status !== "evaluating") {
      return;
    }

    const timer = window.setInterval(async () => {
      try {
        const nextTree = await getBonsaiTree(sessionId, tree.tree_id);
        setTree(nextTree);
      } catch (nextError) {
        setError(formatError(nextError));
      }
    }, 1200);

    return () => window.clearInterval(timer);
  }, [sessionId, tree]);

  useEffect(() => {
    if (
      growthGuidePolicy === "manual" ||
      !sessionId ||
      !tree ||
      hasPendingBatch ||
      isWaitingForEvaluation ||
      tree.evaluation_status === "failed"
    ) {
      setSuggestion(null);
      setIsGuidanceLoading(false);
      return;
    }

    let cancelled = false;
    setSuggestion(null);
    setIsGuidanceLoading(true);
    getBonsaiSearchSuggestion(sessionId, tree.tree_id, growthGuidePolicy)
      .then((nextSuggestion) => {
        if (!cancelled) {
          setSuggestion(nextSuggestion);
        }
      })
      .catch((nextError) => {
        if (!cancelled) {
          setError(formatError(nextError));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsGuidanceLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [growthGuidePolicy, hasPendingBatch, isWaitingForEvaluation, sessionId, tree]);

  const selectedNode = tree?.nodes.find((node) => node.node_id === selectedNodeId) ?? null;
  const hiddenNodeIds = useMemo(
    () => (tree ? computeHiddenNodeIds(tree, lenses, revealedNodeIds) : new Set<string>()),
    [lenses, revealedNodeIds, tree],
  );
  const selectedStatus =
    tree && selectedNode
      ? displayStatusForNode(selectedNode, tree, lenses, hiddenNodeIds, revealedNodeIds)
      : null;

  const canApply = Boolean(
    tree &&
      hasPendingBatch &&
      pendingBatchResolved &&
      tree.evaluation_status === "complete" &&
      !isApplying,
  );
  const applyDisabledReason = tree?.evaluation_status === "failed"
    ? tree.evaluation_errors[0] ?? "Evaluation failed."
    : isApplying
      ? "Applying the completed evaluations."
      : isWaitingForEvaluation
        ? "Background evaluations are still running."
        : !hasPendingBatch
          ? "Grow a branch to create a new evaluation batch."
          : null;
  const canGrow = Boolean(
    tree &&
      selectedNode &&
      !hasPendingBatch &&
      tree.evaluation_status !== "evaluating" &&
      tree.evaluation_status !== "failed" &&
      selectedNode.children_ids.length === 0 &&
      selectedStatus === "green",
  );

  async function handleCreateTree(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = seedThesis.trim();
    if (!cleaned) {
      setError("Enter a seed thesis first.");
      return;
    }

    setIsPlanting(true);
    setError(null);
    try {
      const nextSessionId = sessionId ?? (await createSession()).session_id;
      const nextTree = await createBonsaiTree(nextSessionId, { seed_thesis: cleaned });
      setSessionId(nextSessionId);
      setTree(nextTree);
      setRevealedAnalysis(null);
      setRevealedNodeIds(new Set([nextTree.root_node_id]));
      setPendingBatchNodeIds([]);
      setSelectedNodeId(nextTree.root_node_id);
      setGrowthGuidePolicy("manual");
      setSuggestion(null);
      setLenses(initialLenses);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsPlanting(false);
    }
  }

  async function handleGrow() {
    if (!sessionId || !tree || !selectedNodeId || !canGrow) {
      return;
    }

    setIsSprouting(true);
    setError(null);
    setSuggestion(null);
    try {
      const response = await growBonsaiNode(sessionId, tree.tree_id, selectedNodeId);
      setTree(response.tree);
      if (response.status === "anachronism_error") {
        setError(response.error_message ?? "Reframe this idea around communication, speed of information, or public gossip.");
        setSelectedNodeId(selectedNodeId);
        return;
      }
      setPendingBatchNodeIds(response.created_node_ids);
      setSelectedNodeId(response.created_node_ids[0] ?? selectedNodeId);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsSprouting(false);
    }
  }

  async function handleApplyWorldviews() {
    if (!sessionId || !tree || !canApply) {
      return;
    }

    const batchNodeIds = [...pendingBatchNodeIds];
    setIsApplying(true);
    setError(null);
    try {
      const nextAnalysis = await getBonsaiAnalysis(sessionId, tree.tree_id);
      setRevealedAnalysis(nextAnalysis);
      setRevealedNodeIds((current) => new Set([...current, ...batchNodeIds]));
      setPendingBatchNodeIds([]);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsApplying(false);
    }
  }

  return (
    <main className="min-h-screen bg-parchment text-ink">
      <div className="mx-auto flex min-h-screen max-w-[1560px] flex-col px-4 py-4 md:px-6">
        <header className="mb-4 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.28em] text-clay">Project Bonsai</p>
            <h1 className="font-display text-4xl leading-tight text-ink md:text-5xl">Cultivator Loop</h1>
          </div>
          <p className="max-w-2xl text-sm leading-6 text-ink/65">
            Grow one branch at a time, then reveal which timelines survive Cambridge and Heidelberg.
          </p>
        </header>

        <div className="flex flex-1 flex-col overflow-hidden rounded-md border border-black/10 bg-white shadow-xl shadow-black/10">
          <BonsaiToolbar
            seedThesis={seedThesis}
            tree={tree}
            selectedNodeId={selectedNodeId}
            canGrow={canGrow}
            canApply={canApply}
            isPlanting={isPlanting}
            isSprouting={isSprouting}
            isApplying={isApplying}
            applyDisabledReason={applyDisabledReason}
            growthGuidePolicy={growthGuidePolicy}
            suggestion={suggestion}
            isGuidanceLoading={isGuidanceLoading}
            isWaitingForEvaluation={isWaitingForEvaluation}
            isAwaitingReveal={hasPendingBatch}
            lenses={lenses}
            onSeedThesisChange={setSeedThesis}
            onCreateTree={handleCreateTree}
            onGrow={handleGrow}
            onApplyWorldviews={handleApplyWorldviews}
            onGrowthGuideChange={(policy) => {
              setGrowthGuidePolicy(policy);
              setSuggestion(null);
            }}
            onLensChange={setLenses}
          />

          {error ? (
            <div className="border-b border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
          ) : null}

          <section className="grid flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_360px]">
            <div className="flex min-h-[520px] flex-col gap-3 p-4">
              {tree ? (
                <>
                  <BonsaiMetricsPanel analysis={revealedAnalysis} isLoading={isApplying} />
                  <BonsaiGraph
                    tree={tree}
                    lenses={lenses}
                    revealedNodeIds={revealedNodeIds}
                    selectedNodeId={selectedNodeId}
                    suggestedNodeId={suggestion?.node_id ?? null}
                    onSelectNode={setSelectedNodeId}
                  />
                </>
              ) : (
                <div className="flex h-full min-h-[520px] items-center justify-center rounded-md border border-dashed border-black/20 bg-[#f7f6f0] p-8 text-center">
                  <p className="max-w-md text-sm leading-6 text-ink/60">
                    Plant a seed thesis to create the root node, then grow branches from selected green nodes.
                  </p>
                </div>
              )}
            </div>
            <BonsaiInspector
              sessionId={sessionId}
              tree={tree}
              analysis={revealedAnalysis}
              selectedNodeId={selectedNodeId}
              revealedNodeIds={revealedNodeIds}
            />
          </section>
        </div>
      </div>
    </main>
  );
}

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === "string") {
      return error.detail;
    }
    return `Bonsai API request failed with ${error.status}.`;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong while contacting Project Bonsai.";
}
