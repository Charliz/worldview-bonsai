import type { BonsaiExperiment, BonsaiTree } from "@/lib/types";
import { ExperimentSelectionTrail } from "./ExperimentSelectionTrail";

type ExperimentProgressProps = {
  experiment: BonsaiExperiment | null;
  startingBudget?: number;
  playbackLabel?: string;
  tree: BonsaiTree | null;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
};

const phaseLabels: Record<BonsaiExperiment["status"], string> = {
  pending: "Preparing",
  sprouting: "Generating",
  evaluating: "Evaluating",
  complete: "Complete",
  failed: "Failed",
};

export function ExperimentProgress({
  experiment,
  startingBudget,
  playbackLabel,
  tree,
  selectedNodeId,
  onSelectNode,
}: ExperimentProgressProps) {
  const budget = experiment?.node_budget ?? startingBudget;
  if (budget === undefined) {
    return null;
  }

  const count = experiment?.generated_node_count ?? 0;
  const status = experiment?.status ?? "pending";
  const progress = Math.min(100, Math.round((count / budget) * 100));
  const isRunning = status !== "complete" && status !== "failed";
  const phase = playbackLabel ?? phaseLabels[status];

  return (
    <section className="border-y border-black/10 py-3">
      <div className="flex min-h-5 flex-wrap items-center gap-2">
        <span className={phaseDotClass(status)} aria-hidden="true" />
        <h2 aria-live="polite" aria-atomic="true" className="min-w-[5rem] text-sm font-semibold text-ink">
          {phase}
        </h2>
        <span className="text-xs tabular-nums text-ink/60">
          {count} / {budget} nodes
        </span>
        {experiment?.stop_reason ? (
          <span className="text-xs text-ink/60">{formatStopReason(experiment.stop_reason)}</span>
        ) : null}
      </div>

      <div
        className="bonsai-experiment-progress-track mt-2 h-1 overflow-hidden rounded-sm bg-black/10"
        data-waiting={isRunning && progress === 0}
        role="progressbar"
        aria-label="Experiment progress"
        aria-valuemin={0}
        aria-valuemax={budget}
        aria-valuenow={Math.min(count, budget)}
        aria-valuetext={`${phase}: ${count} of ${budget} nodes`}
      >
        <div
          className="bonsai-experiment-progress-fill h-full bg-tree transition-[width] duration-500 motion-reduce:transition-none"
          data-running={isRunning}
          style={{ width: `${progress}%` }}
        />
      </div>

      {experiment?.error ? (
        <p className="mt-3 border-l-2 border-red-500 pl-3 text-sm text-red-800">
          {experiment.error}
        </p>
      ) : null}

      <ExperimentSelectionTrail
        experiment={experiment}
        tree={tree}
        selectedNodeId={selectedNodeId}
        onSelectNode={onSelectNode}
      />
    </section>
  );
}

function phaseDotClass(status: BonsaiExperiment["status"]): string {
  const color = status === "failed"
    ? "bg-red-500"
    : status === "complete"
      ? "bg-tree"
      : "bg-focus";
  return `h-2.5 w-2.5 rounded-full ${color}`;
}

function formatStopReason(reason: NonNullable<BonsaiExperiment["stop_reason"]>): string {
  const labels: Record<NonNullable<BonsaiExperiment["stop_reason"]>, string> = {
    budget_exhausted: "Budget exhausted",
    frontier_exhausted: "Frontier exhausted",
    lineage_exhausted: "Lineage exhausted",
  };
  return labels[reason];
}
