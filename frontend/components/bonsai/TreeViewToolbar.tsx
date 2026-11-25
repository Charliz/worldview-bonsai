"use client";

import { LensControls } from "./LensControls";
import { Info } from "lucide-react";
import { Tooltip } from "./tooltips";
import type { LensState } from "./visibility";

type TreeViewToolbarProps = {
  mode: "experiment" | "cultivate";
  lenses: LensState;
  onChange: (next: LensState) => void;
  compact?: boolean;
};

export function TreeViewToolbar({
  mode,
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
      <div className="flex items-center gap-1">
        <span className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/60">
          Worldview lens
        </span>
        <Tooltip align="start" label={mode === "experiment"
          ? "Choose which tree to view. The policy always grows branches kept by both NPCs."
          : "All and Master let you grow leaves kept by both NPCs. Choose a single NPC to grow leaves that NPC kept."}>
          <button
            type="button"
            aria-label="Explain worldview lenses"
            className="flex h-5 w-5 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink focus:outline-none focus:ring-2 focus:ring-focus/50"
          >
            <Info aria-hidden="true" size={13} />
          </button>
        </Tooltip>
      </div>
      <LensControls lenses={lenses} onChange={onChange} />
    </div>
  );
}
