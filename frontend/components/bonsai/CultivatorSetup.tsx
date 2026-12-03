"use client";

import type { FormEvent } from "react";
import { Plus } from "lucide-react";
import { SeedThesisPicker } from "./SeedThesisPicker";

type CultivatorSetupProps = {
  seedThesis: string;
  hasTree: boolean;
  isPlanting: boolean;
  newTreeDisabled: boolean;
  onSeedThesisChange: (value: string) => void;
  onCreateTree: (event: FormEvent<HTMLFormElement>) => void;
  onRequestNewTree: () => void;
};

export function CultivatorSetup({
  seedThesis,
  hasTree,
  isPlanting,
  newTreeDisabled,
  onSeedThesisChange,
  onCreateTree,
  onRequestNewTree,
}: CultivatorSetupProps) {
  if (hasTree) {
    return (
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <div className="min-w-0 flex-1">
          <span className="text-xs font-semibold text-muted">
            Seed
          </span>
          <p className="truncate text-sm font-medium text-ink" title={seedThesis}>
            {seedThesis}
          </p>
        </div>
        <button
          type="button"
          disabled={newTreeDisabled}
          onClick={onRequestNewTree}
          className="flex h-9 shrink-0 items-center gap-2 rounded-sm border border-black/15 px-3 text-sm font-semibold text-ink transition hover:border-ink/40 hover:bg-black/[0.02] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Plus aria-hidden="true" size={16} />
          New tree
        </button>
      </div>
    );
  }

  return (
    <form className="flex w-full min-w-0 flex-col gap-3" onSubmit={onCreateTree}>
      <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <label
          htmlFor="cultivate-seed-thesis"
          className="text-xs font-semibold text-muted"
        >
          Seed thesis
        </label>
        <SeedThesisPicker
          value={seedThesis}
          disabled={isPlanting}
          onSelect={onSeedThesisChange}
        />
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          id="cultivate-seed-thesis"
          aria-describedby="cultivate-seed-hint"
          value={seedThesis}
          onChange={(event) => onSeedThesisChange(event.target.value)}
          className="min-h-11 min-w-0 flex-1 rounded-md border border-black/15 bg-white px-3 py-2 text-sm text-ink outline-none transition focus:border-focus"
          placeholder="Does competition help people learn?"
        />
        <button
          type="submit"
          disabled={isPlanting || !seedThesis.trim()}
          className="min-h-11 rounded-md bg-ink px-5 py-2 text-sm font-semibold text-white transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:bg-ink/35"
        >
          {isPlanting ? "Planting..." : "Plant seed"}
        </button>
      </div>
      <p id="cultivate-seed-hint" className="text-xs text-muted">Start with a claim or an open question. Explore everyday topics rather than look up facts.</p>
    </form>
  );
}
