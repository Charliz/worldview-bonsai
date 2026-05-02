"use client";

import { SyntheticEvent, useMemo, useState } from "react";
import { ApiError, arenaRespond, createSession } from "@/lib/api";
import type { ArenaRespondResponse, NpcTurnPayload } from "@/lib/types";

type DebateState = {
  sessionId: string | null;
  artifactId: string | null;
  rounds: ArenaRespondResponse[];
};

const initialState: DebateState = {
  sessionId: null,
  artifactId: null,
  rounds: [],
};

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === "string") {
      return error.detail;
    }
    return `Worldview API request failed with ${error.status}.`;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong while contacting Worldview Lab.";
}

function getLatestRound(rounds: ArenaRespondResponse[]): ArenaRespondResponse | null {
  return rounds.length > 0 ? rounds[rounds.length - 1] : null;
}

function NpcTurnCard({ turn, index }: { turn: NpcTurnPayload; index: number }) {
  const evidenceLabels = useMemo(() => {
    const labels = new Set(turn.evidence.map((item) => item.kind.replace("_", " ")));
    return Array.from(labels);
  }, [turn.evidence]);

  return (
    <article className="rounded-3xl border border-black/10 bg-white/80 p-5 shadow-sm shadow-black/5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Speaker {index + 1}</p>
          <h3 className="mt-1 font-display text-2xl text-ink">{turn.display_name ?? turn.npc_id}</h3>
          {turn.pack_id ? <p className="mt-1 text-xs text-ink/50">{turn.pack_id}</p> : null}
        </div>
        <span className="rounded-full bg-sage/15 px-3 py-1 text-xs font-medium text-ink/70">{turn.npc_id}</span>
      </div>
      <p className="whitespace-pre-wrap text-base leading-8 text-ink/80">{turn.message_text}</p>
      {evidenceLabels.length > 0 ? (
        <div className="mt-5 flex flex-wrap gap-2">
          {evidenceLabels.map((label) => (
            <span key={label} className="rounded-full border border-black/10 bg-parchment px-3 py-1 text-xs text-ink/65">
              {label}
            </span>
          ))}
        </div>
      ) : null}
    </article>
  );
}

function ModeratorCard({ round }: { round: ArenaRespondResponse }) {
  const hasModeratorText = round.moderator.agreement || round.moderator.disagreement_axis;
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
    </aside>
  );
}

function DebateRound({ round, index }: { round: ArenaRespondResponse; index: number }) {
  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-4">
        <h2 className="font-display text-3xl text-ink">Round {index + 1}</h2>
        <span className="rounded-full border border-black/10 bg-white/60 px-3 py-1 text-xs font-medium uppercase tracking-[0.18em] text-ink/60">
          {round.action}
        </span>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {round.npc_turns.map((turn, turnIndex) => (
          <NpcTurnCard key={`${round.round_index}-${turn.npc_id}-${turnIndex}`} turn={turn} index={turnIndex} />
        ))}
      </div>
      <ModeratorCard round={round} />
    </section>
  );
}

