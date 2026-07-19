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
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Alignment</dt>
          <dd className="font-semibold text-ink">{formatAlignment(evaluation.alignment_score)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Corpus resonance</dt>
          <dd className="text-ink/70">{formatResonance(evaluation.corpus_resonance)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Reason</dt>
          <dd className="text-ink/70">{evaluation.reason}</dd>
        </div>
      </dl>
      <div className="mt-3 space-y-2">
        {evaluation.rule_scores.map((ruleScore) => (
          <div key={ruleScore.rule} className="rounded-sm border border-black/10 bg-[#f7f6f0] p-2">
            <div className="flex items-start justify-between gap-3">
              <p className="break-words text-xs font-semibold text-ink">{ruleScore.rule.replaceAll("_", " ")}</p>
              <span className="shrink-0 text-xs font-semibold text-ink/65">{formatRuleScore(ruleScore.score)}</span>
            </div>
            <p className="mt-1 text-xs leading-5 text-ink/60">{ruleScore.reason}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function formatAlignment(value: number | null): string {
  if (value === null) {
    return "Not scored";
  }
  const prefix = value > 0 ? "+" : "";
  return `${prefix}${value.toFixed(2)}`;
}

function formatResonance(value: number | null): string {
  if (value === null) {
    return "Not measured";
  }
  return `${Math.round(value * 100)}%`;
}

function formatRuleScore(value: -1 | 0 | 1): string {
  if (value > 0) {
    return "+1";
  }
  return String(value);
}
