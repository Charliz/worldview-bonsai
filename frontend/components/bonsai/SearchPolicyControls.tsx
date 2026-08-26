"use client";

import type { BonsaiSearchPolicy, BonsaiSearchSuggestion } from "@/lib/types";
import { suggestionStatus } from "./searchPolicyStatus";

export type GrowthGuidePolicy = "manual" | BonsaiSearchPolicy;

type SearchPolicyControlsProps = {
  policy: GrowthGuidePolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
  disabled: boolean;
  onChange: (policy: GrowthGuidePolicy) => void;
};

const policyOptions: Array<{
  value: GrowthGuidePolicy;
  label: string;
  title: string;
}> = [
  { value: "manual", label: "Manual", title: "The Cultivator chooses the next branch" },
  { value: "breadth_first", label: "Breadth", title: "Prefer the shallowest Master survivor" },
  { value: "tension_first", label: "Tension", title: "Prefer surviving branches with the largest alignment gap" },
  { value: "consensus_first", label: "Consensus", title: "Prefer the strongest shared alignment" },
];

export function SearchPolicyControls({
  policy,
  suggestion,
  isLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
  disabled,
  onChange,
}: SearchPolicyControlsProps) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-1" aria-label="Growth guide">
        <span className="mr-1 text-xs font-semibold uppercase text-ink/45">Growth guide</span>
        {policyOptions.map((option) => (
          <button
            key={option.value}
            type="button"
            title={option.title}
            aria-pressed={policy === option.value}
            disabled={disabled}
            onClick={() => {
              if (policy !== option.value) {
                onChange(option.value);
              }
            }}
            className={policyButtonClass(policy === option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
      {policy !== "manual" ? (
        <p className="flex min-h-5 items-center gap-2 text-xs text-ink/55" aria-live="polite">
          <span className="h-2 w-2 shrink-0 rounded-full bg-[#d6a84b]" aria-hidden="true" />
          {suggestionStatus({ suggestion, isLoading, isWaitingForEvaluation, isAwaitingReveal })}
        </p>
      ) : null}
    </div>
  );
}

function policyButtonClass(active: boolean): string {
  return [
    "rounded-sm border px-2.5 py-1.5 text-xs font-semibold transition",
    active
      ? "border-ink bg-ink text-white"
      : "border-black/15 bg-white text-ink/70 hover:border-ink/40",
    "disabled:cursor-not-allowed disabled:opacity-40",
  ].join(" ");
}
