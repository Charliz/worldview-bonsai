import type { BonsaiAnalysis } from "@/lib/types";

type BonsaiMetricsPanelProps = {
  analysis: BonsaiAnalysis | null;
  isLoading: boolean;
};

export function BonsaiMetricsPanel({ analysis, isLoading }: BonsaiMetricsPanelProps) {
  const metrics = analysis?.tree_metrics;
  const values = [
    ["Generated", formatInteger(metrics?.generated_node_count)],
    ["Master", formatInteger(metrics?.master_survivor_count)],
    ["Cambridge only", formatInteger(metrics?.cambridge_only_survivor_count)],
    ["Heidelberg only", formatInteger(metrics?.heidelberg_only_survivor_count)],
    ["LLM calls", formatInteger(metrics?.total_llm_calls)],
    ["Calls saved", formatInteger(metrics?.evaluator_calls_skipped)],
    ["Cambridge prune", formatPercent(metrics?.cambridge_prune_rate)],
    ["Heidelberg prune", formatPercent(metrics?.heidelberg_prune_rate)],
    ["Disagreement", formatPercent(metrics?.agent_disagreement_rate)],
    ["Max tension", formatPercent(metrics?.maximum_worldview_tension)],
  ];

  return (
    <dl
      className={[
        "grid grid-cols-2 gap-x-4 gap-y-3 border-y border-black/10 py-3 sm:grid-cols-3 xl:grid-cols-5",
        isLoading ? "opacity-55" : "",
      ].join(" ")}
      aria-label="Bonsai metrics"
    >
      {values.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-xs font-semibold uppercase text-ink/40">{label}</dt>
          <dd className="mt-1 text-lg font-semibold text-ink">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function formatInteger(value: number | undefined): string {
  return value === undefined ? "-" : String(value);
}

function formatPercent(value: number | undefined): string {
  return value === undefined ? "-" : `${Math.round(value * 100)}%`;
}
