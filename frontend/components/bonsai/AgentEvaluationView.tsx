import type { AgentEvaluation } from "@/lib/types";

type AgentEvaluationViewProps = {
  agentName: "Cambridge" | "Heidelberg";
  evaluation: AgentEvaluation | null | undefined;
};

export function AgentEvaluationView({ agentName, evaluation }: AgentEvaluationViewProps) {
  if (!evaluation) {
    return (
      <div className="rounded-md border border-black/10 bg-white p-3">
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <p className="mt-2 text-sm leading-6 text-ink/60">Agent evaluation pending.</p>
      </div>
    );
  }

  if (evaluation.decision === "skipped") {
    return (
      <div className="rounded-md border border-stone-300 bg-stone-50 p-3">
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <p className="mt-2 text-sm leading-6 text-ink/65">
          Branch pruned upstream by {agentName}. Agent evaluation skipped.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-md border border-black/10 bg-white p-3">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <span
          className={[
            "rounded-sm px-2 py-1 text-[11px] font-semibold uppercase tracking-[0.14em]",
            evaluation.decision === "keep" ? "bg-emerald-100 text-emerald-800" : "bg-stone-200 text-stone-700",
          ].join(" ")}
        >
          {evaluation.decision}
        </span>
      </div>
      <dl className="mt-3 space-y-2 text-sm leading-6">
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Rule</dt>
          <dd className="text-ink">{evaluation.rule}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Evidence</dt>
          <dd className="text-ink/70">{evaluation.evidence_snippet ?? "No directly relevant source snippet found."}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Reason</dt>
          <dd className="text-ink/70">{evaluation.reason}</dd>
        </div>
      </dl>
    </div>
  );
}
