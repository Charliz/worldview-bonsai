import type { BonsaiNodeMetrics } from "@/lib/types";

type NodeMetricsViewProps = {
  metrics: BonsaiNodeMetrics | null;
  isRoot: boolean;
};

export function NodeMetricsView({ metrics, isRoot }: NodeMetricsViewProps) {
  const values = [
    ["Cambridge", formatAlignment(metrics?.cambridge_alignment)],
    ["Heidelberg", formatAlignment(metrics?.heidelberg_alignment)],
    ["Alignment gap", formatDecimal(metrics?.alignment_gap)],
    ["Global tension", formatPercent(metrics?.worldview_tension)],
    ["Novelty", formatPercent(metrics?.novelty)],
    ["Corpus resonance", formatPercent(metrics?.corpus_resonance)],
    ["Master survivor", formatMasterSurvivor(isRoot, metrics?.master_survivor)],
  ];

  return (
    <section className="border-y border-black/10 py-3">
      <h3 className="text-xs font-semibold uppercase text-clay">Node metrics</h3>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
        {values.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-xs text-ink/45">{label}</dt>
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
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}`;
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
