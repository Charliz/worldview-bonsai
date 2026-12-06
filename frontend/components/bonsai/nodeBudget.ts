export const MIN_NODE_BUDGET = 3;
export const MAX_NODE_BUDGET = 60;
export const NODE_BUDGET_STEP = 3;

export function isValidNodeBudget(value: number): boolean {
  return Number.isInteger(value)
    && value >= MIN_NODE_BUDGET
    && value <= MAX_NODE_BUDGET
    && value % NODE_BUDGET_STEP === 0;
}

export function stepNodeBudget(value: number, direction: -1 | 1): number {
  return Math.min(MAX_NODE_BUDGET, Math.max(MIN_NODE_BUDGET, value + direction * NODE_BUDGET_STEP));
}
