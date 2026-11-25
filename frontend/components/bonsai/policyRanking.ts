import type {
  BonsaiExperiment,
  BonsaiNode,
  BonsaiNodeMetrics,
  BonsaiSearchCandidateScore,
  BonsaiSearchPolicy,
  BonsaiSearchScoreComponents,
  BonsaiSearchSuggestion,
} from "@/lib/types";
import { searchPolicyName } from "./searchPolicyLabels";
import { candidateSharesTopScore, topScoreTieCount } from "./policyTies";

export type PolicyRankingStatus =
  | "selected"
  | "candidate"
  | "next_choice"
  | "next_choice_tie"
  | "selected_tie"
  | "suggested"
  | "suggested_tie"
  | "tied_best"
  | "available"
  | "expanded"
  | "not_eligible"
  | "not_ranked";

export type PolicyRankingContext = {
  policy: BonsaiSearchPolicy;
  score: number | null;
  status: PolicyRankingStatus;
  components: BonsaiSearchScoreComponents | null;
  snapshot: "selected" | "ranked" | null;
};

const POLICY_SCORE_WEIGHTS = {
  primary: 0.60,
  novelty: 0.25,
  corpusResonance: 0.15,
} as const;

type ExperimentRanking = Pick<
  BonsaiExperiment,
  "policy" | "trace" | "active_selection" | "next_choice"
>;

export function policyRankingForExperiment(
  experiment: ExperimentRanking,
  nodeId: string,
): PolicyRankingContext {
  const selected = experiment.trace.find(
    (step) => step.selection.node_id === nodeId,
  );
  if (selected) {
    return context(
      experiment.policy,
      selected.selection.priority_score,
      topScoreTieCount(selected.selection) > 1 ? "selected_tie" : "selected",
      selected.selection.components,
      "selected",
    );
  }

  const activeSelection = experiment.active_selection;
  if (activeSelection?.node_id === nodeId) {
    const activeCandidate = candidateScore(activeSelection.ranked_candidates, nodeId);
    return context(
      experiment.policy,
      activeSelection.priority_score
        ?? activeCandidate?.priority_score
        ?? null,
      topScoreTieCount(activeSelection) > 1 ? "selected_tie" : "selected",
      activeSelection.components ?? activeCandidate?.components ?? null,
      "selected",
    );
  }

  const activeCandidate = candidateScore(
    activeSelection?.ranked_candidates ?? [],
    nodeId,
  );
  if (activeCandidate) {
    return context(
      experiment.policy,
      activeCandidate.priority_score,
      tiedCandidateStatus(activeSelection, nodeId),
      activeCandidate.components,
    );
  }

  const nextChoice = experiment.next_choice;
  if (nextChoice?.node_id === nodeId) {
    const nextCandidate = candidateScore(nextChoice.ranked_candidates, nodeId);
    return context(
      experiment.policy,
      nextChoice.priority_score
        ?? nextCandidate?.priority_score
        ?? null,
      topScoreTieCount(nextChoice) > 1 ? "next_choice_tie" : "next_choice",
      nextChoice.components ?? nextCandidate?.components ?? null,
    );
  }

  const nextChoiceCandidate = candidateScore(
    nextChoice?.ranked_candidates ?? [],
    nodeId,
  );
  if (nextChoiceCandidate) {
    return context(
      experiment.policy,
      nextChoiceCandidate.priority_score,
      tiedCandidateStatus(nextChoice, nodeId),
      nextChoiceCandidate.components,
    );
  }

  for (const step of [...experiment.trace].reverse()) {
    const candidate = candidateScore(step.selection.ranked_candidates, nodeId);
    if (candidate) {
      return context(
        experiment.policy,
        candidate.priority_score,
        tiedCandidateStatus(step.selection, nodeId),
        candidate.components,
        "ranked",
      );
    }
  }

  return context(experiment.policy, null, "not_ranked");
}

export function policyRankingForSuggestion(
  suggestion: BonsaiSearchSuggestion,
  node: BonsaiNode,
  metrics: BonsaiNodeMetrics | null,
): PolicyRankingContext {
  const nodeId = node.node_id;
  const rankedCandidate = candidateScore(suggestion.ranked_candidates, nodeId);
  const rankedPriority = rankedCandidate?.priority_score;
  const hasTopTie = topScoreTieCount(suggestion) > 1;

  if (suggestion.node_id === nodeId) {
    return context(
      suggestion.policy,
      suggestion.priority_score ?? rankedPriority ?? null,
      hasTopTie ? "suggested_tie" : "suggested",
      suggestion.components ?? rankedCandidate?.components ?? null,
    );
  }
  if (rankedPriority !== undefined) {
    const tiedForBest = hasTopTie && candidateSharesTopScore(suggestion, nodeId);
    return context(
      suggestion.policy,
      rankedPriority,
      tiedForBest ? "tied_best" : "available",
      rankedCandidate?.components ?? null,
    );
  }
  if (!metrics?.master_survivor) {
    return context(suggestion.policy, null, "not_eligible");
  }
  if (node.children_ids.length > 0) {
    return context(
      suggestion.policy,
      policyScoreForMetrics(suggestion.policy, metrics),
      "expanded",
      scoreComponentsForMetrics(metrics),
    );
  }
  return context(suggestion.policy, null, "not_ranked");
}

