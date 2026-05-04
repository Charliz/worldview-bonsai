import type { SyntheticEvent } from "react";

export function StartPanel({
  topic,
  hasRounds,
  isLoading,
  onTopicChange,
  onSubmit,
}: {
  topic: string;
  hasRounds: boolean;
  isLoading: boolean;
  onTopicChange: (topic: string) => void;
  onSubmit: (event: SyntheticEvent<HTMLFormElement>) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="rounded-3xl border border-black/10 bg-parchment/80 p-4 md:p-5">
      <label htmlFor="topic" className="text-sm font-semibold text-ink">
        Debate topic
      </label>
      <textarea
        id="topic"
        value={topic}
        onChange={(event) => onTopicChange(event.target.value)}
        placeholder="Debate whether strict discipline improves education."
        className="mt-3 min-h-32 w-full resize-none rounded-2xl border border-black/10 bg-white/85 p-4 text-base leading-7 text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
      />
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
