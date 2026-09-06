"use client";

import type { Dispatch, FormEvent, SetStateAction } from "react";
import { useEffect, useMemo, useState } from "react";
import { ApiError, createSession } from "@/lib/api";
import {
  createBonsaiExperiment,
  createBonsaiTree,
  getBonsaiAnalysis,
  getBonsaiExperiment,
  getBonsaiSearchSuggestion,
  getBonsaiTree,
  growBonsaiNode,
} from "@/lib/bonsaiApi";
import type {
  BonsaiAnalysis,
  BonsaiExperiment,
  BonsaiSearchPolicy,
  BonsaiSearchSuggestion,
  BonsaiTree,
} from "@/lib/types";
import { BonsaiGraph } from "./BonsaiGraph";
import { BonsaiGraphViewer } from "./BonsaiGraphViewer";
import { BonsaiInspector } from "./BonsaiInspector";
import { BonsaiMetricsPanel } from "./BonsaiMetricsPanel";
import { BonsaiModeControl, type BonsaiMode } from "./BonsaiModeControl";
import { BonsaiToolbar } from "./BonsaiToolbar";
import { displayStatusForNode, evaluationBatchProgress } from "./displayState";
import { ExperimentControls } from "./ExperimentControls";
import { ExperimentProgress } from "./ExperimentProgress";
import { ExperimentResults } from "./ExperimentResults";
import { ExperimentViewTabs, type ExperimentView } from "./ExperimentViewTabs";
import {
  nextChoiceStepNumber,
  policyStepByNodeId,
} from "./experimentSelectionTrailModel";
import {
  policyNextChoiceTooltip,
  policyStepTooltip,
} from "./experimentSelectionTrailPresentation";
import { topScoreTieCount } from "./policyTies";
import type { CultivatorSearchPolicy } from "./SearchPolicyControls";
import { searchPolicyName } from "./searchPolicyLabels";
import { TreeViewToolbar } from "./TreeViewToolbar";
import { isValidNodeBudget } from "./nodeBudget";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";

const initialLenses: LensState = {
  cambridge: false,
  heidelberg: false,
  intersection: false,
};

