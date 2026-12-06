import type { BonsaiSearchPolicy } from "@/lib/types";

export const policyDescriptions: Record<BonsaiSearchPolicy, string> = {
  "breadth_first": "Favors unexpanded branches kept by both characters, starting with those closest to the seed.",
  "tension_first": "At each step, it considers every unexpanded branch in the entire tree that both characters kept. It favors branches with a larger gap between the two alignment scores.",
  "consensus_first": "At each step, it considers every unexpanded branch in the entire tree that both characters kept. It favors branches where both alignment scores are high. It uses the lower of the two scores, so a high score from one character can’t make up for a low score from the other.",
  "greedy_tension": "Uses the Tension First ranking, but only among children of the last branch grown. If none are eligible, it stops without going back."
};

const fullNames: Record<BonsaiSearchPolicy, string> = {
  breadth_first: "Breadth First",
  tension_first: "Tension First",
  consensus_first: "Consensus First",
  greedy_tension: "Greedy Tension",
};

const shortNames: Record<BonsaiSearchPolicy, string> = {
  breadth_first: "Breadth",
  tension_first: "Tension",
  consensus_first: "Consensus",
  greedy_tension: "Greedy",
};

export function searchPolicyName(policy: BonsaiSearchPolicy): string {
  return fullNames[policy];
}

export function searchPolicyShortName(policy: BonsaiSearchPolicy): string {
  return shortNames[policy];
}
