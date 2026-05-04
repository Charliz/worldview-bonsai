import type { ArenaRespondResponse } from "@/lib/types";

export function ModeratorCard({ round }: { round: ArenaRespondResponse }) {
  const hasModeratorText =
    round.moderator.agreement ||
    round.moderator.disagreement_axis ||
    round.first_order_effects?.length ||
    round.second_order_effects?.length ||
    round.failure_point ||
    typeof round.plausibility_score === "number";

  if (!hasModeratorText) {
    return null;
  }

  return (
    <aside className="rounded-3xl border border-black/10 bg-ink px-5 py-4 text-parchment shadow-sm shadow-black/10">
      <p className="text-xs font-semibold uppercase tracking-[0.22em] text-parchment/60">Moderator</p>
      {round.moderator.agreement ? <p className="mt-2 text-sm leading-6">{round.moderator.agreement}</p> : null}
      {round.moderator.disagreement_axis ? (
        <p className="mt-2 text-sm leading-6 text-parchment/75">Axis: {round.moderator.disagreement_axis}</p>
      ) : null}
      {round.first_order_effects?.length ? (
        <div className="mt-3 text-sm leading-6 text-parchment/75">
          <p className="font-semibold text-parchment">Immediate effects</p>
          <ul className="mt-1 list-inside list-disc">
            {round.first_order_effects.map((effect) => (
              <li key={effect}>{effect}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {round.second_order_effects?.length ? (
        <p className="mt-3 text-sm leading-6 text-parchment/75">Longer-term effect: {round.second_order_effects.join(" ")}</p>
      ) : null}
      {round.failure_point ? <p className="mt-2 text-sm leading-6 text-parchment/75">Failure point: {round.failure_point}</p> : null}
      {typeof round.plausibility_score === "number" ? (
        <p className="mt-2 text-sm leading-6 text-parchment/75">Plausibility: {round.plausibility_score}/100</p>
      ) : null}
    </aside>
  );
}