export function BonsaiApp() {
  const [mode, setMode] = useState<BonsaiMode>("cultivate");
  const [isGraphExpanded, setIsGraphExpanded] = useState(false);
  const [isMobileInspectorOpen, setIsMobileInspectorOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);

  const [seedThesis, setSeedThesis] = useState("");
  const [tree, setTree] = useState<BonsaiTree | null>(null);
  const [revealedAnalysis, setRevealedAnalysis] = useState<BonsaiAnalysis | null>(null);
  const [revealedNodeIds, setRevealedNodeIds] = useState<Set<string>>(new Set());
  const [pendingBatchNodeIds, setPendingBatchNodeIds] = useState<string[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [cultivatorFocusNodeId, setCultivatorFocusNodeId] = useState<string | null>(null);
  const [cultivatorFocusRequestKey, setCultivatorFocusRequestKey] = useState(0);
  const [cultivatorSearchPolicy, setCultivatorSearchPolicy] = useState<CultivatorSearchPolicy>("manual");
  const [suggestion, setSuggestion] = useState<BonsaiSearchSuggestion | null>(null);
  const [lenses, setLenses] = useState<LensState>(initialLenses);
  const [isPlanting, setIsPlanting] = useState(false);
  const [isSprouting, setIsSprouting] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [isPolicyLoading, setIsPolicyLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [experimentSeed, setExperimentSeed] = useState("");
  const [experimentPolicy, setExperimentPolicy] = useState<BonsaiSearchPolicy>("tension_first");
  const [experimentBudget, setExperimentBudget] = useState(12);
  const [experiment, setExperiment] = useState<BonsaiExperiment | null>(null);
  const [experimentTree, setExperimentTree] = useState<BonsaiTree | null>(null);
  const [experimentAnalysis, setExperimentAnalysis] = useState<BonsaiAnalysis | null>(null);
  const [experimentSelectedNodeId, setExperimentSelectedNodeId] = useState<string | null>(null);
  const [experimentFocusNodeId, setExperimentFocusNodeId] = useState<string | null>(null);
  const [experimentFocusRequestKey, setExperimentFocusRequestKey] = useState(0);
  const [experimentLenses, setExperimentLenses] = useState<LensState>(initialLenses);
  const [completedExperiments, setCompletedExperiments] = useState<BonsaiExperiment[]>([]);
  const [experimentView, setExperimentView] = useState<ExperimentView>("current");
  const [experimentConfigOpen, setExperimentConfigOpen] = useState(true);
  const [isStartingExperiment, setIsStartingExperiment] = useState(false);
  const [loadingExperimentId, setLoadingExperimentId] = useState<string | null>(null);
  const [experimentError, setExperimentError] = useState<string | null>(null);

  const hasPendingBatch = pendingBatchNodeIds.length > 0;
  const pendingBatchProgress = tree && hasPendingBatch
    ? evaluationBatchProgress(tree, pendingBatchNodeIds)
    : null;
  const pendingBatchResolved = Boolean(
    pendingBatchProgress
      && pendingBatchProgress.total > 0
      && pendingBatchProgress.completed === pendingBatchProgress.total,
  );
  const isWaitingForEvaluation = Boolean(
    tree &&
      hasPendingBatch &&
      (tree.evaluation_status === "evaluating" || !pendingBatchResolved),
  );
  const isExperimentRunning = Boolean(
    experiment && !["complete", "failed"].includes(experiment.status),
  );
  const activeExperimentId = isExperimentRunning ? experiment?.experiment_id ?? null : null;
  const activeExperimentTreeId = isExperimentRunning ? experiment?.tree_id ?? null : null;

  useEffect(() => {
    document.body.classList.toggle("bonsai-mobile-inspector-open", isMobileInspectorOpen);
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsMobileInspectorOpen(false);
      }
    };
    if (isMobileInspectorOpen) {
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.body.classList.remove("bonsai-mobile-inspector-open");
    };
  }, [isMobileInspectorOpen]);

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
      cultivatorSearchPolicy === "manual" ||
      !sessionId ||
      !tree ||
      hasPendingBatch ||
      isWaitingForEvaluation ||
      tree.evaluation_status === "failed"
    ) {
      setSuggestion(null);
      setIsPolicyLoading(false);
      return;
    }

    let cancelled = false;
    setSuggestion(null);
    setIsPolicyLoading(true);
    getBonsaiSearchSuggestion(sessionId, tree.tree_id, cultivatorSearchPolicy)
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
          setIsPolicyLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [cultivatorSearchPolicy, hasPendingBatch, isWaitingForEvaluation, sessionId, tree]);

  useEffect(() => {
    if (!sessionId || !activeExperimentId || !activeExperimentTreeId) {
      return;
    }

    let cancelled = false;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const [nextExperiment, nextTree, nextAnalysis] = await Promise.all([
          getBonsaiExperiment(sessionId, activeExperimentId),
          getBonsaiTree(sessionId, activeExperimentTreeId),
          getBonsaiAnalysis(sessionId, activeExperimentTreeId),
        ]);
        if (cancelled) {
          return;
        }

        setExperiment(nextExperiment);
        setExperimentTree(nextTree);
        setExperimentAnalysis(nextExperiment.final_analysis ?? nextAnalysis);
        setExperimentError(null);

        if (nextExperiment.status === "complete") {
          rememberCompletedExperiment(setCompletedExperiments, nextExperiment);
          return;
        }
        if (nextExperiment.status === "failed") {
          return;
        }
        timer = window.setTimeout(poll, 800);
      } catch (nextError) {
        if (!cancelled) {
          setExperimentError(formatError(nextError));
          timer = window.setTimeout(poll, 1600);
        }
      }
    };

    timer = window.setTimeout(poll, 500);
    return () => {
      cancelled = true;
      if (timer !== undefined) {
        window.clearTimeout(timer);
      }
    };
  }, [activeExperimentId, activeExperimentTreeId, sessionId]);

  const activePolicyNodeId = experiment?.active_selection?.node_id ?? null;
  useEffect(() => {
    if (activePolicyNodeId) {
      setExperimentSelectedNodeId(activePolicyNodeId);
    }
  }, [activePolicyNodeId]);

  const selectedNode = tree?.nodes.find((node) => node.node_id === selectedNodeId) ?? null;
  const hiddenNodeIds = useMemo(
    () => (tree ? computeHiddenNodeIds(tree, lenses, revealedNodeIds) : new Set<string>()),
    [lenses, revealedNodeIds, tree],
  );
  const selectedStatus =
    tree && selectedNode
      ? displayStatusForNode(selectedNode, tree, lenses, hiddenNodeIds, revealedNodeIds)
      : null;
  const experimentRevealedNodeIds = useMemo(() => {
    const revealed = new Set<string>();
    if (experimentTree) {
      revealed.add(experimentTree.root_node_id);
    }
    for (const step of experiment?.trace ?? []) {
      for (const nodeId of step.created_node_ids) {
        revealed.add(nodeId);
      }
    }
    return revealed;
  }, [experiment?.trace, experimentTree]);
  const highlightedExperimentNodeId =
    experiment?.active_selection?.node_id ??
    experiment?.next_choice?.node_id ??
    experiment?.trace.at(-1)?.selection.node_id ??
    null;
  const highlightedExperimentNodeIsNextChoice = Boolean(
    !experiment?.active_selection && experiment?.next_choice?.node_id,
  );
  const experimentPolicySteps = useMemo(
    () => policyStepByNodeId(experiment),
    [experiment],
  );
  const experimentNextChoiceStep = nextChoiceStepNumber(experiment);

  const canApply = Boolean(
    tree &&
      hasPendingBatch &&
      pendingBatchResolved &&
      tree.evaluation_status === "complete" &&
      !isApplying,
  );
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
      setCultivatorSearchPolicy("manual");
      setSuggestion(null);
      setCultivatorFocusNodeId(null);
      setLenses(initialLenses);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsPlanting(false);
    }
  }

  function handleResetCultivatorTree() {
    setTree(null);
    setRevealedAnalysis(null);
    setRevealedNodeIds(new Set());
    setPendingBatchNodeIds([]);
    setSelectedNodeId(null);
    setCultivatorSearchPolicy("manual");
    setSuggestion(null);
    setCultivatorFocusNodeId(null);
    setLenses(initialLenses);
    setError(null);
    setIsGraphExpanded(false);
  }

  function handleUseSuggestion() {
    if (!suggestion?.node_id) {
      return;
    }
    setSelectedNodeId(suggestion.node_id);
    setCultivatorFocusNodeId(suggestion.node_id);
    setCultivatorFocusRequestKey((current) => current + 1);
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
        setError(
          response.error_message ??
            "Reframe this idea around communication, speed of information, or public gossip.",
        );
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

  async function handleStartExperiment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = experimentSeed.trim();
    if (!cleaned) {
      setExperimentError("Enter a seed thesis first.");
      return;
    }
    if (!isValidNodeBudget(experimentBudget)) {
      setExperimentError("Node budget must be a positive multiple of three.");
      return;
    }

    setIsStartingExperiment(true);
    setExperimentError(null);
    setExperimentView("current");
    try {
      const nextSessionId = sessionId ?? (await createSession()).session_id;
      const nextExperiment = await createBonsaiExperiment(nextSessionId, {
        seed_thesis: cleaned,
        policy: experimentPolicy,
        node_budget: experimentBudget,
      });
      const [nextTree, nextAnalysis] = await Promise.all([
        getBonsaiTree(nextSessionId, nextExperiment.tree_id),
        getBonsaiAnalysis(nextSessionId, nextExperiment.tree_id),
      ]);
      setSessionId(nextSessionId);
      setExperiment(nextExperiment);
      setExperimentTree(nextTree);
      setExperimentAnalysis(nextAnalysis);
      setExperimentSelectedNodeId(nextTree.root_node_id);
      setExperimentFocusNodeId(null);
      setExperimentLenses(initialLenses);
      setExperimentConfigOpen(false);
      if (nextExperiment.status === "complete") {
        rememberCompletedExperiment(setCompletedExperiments, nextExperiment);
      }
    } catch (nextError) {
      setExperimentError(formatError(nextError));
    } finally {
      setIsStartingExperiment(false);
    }
  }

  async function handleSelectExperiment(selectedExperiment: BonsaiExperiment) {
    if (!sessionId) {
      return;
    }

    setLoadingExperimentId(selectedExperiment.experiment_id);
    setExperimentError(null);
    try {
      const [nextExperiment, nextTree, nextAnalysis] = await Promise.all([
        getBonsaiExperiment(sessionId, selectedExperiment.experiment_id),
        getBonsaiTree(sessionId, selectedExperiment.tree_id),
        getBonsaiAnalysis(sessionId, selectedExperiment.tree_id),
      ]);
      setExperiment(nextExperiment);
      setExperimentTree(nextTree);
      setExperimentAnalysis(nextExperiment.final_analysis ?? nextAnalysis);
      setExperimentSelectedNodeId(nextTree.root_node_id);
      setExperimentFocusNodeId(null);
      setExperimentView("current");
      setExperimentConfigOpen(false);
      setExperimentSeed(nextExperiment.seed_thesis);
      setExperimentPolicy(nextExperiment.policy);
      setExperimentBudget(nextExperiment.node_budget);
    } catch (nextError) {
      setExperimentError(formatError(nextError));
    } finally {
      setLoadingExperimentId(null);
    }
  }

  const shownTree = mode === "cultivate" ? tree : experimentTree;
  const shownAnalysis = mode === "cultivate" ? revealedAnalysis : experimentAnalysis;
  const shownSelectedNodeId = mode === "cultivate" ? selectedNodeId : experimentSelectedNodeId;
  const shownRevealedNodeIds = mode === "cultivate" ? revealedNodeIds : experimentRevealedNodeIds;
  const shownLenses = mode === "cultivate" ? lenses : experimentLenses;
  const handleShownLensChange = mode === "cultivate" ? setLenses : setExperimentLenses;
  const handleShownNodeSelect = (nodeId: string) => {
    if (mode === "cultivate") {
      setSelectedNodeId(nodeId);
    } else {
      setExperimentSelectedNodeId(nodeId);
    }
    openMobileInspector(setIsMobileInspectorOpen);
  };
  const handleExperimentTrailSelect = (nodeId: string) => {
    setExperimentSelectedNodeId(nodeId);
    setExperimentFocusNodeId(nodeId);
    setExperimentFocusRequestKey((current) => current + 1);
    openMobileInspector(setIsMobileInspectorOpen);
  };
  const shownSuggestedNodeId =
    mode === "cultivate" ? suggestion?.node_id ?? null : highlightedExperimentNodeId;
  const shownSuggestedNodeLabel =
    mode === "cultivate"
      ? suggestion
        ? `Suggested by ${searchPolicyName(suggestion.policy)}`
        : undefined
      : experiment
        ? highlightedExperimentNodeIsNextChoice
          ? policyNextChoiceTooltip(
              searchPolicyName(experiment.policy),
              experimentNextChoiceStep ?? experiment.trace.length + 1,
              experiment.next_choice ? topScoreTieCount(experiment.next_choice) : 1,
            )
          : experiment.active_selection?.node_id
            ? policyStepTooltip(
                searchPolicyName(experiment.policy),
                (experiment.trace.at(-1)?.step_index ?? 0) + 1,
                experiment.active_selection.node_id === experimentTree?.root_node_id,
                topScoreTieCount(experiment.active_selection),
              )
            : `Selected by ${searchPolicyName(experiment.policy)}`
        : undefined;

  return (
    <>
      <main className="min-h-screen bg-app text-ink lg:h-dvh lg:overflow-hidden">
      <div className="mx-auto flex min-h-screen w-full min-w-0 max-w-[1560px] flex-col px-4 py-3 md:px-6 lg:h-full lg:min-h-0">
        <header className="mb-3 flex min-w-0 flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div className="flex min-w-0 flex-wrap items-baseline gap-x-3 gap-y-1">
            <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-clay sm:text-xs">Project Bonsai</p>
            <h1 className="font-display text-2xl leading-tight text-ink sm:text-3xl">
              {mode === "cultivate" ? "Cultivator Loop" : "Policy Experiment"}
            </h1>
          </div>
          <BonsaiModeControl
            mode={mode}
            onChange={(nextMode) => {
              setMode(nextMode);
              setIsMobileInspectorOpen(false);
              setError(null);
              setExperimentError(null);
            }}
          />
        </header>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-md border border-separator/80 bg-white shadow-sm shadow-black/5">
          {mode === "cultivate" ? (
            <BonsaiToolbar
              seedThesis={seedThesis}
              tree={tree}
              canGrow={canGrow}
              canApply={canApply}
              isSeedSelected={selectedNodeId === tree?.root_node_id}
              isPlanting={isPlanting}
              isSprouting={isSprouting}
              isApplying={isApplying}
              evaluationProgress={pendingBatchProgress}
              searchPolicy={cultivatorSearchPolicy}
              suggestion={suggestion}
              isPolicyLoading={isPolicyLoading}
              isWaitingForEvaluation={isWaitingForEvaluation}
              isAwaitingReveal={hasPendingBatch}
              onSeedThesisChange={setSeedThesis}
              onCreateTree={handleCreateTree}
              onGrow={handleGrow}
              onApplyWorldviews={handleApplyWorldviews}
              onSearchPolicyChange={(policy) => {
                setCultivatorSearchPolicy(policy);
                setSuggestion(null);
              }}
              onUseSuggestion={handleUseSuggestion}
              onResetTree={handleResetCultivatorTree}
            />
          ) : (
            <ExperimentControls
              seedThesis={experimentSeed}
              policy={experimentPolicy}
              nodeBudget={experimentBudget}
              experiment={experiment}
              configOpen={experimentConfigOpen}
              isStarting={isStartingExperiment}
              isRunning={isExperimentRunning}
              onSeedThesisChange={setExperimentSeed}
              onPolicyChange={setExperimentPolicy}
              onNodeBudgetChange={setExperimentBudget}
              onConfigure={() => setExperimentConfigOpen(true)}
              onSubmit={handleStartExperiment}
            />
          )}

          {mode === "cultivate" && error ? (
            <div className="border-b border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
          ) : null}
          {mode === "experiment" && experimentError ? (
            <div className="border-b border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {experimentError}
            </div>
          ) : null}

          {mode === "experiment" ? (
            <ExperimentViewTabs
              view={experimentView}
              completedCount={completedExperiments.length}
              onChange={setExperimentView}
            />
          ) : null}

          {mode === "experiment" && experimentView === "completed" ? (
            <section
              id="experiment-completed-panel"
              role="tabpanel"
              aria-labelledby="experiment-completed-tab"
              className="bonsai-scroll-region min-h-0 flex-1 overflow-y-auto p-4 md:p-5"
            >
              <ExperimentResults
                experiments={completedExperiments}
                selectedExperimentId={experiment?.experiment_id ?? null}
                loadingExperimentId={loadingExperimentId}
                onSelect={handleSelectExperiment}
              />
            </section>
          ) : (
            <section
              id={mode === "experiment" ? "experiment-current-panel" : undefined}
              role={mode === "experiment" ? "tabpanel" : undefined}
              aria-labelledby={mode === "experiment" ? "experiment-current-tab" : undefined}
              className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_400px]"
            >
              <div className="bonsai-scroll-region flex min-h-[520px] min-w-0 flex-col gap-3 p-4 lg:min-h-0 lg:overflow-y-auto">
                {mode === "experiment" ? (
                  <ExperimentProgress
                    experiment={experiment}
                    tree={experimentTree}
                    selectedNodeId={experimentSelectedNodeId}
                    onSelectNode={handleExperimentTrailSelect}
                  />
                ) : null}

                {shownTree ? (
                  <>
                    <TreeViewToolbar
                      lenses={shownLenses}
                      onChange={handleShownLensChange}
                    />
                    <BonsaiMetricsPanel
                      analysis={shownAnalysis}
                      isLoading={mode === "cultivate" && isApplying}
                    />
                    <BonsaiGraph
                      key={shownTree.tree_id}
                      tree={shownTree}
                      lenses={shownLenses}
                      revealedNodeIds={shownRevealedNodeIds}
                      selectedNodeId={shownSelectedNodeId}
                      suggestedNodeId={shownSuggestedNodeId}
                      suggestedNodeLabel={shownSuggestedNodeLabel}
                      policyStepByNodeId={mode === "experiment" ? experimentPolicySteps : undefined}
                      policyName={
                        mode === "experiment" && experiment
                          ? searchPolicyName(experiment.policy)
                          : undefined
                      }
                      nextChoiceNodeId={
                        mode === "experiment" ? experiment?.next_choice?.node_id ?? null : null
                      }
                      nextChoiceStepNumber={
                        mode === "experiment" ? experimentNextChoiceStep : undefined
                      }
                      focusNodeId={
                        mode === "experiment" ? experimentFocusNodeId : cultivatorFocusNodeId
                      }
                      focusRequestKey={
                        mode === "experiment"
                          ? experimentFocusRequestKey
                          : cultivatorFocusRequestKey
                      }
                      onSelectNode={handleShownNodeSelect}
                      onToggleExpanded={() => setIsGraphExpanded(true)}
                    />
                  </>
                ) : (
                  <div className="flex h-full min-h-[520px] items-center justify-center rounded-md border border-dashed border-separator bg-surface-muted p-8 text-center">
                    <p className="max-w-md text-sm leading-6 text-ink/60">
                      {mode === "cultivate"
                        ? "Plant a seed thesis to create the root node, then grow branches from selected green nodes."
                        : "Choose a seed, policy, and node budget to run a controlled Bonsai experiment."}
                    </p>
                  </div>
                )}
              </div>
              <div className="hidden min-h-0 lg:block">
                <BonsaiInspector
                  sessionId={sessionId}
                  tree={shownTree}
                  analysis={shownAnalysis}
                  selectedNodeId={shownSelectedNodeId}
                  revealedNodeIds={shownRevealedNodeIds}
                  experiment={mode === "experiment" ? experiment : null}
                  cultivatorSuggestion={mode === "cultivate" ? suggestion : null}
                />
              </div>
            </section>
          )}
        </div>
      </div>
      </main>

      {isMobileInspectorOpen && shownTree && shownSelectedNodeId ? (
        <div className="fixed inset-0 z-40 lg:hidden" role="presentation">
          <button
            type="button"
            aria-label="Close Inspector"
            className="absolute inset-0 bg-black/25"
            onClick={() => setIsMobileInspectorOpen(false)}
          />
          <div className="absolute inset-x-0 bottom-0 h-[min(72dvh,680px)] overflow-hidden rounded-t-md bg-white shadow-2xl">
            <BonsaiInspector
              sessionId={sessionId}
              tree={shownTree}
              analysis={shownAnalysis}
              selectedNodeId={shownSelectedNodeId}
              revealedNodeIds={shownRevealedNodeIds}
              experiment={mode === "experiment" ? experiment : null}
              cultivatorSuggestion={mode === "cultivate" ? suggestion : null}
              presentation="drawer"
              onClose={() => setIsMobileInspectorOpen(false)}
            />
          </div>
        </div>
      ) : null}

      {isGraphExpanded && shownTree ? (
        <BonsaiGraphViewer
          sessionId={sessionId}
          tree={shownTree}
          analysis={shownAnalysis}
          experiment={mode === "experiment" ? experiment : null}
          cultivatorSuggestion={mode === "cultivate" ? suggestion : null}
          lenses={shownLenses}
          revealedNodeIds={shownRevealedNodeIds}
          selectedNodeId={shownSelectedNodeId}
          suggestedNodeId={shownSuggestedNodeId}
          suggestedNodeLabel={shownSuggestedNodeLabel}
          policyStepByNodeId={mode === "experiment" ? experimentPolicySteps : undefined}
          nextChoiceNodeId={
            mode === "experiment" ? experiment?.next_choice?.node_id ?? null : null
          }
          nextChoiceStepNumber={
            mode === "experiment" ? experimentNextChoiceStep : undefined
          }
          focusNodeId={
            mode === "experiment" ? experimentFocusNodeId : cultivatorFocusNodeId
          }
          focusRequestKey={
            mode === "experiment" ? experimentFocusRequestKey : cultivatorFocusRequestKey
          }
          onSelectNode={handleShownNodeSelect}
          onLensChange={handleShownLensChange}
          onClose={() => setIsGraphExpanded(false)}
        />
      ) : null}
    </>
  );
}

function rememberCompletedExperiment(
  setExperiments: Dispatch<SetStateAction<BonsaiExperiment[]>>,
  experiment: BonsaiExperiment,
) {
  setExperiments((current) => {
    const withoutCurrent = current.filter(
      (item) => item.experiment_id !== experiment.experiment_id,
    );
    return [experiment, ...withoutCurrent];
  });
}

function openMobileInspector(setOpen: Dispatch<SetStateAction<boolean>>) {
  if (window.matchMedia("(max-width: 1023px)").matches) {
    setOpen(true);
  }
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
