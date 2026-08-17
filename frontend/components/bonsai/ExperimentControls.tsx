"use client";

import type { FormEvent } from "react";
import type { BonsaiSearchPolicy } from "@/lib/types";
import { LensControls } from "./LensControls";
import { SeedThesisPicker } from "./SeedThesisPicker";
import type { LensState } from "./visibility";

type ExperimentControlsProps = {
  seedThesis: string;
  policy: BonsaiSearchPolicy;
  nodeBudget: number;
  lenses: LensState;
  isStarting: boolean;
  isRunning: boolean;
  onSeedThesisChange: (value: string) => void;
  onPolicyChange: (policy: BonsaiSearchPolicy) => void;
  onNodeBudgetChange: (budget: number) => void;
  onLensChange: (lenses: LensState) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

const policies: Array<{ value: BonsaiSearchPolicy; label: string; title: string }> = [
  {
    value: "breadth_first",
    label: "Breadth",
    title: "Select the shallowest unexpanded Master survivor",
  },
  {
    value: "tension_first",
    label: "Tension",
    title: "Prioritize the largest normalized worldview disagreement",
  },
  {
    value: "consensus_first",
    label: "Consensus",
    title: "Prioritize balanced support from both worldviews",
  },
  {
    value: "greedy_tension",
    label: "Greedy",
    title: "Follow the highest-tension Master child without returning to sibling branches",
  },
];

export function ExperimentControls({
  seedThesis,
  policy,
  nodeBudget,
  lenses,
  isStarting,
  isRunning,
  onSeedThesisChange,
  onPolicyChange,
  onNodeBudgetChange,
  onLensChange,
  onSubmit,
}: ExperimentControlsProps) {
  const controlsDisabled = isStarting || isRunning;

  return (
    <section className="flex flex-col gap-4 border-b border-black/10 bg-white/80 p-4">
      <form className="grid gap-3 lg:grid-cols-[minmax(280px,1fr)_auto_110px_auto] lg:items-end" onSubmit={onSubmit}>
        <div className="flex min-w-0 flex-col gap-2">
          <span className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="experiment-seed-thesis"
              className="text-xs font-semibold uppercase tracking-[0.22em] text-clay"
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
            value={seedThesis}
            onChange={(event) => onSeedThesisChange(event.target.value)}
            disabled={controlsDisabled}
            className="min-h-11 rounded-md border border-black/15 bg-white px-3 py-2 text-sm text-ink outline-none transition focus:border-emerald-700 disabled:cursor-not-allowed disabled:bg-black/5"
            placeholder="A society reveals itself through how it educates citizens."
          />
        </div>

        <fieldset className="flex min-w-0 flex-col gap-2" disabled={controlsDisabled}>
          <legend className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">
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
                {option.label}
              </button>
            ))}
          </div>
        </fieldset>

        <label className="flex flex-col gap-2">
          <span className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">
            Node budget
          </span>
          <input
            type="number"
            min={3}
            step={3}
            value={nodeBudget}
            disabled={controlsDisabled}
            onChange={(event) => onNodeBudgetChange(Number(event.target.value))}
            className="min-h-11 rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-semibold text-ink outline-none transition focus:border-emerald-700 disabled:cursor-not-allowed disabled:bg-black/5"
          />
        </label>

        <button
          type="submit"
          disabled={controlsDisabled || !seedThesis.trim() || nodeBudget < 3 || nodeBudget % 3 !== 0}
          className="min-h-11 rounded-md bg-ink px-4 py-2 text-sm font-semibold text-white transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:bg-ink/35"
        >
          {isStarting ? "Starting..." : isRunning ? "Running..." : "Run Experiment"}
        </button>
      </form>

      <div className="flex justify-end">
        <LensControls lenses={lenses} onChange={onLensChange} />
      </div>
    </section>
  );
}
