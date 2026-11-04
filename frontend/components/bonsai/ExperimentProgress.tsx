import type { BonsaiExperiment, BonsaiTree } from "@/lib/types";
import { ExperimentSelectionTrail } from "./ExperimentSelectionTrail";
import { topScoreTieCount } from "./policyTies";
import { searchPolicyName } from "./searchPolicyLabels";

type ExperimentProgressProps = {
  experiment: BonsaiExperiment | null;
  tree: BonsaiTree | null;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
};

const phaseLabels: Record<BonsaiExperiment["status"], string> = {
  pending: "Preparing",
  sprouting: "Sprouting",
  evaluating: "Evaluating",
  complete: "Complete",
  failed: "Failed",
};

export function ExperimentProgress({
  experiment,
  tree,
  selectedNodeId,
  onSelectNode,
}: ExperimentProgressProps) {
  if (!experiment) {
    return null;
  }

  const progress = Math.min(
    100,
    Math.round((experiment.generated_node_count / experiment.node_budget) * 100),
  );
  const isRunning = experiment.status === "pending"
    || experiment.status === "sprouting"
    || experiment.status === "evaluating";
  const activeNode = experiment.active_selection?.node_id
    ? tree?.nodes.find((node) => node.node_id === experiment.active_selection?.node_id)
    : null;
  const activeTieCount = experiment.active_selection
    ? topScoreTieCount(experiment.active_selection)
    : 0;

  return (
    <section className="border-y border-black/10 py-3" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className={phaseDotClass(experiment.status)} aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{phaseLabels[experiment.status]}</h2>
          <span className="text-xs text-ink/60">
            {experiment.generated_node_count} / {experiment.node_budget} nodes
          </span>
          {experiment.stop_reason ? (
            <span className="text-xs text-ink/60">| {formatStopReason(experiment.stop_reason)}</span>
          ) : null}
        </div>
        <span className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">
          {searchPolicyName(experiment.policy)}
        </span>
      </div>

      <div
        className="bonsai-experiment-progress-track mt-3 h-1.5 overflow-hidden rounded-sm bg-black/10"
        data-waiting={isRunning && progress === 0}
        role="progressbar"
        aria-label="Experiment progress"
        aria-valuemin={0}
        aria-valuemax={experiment.node_budget}
        aria-valuenow={Math.min(experiment.generated_node_count, experiment.node_budget)}
        aria-valuetext={`${phaseLabels[experiment.status]}: ${experiment.generated_node_count} of ${experiment.node_budget} nodes`}
      >
        <div
          className="bonsai-experiment-progress-fill h-full bg-tree transition-[width] duration-500 motion-reduce:transition-none"
          data-running={isRunning}
          style={{ width: `${progress}%` }}
        />
      </div>

      {experiment.active_selection ? (
        <div className="mt-3 grid gap-1 text-sm md:grid-cols-[110px_minmax(0,1fr)]">
          <span className="font-semibold text-ink/60">Selected branch</span>
          <div className="min-w-0">
            <p className="truncate font-semibold text-ink">
              {activeNode?.thesis ?? experiment.active_selection.node_id}
            </p>
            <p className="mt-1 text-xs leading-5 text-ink/55">
              {experiment.active_selection.reason}
            </p>
            <p className="mt-1 text-xs text-ink/60">
              {formatCandidateCount(
                experiment.active_selection.ranked_candidates.length ||
                  experiment.active_selection.frontier_size,
              )}
            </p>
            {activeTieCount > 1 && experiment.active_selection.priority_score !== null ? (
              <p className="mt-1 text-xs text-ink/60">
                {activeTieCount} branches tied at {experiment.active_selection.priority_score.toFixed(2)}; tree order selected this branch.
              </p>
            ) : null}
          </div>
        </div>
      ) : null}

      {experiment.error ? (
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
      : "bg-focus motion-safe:animate-pulse";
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

function formatCandidateCount(count: number): string {
  return `${count} eligible ${count === 1 ? "branch" : "branches"}`;
}
