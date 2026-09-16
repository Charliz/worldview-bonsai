import type { AgentEvaluation } from "@/lib/types";

export function AgentEvaluationSummary({
  agentName,
  evaluation,
}: {
  agentName: "Cambridge" | "Heidelberg";
  evaluation: AgentEvaluation | null | undefined;
}) {
  const decision = evaluation?.decision;
  return (
    <div className="py-3 first:pt-0 last:pb-0">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-ink">{agentName}</p>
        {decision ? (
          <span
            className={[
              "rounded-sm px-2 py-1 text-[11px] font-semibold uppercase tracking-[0.12em]",
              evaluation?.stance === "support"
                ? "bg-tree-soft text-tree-dark"
                : "bg-pruned/20 text-ink/60",
            ].join(" ")}
          >
            {evaluation?.stance ?? decision}
          </span>
        ) : null}
      </div>
      {!evaluation ? (
        <p className="mt-1 text-xs leading-5 text-ink/60">Agent evaluation pending.</p>
      ) : decision === "skipped" ? (
        <p className="mt-1 text-xs leading-5 text-ink/60">Branch pruned upstream; evaluation skipped.</p>
      ) : (
        <p className="mt-1 break-words text-xs leading-5 text-ink/65">{evaluation.reason}</p>
      )}
    </div>
  );
}
