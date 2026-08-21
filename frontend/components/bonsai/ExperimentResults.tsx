import type { BonsaiExperiment, BonsaiSearchPolicy } from "@/lib/types";

type ExperimentResultsProps = {
  experiments: BonsaiExperiment[];
  selectedExperimentId: string | null;
  loadingExperimentId: string | null;
  onSelect: (experiment: BonsaiExperiment) => void;
};

export function ExperimentResults({
  experiments,
  selectedExperimentId,
  loadingExperimentId,
  onSelect,
}: ExperimentResultsProps) {
  return (
    <section aria-labelledby="completed-experiments-heading">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-3">
        <h2
          id="completed-experiments-heading"
          className="text-xs font-semibold uppercase tracking-[0.2em] text-clay"
        >
          Completed experiments
        </h2>
        <span className="text-xs text-ink/45">
          {experiments.length} completed this session
        </span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[980px] table-fixed border-collapse text-left text-sm">
          <colgroup>
            <col className="w-[150px]" />
            <col />
            <col className="w-[82px]" />
            <col className="w-[82px]" />
            <col className="w-[72px]" />
            <col className="w-[112px]" />
            <col className="w-[94px]" />
            <col className="w-[90px]" />
          </colgroup>
          <thead>
            <tr className="border-b border-black/10 text-xs uppercase text-ink/40">
              <th className="py-2 pr-3 font-semibold">Policy</th>
              <th className="px-3 py-2 font-semibold">Seed thesis</th>
              <th className="px-3 py-2 font-semibold">Budget</th>
              <th className="px-3 py-2 font-semibold">Master</th>
              <th className="px-3 py-2 font-semibold">Depth</th>
              <th className="px-3 py-2 font-semibold">Max tension</th>
              <th className="px-3 py-2 font-semibold">LLM calls</th>
              <th className="py-2 pl-3 text-right font-semibold">Tree</th>
            </tr>
          </thead>
          <tbody>
            {experiments.length === 0 ? (
              <tr>
                <td colSpan={8} className="border-b border-black/5 py-12 text-center text-sm text-ink/45">
                  No completed experiments in this session.
                </td>
              </tr>
            ) : (
              experiments.map((experiment) => {
                const metrics = experiment.final_analysis?.tree_metrics;
                const isSelected = selectedExperimentId === experiment.experiment_id;
                return (
                  <tr
                    key={experiment.experiment_id}
                    className={[
                      "border-b border-black/5",
                      isSelected ? "bg-emerald-50" : "",
                    ].join(" ")}
                  >
                  <td className="py-3 pr-3 align-top font-semibold text-ink">
                    {policyLabels[experiment.policy]}
                  </td>
                  <td className="whitespace-normal break-words px-3 py-3 align-top text-xs leading-5 text-ink/60">
                    {experiment.seed_thesis}
                  </td>
                  <td className="px-3 py-3 align-top text-ink/65">{experiment.node_budget}</td>
                  <td className="px-3 py-3 align-top font-semibold text-ink">
                    {metrics?.master_survivor_count ?? "-"}
                  </td>
                  <td className="px-3 py-3 align-top text-ink/65">
                    {metrics?.maximum_master_depth ?? "-"}
                  </td>
                  <td className="px-3 py-3 align-top text-ink/65">
                    {metrics ? `${Math.round(metrics.maximum_worldview_tension * 100)}%` : "-"}
                  </td>
                  <td className="px-3 py-3 align-top text-ink/65">{metrics?.total_llm_calls ?? "-"}</td>
                  <td className="py-3 pl-3 text-right align-top">
                    <button
                      type="button"
                      disabled={isSelected || loadingExperimentId !== null}
                      onClick={() => onSelect(experiment)}
                      className="rounded-sm border border-black/15 px-3 py-1.5 text-xs font-semibold text-ink transition hover:border-ink/40 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      {loadingExperimentId === experiment.experiment_id
                        ? "Loading..."
                        : isSelected
                          ? "Viewing"
                          : "View"}
                    </button>
                  </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const policyLabels: Record<BonsaiSearchPolicy, string> = {
  breadth_first: "Breadth First",
  tension_first: "Tension First",
  consensus_first: "Consensus First",
  greedy_tension: "Greedy Tension",
};
