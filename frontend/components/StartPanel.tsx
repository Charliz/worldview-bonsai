import type { SyntheticEvent } from "react";

export type StartMode = "topic" | "user_artifact" | "curated_artifact";

export type UserArtifactDraft = {
  text: string;
};

const startModeOptions: Array<{ mode: StartMode; label: string; shortLabel: string }> = [
  {
    mode: "topic",
    label: "Prompt only",
    shortLabel: "Prompt only",
  },
  {
    mode: "user_artifact",
    label: "My evidence",
    shortLabel: "My evidence",
  },
  {
    mode: "curated_artifact",
    label: "Library evidence",
    shortLabel: "Library",
  },
];

export function StartPanel({
  topic,
  startMode,
  curatedArtifactId,
  userArtifact,
  hasRounds,
  isLoading,
  onTopicChange,
  onStartModeChange,
  onCuratedArtifactIdChange,
  onUserArtifactChange,
  onSubmit,
}: {
  topic: string;
  startMode: StartMode;
  curatedArtifactId: string;
  userArtifact: UserArtifactDraft;
  hasRounds: boolean;
  isLoading: boolean;
  onTopicChange: (topic: string) => void;
  onStartModeChange: (mode: StartMode) => void;
  onCuratedArtifactIdChange: (artifactId: string) => void;
  onUserArtifactChange: (artifact: UserArtifactDraft) => void;
  onSubmit: (event: SyntheticEvent<HTMLFormElement>) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="rounded-3xl border border-black/10 bg-parchment/80 p-4 md:min-h-[640px] md:p-5">
      <label htmlFor="topic" className="block text-sm font-semibold text-ink">
        Debate prompt
      </label>
      <textarea
        id="topic"
        value={topic}
        onChange={(event) => onTopicChange(event.target.value)}
        placeholder="Debate whether strict discipline improves education."
        className="mt-3 min-h-28 w-full resize-none rounded-2xl border border-black/10 bg-white/85 p-4 text-base leading-7 text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
      />

      <fieldset className="mt-4">
        <legend className="text-sm font-semibold text-ink">Debate focus</legend>
        <div className="mt-3 rounded-2xl border border-black/10 bg-white/55 p-1">
          <div className="grid grid-cols-3 gap-1">
            {startModeOptions.map((option) => (
              <label
                key={option.mode}
                className={`cursor-pointer rounded-xl px-3 py-2 text-center text-xs font-semibold transition md:text-sm ${
                  startMode === option.mode ? "bg-ink text-parchment shadow-sm" : "text-ink/65 hover:bg-white/70 hover:text-ink"
                }`}
              >
                <input
                  type="radio"
                  name="start-mode"
                  value={option.mode}
                  checked={startMode === option.mode}
                  onChange={() => onStartModeChange(option.mode)}
                  className="sr-only"
                />
                {option.shortLabel}
              </label>
            ))}
          </div>
        </div>
      </fieldset>

      <div className="mt-4 min-h-[320px] rounded-2xl border border-black/10 bg-white/45 p-3 md:h-[320px]">
        {startMode === "topic" ? (
          <div className="flex min-h-[260px] flex-col justify-center rounded-2xl bg-white/45 p-4 md:min-h-full">
            <p className="text-sm font-semibold text-ink">Prompt-only focus</p>
            <p className="mt-2 text-sm leading-6 text-ink/60">No separate evidence is needed. The debate will be anchored by your prompt.</p>
          </div>
        ) : null}

        {startMode === "curated_artifact" ? (
          <div className="flex min-h-[260px] flex-col justify-center rounded-2xl bg-white/45 p-4 md:min-h-full">
            <p className="text-sm font-semibold text-ink">Library evidence</p>
            <p className="mt-2 text-sm leading-6 text-ink/60">
              Choose a built-in source from the Worldview Lab library as shared evidence for the debate.
            </p>
            <label htmlFor="curated-artifact-id" className="mt-4 block text-sm font-semibold text-ink">
              Library source name
              <input
                id="curated-artifact-id"
                value={curatedArtifactId}
                onChange={(event) => onCuratedArtifactIdChange(event.target.value)}
                placeholder="cambridge_built_for_the_few"
                className="mt-2 w-full rounded-2xl border border-black/10 bg-white/85 p-3 text-sm text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
              />
            </label>
          </div>
        ) : null}

        {startMode === "user_artifact" ? (
          <div className="space-y-3">
            <div className="rounded-2xl bg-white/45 p-4">
              <p className="text-sm leading-6 text-ink/60">
                A short text the NPCs should treat as shared evidence. Use the prompt above to tell them what to debate about it.
              </p>
            </div>
            <label htmlFor="user-artifact-text" className="block text-sm font-semibold text-ink">
              Evidence text
              <textarea
                id="user-artifact-text"
                value={userArtifact.text}
                onChange={(event) => onUserArtifactChange({ ...userArtifact, text: event.target.value })}
                placeholder="Paste a source snippet for the NPCs to debate."
                className="mt-2 min-h-28 w-full resize-none rounded-2xl border border-black/10 bg-white/85 p-3 text-sm leading-6 text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
              />
            </label>
          </div>
        ) : null}
      </div>

      <button
        type="submit"
        disabled={isLoading}
        className="mt-4 w-full rounded-2xl bg-ink px-5 py-3 text-sm font-semibold text-parchment transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isLoading && !hasRounds ? "Starting debate..." : hasRounds ? "Start fresh debate" : "Start debate"}
      </button>
    </form>
  );
}
