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
              decision === "keep"
                ? "bg-emerald-100 text-emerald-800"
                : "bg-stone-200 text-stone-700",
            ].join(" ")}
          >
            {decision}
          </span>
        ) : null}
      </div>
      {!evaluation ? (
        <p className="mt-1 text-xs leading-5 text-ink/60">Agent evaluation pending.</p>
      ) : decision === "skipped" ? (
        <p className="mt-1 text-xs leading-5 text-ink/60">Branch pruned upstream; evaluation skipped.</p>
      ) : (
        <div className="mt-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 text-xs leading-5">
          <span className="font-semibold tabular-nums text-ink">{formatAlignment(evaluation.alignment_score)}</span>
          <span className="text-ink/65">{evaluation.reason}</span>
        </div>
      )}
    </div>
  );
}

function formatAlignment(value: number | null): string {
  if (value === null) {
    return "Unscored";
  }
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}`;
}
