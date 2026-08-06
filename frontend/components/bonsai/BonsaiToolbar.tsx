"use client";

import type { FormEvent } from "react";
import type { BonsaiSearchSuggestion, BonsaiTree } from "@/lib/types";
import { LensControls } from "./LensControls";
import { SearchPolicyControls, type GrowthGuidePolicy } from "./SearchPolicyControls";
import { SeedThesisPicker } from "./SeedThesisPicker";
import type { LensState } from "./visibility";

type BonsaiToolbarProps = {
  seedThesis: string;
  tree: BonsaiTree | null;
  selectedNodeId: string | null;
  canGrow: boolean;
  canApply: boolean;
  isPlanting: boolean;
  isSprouting: boolean;
  isApplying: boolean;
  applyDisabledReason: string | null;
  growthGuidePolicy: GrowthGuidePolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isGuidanceLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
  lenses: LensState;
  onSeedThesisChange: (value: string) => void;
  onCreateTree: (event: FormEvent<HTMLFormElement>) => void;
  onGrow: () => void;
  onApplyWorldviews: () => void;
  onGrowthGuideChange: (policy: GrowthGuidePolicy) => void;
  onLensChange: (next: LensState) => void;
};

export function BonsaiToolbar({
  seedThesis,
  tree,
  selectedNodeId,
  canGrow,
  canApply,
  isPlanting,
  isSprouting,
  isApplying,
  applyDisabledReason,
  growthGuidePolicy,
  suggestion,
  isGuidanceLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
  lenses,
  onSeedThesisChange,
  onCreateTree,
  onGrow,
  onApplyWorldviews,
  onGrowthGuideChange,
  onLensChange,
}: BonsaiToolbarProps) {
  const isBusy = isPlanting || isSprouting || isApplying;

  return (
    <section className="flex flex-col gap-4 border-b border-black/10 bg-white/80 p-4 lg:flex-row lg:items-end lg:justify-between">
      <form className="flex flex-1 flex-col gap-3 md:flex-row md:items-end" onSubmit={onCreateTree}>
        <div className="flex flex-1 flex-col gap-2">
          <span className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="cultivate-seed-thesis"
              className="text-xs font-semibold uppercase tracking-[0.22em] text-clay"
            >
              Seed thesis
            </label>
            <SeedThesisPicker
              value={seedThesis}
              disabled={isBusy}
              onSelect={onSeedThesisChange}
            />
          </span>
          <input
            id="cultivate-seed-thesis"
            value={seedThesis}
            onChange={(event) => onSeedThesisChange(event.target.value)}
            className="min-h-11 rounded-md border border-black/15 bg-white px-3 py-2 text-sm text-ink outline-none transition focus:border-emerald-700"
            placeholder="A society reveals itself through how it educates citizens."
          />
        </div>
        <button
          type="submit"
          disabled={isBusy || !seedThesis.trim()}
          className="rounded-md bg-ink px-4 py-3 text-sm font-semibold text-white transition disabled:cursor-not-allowed disabled:bg-ink/35"
        >
          {isPlanting ? "Planting..." : tree ? "New Tree" : "Plant Seed"}
        </button>
      </form>

      <div className="flex flex-col gap-3">
        <SearchPolicyControls
          policy={growthGuidePolicy}
          suggestion={suggestion}
          isLoading={isGuidanceLoading}
          isWaitingForEvaluation={isWaitingForEvaluation}
          isAwaitingReveal={isAwaitingReveal}
          disabled={!tree || isBusy || isAwaitingReveal}
          onChange={onGrowthGuideChange}
        />
        <LensControls lenses={lenses} onChange={onLensChange} />
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onGrow}
            disabled={!canGrow || isBusy}
            className="rounded-md border border-emerald-700 bg-white px-4 py-2 text-sm font-semibold text-emerald-800 transition hover:bg-emerald-50 disabled:cursor-not-allowed disabled:border-black/15 disabled:text-ink/35"
          >
            {isSprouting ? "Sprouting..." : "Grow"}
          </button>
          <button
            type="button"
            onClick={onApplyWorldviews}
            disabled={!canApply || isBusy}
            title={applyDisabledReason ?? undefined}
            className="rounded-md bg-clay px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#a45f45] disabled:cursor-not-allowed disabled:bg-clay/35"
          >
            {isApplying ? "Applying..." : "Apply Worldviews"}
          </button>
          <span className="text-xs text-ink/55">
            {selectedNodeId ? "Node selected" : "Select a green node"}
          </span>
        </div>
      </div>
    </section>
  );
}
