"use client";

import { Minus, Plus } from "lucide-react";
import {
  MIN_NODE_BUDGET,
  MAX_NODE_BUDGET,
  NODE_BUDGET_STEP,
  stepNodeBudget,
} from "./nodeBudget";

type NodeBudgetStepperProps = {
  value: number;
  disabled?: boolean;
  onChange: (value: number) => void;
};

export function NodeBudgetStepper({
  value,
  disabled = false,
  onChange,
}: NodeBudgetStepperProps) {
  return (
    <div className="flex min-h-11 items-center rounded-md border border-black/15 bg-white">
      <button
        type="button"
        aria-label="Decrease node budget by three"
        title="Decrease by 3"
        disabled={disabled || value <= MIN_NODE_BUDGET}
        onClick={() => onChange(stepNodeBudget(value, -1))}
        className="flex h-10 w-10 items-center justify-center text-ink/60 transition hover:bg-black/5 hover:text-ink disabled:cursor-not-allowed disabled:opacity-30"
      >
        <Minus aria-hidden="true" size={16} />
      </button>
      <input
        aria-label="Node budget"
        type="number"
        min={MIN_NODE_BUDGET}
        max={MAX_NODE_BUDGET}
        step={NODE_BUDGET_STEP}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-10 w-14 border-x border-black/10 bg-transparent text-center text-sm font-semibold text-ink outline-none disabled:cursor-not-allowed"
      />
      <button
        type="button"
        aria-label="Increase node budget by three"
        title="Increase by 3"
        disabled={disabled || value >= MAX_NODE_BUDGET}
        onClick={() => onChange(stepNodeBudget(value, 1))}
        className="flex h-10 w-10 items-center justify-center text-ink/60 transition hover:bg-black/5 hover:text-ink disabled:cursor-not-allowed disabled:opacity-30"
      >
        <Plus aria-hidden="true" size={16} />
      </button>
    </div>
  );
}
