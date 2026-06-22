"use client";

import type { FormEvent } from "react";
import { useEffect, useMemo, useState } from "react";
import { ApiError, createSession } from "@/lib/api";
import { createBonsaiTree, getBonsaiTree, growBonsaiNode } from "@/lib/bonsaiApi";
import type { BonsaiTree } from "@/lib/types";
import { BonsaiGraph } from "./BonsaiGraph";
import { BonsaiInspector } from "./BonsaiInspector";
import { BonsaiToolbar } from "./BonsaiToolbar";
import { displayStatusForNode, hasUnresolvedEvaluations } from "./displayState";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";

const initialLenses: LensState = {
  cambridge: true,
  heidelberg: true,
  intersection: true,
};

export function BonsaiApp() {
  const [seedThesis, setSeedThesis] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [tree, setTree] = useState<BonsaiTree | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [lenses, setLenses] = useState<LensState>(initialLenses);
  const [worldviewApplied, setWorldviewApplied] = useState(false);
  const [isPlanting, setIsPlanting] = useState(false);
  const [isSprouting, setIsSprouting] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const selectedNode = tree?.nodes.find((node) => node.node_id === selectedNodeId) ?? null;
  const hiddenNodeIds = useMemo(() => (tree ? computeHiddenNodeIds(tree, lenses) : new Set<string>()), [lenses, tree]);
  const selectedStatus =
    tree && selectedNode
      ? displayStatusForNode(selectedNode, tree, lenses, hiddenNodeIds, worldviewApplied)
      : null;

  const unresolved = tree ? hasUnresolvedEvaluations(tree) : false;
  const canApply = Boolean(
    tree &&
      tree.nodes.length > 1 &&
      !unresolved &&
      tree.evaluation_status === "complete",
  );
  const applyDisabledReason = tree?.evaluation_status === "failed"
    ? tree.evaluation_errors[0] ?? "Evaluation failed."
    : unresolved || tree?.evaluation_status === "evaluating"
      ? "Background evaluations are still running."
      : null;
  const canGrow = Boolean(tree && selectedNode && selectedStatus === "green");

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
      setSelectedNodeId(nextTree.root_node_id);
      setWorldviewApplied(false);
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
    try {
      const response = await growBonsaiNode(sessionId, tree.tree_id, selectedNodeId);
      setTree(response.tree);
      if (response.status === "anachronism_error") {
        setError(response.error_message ?? "Reframe this idea around communication, speed of information, or public gossip.");
        setSelectedNodeId(selectedNodeId);
        return;
      }
      setSelectedNodeId(response.created_node_ids[0] ?? selectedNodeId);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsSprouting(false);
    }
  }

  function handleApplyWorldviews() {
    if (!canApply) {
      return;
    }
    setWorldviewApplied(true);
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
            applyDisabledReason={applyDisabledReason}
            lenses={lenses}
            onSeedThesisChange={setSeedThesis}
            onCreateTree={handleCreateTree}
            onGrow={handleGrow}
            onApplyWorldviews={handleApplyWorldviews}
            onLensChange={setLenses}
          />

          {error ? (
            <div className="border-b border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
          ) : null}

          <section className="grid flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_360px]">
            <div className="min-h-[520px] p-4">
              {tree ? (
                <BonsaiGraph
                  tree={tree}
                  lenses={lenses}
                  worldviewApplied={worldviewApplied}
                  selectedNodeId={selectedNodeId}
                  onSelectNode={setSelectedNodeId}
                />
              ) : (
                <div className="flex h-full min-h-[520px] items-center justify-center rounded-md border border-dashed border-black/20 bg-[#f7f6f0] p-8 text-center">
                  <p className="max-w-md text-sm leading-6 text-ink/60">
                    Plant a seed thesis to create the root node, then grow branches from selected green nodes.
                  </p>
                </div>
              )}
            </div>
            <BonsaiInspector sessionId={sessionId} tree={tree} selectedNodeId={selectedNodeId} />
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
