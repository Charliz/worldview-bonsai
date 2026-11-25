"use client";

import { useId, useState } from "react";
import { ChevronDown, Info } from "lucide-react";
import type { BonsaiAnalysis } from "@/lib/types";
import { Tooltip } from "./tooltips";

type BonsaiMetricsPanelProps = {
  analysis: BonsaiAnalysis | null;
  isLoading: boolean;
};

export function BonsaiMetricsPanel({ analysis, isLoading }: BonsaiMetricsPanelProps) {
  const [detailsOpen, setDetailsOpen] = useState(false);
  const detailsId = useId();
  const metrics = analysis?.tree_metrics;
  const pendingCount = metrics
    ? Math.max(0, metrics.generated_node_count - metrics.evaluated_node_count)
    : 0;
  const hasAlignmentPair = analysis?.node_metrics.some((node) => node.alignment_gap !== null);
  const primaryValues = [
    ["Kept by both", metrics ? `${metrics.master_survivor_count} / ${metrics.evaluated_node_count}` : "-",
      "Nodes kept by both NPCs, out of completed nodes. Each may support the thesis or remain undecided. Covers the whole tree across all lenses, excluding the seed."],
    ["Pruning disagreement", metrics && metrics.evaluated_node_count > 0 ? formatPercent(metrics.agent_disagreement_rate) : "-",
      "Share of nodes where one NPC kept the thesis and the other pruned it. Includes only nodes evaluated by both."],
    ["Largest alignment gap", metrics && hasAlignmentPair ? metrics.maximum_worldview_tension.toFixed(3) : "-",
      "Largest difference between the two NPC worldview alignment scores in this tree. Describes one node, not the typical gap."],
  ];
  const secondaryValues = [
    ["Kept by Cambridge only", formatInteger(metrics?.cambridge_only_survivor_count),
      "Nodes Cambridge kept where Heidelberg pruned this node or an earlier node on the same path."],
    ["Kept by Heidelberg only", formatInteger(metrics?.heidelberg_only_survivor_count),
      "Nodes Heidelberg kept where Cambridge pruned this node or an earlier node on the same path."],
    ["Pruned by both", formatInteger(metrics?.rejected_by_both_count),
      "Nodes missing from both NPCs' trees because each pruned this node or an earlier node on its path."],
  ];

  return (
    <section
      className={[
        "border-b border-separator/70 py-1",
        isLoading ? "opacity-55" : "",
      ].join(" ")}
      aria-label="Whole-tree metrics"
      aria-busy={isLoading}
    >
      <div className="flex min-h-10 items-start gap-3">
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-6 gap-y-1">
          <dl className="flex min-w-0 flex-wrap items-center gap-x-6 gap-y-1">
            {primaryValues.map(([label, value, tooltip]) => (
              <MetricValue key={label} label={label} value={value} tooltip={tooltip} prominent />
            ))}
          </dl>
          {pendingCount > 0 ? (
            <p role="status" className="flex min-h-8 items-center whitespace-nowrap text-xs text-muted">
              {pendingCount} pending
            </p>
          ) : null}
        </div>
        <button
          type="button"
          aria-expanded={detailsOpen}
          aria-controls={detailsId}
          title={detailsOpen ? "Hide additional metrics" : "Show additional metrics"}
          onClick={() => setDetailsOpen((current) => !current)}
          className="flex h-8 shrink-0 items-center gap-1 rounded-sm px-1.5 text-xs font-medium text-ink/60 transition hover:bg-black/[0.03] hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50"
        >
          Details
          <ChevronDown
            aria-hidden="true"
            size={14}
            className={detailsOpen ? "rotate-180 transition-transform" : "transition-transform"}
          />
        </button>
      </div>
      <div id={detailsId} hidden={!detailsOpen} className="pb-1">
        <dl className="flex min-h-8 min-w-0 flex-wrap items-center gap-x-6 gap-y-1">
          {secondaryValues.map(([label, value, tooltip]) => (
            <MetricValue key={label} label={label} value={value} tooltip={tooltip} />
          ))}
          <MetricValue label="LLM calls" value={formatInteger(metrics?.total_llm_calls)}
            tooltip="Model requests used to generate and evaluate candidates for this tree." />
        </dl>
      </div>
    </section>
  );
}

function MetricValue({
  label,
  value,
  prominent = false,
  tooltip,
}: {
  label: string;
  value: string;
  prominent?: boolean;
  tooltip?: string;
}) {
  return (
    <div className="flex min-h-8 min-w-0 max-w-full items-center gap-2">
      <dt className="flex min-w-0 items-center gap-1 text-xs leading-5 text-ink/60">
        {label}
        {tooltip ? (
          <Tooltip align="start" label={tooltip}>
            <button type="button" aria-label={`Explain ${label}`}
              className="flex h-5 w-4 shrink-0 items-center justify-center rounded-sm text-ink/40 hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50">
              <Info aria-hidden="true" size={12} />
            </button>
          </Tooltip>
        ) : null}
      </dt>
      <dd className={[
        "shrink-0 whitespace-nowrap font-mono tabular-nums",
        prominent ? "text-sm font-semibold text-ink" : "text-xs font-medium text-ink/75",
      ].join(" ")}>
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
