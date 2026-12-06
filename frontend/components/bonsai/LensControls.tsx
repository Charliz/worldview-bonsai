"use client";

import type { LensState } from "./visibility";
import {
  lensModeFromState,
  lensStateForMode,
  type LensMode,
} from "./lensMode";

type LensControlsProps = {
  lenses: LensState;
  onChange: (next: LensState) => void;
};

export function LensControls({ lenses, onChange }: LensControlsProps) {
  const mode = lensModeFromState(lenses);
  const options: Array<{ value: LensMode; label: string; title: string }> = [
    { value: "all", label: "All", title: "Show every revealed branch" },
    { value: "cambridge", label: "Cambridge", title: "Hide branches Cambridge pruned" },
    { value: "heidelberg", label: "Heidelberg", title: "Hide branches Heidelberg pruned" },
    { value: "master", label: "Kept by both", title: "Show branches kept by both agents" },
  ];

  return (
    <div
      className="inline-flex min-h-9 items-center rounded-md border border-black/15 bg-white p-1"
      aria-label="Tree worldview"
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          title={option.title}
          aria-pressed={mode === option.value}
          onClick={() => onChange(lensStateForMode(option.value))}
          className={buttonClass(mode === option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function buttonClass(active: boolean): string {
  return [
    "h-7 rounded-sm px-2.5 text-xs font-semibold transition sm:px-3",
    active
      ? "bg-ink text-white"
      : "text-ink/60 hover:bg-black/5 hover:text-ink",
  ].join(" ");
}
