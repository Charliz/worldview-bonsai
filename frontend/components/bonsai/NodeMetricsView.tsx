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
    { label: "Cambridge", value: formatAlignment(metrics?.cambridge_alignment) },
    { label: "Heidelberg", value: formatAlignment(metrics?.heidelberg_alignment) },
    { label: "Alignment gap", value: formatDecimal(metrics?.alignment_gap) },
    { label: "Global tension", value: formatPercent(metrics?.worldview_tension) },
    {
      label: "Parent divergence",
      value: isRoot ? "-" : formatPercent(metrics?.parent_divergence),
    },
    {
      label: "Sibling divergence",
      value: isRoot ? "-" : formatPercent(metrics?.sibling_divergence),
    },
    {
      label: "Branch novelty",
      value: isRoot ? "-" : formatPercent(metrics?.novelty),
      tooltip: "Word differences from the parent and closest sibling; not a measure of reasoning quality.",
    },
    { label: "Corpus resonance", value: formatPercent(metrics?.corpus_resonance), tooltip: "Keyword overlap with retrieved context; not factual verification." },
    {
      label: "Master survivor",
      value: formatMasterSurvivor(isRoot, metrics?.master_survivor),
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
  return value === 1 ? "Support" : value === -1 ? "Oppose" : "Undecided";
}

function formatDecimal(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : value.toFixed(2);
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