export function DebateApp() {
  const [topic, setTopic] = useState("");
  const [state, setState] = useState<DebateState>(initialState);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const latestRound = getLatestRound(state.rounds);
  const canContinue = Boolean(
    state.sessionId &&
      state.artifactId &&
      latestRound &&
      latestRound.status !== "completed" &&
      latestRound.remaining_rounds > 0 &&
      !isLoading,
  );

  async function handleStart(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedTopic = topic.trim();
    if (!trimmedTopic) {
      setError("Enter a debate topic first.");
      return;
    }

    setIsLoading(true);
    setError(null);
    try {
      const session = await createSession();
      const round = await arenaRespond(session.session_id, {
        action: "start",
        user_message: trimmedTopic,
      });
      setState({
        sessionId: session.session_id,
        artifactId: round.artifact_id,
        rounds: [round],
      });
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
    }
  }

  async function handleContinue() {
    if (!state.sessionId || !state.artifactId) {
      return;
    }

    setIsLoading(true);
    setError(null);
    try {
      const round = await arenaRespond(state.sessionId, {
        artifact_id: state.artifactId,
        action: "continue",
      });
      setState((current) => ({
        ...current,
        artifactId: round.artifact_id,
        rounds: [...current.rounds, round],
      }));
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-8 md:px-8 md:py-12">
      <section className="rounded-[2rem] border border-black/10 bg-white/70 p-6 shadow-2xl shadow-black/10 backdrop-blur md:p-10">
        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-end">
          <div>
            <p className="mb-4 text-sm font-semibold uppercase tracking-[0.3em] text-clay">Worldview Lab</p>
            <h1 className="font-display text-5xl leading-tight text-ink md:text-7xl">Same artifact. Two historical minds.</h1>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-ink/75">
              Start with a topic. Worldview Lab creates a focused debate and returns one round with exactly two NPC turns.
            </p>
          </div>

          <form onSubmit={handleStart} className="rounded-3xl border border-black/10 bg-parchment/80 p-4 md:p-5">
            <label htmlFor="topic" className="text-sm font-semibold text-ink">
              Debate topic
            </label>
            <textarea
              id="topic"
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              placeholder="Debate whether strict discipline improves education."
              className="mt-3 min-h-32 w-full resize-none rounded-2xl border border-black/10 bg-white/85 p-4 text-base leading-7 text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
            />
            <button
              type="submit"
              disabled={isLoading}
              className="mt-4 w-full rounded-2xl bg-ink px-5 py-3 text-sm font-semibold text-parchment transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isLoading && state.rounds.length === 0 ? "Starting debate..." : "Start debate"}
            </button>
          </form>
        </div>

        {latestRound ? (
          <div className="mt-8 flex flex-wrap gap-3 border-t border-black/10 pt-6">
            <span className="rounded-full bg-white/75 px-4 py-2 text-sm text-ink/70">Round {latestRound.round_index} of {latestRound.max_rounds}</span>
            <span className="rounded-full bg-white/75 px-4 py-2 text-sm text-ink/70">Status: {latestRound.status}</span>
            <span className="rounded-full bg-white/75 px-4 py-2 text-sm text-ink/70">Remaining rounds: {latestRound.remaining_rounds}</span>
          </div>
        ) : null}
      </section>

      {error ? (
        <div className="mt-6 rounded-3xl border border-clay/30 bg-clay/10 p-4 text-sm leading-6 text-ink">
          {error}
        </div>
      ) : null}

      {state.rounds.length > 0 ? (
        <div className="mt-8 space-y-10">
          {state.rounds.map((round, index) => (
            <DebateRound key={`${round.action}-${index}-${round.round_index}`} round={round} index={index} />
          ))}

          <div className="sticky bottom-4 rounded-3xl border border-black/10 bg-white/85 p-4 shadow-xl shadow-black/10 backdrop-blur">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div>
                <p className="text-sm font-semibold text-ink">Next step</p>
                <p className="text-sm text-ink/60">Continue advances the same debate by one two-NPC round.</p>
              </div>
              <button
                type="button"
                onClick={handleContinue}
                disabled={!canContinue}
                className="rounded-2xl bg-clay px-5 py-3 text-sm font-semibold text-white transition hover:bg-clay/90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isLoading && state.rounds.length > 0 ? "Continuing..." : "Continue debate"}
              </button>
            </div>
          </div>
        </div>
      ) : (
        <section className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
            <h2 className="font-semibold text-ink">One topic</h2>
            <p className="mt-2 text-sm leading-6 text-ink/65">Start from natural language. No raw API fields required.</p>
          </div>
          <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
            <h2 className="font-semibold text-ink">Two voices</h2>
            <p className="mt-2 text-sm leading-6 text-ink/65">Each round renders one turn from each configured NPC.</p>
          </div>
          <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
            <h2 className="font-semibold text-ink">Clear progress</h2>
            <p className="mt-2 text-sm leading-6 text-ink/65">The UI tracks round state and lets you continue the debate.</p>
          </div>
        </section>
      )}
    </main>
  );
}
