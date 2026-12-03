"use client";

import type { FormEvent } from "react";
import { Settings2 } from "lucide-react";
import type { BonsaiExperiment, BonsaiSearchPolicy } from "@/lib/types";
import { NodeBudgetStepper } from "./NodeBudgetStepper";
import { isValidNodeBudget } from "./nodeBudget";
import { searchPolicyName, searchPolicyShortName } from "./searchPolicyLabels";
import { SeedThesisPicker } from "./SeedThesisPicker";

type ExperimentControlsProps = {
  seedThesis: string;
  policy: BonsaiSearchPolicy;
  nodeBudget: number;
  experiment: BonsaiExperiment | null;
  configOpen: boolean;
  isStarting: boolean;
  isRunning: boolean;
  onSeedThesisChange: (value: string) => void;
  onPolicyChange: (policy: BonsaiSearchPolicy) => void;
  onNodeBudgetChange: (budget: number) => void;
  onConfigure: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

const policies: Array<{ value: BonsaiSearchPolicy; title: string }> = [
  {
    value: "breadth_first",
    title: "Select the shallowest unexpanded Master survivor",
  },
  {
    value: "tension_first",
    title: "Prioritize the largest normalized worldview disagreement",
  },
  {
    value: "consensus_first",
    title: "Prioritize balanced support from both worldviews",
  },
  {
    value: "greedy_tension",
    title: "Follow the highest-tension Master child without returning to sibling branches",
  },
];

export function ExperimentControls({
  seedThesis,
  policy,
  nodeBudget,
  experiment,
  configOpen,
  isStarting,
  isRunning,
  onSeedThesisChange,
  onPolicyChange,
  onNodeBudgetChange,
  onConfigure,
  onSubmit,
}: ExperimentControlsProps) {
  const controlsDisabled = isStarting || isRunning;
  const submitDisabled = controlsDisabled
    || !seedThesis.trim()
    || !isValidNodeBudget(nodeBudget);
  const disabledReason = experimentDisabledReason({
    seedThesis,
    nodeBudget,
    isStarting,
    isRunning,
  });

  if (experiment && !configOpen) {
    return (
      <section className="flex flex-wrap items-center justify-between gap-3 border-b border-separator/70 bg-white px-4 py-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-muted">
            Experiment configuration
          </p>
          <p className="mt-1 truncate text-sm text-ink">
            <span className="font-semibold">{searchPolicyName(experiment.policy)}</span>
            <span className="text-ink/40"> · </span>
            {experiment.node_budget} nodes
            <span className="text-ink/40"> · </span>
            <span title={experiment.seed_thesis}>{experiment.seed_thesis}</span>
          </p>
        </div>
        <button
          type="button"
          disabled={isRunning}
          onClick={onConfigure}
          className="flex h-9 shrink-0 items-center gap-2 rounded-sm border border-black/15 px-3 text-sm font-semibold text-ink transition hover:border-ink/40 hover:bg-black/[0.02] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Settings2 aria-hidden="true" size={16} />
          Configure new run
        </button>
      </section>
    );
  }

  return (
    <section className="min-w-0 border-b border-separator/70 bg-white p-4">
      <form
        className="grid gap-x-3 gap-y-2 md:grid-cols-2 md:items-end xl:grid-cols-[minmax(300px,1fr)_auto_auto_200px]"
        onSubmit={onSubmit}
      >
        <div className="flex min-w-0 flex-col gap-2">
          <span className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="experiment-seed-thesis"
              className="text-xs font-semibold text-muted"
            >
              Seed thesis
            </label>
            <SeedThesisPicker
              value={seedThesis}
              disabled={controlsDisabled}
              onSelect={onSeedThesisChange}
            />
          </span>
          <input
            id="experiment-seed-thesis"
            aria-describedby="experiment-seed-hint"
            value={seedThesis}
            onChange={(event) => onSeedThesisChange(event.target.value)}
            disabled={controlsDisabled}
            className="min-h-11 rounded-md border border-black/15 bg-white px-3 py-2 text-sm text-ink outline-none transition focus:border-focus disabled:cursor-not-allowed disabled:bg-black/5"
            placeholder="Does competition help people learn?"
          />
          <p id="experiment-seed-hint" className="text-xs text-muted">Start with a claim or an open question. Explore everyday topics rather than look up facts.</p>
        </div>

        <fieldset className="flex min-w-0 flex-col gap-2" disabled={controlsDisabled}>
          <legend className="text-xs font-semibold text-muted">
            Search policy
          </legend>
          <div className="flex min-h-11 items-center gap-1 rounded-md border border-black/15 bg-white p-1">
            {policies.map((option) => (
              <button
                key={option.value}
                type="button"
                title={option.title}
                aria-pressed={policy === option.value}
                onClick={() => onPolicyChange(option.value)}
                className={[
                  "h-8 rounded-sm px-3 text-xs font-semibold transition",
                  policy === option.value
                    ? "bg-ink text-white"
                    : "text-ink/60 hover:bg-black/5 hover:text-ink",
                  "disabled:cursor-not-allowed disabled:opacity-40",
                ].join(" ")}
              >
                {option.value === "greedy_tension"
                  ? searchPolicyName(option.value)
                  : searchPolicyShortName(option.value)}
              </button>
            ))}
          </div>
        </fieldset>

        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-muted">
            Node budget
          </span>
          <NodeBudgetStepper
            value={nodeBudget}
            disabled={controlsDisabled}
            onChange={onNodeBudgetChange}
          />
        </div>

        <button
          type="submit"
          disabled={submitDisabled}
          className="min-h-11 w-full self-end rounded-md bg-ink px-5 py-2 text-sm font-semibold text-white transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:bg-ink/35"
        >
          {isStarting ? "Starting..." : isRunning ? "Running..." : "Run experiment"}
        </button>

        <p
          className="min-h-4 text-[11px] text-ink/45 md:col-span-2 md:text-right xl:col-span-4"
          aria-live="polite"
        >
          {disabledReason}
        </p>
      </form>
    </section>
  );
}

function experimentDisabledReason({
  seedThesis,
  nodeBudget,
  isStarting,
  isRunning,
}: {
  seedThesis: string;
  nodeBudget: number;
  isStarting: boolean;
  isRunning: boolean;
}): string | null {
  if (isStarting) {
    return "Creating the experiment";
  }
  if (isRunning) {
    return "Experiment in progress";
  }
  if (!seedThesis.trim()) {
    return "Choose or enter a seed thesis";
  }
  if (!isValidNodeBudget(nodeBudget)) {
    return "Budget must be a multiple of 3";
  }
  return null;
}
