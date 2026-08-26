"use client";

import { Info } from "lucide-react";
import type { PolicyRankingContext, PolicyRankingStatus } from "./policyRanking";
import { priorityFormula } from "./policyRanking";
import { Tooltip } from "./tooltips";

const statusLabels: Record<PolicyRankingStatus, string> = {
  selected: "Selected",
  candidate: "Candidate",
  next_choice: "Next choice",
  suggested: "Suggested",
  not_ranked: "Not ranked",
};

export function PolicyRankingView({ context }: { context: PolicyRankingContext }) {
  const formula = priorityFormula(context.policy);

  return (
    <section className="border-y border-black/10 py-3">
      <h3 className="text-xs font-semibold uppercase text-clay">Policy ranking</h3>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
        <div className="min-w-0">
          <dt className="flex items-center gap-1 text-xs text-ink/45">
            Priority
            <Tooltip
              align="start"
              label={(
                <span className="block">
                  <span className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-white/65">
                    {formula.title}
                  </span>
                  <span className="mt-2 block space-y-1 font-mono text-[12px] leading-4 tracking-normal tabular-nums">
                    {formula.lines.map((line) => (
                      <span key={line} className="block whitespace-nowrap">
                        {line}
                      </span>
                    ))}
                  </span>
                  {formula.note ? (
                    <span className="mt-2 block text-[11px] text-white/70">
                      {formula.note}
                    </span>
                  ) : null}
                </span>
              )}
            >
              <button
                type="button"
                aria-label="Explain priority formula"
                className="flex h-5 w-5 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink focus:outline-none focus:ring-2 focus:ring-clay/50"
              >
                <Info aria-hidden="true" size={13} />
              </button>
            </Tooltip>
          </dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {formatPriority(context)}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-xs text-ink/45">Policy status</dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {statusLabels[context.status]}
          </dd>
        </div>
      </dl>
    </section>
  );
}

function formatPriority(context: PolicyRankingContext): string {
  if (context.status === "not_ranked") {
    return "-";
  }
  return context.priority === null ? "Not scored" : context.priority.toFixed(2);
}
