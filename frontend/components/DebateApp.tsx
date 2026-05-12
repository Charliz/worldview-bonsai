"use client";

import type { SyntheticEvent } from "react";
import { useState } from "react";
import { ApiError, arenaRespond, createSession } from "@/lib/api";
import type { ArenaRespondResponse } from "@/lib/types";
import { ActionBar } from "./ActionBar";
import { CounterfactualPanel } from "./CounterfactualPanel";
import { DebateFocusCard } from "./DebateFocusCard";
import { DebateRound } from "./DebateRound";
import { getLatestRound } from "./debateUi";
import { EmptyState } from "./EmptyState";
import { LoadingRoundSkeleton } from "./LoadingRoundSkeleton";
import { StartPanel, type StartMode, type UserArtifactDraft } from "./StartPanel";

type DebateState = {
  sessionId: string | null;
  artifactId: string | null;
  rounds: ArenaRespondResponse[];
};

type PendingAction = "start" | "continue" | "counterfactual" | "reset" | null;

const initialState: DebateState = {
  sessionId: null,
  artifactId: null,
  rounds: [],
};

const initialUserArtifact: UserArtifactDraft = {
  text: "",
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

export function DebateApp() {
  const [topic, setTopic] = useState("");
  const [activeTopic, setActiveTopic] = useState("");
  const [startMode, setStartMode] = useState<StartMode>("topic");
  const [curatedArtifactId, setCuratedArtifactId] = useState("");
  const [userArtifact, setUserArtifact] = useState<UserArtifactDraft>(initialUserArtifact);
  const [counterfactualText, setCounterfactualText] = useState("");
  const [isCounterfactualOpen, setIsCounterfactualOpen] = useState(false);
  const [state, setState] = useState<DebateState>(initialState);
  const [isLoading, setIsLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState<PendingAction>(null);
  const [loadingLabel, setLoadingLabel] = useState("The NPCs are preparing their replies...");
  const [error, setError] = useState<string | null>(null);

  const latestRound = getLatestRound(state.rounds);
  const isAwaitingClarification = latestRound?.status === "awaiting_clarification";
  const canContinue = Boolean(
    state.sessionId &&
      state.artifactId &&
      latestRound &&
      latestRound.status !== "completed" &&
      latestRound.status !== "awaiting_clarification" &&
      latestRound.remaining_rounds > 0 &&
      !isLoading,
  );
  const canAskCounterfactual = Boolean(
    state.sessionId &&
      state.artifactId &&
      latestRound &&
      latestRound.status !== "completed" &&
      latestRound.remaining_counterfactuals > 0 &&
      !isLoading,
  );
  const canReset = Boolean(state.sessionId && state.artifactId && !isLoading);

  async function handleStart(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedTopic = topic.trim();
    if (!trimmedTopic) {
      setError("Enter a debate prompt first.");
      return;
    }

    const trimmedCuratedArtifactId = curatedArtifactId.trim();
    const trimmedUserArtifactText = userArtifact.text.trim();
    if (startMode === "curated_artifact" && !trimmedCuratedArtifactId) {
      setError("Enter a library source name first.");
      return;
    }
    if (startMode === "user_artifact" && !trimmedUserArtifactText) {
      setError("Paste an evidence snippet first.");
      return;
    }

    setIsLoading(true);
    setPendingAction("start");
    setLoadingLabel("Opening the debate...");
    setError(null);
    try {
      const sessionId = state.sessionId ?? (await createSession()).session_id;
      const userArtifactPayload =
        startMode === "user_artifact"
          ? {
              text: trimmedUserArtifactText,
            }
          : undefined;
      const round = await arenaRespond(sessionId, {
        action: "start",
        user_message: trimmedTopic,
        artifact_id: startMode === "curated_artifact" ? trimmedCuratedArtifactId : undefined,
        user_artifact: userArtifactPayload,
      });
      setState({
        sessionId,
        artifactId: round.artifact_id,
        rounds: [round],
      });
      setActiveTopic(
        startMode === "curated_artifact" ? `${trimmedTopic} · ${trimmedCuratedArtifactId}` : trimmedTopic,
      );
      setCounterfactualText("");
      setIsCounterfactualOpen(false);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
      setPendingAction(null);
    }
  }

  async function handleContinue() {
    if (!state.sessionId || !state.artifactId) {
      return;
    }

    setIsLoading(true);
    setPendingAction("continue");
    setLoadingLabel("Continuing the debate...");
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
      setPendingAction(null);
    }
  }

  async function handleCounterfactual(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!state.sessionId || !state.artifactId) {
      return;
    }

    const trimmedCounterfactual = counterfactualText.trim();
    if (!trimmedCounterfactual) {
      setError(isAwaitingClarification ? "Enter a clarification first." : "Enter a what-if question first.");
      return;
    }

    setIsLoading(true);
    setPendingAction("counterfactual");
    setLoadingLabel(isAwaitingClarification ? "Applying your clarification..." : "Testing the what-if...");
    setError(null);
    try {
      const round = await arenaRespond(state.sessionId, {
        artifact_id: state.artifactId,
        action: "counterfactual",
        user_message: trimmedCounterfactual,
      });
      setState((current) => ({
        ...current,
        artifactId: round.artifact_id,
        rounds: [...current.rounds, round],
      }));
      setCounterfactualText("");
      setIsCounterfactualOpen(false);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
      setPendingAction(null);
    }
  }

  async function handleReset() {
    if (!state.sessionId || !state.artifactId) {
      return;
    }

    setIsLoading(true);
    setPendingAction("reset");
    setLoadingLabel("Resetting the debate...");
    setError(null);
    try {
      await arenaRespond(state.sessionId, {
        artifact_id: state.artifactId,
        action: "reset",
      });
      setState({
        sessionId: state.sessionId,
        artifactId: null,
        rounds: [],
      });
      setActiveTopic("");
      setCounterfactualText("");
      setIsCounterfactualOpen(false);
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
      setPendingAction(null);
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-8 md:px-8 md:py-12">
      {state.rounds.length === 0 ? (
        <section className="rounded-[2rem] border border-black/10 bg-white/70 p-6 shadow-2xl shadow-black/10 backdrop-blur md:p-10">
          <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-start">
            <div>
              <p className="mb-4 text-sm font-semibold uppercase tracking-[0.3em] text-clay">Worldview Lab</p>
              <h1 className="font-display text-5xl leading-tight text-ink md:text-7xl">
                One debate focus.
                <br />
                Two historical minds.
              </h1>
              <p className="mt-5 max-w-2xl text-lg leading-8 text-ink/75">
                Start with a topic or source. Worldview Lab creates a focused debate and returns one turn from each NPC.
              </p>
            </div>

            <StartPanel
              topic={topic}
              startMode={startMode}
              curatedArtifactId={curatedArtifactId}
              userArtifact={userArtifact}
              hasRounds={state.rounds.length > 0}
              isLoading={isLoading}
              onTopicChange={setTopic}
              onStartModeChange={setStartMode}
              onCuratedArtifactIdChange={setCuratedArtifactId}
              onUserArtifactChange={setUserArtifact}
              onSubmit={handleStart}
            />
          </div>
        </section>
      ) : (
        <>
          <header className="mb-6 flex flex-col gap-3 rounded-[1.75rem] border border-black/10 bg-white/60 px-5 py-4 shadow-sm shadow-black/5 backdrop-blur md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.3em] text-clay">Worldview Lab</p>
              <p className="mt-1 text-sm text-ink/60">Two historical NPCs debating the same focus.</p>
            </div>
            <div className="flex flex-wrap gap-2 text-xs font-medium text-ink/65">
              <span className="rounded-full bg-parchment px-3 py-1">2 NPCs</span>
              <span className="rounded-full bg-parchment px-3 py-1">4 rounds</span>
              <span className="rounded-full bg-parchment px-3 py-1">2 what-ifs</span>
            </div>
          </header>
          <DebateFocusCard topic={activeTopic} latestRound={latestRound} />
        </>
      )}

      {error ? <div className="mt-6 rounded-3xl border border-clay/30 bg-clay/10 p-4 text-sm leading-6 text-ink">{error}</div> : null}

      {state.rounds.length > 0 ? (
        <div className="mt-8 space-y-10">
          {state.rounds.map((round, index) => (
            <DebateRound key={`${round.action}-${index}-${round.round_index}`} round={round} index={index} />
          ))}

          {isLoading ? <LoadingRoundSkeleton label={loadingLabel} /> : null}

          {isCounterfactualOpen ? (
            <CounterfactualPanel
              value={counterfactualText}
              isLoading={isLoading}
              isAwaitingClarification={Boolean(isAwaitingClarification)}
              canSubmit={canAskCounterfactual}
              onChange={setCounterfactualText}
              onClose={() => setIsCounterfactualOpen(false)}
              onSubmit={handleCounterfactual}
            />
          ) : null}

          <ActionBar
            latestRound={latestRound}
            pendingAction={pendingAction === "start" ? null : pendingAction}
            canContinue={canContinue}
            canAskCounterfactual={canAskCounterfactual}
            canReset={canReset}
            isAwaitingClarification={Boolean(isAwaitingClarification)}
            onContinue={handleContinue}
            onOpenCounterfactual={() => setIsCounterfactualOpen(true)}
            onReset={handleReset}
          />
        </div>
      ) : (
        <>
          {isLoading ? <div className="mt-8"><LoadingRoundSkeleton label={loadingLabel} /></div> : null}
          {!isLoading ? <EmptyState /> : null}
        </>
      )}
    </main>
  );
}
