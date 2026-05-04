import type { ArenaRespondResponse } from "@/lib/types";
import { formatActionLabel } from "./debateUi";
import { ModeratorCard } from "./ModeratorCard";
import { NpcTurnCard } from "./NpcTurnCard";

export function DebateRound({ round, index }: { round: ArenaRespondResponse; index: number }) {
  const title = round.needs_clarification ? "Clarification" : `Round ${index + 1}`;
  const isCounterfactual = round.action === "counterfactual";

  return (
    <section className={`space-y-4 rounded-[2rem] ${isCounterfactual ? "bg-clay/10 p-4 ring-1 ring-clay/20" : ""}`}>
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="font-display text-3xl text-ink">{title}</h2>
          {isCounterfactual ? <p className="mt-1 text-sm text-ink/60">The user redirected the debate with a what-if question.</p> : null}
        </div>
        <span className="rounded-full border border-black/10 bg-white/70 px-3 py-1 text-xs font-medium uppercase tracking-[0.18em] text-ink/60">
          {formatActionLabel(round.action)}
        </span>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {round.npc_turns.map((turn, turnIndex) => (
          <NpcTurnCard key={`${round.action}-${index}-${turn.npc_id}-${turnIndex}`} turn={turn} index={turnIndex} />
        ))}
      </div>
      <ModeratorCard round={round} />
    </section>
  );
}
