import type { AgentEvaluation } from "@/lib/types";
import { Info } from "lucide-react";
import { Tooltip } from "./tooltips";

type AgentEvaluationViewProps = {
  agentName: "Cambridge" | "Heidelberg";
  evaluation: AgentEvaluation | null | undefined;
};

export function AgentEvaluationView({ agentName, evaluation }: AgentEvaluationViewProps) {
  if (!evaluation) {
    return (
      <section>
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <p className="mt-2 text-sm leading-6 text-ink/60">Agent evaluation pending.</p>
      </section>
    );
  }

  if (evaluation.decision === "skipped") {
    return (
      <section>
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <p className="mt-2 text-sm leading-6 text-ink/65">
          Branch pruned upstream by {agentName}. Agent evaluation skipped.
        </p>
      </section>
    );
  }

  return (
    <section>
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-ink">{agentName}</h3>
        <span
          className={[
            "rounded-sm px-2 py-1 text-[11px] font-semibold uppercase tracking-[0.14em]",
            evaluation.stance === "support" ? "bg-tree-soft text-tree-dark" : "bg-pruned/20 text-ink/60",
          ].join(" ")}
        >
          {evaluation.stance}
        </span>
      </div>
      <dl className="mt-3 space-y-2 text-sm leading-6">
        <div>
          <dt className="flex min-h-5 items-center gap-1 text-xs font-semibold text-ink/60">
            Alignment
            <Tooltip align="start" label="How this idea aligns with the NPC’s worldview: support +1, undecided 0, oppose −1.">
              <button
                type="button"
                aria-label="Explain alignment"
                className="flex h-5 w-5 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50"
              >
                <Info aria-hidden="true" size={13} />
              </button>
            </Tooltip>
          </dt>
          <dd className="font-semibold text-ink">{formatAlignment(evaluation.alignment_score)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">Corpus resonance</dt>
          <dd className="text-ink/70">{formatResonance(evaluation.corpus_resonance)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">NPC interpretation</dt>
          <dd className="break-words text-ink/70">{evaluation.reason}</dd>
        </div>
      </dl>
      {evaluation.candidate_basis ? (
        <blockquote className="mt-3 border-l-2 border-separator pl-3 text-sm leading-6 text-ink/70">
          {evaluation.candidate_basis}
        </blockquote>
      ) : null}
    </section>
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
