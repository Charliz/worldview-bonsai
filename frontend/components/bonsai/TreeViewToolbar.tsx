"use client";

import { LensControls } from "./LensControls";
import type { LensState } from "./visibility";

type TreeViewToolbarProps = {
  lenses: LensState;
  onChange: (next: LensState) => void;
  compact?: boolean;
};

export function TreeViewToolbar({
  lenses,
  onChange,
  compact = false,
}: TreeViewToolbarProps) {
  return (
    <div
      className={[
        "flex flex-wrap items-center justify-between gap-2",
        compact ? "" : "border-b border-black/10 pb-3",
      ].join(" ")}
    >
      <span className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">
        Worldview lens
      </span>
      <LensControls lenses={lenses} onChange={onChange} />
    </div>
  );
}
