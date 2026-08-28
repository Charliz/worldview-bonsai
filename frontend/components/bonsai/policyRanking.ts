import type {
  BonsaiExperiment,
  BonsaiNode,
  BonsaiNodeMetrics,
  BonsaiSearchCandidateScore,
  BonsaiSearchPolicy,
  BonsaiSearchSuggestion,
} from "@/lib/types";
import { searchPolicyName } from "./searchPolicyLabels";

export type PolicyRankingStatus =
  | "selected"
  | "candidate"
  | "next_choice"
  | "suggested"
  | "available"
  | "expanded"
  | "not_eligible"
  | "not_ranked";

export type PolicyRankingContext = {
  policy: BonsaiSearchPolicy;
  score: number | null;
  status: PolicyRankingStatus;
};

const POLICY_SCORE_WEIGHTS = {
  primary: 0.60,
  novelty: 0.25,
  corpusResonance: 0.15,
} as const;

type ExperimentRanking = Pick<
  BonsaiExperiment,
  "policy" | "trace" | "next_choice"
>;

export function policyRankingForExperiment(
  experiment: ExperimentRanking,
  nodeId: string,
): PolicyRankingContext {
  const selected = experiment.trace.find(
    (step) => step.selection.node_id === nodeId,
  );
  if (selected) {
    return context(experiment.policy, selected.selection.priority_score, "selected");
  }

  const nextChoice = experiment.next_choice;
  if (nextChoice?.node_id === nodeId) {
    return context(
      experiment.policy,
      nextChoice.priority_score
        ?? candidatePriority(nextChoice.ranked_candidates, nodeId)
        ?? null,
      "next_choice",
    );
  }

  const nextChoicePriority = candidatePriority(
    nextChoice?.ranked_candidates ?? [],
    nodeId,
  );
  if (nextChoicePriority !== undefined) {
    return context(experiment.policy, nextChoicePriority, "candidate");
  }

  for (const step of [...experiment.trace].reverse()) {
    const priority = candidatePriority(step.selection.ranked_candidates, nodeId);
    if (priority !== undefined) {
      return context(experiment.policy, priority, "candidate");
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
  const rankedPriority = candidatePriority(suggestion.ranked_candidates, nodeId);
  if (suggestion.node_id === nodeId) {
    return context(
      suggestion.policy,
      suggestion.priority_score ?? rankedPriority ?? null,
      "suggested",
    );
  }
  if (rankedPriority !== undefined) {
    return context(suggestion.policy, rankedPriority, "available");
  }
  if (!metrics?.master_survivor) {
    return context(suggestion.policy, null, "not_eligible");
  }
  if (node.children_ids.length > 0) {
    return context(
      suggestion.policy,
      policyScoreForMetrics(suggestion.policy, metrics),
      "expanded",
    );
  }
  return context(suggestion.policy, null, "not_ranked");
}

export type PolicyScoreFormula = {
  title: string;
  lines: string[];
  note?: string;
};

export function policyScoreFormula(policy: BonsaiSearchPolicy): PolicyScoreFormula {
  if (policy === "breadth_first") {
    return {
      title: `${searchPolicyName(policy)} score`,
      lines: ["Shallowest depth", "then tree order"],
      note: "No numeric score.",
    };
  }
  if (policy === "consensus_first") {
    return {
      title: `${searchPolicyName(policy)} score`,
      lines: [
        `${formatWeight(POLICY_SCORE_WEIGHTS.primary)} × shared alignment`,
        `+ ${formatWeight(POLICY_SCORE_WEIGHTS.novelty)} × novelty`,
        `+ ${formatWeight(POLICY_SCORE_WEIGHTS.corpusResonance)} × corpus resonance`,
      ],
    };
  }
  return {
    title: `${searchPolicyName(policy)} score`,
    lines: [
      `${formatWeight(POLICY_SCORE_WEIGHTS.primary)} × alignment gap`,
      `+ ${formatWeight(POLICY_SCORE_WEIGHTS.novelty)} × novelty`,
      `+ ${formatWeight(POLICY_SCORE_WEIGHTS.corpusResonance)} × corpus resonance`,
    ],
  };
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

function candidatePriority(
  candidates: BonsaiSearchCandidateScore[],
  nodeId: string,
): number | null | undefined {
  return candidates.find((candidate) => candidate.node_id === nodeId)?.priority_score;
}

function context(
  policy: BonsaiSearchPolicy,
  score: number | null,
  status: PolicyRankingStatus,
): PolicyRankingContext {
  return { policy, score, status };
}

function formatWeight(weight: number): string {
  return weight.toFixed(2);
}

function rounded(value: number): number {
  return Math.round(value * 1_000_000) / 1_000_000;
}
