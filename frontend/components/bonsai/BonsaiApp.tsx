"use client";

import type { Dispatch, FormEvent, ReactNode, SetStateAction } from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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
import { WorldviewMap } from "./WorldviewMap";
import { isValidNodeBudget } from "./nodeBudget";
import type { LensState } from "./visibility";
import { computeHiddenNodeIds } from "./visibility";
import { growthIsActive, growthProgressLabel } from "./growthProgress";

const initialLenses: LensState = {
  cambridge: false,
  heidelberg: false,
  intersection: false,
};

type Replay = {
  experiment: BonsaiExperiment;
  tree: BonsaiTree;
  analysis: BonsaiAnalysis | null;
  initialNodeId: string;
  controls: ReactNode;
  playbackLabel?: string;
};

export function BonsaiApp({ replay }: { replay?: Replay }) {
  const [client] = useState(() => new QueryClient());
  return <QueryClientProvider client={client}><BonsaiWorkspace replay={replay} /></QueryClientProvider>;
}

function BonsaiWorkspace({ replay }: { replay?: Replay }) {
  const [mode, setMode] = useState<BonsaiMode>(replay ? "experiment" : "cultivate");
  const [isGraphExpanded, setIsGraphExpanded] = useState(false);
  const [mappedTreeId, setMappedTreeId] = useState<string | null>(null);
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
  const [isStartingGrowth, setIsStartingGrowth] = useState(false);
  const growthRequestPending = useRef(false);
  const mounted = useRef(true);
  const currentTreeId = useRef(tree?.tree_id);
  currentTreeId.current = tree?.tree_id;
  const isSprouting = isStartingGrowth || growthIsActive(tree?.growth_operation);
  const [isApplying, setIsApplying] = useState(false);
  const [isPolicyLoading, setIsPolicyLoading] = useState(false);
  const pendingPolicy = mode === "cultivate" && isPolicyLoading && cultivatorSearchPolicy !== "manual"
    ? cultivatorSearchPolicy : null;
  const [error, setError] = useState<string | null>(null);

  const [experimentSeed, setExperimentSeed] = useState("");
  const [experimentPolicy, setExperimentPolicy] = useState<BonsaiSearchPolicy>("tension_first");
  const [experimentBudget, setExperimentBudget] = useState(12);
  const [liveExperiment, setExperiment] = useState<BonsaiExperiment | null>(null);
  const [liveTree, setExperimentTree] = useState<BonsaiTree | null>(null);
  const [liveAnalysis, setExperimentAnalysis] = useState<BonsaiAnalysis | null>(null);
  const experiment = replay ? replay.experiment : liveExperiment;
  const experimentTree = replay ? replay.tree : liveTree;
  const experimentAnalysis = replay ? replay.analysis : liveAnalysis;
  const [experimentSelectedNodeId, setExperimentSelectedNodeId] = useState<string | null>(replay?.initialNodeId ?? null);
  const [followGrowth, setFollowGrowth] = useState(true);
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
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  const cultivatorTreeId = tree?.tree_id;
  const activeGrowthId = growthIsActive(tree?.growth_operation) ? tree?.growth_operation?.operation_id : null;
  const eagerEvaluationActive = tree?.evaluation_status === "evaluating";
  useEffect(() => {
    if (!sessionId || !cultivatorTreeId || (!activeGrowthId && !eagerEvaluationActive)) {
      return;
    }
    let cancelled = false;
    let timer: number;
    const poll = async () => {
      try {
        const nextTree = await getBonsaiTree(sessionId, cultivatorTreeId);
        if (cancelled) return;
        setTree(nextTree);
        const operation = nextTree.growth_operation;
        if (activeGrowthId && operation?.operation_id === activeGrowthId) {
          if (operation.status === "complete") {
            setPendingBatchNodeIds(operation.node_ids);
            setError(null);
            return;
          }
          if (operation.status === "failed") {
            setError(operation.error ?? "Growth failed. Please retry Grow.");
            return;
          }
        }
        setError(null);
      } catch (nextError) {
        if (cancelled) return;
        setError(formatError(nextError));
        // A restarted local gateway has lost its in-memory tree; do not poll forever.
        if (nextError instanceof ApiError && nextError.status === 404) {
          setTree(null);
          setPendingBatchNodeIds([]);
          return;
        }
      }
      timer = window.setTimeout(poll, 800);
    };
    timer = window.setTimeout(poll, 300);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [sessionId, cultivatorTreeId, activeGrowthId, eagerEvaluationActive]);

  useEffect(() => {
    if (
      cultivatorSearchPolicy === "manual" ||
      !sessionId ||
      !tree ||
      isSprouting ||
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
  }, [cultivatorSearchPolicy, hasPendingBatch, isWaitingForEvaluation, isSprouting, sessionId, tree]);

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
    if (followGrowth && isExperimentRunning && activePolicyNodeId) {
      setExperimentSelectedNodeId(activePolicyNodeId);
    }
  }, [activePolicyNodeId, followGrowth, isExperimentRunning]);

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
  const soleKeeper = selectedStatus === "stump" && selectedNode?.children_ids.length === 0
    && !hasPendingBatch && !lenses.cambridge && !lenses.heidelberg
    ? selectedNode.evaluations?.cambridge?.decision === "keep" ? "Cambridge"
      : selectedNode.evaluations?.heidelberg?.decision === "keep" ? "Heidelberg" : undefined
    : undefined;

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
    if (!sessionId || !tree || !selectedNodeId || !canGrow || isSprouting || growthRequestPending.current) {
      return;
    }

    growthRequestPending.current = true;
    setIsStartingGrowth(true);
    setError(null);
    setSuggestion(null);
    try {
      const nextTree = await growBonsaiNode(sessionId, tree.tree_id, selectedNodeId);
      if (!mounted.current || currentTreeId.current !== tree.tree_id) return;
      setTree(nextTree);
      if (nextTree.growth_operation?.status === "complete") {
        setPendingBatchNodeIds(nextTree.growth_operation.node_ids);
      }
    } catch (nextError) {
      if (mounted.current && currentTreeId.current === tree.tree_id) setError(formatError(nextError));
    } finally {
      growthRequestPending.current = false;
      if (mounted.current) setIsStartingGrowth(false);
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
    setFollowGrowth(true);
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
  const showMap = !!shownTree && mappedTreeId === shownTree.tree_id;
  const shownAnalysis = mode === "cultivate" ? revealedAnalysis : experimentAnalysis;
  const shownSelectedNodeId = mode === "cultivate" ? selectedNodeId : experimentSelectedNodeId;
  const shownRevealedNodeIds = mode === "cultivate" ? revealedNodeIds : experimentRevealedNodeIds;
  const shownLenses = mode === "cultivate" ? lenses : experimentLenses;
  const handleShownLensChange = mode === "cultivate" ? setLenses : setExperimentLenses;
  const handleShownNodeSelect = (nodeId: string) => {
    if (mode === "cultivate") {
      setSelectedNodeId(nodeId);
    } else {
      setFollowGrowth(false);
      setExperimentSelectedNodeId(nodeId);
    }
    openMobileInspector(setIsMobileInspectorOpen);
  };
  const handleExperimentTrailSelect = (nodeId: string) => {
    setFollowGrowth(false);
    setExperimentSelectedNodeId(nodeId);
    setExperimentFocusNodeId(nodeId);
    setExperimentFocusRequestKey((current) => current + 1);
    openMobileInspector(setIsMobileInspectorOpen);
  };
  const experimentCamera = mode === "experiment" ? {
    followGrowth: isExperimentRunning && followGrowth,
    onFollowGrowthChange: isExperimentRunning ? (enabled: boolean) => {
      setFollowGrowth(enabled);
      if (enabled) {
        const target = highlightedExperimentNodeId ?? experimentTree?.root_node_id;
        setExperimentFocusNodeId(target ?? null);
        setExperimentSelectedNodeId(target ?? null);
        setExperimentFocusRequestKey((key) => key + 1);
      }
    } : undefined,
  } : {};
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
          <div className="flex min-w-0 flex-col gap-x-5 gap-y-1 sm:flex-row sm:flex-wrap sm:items-center">
            <p className="bonsai-wordmark grid w-fit place-items-center px-3 text-sm font-medium text-ink">
              Worldview Bonsai
            </p>
            <h1 className="font-display text-[26px] leading-tight text-ink sm:text-[28px]">
              {mode === "cultivate" ? "Cultivator Loop" : "Policy Experiment"}
            </h1>
          </div>
          {replay ? <span className="text-sm text-ink/65">Recorded experiment</span> : <BonsaiModeControl
            mode={mode}
            onChange={(nextMode) => {
              setMode(nextMode);
              setIsMobileInspectorOpen(false);
              setError(null);
              setExperimentError(null);
            }}
          />}
        </header>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-md border border-separator/80 bg-white shadow-sm shadow-black/5">
          {mode === "cultivate" ? (
            <BonsaiToolbar
              seedThesis={seedThesis}
              tree={tree}
              canGrow={canGrow}
              soleKeeper={soleKeeper}
              canApply={canApply}
              isSeedSelected={selectedNodeId === tree?.root_node_id}
              isPlanting={isPlanting}
              isSprouting={isSprouting}
              growthProgress={growthProgressLabel(tree?.growth_operation)}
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
                if (policy === cultivatorSearchPolicy) return;
                setIsPolicyLoading(policy !== "manual");
                setCultivatorSearchPolicy(policy);
                setSuggestion(null);
              }}
              onUseSuggestion={handleUseSuggestion}
              onResetTree={handleResetCultivatorTree}
            />
          ) : replay ? replay.controls : (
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

          {mode === "experiment" && !replay ? (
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
              role={mode === "experiment" && !replay ? "tabpanel" : undefined}
              aria-labelledby={mode === "experiment" && !replay ? "experiment-current-tab" : undefined}
              className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_400px]"
            >
              <div className="bonsai-scroll-region flex min-h-[520px] min-w-0 flex-col gap-3 p-4 lg:min-h-0 lg:overflow-y-auto">
                {mode === "experiment" ? (
                  <ExperimentProgress
                    playbackLabel={replay?.playbackLabel}
                    experiment={isStartingExperiment ? null : experiment}
                    startingBudget={isStartingExperiment ? experimentBudget : undefined}
                    tree={experimentTree}
                    selectedNodeId={experimentSelectedNodeId}
                    onSelectNode={handleExperimentTrailSelect}
                  />
                ) : null}

                {shownTree ? (
                  <>
                    <TreeViewToolbar
                      showMap={showMap}
                      onViewChange={(enabled) => setMappedTreeId(enabled ? shownTree.tree_id : null)}
                      mode={mode}
                      lenses={shownLenses}
                      onChange={handleShownLensChange}
                    />
                    <BonsaiMetricsPanel
                      analysis={shownAnalysis}
                      isLoading={mode === "cultivate" && isApplying}
                    />
                    <div className={`relative flex flex-1 flex-col ${showMap ? "" : "min-h-[520px]"}`}>
                      {/* Keep React Flow mounted and measurable without sizing the map. */}
                      <div inert={showMap} className={`flex flex-col ${showMap ? "pointer-events-none absolute inset-0 overflow-clip opacity-0" : "flex-1"}`}>
                        <BonsaiGraph
                          {...experimentCamera}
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
                      </div>
                      {showMap && (
                        <WorldviewMap tree={shownTree} lenses={shownLenses} revealed={shownRevealedNodeIds}
                          selectedId={shownSelectedNodeId} onSelect={handleShownNodeSelect} />
                      )}
                    </div>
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
                  pendingPolicy={pendingPolicy}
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
              pendingPolicy={pendingPolicy}
              presentation="drawer"
              onClose={() => setIsMobileInspectorOpen(false)}
            />
          </div>
        </div>
      ) : null}

      {isGraphExpanded && shownTree ? (
        <BonsaiGraphViewer
          {...experimentCamera}
          sessionId={sessionId}
          tree={shownTree}
          analysis={shownAnalysis}
          experiment={mode === "experiment" ? experiment : null}
          cultivatorSuggestion={mode === "cultivate" ? suggestion : null}
          pendingPolicy={pendingPolicy}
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
  return "Something went wrong while contacting Worldview Bonsai.";
}
