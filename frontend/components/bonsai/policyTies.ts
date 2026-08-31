import type { BonsaiSearchSuggestion } from "@/lib/types";

type RankingSnapshot = Pick<
  BonsaiSearchSuggestion,
  "node_id" | "priority_score" | "ranked_candidates"
>;

export function topScoreTieCount(selection: RankingSnapshot): number {
  const topScore = selection.priority_score
    ?? selection.ranked_candidates.find(
      (candidate) => candidate.node_id === selection.node_id,
    )?.priority_score
    ?? null;
  if (topScore === null) {
    return 0;
  }
  return selection.ranked_candidates.filter(
    (candidate) => candidate.priority_score !== null
      && scoresEqual(candidate.priority_score, topScore),
  ).length;
}

export function candidateSharesTopScore(
  selection: RankingSnapshot,
  nodeId: string,
): boolean {
  const candidateScore = selection.ranked_candidates.find(
    (candidate) => candidate.node_id === nodeId,
  )?.priority_score;
  const topScore = selection.priority_score
    ?? selection.ranked_candidates.find(
      (candidate) => candidate.node_id === selection.node_id,
    )?.priority_score;
  return candidateScore !== null
    && candidateScore !== undefined
    && topScore !== null
    && topScore !== undefined
    && scoresEqual(candidateScore, topScore);
}

function scoresEqual(left: number, right: number): boolean {
  return Math.abs(left - right) < 1e-9;
}
