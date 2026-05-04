import type { ArenaRespondResponse } from "@/lib/types";
import { getActionHint } from "./debateUi";

type ActionBarProps = {
  latestRound: ArenaRespondResponse | null;
  pendingAction: "continue" | "counterfactual" | "reset" | null;
  canContinue: boolean;
  canAskCounterfactual: boolean;
  canReset: boolean;
  isAwaitingClarification: boolean;
  onContinue: () => void;
  onOpenCounterfactual: () => void;
  onReset: () => void;
};

export function ActionBar({
  latestRound,
  pendingAction,
  canContinue,
  canAskCounterfactual,
  canReset,
  isAwaitingClarification,
  onContinue,
  onOpenCounterfactual,
  onReset,
}: ActionBarProps) {
  return (
    <div className="sticky bottom-4 rounded-3xl border border-black/10 bg-white/85 p-4 shadow-xl shadow-black/10 backdrop-blur">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-sm font-semibold text-ink">Next step</p>
          <p className="text-sm text-ink/60">{getActionHint(latestRound)}</p>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            onClick={onContinue}
            disabled={!canContinue}
            title={!canContinue && latestRound ? getActionHint(latestRound) : undefined}
            className="rounded-2xl bg-clay px-5 py-3 text-sm font-semibold text-white transition hover:bg-clay/90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {pendingAction === "continue" ? "Continuing..." : "Continue debate"}
          </button>
          <button
            type="button"
            onClick={onOpenCounterfactual}
            disabled={!canAskCounterfactual}
            title={!canAskCounterfactual && latestRound ? getActionHint(latestRound) : undefined}
            className="rounded-2xl border border-black/10 bg-parchment px-5 py-3 text-sm font-semibold text-ink transition hover:bg-parchment/70 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isAwaitingClarification ? "Clarify what-if" : "Ask a what-if"}
          </button>
          <button
            type="button"
            onClick={onReset}
            disabled={!canReset}
            className="rounded-2xl border border-black/10 bg-white px-5 py-3 text-sm font-semibold text-ink/70 transition hover:bg-white/70 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {pendingAction === "reset" ? "Resetting..." : "Reset debate"}
          </button>
        </div>
      </div>
    </div>
  );
}
