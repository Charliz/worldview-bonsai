"use client";

import { LocateFixed } from "lucide-react";
import type { BonsaiSearchPolicy, BonsaiSearchSuggestion } from "@/lib/types";
import { searchPolicyShortName } from "./searchPolicyLabels";
import { suggestionStatus } from "./searchPolicyStatus";

export type CultivatorSearchPolicy = "manual" | BonsaiSearchPolicy;

type SearchPolicyControlsProps = {
  policy: CultivatorSearchPolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
  disabled: boolean;
  canUseSuggestion: boolean;
  onChange: (policy: CultivatorSearchPolicy) => void;
  onUseSuggestion: () => void;
};

const policyOptions: Array<{
  value: CultivatorSearchPolicy;
  title: string;
}> = [
  { value: "manual", title: "No search policy. The Cultivator chooses the next branch" },
  { value: "breadth_first", title: "Prefer the shallowest Master survivor" },
  { value: "tension_first", title: "Prefer surviving branches with the largest alignment gap" },
  { value: "consensus_first", title: "Prefer the strongest shared alignment" },
];

export function SearchPolicyControls({
  policy,
  suggestion,
  isLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
  disabled,
  canUseSuggestion,
  onChange,
  onUseSuggestion,
}: SearchPolicyControlsProps) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-1" aria-label="Search policy">
        <span className="mr-1 text-xs font-semibold uppercase text-ink/45">Search policy</span>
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
            {option.value === "manual" ? "Manual" : searchPolicyShortName(option.value)}
          </button>
        ))}
      </div>
      <div className="flex min-h-8 flex-wrap items-center gap-x-3 gap-y-1">
        <p className="flex min-w-0 items-center gap-2 text-xs text-ink/55" aria-live="polite">
          <span
            className={[
              "h-2 w-2 shrink-0 rounded-full",
              policy === "manual"
                ? "bg-ink/25"
                : isLoading
                  ? "animate-pulse bg-focus"
                  : suggestion?.node_id
                    ? "bg-tree"
                    : "bg-ink/25",
            ].join(" ")}
            aria-hidden="true"
          />
          {policy === "manual"
            ? "Manual selection · choose the next branch directly in the tree"
            : suggestionStatus({
                policy,
                suggestion,
                isLoading,
                isWaitingForEvaluation,
                isAwaitingReveal,
              })}
        </p>
        {policy !== "manual" && suggestion?.node_id ? (
          <button
            type="button"
            disabled={!canUseSuggestion}
            onClick={onUseSuggestion}
            className="flex h-7 items-center gap-1.5 rounded-sm px-2 text-xs font-semibold text-ink/70 transition hover:bg-black/5 hover:text-ink disabled:cursor-not-allowed disabled:opacity-35"
          >
            <LocateFixed aria-hidden="true" size={14} />
            Use suggestion
          </button>
        ) : null}
      </div>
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
