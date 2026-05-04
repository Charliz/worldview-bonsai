import type { SyntheticEvent } from "react";

export function CounterfactualPanel({
  value,
  isLoading,
  isAwaitingClarification,
  canSubmit,
  onChange,
  onClose,
  onSubmit,
}: {
  value: string;
  isLoading: boolean;
  isAwaitingClarification: boolean;
  canSubmit: boolean;
  onChange: (value: string) => void;
  onClose: () => void;
  onSubmit: (event: SyntheticEvent<HTMLFormElement>) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="rounded-3xl border border-black/10 bg-white/75 p-5 shadow-lg shadow-black/5">
      <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
        <div>
          <h2 className="font-display text-3xl text-ink">{isAwaitingClarification ? "Clarify the what-if" : "Ask a what-if"}</h2>
          <p className="mt-1 text-sm leading-6 text-ink/60">
            {isAwaitingClarification
              ? "The NPCs need a functional clarification before they can continue."
              : "Redirect the debate with one counterfactual intervention."}
          </p>
        </div>
        <button type="button" onClick={onClose} className="rounded-full border border-black/10 px-3 py-1 text-sm text-ink/65 transition hover:bg-parchment">
          Close
        </button>
      </div>
      <textarea
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="What if women could attend universities on an equal basis with men?"
        className="mt-4 min-h-28 w-full resize-none rounded-2xl border border-black/10 bg-parchment/80 p-4 text-base leading-7 text-ink outline-none transition focus:border-clay focus:ring-4 focus:ring-clay/15"
      />
      <button
        type="submit"
        disabled={isLoading || !canSubmit}
        className="mt-4 rounded-2xl bg-ink px-5 py-3 text-sm font-semibold text-parchment transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isLoading ? "Submitting..." : isAwaitingClarification ? "Send clarification" : "Send what-if"}
      </button>
    </form>
  );
}
