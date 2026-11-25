import type { EvaluationBatchProgress } from "./displayState";

export type CultivatorCommand = "grow" | "apply" | null;

export type CultivatorActionState = {
  command: CultivatorCommand;
  label: string;
  disabled: boolean;
  status: string | null;
  tone: "neutral" | "working" | "ready" | "error";
};

export function cultivatorActionState({
  canGrow,
  soleKeeper,
  canApply,
  isSeedSelected,
  isSprouting,
  isApplying,
  evaluationProgress,
  evaluationFailed,
}: {
  canGrow: boolean;
  soleKeeper?: "Cambridge" | "Heidelberg";
  canApply: boolean;
  isSeedSelected: boolean;
  isSprouting: boolean;
  isApplying: boolean;
  evaluationProgress: EvaluationBatchProgress | null;
  evaluationFailed: boolean;
}): CultivatorActionState {
  if (evaluationFailed) {
    return {
      command: null,
      label: "Evaluation failed",
      disabled: true,
      status: "Review the error before continuing",
      tone: "error",
    };
  }
  if (isSprouting) {
    return {
      command: null,
      label: "Preparing branches...",
      disabled: true,
      status: "Generating and evaluating candidates",
      tone: "working",
    };
  }
  if (isApplying) {
    return {
      command: null,
      label: "Applying...",
      disabled: true,
      status: "Revealing agent decisions",
      tone: "working",
    };
  }
  if (evaluationProgress) {
    const { completed, total } = evaluationProgress;
    if (completed < total) {
      return {
        command: null,
        label: `Evaluating ${completed}/${total}`,
        disabled: true,
        status: "Agent evaluations are running in the background",
        tone: "working",
      };
    }
    return {
      command: "apply",
      label: "Apply worldviews",
      disabled: !canApply,
      status: `${completed}/${total} agent evaluation pairs complete`,
      tone: "ready",
    };
  }
  if (canGrow) {
    return {
      command: "grow",
      label: "Grow branch",
      disabled: false,
      status: isSeedSelected
        ? "Seed is ready to grow"
        : "Selected Kept leaf is ready to grow",
      tone: "ready",
    };
  }
  return {
    command: null,
    label: soleKeeper ? "Grow branch" : "Select a Kept leaf node",
    disabled: true,
    status: soleKeeper
      ? `Only ${soleKeeper} kept this leaf. Switch to the ${soleKeeper} lens to grow it.`
      : "Choose an unexpanded branch in the tree",
    tone: "neutral",
  };
}
