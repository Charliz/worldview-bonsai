import type { ArenaRespondResponse, ThreadStatus } from "@/lib/types";

export function getLatestRound(rounds: ArenaRespondResponse[]): ArenaRespondResponse | null {
  return rounds.length > 0 ? rounds[rounds.length - 1] : null;
}

export function formatThreadStatus(status: ThreadStatus): string {
  const labels: Record<ThreadStatus, string> = {
    ready: "Ready",
    awaiting_user: "Your turn",
    awaiting_clarification: "Needs clarification",
    completed: "Completed",
    reset: "Reset",
  };
  return labels[status];
}

export function formatActionLabel(action: ArenaRespondResponse["action"]): string {
  const labels: Record<ArenaRespondResponse["action"], string> = {
    start: "Opening round",
    continue: "Continuation",
    counterfactual: "What-if pivot",
    reset: "Reset",
  };
  return labels[action];
}

export function getActionHint(round: ArenaRespondResponse | null): string {
  if (!round) {
    return "Start with a topic to open the debate.";
  }
  if (round.status === "completed" || round.remaining_rounds <= 0) {
    return "The debate has reached its round limit. Reset to start again on a fresh thread.";
  }
  if (round.status === "awaiting_clarification") {
    return "The NPCs need a functional clarification before the debate can continue.";
  }
  if (round.remaining_counterfactuals <= 0) {
    return "Continue the debate, or reset to begin a new thread. No what-if questions remain.";
  }
  return "Continue advances the debate. Ask a what-if to redirect it. Reset clears this artifact thread.";
}
