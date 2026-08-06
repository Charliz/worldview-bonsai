import type { BonsaiExperiment } from "@/lib/types";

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
  if (experiments.length === 0) {
    return null;
  }

  return (
    <section className="border-t border-black/10 pt-3">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-clay">
          Completed experiments
        </h2>
        <span className="text-xs text-ink/45">{experiments.length} saved this session</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-black/10 text-xs uppercase text-ink/40">
              <th className="py-2 pr-4 font-semibold">Policy</th>
              <th className="px-3 py-2 font-semibold">Budget</th>
              <th className="px-3 py-2 font-semibold">Master</th>
              <th className="px-3 py-2 font-semibold">Depth</th>
              <th className="px-3 py-2 font-semibold">Max tension</th>
              <th className="px-3 py-2 font-semibold">LLM calls</th>
              <th className="py-2 pl-3 text-right font-semibold">Tree</th>
            </tr>
          </thead>
          <tbody>
            {experiments.map((experiment) => {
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
                  <td className="max-w-[260px] py-2 pr-4">
                    <p className="font-semibold capitalize text-ink">
                      {experiment.policy.replace("_first", "").replace("_", " ")}
                    </p>
                    <p className="truncate text-xs text-ink/45">{experiment.seed_thesis}</p>
                  </td>
                  <td className="px-3 py-2 text-ink/65">{experiment.node_budget}</td>
                  <td className="px-3 py-2 font-semibold text-ink">
                    {metrics?.master_survivor_count ?? "-"}
                  </td>
                  <td className="px-3 py-2 text-ink/65">
                    {metrics?.maximum_master_depth ?? "-"}
                  </td>
                  <td className="px-3 py-2 text-ink/65">
                    {metrics ? `${Math.round(metrics.maximum_worldview_tension * 100)}%` : "-"}
                  </td>
                  <td className="px-3 py-2 text-ink/65">{metrics?.total_llm_calls ?? "-"}</td>
                  <td className="py-2 pl-3 text-right">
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
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
