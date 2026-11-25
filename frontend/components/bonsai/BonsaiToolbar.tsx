"use client";

import { useState, type FormEvent } from "react";
import type { BonsaiSearchSuggestion, BonsaiTree } from "@/lib/types";
import { CultivatorActionBar } from "./CultivatorActionBar";
import { CultivatorSetup } from "./CultivatorSetup";
import type { EvaluationBatchProgress } from "./displayState";
import { NewTreeDialog } from "./NewTreeDialog";
import type { CultivatorSearchPolicy } from "./SearchPolicyControls";

type BonsaiToolbarProps = {
  seedThesis: string;
  tree: BonsaiTree | null;
  canGrow: boolean;
  soleKeeper?: "Cambridge" | "Heidelberg";
  canApply: boolean;
  isSeedSelected: boolean;
  isPlanting: boolean;
  isSprouting: boolean;
  growthProgress?: string;
  isApplying: boolean;
  evaluationProgress: EvaluationBatchProgress | null;
  searchPolicy: CultivatorSearchPolicy;
  suggestion: BonsaiSearchSuggestion | null;
  isPolicyLoading: boolean;
  isWaitingForEvaluation: boolean;
  isAwaitingReveal: boolean;
  onSeedThesisChange: (value: string) => void;
  onCreateTree: (event: FormEvent<HTMLFormElement>) => void;
  onGrow: () => void;
  onApplyWorldviews: () => void;
  onSearchPolicyChange: (policy: CultivatorSearchPolicy) => void;
  onUseSuggestion: () => void;
  onResetTree: () => void;
};

export function BonsaiToolbar({
  seedThesis,
  tree,
  canGrow,
  soleKeeper,
  canApply,
  isSeedSelected,
  isPlanting,
  isSprouting,
  growthProgress,
  isApplying,
  evaluationProgress,
  searchPolicy,
  suggestion,
  isPolicyLoading,
  isWaitingForEvaluation,
  isAwaitingReveal,
  onSeedThesisChange,
  onCreateTree,
  onGrow,
  onApplyWorldviews,
  onSearchPolicyChange,
  onUseSuggestion,
  onResetTree,
}: BonsaiToolbarProps) {
  const [newTreeDialogOpen, setNewTreeDialogOpen] = useState(false);

  return (
    <section className="min-w-0 border-b border-separator/70 bg-white p-4">
      <CultivatorSetup
        seedThesis={seedThesis}
        hasTree={Boolean(tree)}
        isPlanting={isPlanting}
        newTreeDisabled={isSprouting || isApplying || isWaitingForEvaluation}
        onSeedThesisChange={onSeedThesisChange}
        onCreateTree={onCreateTree}
        onRequestNewTree={() => setNewTreeDialogOpen(true)}
      />

      {tree ? (
        <CultivatorActionBar
          canGrow={canGrow}
          soleKeeper={soleKeeper}
          canApply={canApply}
          isSeedSelected={isSeedSelected}
          isSprouting={isSprouting}
          growthProgress={growthProgress}
          isApplying={isApplying}
          evaluationProgress={evaluationProgress}
          evaluationFailed={tree.evaluation_status === "failed"}
          searchPolicy={searchPolicy}
          suggestion={suggestion}
          isPolicyLoading={isPolicyLoading}
          isWaitingForEvaluation={isWaitingForEvaluation}
          isAwaitingReveal={isAwaitingReveal}
          onCommand={(command) => {
            if (command === "grow") {
              onGrow();
            } else {
              onApplyWorldviews();
            }
          }}
          onSearchPolicyChange={onSearchPolicyChange}
          onUseSuggestion={onUseSuggestion}
        />
      ) : null}

      <NewTreeDialog
        open={newTreeDialogOpen}
        onCancel={() => setNewTreeDialogOpen(false)}
        onConfirm={() => {
          setNewTreeDialogOpen(false);
          onResetTree();
        }}
      />
    </section>
  );
}
