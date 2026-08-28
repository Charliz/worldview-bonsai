import type { BonsaiSearchPolicy } from "@/lib/types";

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
