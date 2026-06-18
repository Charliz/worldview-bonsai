"use client";

import type { LensState } from "./visibility";

type LensControlsProps = {
  lenses: LensState;
  onChange: (next: LensState) => void;
};

export function LensControls({ lenses, onChange }: LensControlsProps) {
  function toggle(key: keyof LensState) {
    onChange({ ...lenses, [key]: !lenses[key] });
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={() => toggle("cambridge")}
        className={buttonClass(lenses.cambridge)}
      >
        Cambridge
      </button>
      <button
        type="button"
        onClick={() => toggle("heidelberg")}
        className={buttonClass(lenses.heidelberg)}
      >
        Heidelberg
      </button>
      <button
        type="button"
        onClick={() => toggle("intersection")}
        className={buttonClass(lenses.intersection)}
      >
        Master Bonsai
      </button>
    </div>
  );
}

function buttonClass(active: boolean): string {
  return [
    "rounded-md border px-3 py-2 text-sm font-semibold transition",
    active
      ? "border-emerald-700 bg-emerald-700 text-white"
      : "border-black/15 bg-white text-ink hover:border-ink/40",
  ].join(" ");
}
