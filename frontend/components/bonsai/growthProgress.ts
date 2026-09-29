import type { BonsaiTree } from "@/lib/types";

export function growthIsActive(operation: BonsaiTree["growth_operation"]): boolean {
  return operation?.status === "generating" || operation?.status === "evaluating";
}

export function growthProgressLabel(operation: BonsaiTree["growth_operation"]): string {
  if (operation?.status !== "evaluating") return "Generating candidates...";
  return (["cambridge", "heidelberg"] as const)
    .filter((agent) => operation.agent_status[agent] && operation.agent_status[agent] !== "skipped")
    .map((agent) => `${agent === "cambridge" ? "Cambridge" : "Heidelberg"} ${operation.agent_status[agent]}`)
    .join(" · ") || "Evaluating worldviews...";
}
