"use client";

import { Info } from "lucide-react";
import type { BonsaiNodeMetrics } from "@/lib/types";
import { Tooltip } from "./tooltips";

type NodeMetricsViewProps = {
  metrics: BonsaiNodeMetrics | null;
  isRoot: boolean;
};

export function NodeMetricsView({ metrics, isRoot }: NodeMetricsViewProps) {
  const values = [
    { label: "Cambridge alignment", value: formatAlignment(metrics?.cambridge_alignment),
      tooltip: "How closely this thesis aligns with the NPC's worldview, from 0 to 1." },
    { label: "Heidelberg alignment", value: formatAlignment(metrics?.heidelberg_alignment),
      tooltip: "How closely this thesis aligns with the NPC's worldview, from 0 to 1." },
    { label: "Alignment gap", value: formatDecimal(metrics?.alignment_gap),
      tooltip: "Difference between Cambridge and Heidelberg worldview alignment scores." },
    {
      label: "Parent divergence",
      value: isRoot ? "-" : formatPercent(metrics?.parent_divergence),
      tooltip: "Word differences between this thesis and its parent.",
    },
    {
      label: "Sibling divergence",
      value: isRoot ? "-" : formatPercent(metrics?.sibling_divergence),
      tooltip: "Word differences between this thesis and its most similar sibling.",
    },
    {
      label: "Branch novelty",
      value: isRoot ? "-" : formatPercent(metrics?.novelty),
      tooltip: "Word differences from the parent and most similar sibling.",
    },
    { label: "Corpus resonance", value: formatPercent(metrics?.corpus_resonance), tooltip: "Keyword overlap with retrieved source passages." },
    {
      label: "Kept by both",
      value: formatMasterSurvivor(isRoot, metrics?.master_survivor),
      tooltip: "Yes if both characters kept the branch. Support and Undecided both count as keeping it.",
    },
  ];

  return (
    <section className="border-y border-separator/70 py-3">
      <h3 className="text-xs font-semibold text-muted">Node metrics</h3>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
        {values.map(({ label, value, tooltip }) => (
          <div key={label} className="min-w-0">
            <dt className="flex min-h-5 items-center gap-1 text-xs text-ink/60">
              {label}
              {tooltip ? (
                <Tooltip align="start" label={tooltip}>
                  <button
                    type="button"
                    aria-label={`Explain ${label}`}
                    className="flex h-5 w-5 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50"
                  >
                    <Info aria-hidden="true" size={13} />
                  </button>
                </Tooltip>
              ) : null}
            </dt>
            <dd className="mt-1 text-sm font-semibold text-ink">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function formatAlignment(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "Unscored";
  }
  return value.toFixed(3);
}

function formatDecimal(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : value.toFixed(3);
}

function formatPercent(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : `${Math.round(value * 100)}%`;
}

function formatMasterSurvivor(isRoot: boolean, value: boolean | undefined): string {
  if (isRoot) {
    return "Seed";
  }
  if (value === undefined) {
    return "-";
  }
  return value ? "Yes" : "No";
}
