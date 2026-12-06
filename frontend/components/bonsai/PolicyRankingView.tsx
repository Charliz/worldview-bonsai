"use client";

import { Info } from "lucide-react";
import type { PolicyRankingContext, PolicyRankingStatus } from "./policyRanking";
import { policyAnalysisExplanation, policyPriorityLabel, policyScoreCalculation } from "./policyRanking";
import { Tooltip } from "./tooltips";
import { topScoreTieCount } from "./policyTies";

const statusLabels: Record<PolicyRankingStatus, string> = {
  selected: "Selected",
  selected_tie: "Selected by tie-break",
  candidate: "Candidate",
  next_choice: "Next choice",
  next_choice_tie: "Next choice by tie-break",
  suggested: "Suggested",
  suggested_tie: "Suggested by tie-break",
  tied_best: "Tied for best",
  available: "Available",
  expanded: "Expanded",
  not_eligible: "Not eligible",
  not_ranked: "Not ranked",
};

export function PolicyRankingView(props: { context: PolicyRankingContext; inlineNote?: boolean } | { pendingPolicy: PolicyRankingContext["policy"] }) {
  const context = "context" in props ? props.context : null;
  const policy = "pendingPolicy" in props ? props.pendingPolicy : props.context.policy;
  const explanation = policyAnalysisExplanation(policy);
  const calculation = context && policyScoreCalculation(context);
  const usesTraversalRule = policy === "breadth_first";
  const note = context && policyAnalysisNote(context);
  const inlineNote = "context" in props && props.inlineNote !== false;

  return (
    <section aria-busy={!context} className="border-y border-separator/70 py-3">
      <h3 className="text-xs font-semibold text-muted">Policy analysis</h3>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
        <div className="min-w-0">
          <dt className="flex min-h-5 items-center gap-1 text-xs text-ink/60">
            {policyPriorityLabel(context ?? { policy, snapshot: null })}
            <Tooltip
              align="start"
              appearance="formula"
              label={(
                <span className="block">
                  <span className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-white/65">
                    {explanation.title}
                  </span>
                  {!usesTraversalRule ? (
                    <span className="mt-2 block text-xs leading-5">
                      {policy === "consensus_first"
                        ? "Prioritizes branches with stronger alignment from both NPCs, greater novelty, and stronger corpus resonance."
                        : "Prioritizes branches with larger alignment gaps, greater novelty, and stronger corpus resonance."}
                    </span>
                  ) : null}
                  <span
                    className={[
                      "mt-2 block space-y-1 text-[12px] tracking-normal",
                      explanation.presentation === "formula"
                        ? "font-mono leading-4 tabular-nums"
                        : "leading-5",
                    ].join(" ")}
                  >
                    {explanation.lines.map((line) => (
                      <span
                        key={line}
                        className={[
                          "block",
                          explanation.presentation === "formula" ? "whitespace-nowrap" : "",
                        ].join(" ")}
                      >
                        {line}
                      </span>
                    ))}
                  </span>
                  {policy === "consensus_first" ? (
                    <span className="mt-2 block text-xs leading-5">
                      Shared alignment = the lower NPC alignment score.
                    </span>
                  ) : null}
                  {calculation ? (
                    <span className="mt-3 block border-t border-white/20 pt-2">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-white/65">
                        This node
                      </span>
                      <span className="mt-1 block space-y-1 font-mono text-[12px] leading-4 tracking-normal tabular-nums">
                        {calculation.map((line) => (
                          <span key={line} className="block whitespace-nowrap">{line}</span>
                        ))}
                      </span>
                    </span>
                  ) : null}
                </span>
              )}
            >
              <button
                type="button"
                aria-label={
                  usesTraversalRule
                    ? "Explain Breadth First traversal"
                    : "Explain policy priority formula"
                }
                className="flex h-5 w-5 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50"
              >
                <Info aria-hidden="true" size={13} />
              </button>
            </Tooltip>
          </dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {!context ? "…" : usesTraversalRule ? "Level order" : formatPolicyScore(context)}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="flex min-h-5 items-center text-xs text-ink/60">Growth status</dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {context && note && !inlineNote ? (
              <Tooltip label={note}>
                <button type="button" className="underline decoration-dotted underline-offset-4">
                  {statusLabels[context.status]}
                </button>
              </Tooltip>
            ) : context ? statusLabels[context.status] : "…"}
          </dd>
        </div>
      </dl>
      {inlineNote && note ? <p className="mt-3 text-xs leading-5 text-ink/65">{note}</p> : null}
    </section>
  );
}

function formatPolicyScore(context: PolicyRankingContext): string {
  return context.score === null ? "Not scored" : context.score.toFixed(3);
}

function policyAnalysisNote(context: PolicyRankingContext): string | null {
  if (context.selection) {
    const { frontier_size: count, reason } = context.selection;
    const details = [reason, `${count} eligible ${count === 1 ? "branch" : "branches"}.`];
    const tied = topScoreTieCount(context.selection);
    if (tied > 1 && context.score !== null) {
      const order = context.policy === "greedy_tension" ? "tree order" : "depth, then tree order";
      details.push(`${tied} branches tied at ${context.score.toFixed(3)}. The policy broke the tie using ${order}.`);
    }
    return details.join(" ");
  }
  if (context.score === null && context.policy !== "breadth_first"
      && ["available", "candidate", "suggested", "selected", "next_choice"].includes(context.status)) {
    return "No weighted priority is available. Scored branches rank first; otherwise depth and tree order decide.";
  }
  if (context.status === "expanded") {
    return context.score === null
      ? "This node is already expanded and is no longer in the growth frontier."
      : "Priority calculated using the current policy. This node is already expanded and cannot be suggested.";
  }
  if (context.status === "not_eligible") {
    return "Only unexpanded branches kept by both characters are eligible for policy suggestions.";
  }
  if (context.status === "suggested_tie") {
    return "This branch shares the highest score and was suggested using deterministic tree order.";
  }
  if (context.status === "tied_best") {
    return "This branch shares the highest score; deterministic tree order chose another tied branch.";
  }
  if (context.status === "selected_tie") {
    return "This branch shared the highest score and was selected using deterministic tree order.";
  }
  if (context.status === "next_choice_tie") {
    return "This branch shares the highest score and is next using deterministic tree order.";
  }
  return null;
}
