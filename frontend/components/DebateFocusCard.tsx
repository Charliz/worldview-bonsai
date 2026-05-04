import type { ArenaRespondResponse } from "@/lib/types";
import { formatThreadStatus } from "./debateUi";

export function DebateFocusCard({ topic, latestRound }: { topic: string; latestRound: ArenaRespondResponse | null }) {
  if (!latestRound) {
    return null;
  }

  return (
    <section className="mt-6 rounded-3xl border border-black/10 bg-white/65 p-5">
      <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Debate focus</p>
      <p className="mt-2 text-lg leading-7 text-ink">{topic}</p>
      <div className="mt-4 flex flex-wrap gap-3">
        <span className="rounded-full bg-parchment px-4 py-2 text-sm text-ink/70">
          Round {latestRound.round_index} of {latestRound.max_rounds}
        </span>
        <span className="rounded-full bg-parchment px-4 py-2 text-sm text-ink/70">{formatThreadStatus(latestRound.status)}</span>
        <span className="rounded-full bg-parchment px-4 py-2 text-sm text-ink/70">Remaining rounds: {latestRound.remaining_rounds}</span>
        <span className="rounded-full bg-parchment px-4 py-2 text-sm text-ink/70">
          What-if: {latestRound.counterfactuals_used}/{latestRound.max_counterfactuals} used
        </span>
      </div>
    </section>
  );
}