export type PolicyAnalysisExplanation = {
  title: string;
  lines: string[];
  presentation: "formula" | "prose";
};

export function policyAnalysisExplanation(
  policy: BonsaiSearchPolicy,
): PolicyAnalysisExplanation {
  if (policy === "breadth_first") {
    return {
      title: `${searchPolicyName(policy)} traversal`,
      lines: ["Traverses the tree level by level, from the root downward."],
      presentation: "prose",
    };
  }
  if (policy === "consensus_first") {
    return {
      title: `${searchPolicyName(policy)} priority`,
      lines: [
        `${formatWeight(POLICY_SCORE_WEIGHTS.primary)} × shared alignment`,
        `+ ${formatWeight(POLICY_SCORE_WEIGHTS.novelty)} × branch novelty`,
        `+ ${formatWeight(POLICY_SCORE_WEIGHTS.corpusResonance)} × corpus resonance`,
      ],
      presentation: "formula",
    };
  }
  return {
    title: `${searchPolicyName(policy)} priority`,
    lines: [
      `${formatWeight(POLICY_SCORE_WEIGHTS.primary)} × alignment gap`,
      `+ ${formatWeight(POLICY_SCORE_WEIGHTS.novelty)} × branch novelty`,
      `+ ${formatWeight(POLICY_SCORE_WEIGHTS.corpusResonance)} × corpus resonance`,
    ],
    presentation: "formula",
  };
}

export function policyScoreCalculation(
  context: PolicyRankingContext,
): string[] | null {
  if (
    context.policy === "breadth_first"
    || context.score === null
    || context.components === null
  ) {
    return null;
  }

  const primary = context.policy === "consensus_first"
    ? context.components.shared_alignment
    : context.components.alignment_gap;
  return [
    `${formatWeight(POLICY_SCORE_WEIGHTS.primary)} × ${formatScorePart(primary)}`,
    `+ ${formatWeight(POLICY_SCORE_WEIGHTS.novelty)} × ${formatScorePart(context.components.novelty)}`,
    `+ ${formatWeight(POLICY_SCORE_WEIGHTS.corpusResonance)} × ${formatScorePart(context.components.corpus_resonance)}`,
    `= ${formatScorePart(context.score)}`,
  ];
}

function policyScoreForMetrics(
  policy: BonsaiSearchPolicy,
  metrics: BonsaiNodeMetrics,
): number | null {
  if (policy === "breadth_first") {
    return null;
  }
  if (
    metrics.cambridge_alignment === null
    || metrics.heidelberg_alignment === null
    || metrics.alignment_gap === null
    || metrics.corpus_resonance === null
  ) {
    return null;
  }
  const primary = policy === "consensus_first"
    ? Math.min(metrics.cambridge_alignment, metrics.heidelberg_alignment)
    : metrics.alignment_gap;
  return rounded(
    POLICY_SCORE_WEIGHTS.primary * primary
      + POLICY_SCORE_WEIGHTS.novelty * metrics.novelty
      + POLICY_SCORE_WEIGHTS.corpusResonance * metrics.corpus_resonance,
  );
}

function scoreComponentsForMetrics(
  metrics: BonsaiNodeMetrics,
): BonsaiSearchScoreComponents | null {
  if (
    metrics.cambridge_alignment === null
    || metrics.heidelberg_alignment === null
    || metrics.alignment_gap === null
    || metrics.corpus_resonance === null
  ) {
    return null;
  }
  return {
    alignment_gap: metrics.alignment_gap,
    shared_alignment: Math.min(
      metrics.cambridge_alignment,
      metrics.heidelberg_alignment,
    ),
    novelty: metrics.novelty,
    corpus_resonance: metrics.corpus_resonance,
  };
}

function candidateScore(
  candidates: BonsaiSearchCandidateScore[],
  nodeId: string,
): BonsaiSearchCandidateScore | undefined {
  return candidates.find((candidate) => candidate.node_id === nodeId);
}

function tiedCandidateStatus(
  selection: BonsaiSearchSuggestion | null | undefined,
  nodeId: string,
): PolicyRankingStatus {
  return selection
    && topScoreTieCount(selection) > 1
    && candidateSharesTopScore(selection, nodeId)
    ? "tied_best"
    : "candidate";
}

function context(
  policy: BonsaiSearchPolicy,
  score: number | null,
  status: PolicyRankingStatus,
  components: BonsaiSearchScoreComponents | null = null,
  snapshot: PolicyRankingContext["snapshot"] = null,
): PolicyRankingContext {
  return { policy, score, status, components, snapshot };
}

export function policyPriorityLabel(context: PolicyRankingContext): string {
  if (context.policy === "breadth_first") return "Traversal";
  if (context.snapshot === "selected") return "Priority when selected";
  if (context.snapshot === "ranked") return "Priority when ranked";
  if (context.policy === "consensus_first") return "Consensus priority";
  return context.policy === "greedy_tension" ? "Greedy Tension priority" : "Tension priority";
}

function formatWeight(weight: number): string {
  return weight.toFixed(2);
}

function formatScorePart(value: number): string {
  return value.toFixed(3);
}

function rounded(value: number): number {
  return Math.round(value * 1_000_000) / 1_000_000;
}
