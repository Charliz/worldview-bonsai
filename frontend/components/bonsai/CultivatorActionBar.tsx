"use client";

import type { BonsaiSearchSuggestion } from "@/lib/types";
import { LoaderCircle } from "lucide-react";
import type { EvaluationBatchProgress } from "./displayState";
import {
  cultivatorActionState,
  type CultivatorActionState,
  type CultivatorCommand,
} from "./cultivatorActionState";
import {
  SearchPolicyControls,
  type CultivatorSearchPolicy,
} from "./SearchPolicyControls";

type CultivatorActionBarProps = {
  canGrow: boolean;
  soleKeeper?: "Cambridge" | "Heidelberg";
  canApply: boolean;
  isSeedSelected: boolean;
  isSprouting: boolean;
  growthProgress?: string;
  isApplying: boolean;
  evaluationProgress: EvaluationBatchProgress | null;
  evaluationFailed: boolean;
  searchPolicy: CultivatorSearchPolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isPolicyLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
  onCommand: (command: Exclude<CultivatorCommand, null>) => void;
  onSearchPolicyChange: (policy: CultivatorSearchPolicy) => void;
  onUseSuggestion: () => void;
};

export function CultivatorActionBar({
  canGrow,
  soleKeeper,
  canApply,
  isSeedSelected,
  isSprouting,
  growthProgress,
  isApplying,
  evaluationProgress,
  evaluationFailed,
  searchPolicy,
  suggestion,
  isPolicyLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
  onCommand,
  onSearchPolicyChange,
  onUseSuggestion,
}: CultivatorActionBarProps) {
  const action = cultivatorActionState({
    soleKeeper,
    canGrow,
    canApply,
    isSeedSelected,
    isSprouting,
    isApplying,
    evaluationProgress,
    evaluationFailed,
  });
  const controlsDisabled = isSprouting
    || isApplying
    || isAwaitingReveal
    || evaluationFailed;
  const canUseSuggestion = Boolean(
    suggestion?.node_id && !isPolicyLoading && !controlsDisabled,
  );

  return (
    <div className="flex flex-col gap-3 border-t border-black/10 pt-3 lg:flex-row lg:items-end lg:justify-between">
      <div className="min-w-0 flex-1">
        <SearchPolicyControls
          policy={searchPolicy}
          suggestion={suggestion}
          isLoading={isPolicyLoading}
          isWaitingForEvaluation={isWaitingForEvaluation}
          isAwaitingReveal={isAwaitingReveal}
          disabled={controlsDisabled}
          onChange={onSearchPolicyChange}
          canUseSuggestion={canUseSuggestion}
          onUseSuggestion={onUseSuggestion}
        />
      </div>

      <div className="w-full sm:w-[220px] lg:shrink-0">
          <button
            type="button"
            disabled={action.disabled}
            onClick={() => action.command && onCommand(action.command)}
            className={primaryActionClass(action.tone)}
          >
            {isSprouting ? (
              <LoaderCircle size={16} aria-hidden="true" className="shrink-0 motion-safe:animate-spin" />
            ) : null}
            {action.label}
          </button>
          <p
            aria-live="polite"
            className={[
              "mt-1 min-h-4 text-right text-[11px]",
              action.tone === "error" ? "text-red-700" : "text-ink/45",
            ].join(" ")}
          >
            {isSprouting && growthProgress ? growthProgress : action.status}
          </p>
      </div>
    </div>
  );
}

function primaryActionClass(tone: CultivatorActionState["tone"]): string {
  return [
    "flex min-h-10 w-full items-center justify-center gap-2 rounded-md px-4 text-sm font-semibold transition",
    tone === "ready"
      ? "bg-ink text-white hover:bg-ink/90"
      : tone === "error"
        ? "bg-red-100 text-red-800"
        : "bg-black/10 text-ink/45",
    "disabled:cursor-not-allowed",
  ].join(" ");
}
