import type {
  BonsaiExperiment,
  BonsaiSearchCandidateScore,
  BonsaiSearchPolicy,
  BonsaiSearchSuggestion,
} from "@/lib/types";

export type PolicyRankingStatus =
  | "selected"
  | "candidate"
  | "next_choice"
  | "suggested"
  | "not_ranked";

export type PolicyRankingContext = {
  policy: BonsaiSearchPolicy;
  priority: number | null;
  status: PolicyRankingStatus;
};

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
  nodeId: string,
): PolicyRankingContext {
  const rankedPriority = candidatePriority(suggestion.ranked_candidates, nodeId);
  if (suggestion.node_id === nodeId) {
    return context(
      suggestion.policy,
      suggestion.priority_score ?? rankedPriority ?? null,
      "suggested",
    );
  }
  if (rankedPriority !== undefined) {
    return context(suggestion.policy, rankedPriority, "candidate");
  }
  return context(suggestion.policy, null, "not_ranked");
}

export type PriorityFormula = {
  title: string;
  lines: string[];
  note?: string;
};

export function priorityFormula(policy: BonsaiSearchPolicy): PriorityFormula {
  if (policy === "breadth_first") {
    return {
      title: "Breadth First priority",
      lines: ["Shallowest depth", "then tree order"],
      note: "No numeric priority.",
    };
  }
  if (policy === "consensus_first") {
    return {
      title: "Consensus First priority",
      lines: [
        "0.60 × shared alignment",
        "+ 0.25 × novelty",
        "+ 0.15 × corpus resonance",
      ],
    };
  }
  const name = policy === "greedy_tension" ? "Greedy Tension" : "Tension First";
  return {
    title: `${name} priority`,
    lines: [
      "0.60 × alignment gap",
      "+ 0.25 × novelty",
      "+ 0.15 × corpus resonance",
    ],
  };
}

function candidatePriority(
  candidates: BonsaiSearchCandidateScore[],
  nodeId: string,
): number | null | undefined {
  return candidates.find((candidate) => candidate.node_id === nodeId)?.priority_score;
}

function context(
  policy: BonsaiSearchPolicy,
  priority: number | null,
  status: PolicyRankingStatus,
): PolicyRankingContext {
  return { policy, priority, status };
}
