"use client";

import { useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { BonsaiAnalysis } from "@/lib/types";

type BonsaiMetricsPanelProps = {
  analysis: BonsaiAnalysis | null;
  isLoading: boolean;
};

export function BonsaiMetricsPanel({ analysis, isLoading }: BonsaiMetricsPanelProps) {
  const [detailsOpen, setDetailsOpen] = useState(false);
  const detailsId = useId();
  const metrics = analysis?.tree_metrics;
  const primaryValues = [
    ["Master survivors", formatInteger(metrics?.master_survivor_count)],
    ["Disagreement", formatPercent(metrics?.agent_disagreement_rate)],
    ["Maximum tension", formatPercent(metrics?.maximum_worldview_tension)],
    ["LLM calls", formatInteger(metrics?.total_llm_calls)],
  ];
  const secondaryValues = [
    ["Generated nodes", formatInteger(metrics?.generated_node_count)],
    ["Cambridge only", formatInteger(metrics?.cambridge_only_survivor_count)],
    ["Heidelberg only", formatInteger(metrics?.heidelberg_only_survivor_count)],
    ["Evaluator calls saved", formatInteger(metrics?.evaluator_calls_skipped)],
    ["Cambridge pruned", formatPercent(metrics?.cambridge_prune_rate)],
    ["Heidelberg pruned", formatPercent(metrics?.heidelberg_prune_rate)],
    [
      "Average parent-child divergence",
      formatPercent(metrics?.average_parent_child_divergence),
    ],
    [
      "Minimum parent-child divergence",
      formatPercent(metrics?.minimum_parent_child_divergence),
    ],
  ];

  return (
    <section
      className={[
        "border-y border-separator/70 py-3",
        isLoading ? "opacity-55" : "",
      ].join(" ")}
      aria-label="Bonsai metrics"
    >
      <div className="flex items-start gap-3">
        <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
          {primaryValues.map(([label, value]) => (
            <MetricValue key={label} label={label} value={value} prominent />
          ))}
        </dl>
        <button
          type="button"
          aria-expanded={detailsOpen}
          aria-controls={detailsId}
          title={detailsOpen ? "Hide additional metrics" : "Show additional metrics"}
          onClick={() => setDetailsOpen((current) => !current)}
          className="flex h-8 shrink-0 items-center gap-1 rounded-sm border border-separator px-2 text-xs font-semibold text-ink/65 transition hover:border-ink/25 hover:bg-black/[0.03] hover:text-ink"
        >
          Details
          <ChevronDown
            aria-hidden="true"
            size={14}
            className={detailsOpen ? "rotate-180 transition-transform" : "transition-transform"}
          />
        </button>
      </div>
      {detailsOpen ? (
        <dl
          id={detailsId}
          className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 rounded-sm bg-surface-muted px-3 py-3 sm:grid-cols-4"
        >
          {secondaryValues.map(([label, value]) => (
            <MetricValue key={label} label={label} value={value} />
          ))}
        </dl>
      ) : null}
    </section>
  );
}

function MetricValue({
  label,
  value,
  prominent = false,
}: {
  label: string;
  value: string;
  prominent?: boolean;
}) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-semibold text-ink/60">{label}</dt>
      <dd className={prominent ? "mt-1 text-lg font-semibold text-ink" : "mt-1 text-base font-semibold text-ink"}>
        {value}
      </dd>
    </div>
  );
}

function formatInteger(value: number | undefined): string {
  return value === undefined ? "-" : String(value);
}

function formatPercent(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : `${Math.round(value * 100)}%`;
}
