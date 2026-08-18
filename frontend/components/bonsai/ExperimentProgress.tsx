import type { BonsaiExperiment, BonsaiTree } from "@/lib/types";

type ExperimentProgressProps = {
  experiment: BonsaiExperiment | null;
  tree: BonsaiTree | null;
};

const phaseLabels: Record<BonsaiExperiment["status"], string> = {
  pending: "Preparing",
  sprouting: "Sprouting",
  evaluating: "Evaluating",
  complete: "Complete",
  failed: "Failed",
};

export function ExperimentProgress({ experiment, tree }: ExperimentProgressProps) {
  if (!experiment) {
    return null;
  }

  const progress = Math.min(
    100,
    Math.round((experiment.generated_node_count / experiment.node_budget) * 100),
  );
  const activeNode = experiment.active_selection?.node_id
    ? tree?.nodes.find((node) => node.node_id === experiment.active_selection?.node_id)
    : null;
  const nextChoiceNode = experiment.next_choice?.node_id
    ? tree?.nodes.find((node) => node.node_id === experiment.next_choice?.node_id)
    : null;

  return (
    <section className="border-y border-black/10 py-3" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className={phaseDotClass(experiment.status)} aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{phaseLabels[experiment.status]}</h2>
          <span className="text-xs text-ink/45">
            {experiment.generated_node_count} / {experiment.node_budget} nodes
          </span>
          {experiment.stop_reason ? (
            <span className="text-xs text-ink/45">| {formatStopReason(experiment.stop_reason)}</span>
          ) : null}
        </div>
        <span className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
          {formatPolicy(experiment.policy)}
        </span>
      </div>

      <div className="mt-3 h-1.5 overflow-hidden rounded-sm bg-black/10">
        <div
          className="h-full bg-emerald-700 transition-[width] duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      {experiment.active_selection ? (
        <div className="mt-3 grid gap-1 text-sm md:grid-cols-[110px_minmax(0,1fr)]">
          <span className="font-semibold text-ink/45">Selected branch</span>
          <div className="min-w-0">
            <p className="truncate font-semibold text-ink">
              {activeNode?.thesis ?? experiment.active_selection.node_id}
            </p>
            <p className="mt-1 text-xs leading-5 text-ink/55">
              {experiment.active_selection.reason}
            </p>
            <p className="mt-1 text-xs text-ink/40">
              {formatCandidateCount(
                experiment.active_selection.ranked_candidates.length ||
                  experiment.active_selection.frontier_size,
              )}
            </p>
          </div>
        </div>
      ) : null}

      {experiment.error ? (
        <p className="mt-3 border-l-2 border-red-500 pl-3 text-sm text-red-800">
          {experiment.error}
        </p>
      ) : null}

      {experiment.trace.length > 0 ? (
        <ol className="mt-3 grid gap-2 border-t border-black/10 pt-3 sm:grid-cols-2 xl:grid-cols-3">
          {experiment.trace.map((step) => {
            const selected = tree?.nodes.find((node) => node.node_id === step.selection.node_id);
            return (
              <li key={step.step_index} className="min-w-0 border-l-2 border-emerald-700/35 pl-3">
                <p className="text-xs font-semibold uppercase text-ink/40">Step {step.step_index}</p>
                <p className="mt-1 truncate text-sm font-semibold text-ink">
                  {selected?.thesis ?? step.selection.node_id}
                </p>
                <p className="mt-1 text-xs text-ink/50">
                  {step.tree_metrics.master_survivor_count} Master survivors
                  {step.selection.priority_score === null
                    ? ""
                    : ` | priority ${step.selection.priority_score.toFixed(2)}`}
                  {` | ${formatCandidateCount(
                    step.selection.ranked_candidates.length || step.selection.frontier_size,
                  )}`}
                </p>
                <p className="mt-1 line-clamp-2 text-xs leading-5 text-ink/55">
                  {step.selection.reason}
                </p>
              </li>
            );
          })}
          {experiment.next_choice?.node_id ? (
            <li className="min-w-0 border-l-2 border-dashed border-[#b7862c] pl-3">
              <p className="text-xs font-semibold uppercase text-[#8b651f]">
                Next choice
              </p>
              <p className="mt-1 truncate text-sm font-semibold text-ink">
                {nextChoiceNode?.thesis ?? experiment.next_choice.node_id}
              </p>
              <p className="mt-1 text-xs text-ink/50">
                {experiment.next_choice.priority_score === null
                  ? "Priority not scored"
                  : `Priority ${experiment.next_choice.priority_score.toFixed(2)}`}
                {` | ${formatCandidateCount(
                  experiment.next_choice.ranked_candidates.length
                    || experiment.next_choice.frontier_size,
                )}`}
              </p>
              <p className="mt-1 text-xs leading-5 text-ink/55">
                Next policy choice; not expanded.
              </p>
            </li>
          ) : null}
        </ol>
      ) : null}
    </section>
  );
}

function phaseDotClass(status: BonsaiExperiment["status"]): string {
  const color = status === "failed"
    ? "bg-red-500"
    : status === "complete"
      ? "bg-emerald-700"
      : "bg-[#d6a84b] animate-pulse";
  return `h-2.5 w-2.5 rounded-full ${color}`;
}

function formatPolicy(policy: BonsaiExperiment["policy"]): string {
  return policy.replace("_first", "").replace("_", " ");
}

function formatStopReason(reason: NonNullable<BonsaiExperiment["stop_reason"]>): string {
  const labels: Record<NonNullable<BonsaiExperiment["stop_reason"]>, string> = {
    budget_exhausted: "Budget exhausted",
    frontier_exhausted: "Frontier exhausted",
    lineage_exhausted: "Lineage exhausted",
  };
  return labels[reason];
}

function formatCandidateCount(count: number): string {
  return `${count} eligible ${count === 1 ? "branch" : "branches"}`;
}
