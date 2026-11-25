import { Focus, Maximize2, Minimize2, ZoomIn, ZoomOut } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { GrowthCameraProps } from "./BonsaiGraph";

type BonsaiGraphControlsProps = GrowthCameraProps & {
  expanded: boolean;
  onFit: () => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onToggleExpanded?: () => void;
};

export function BonsaiGraphControls({
  expanded,
  followGrowth,
  onFollowGrowthChange,
  onFit,
  onZoomIn,
  onZoomOut,
  onToggleExpanded,
}: BonsaiGraphControlsProps) {
  return (
    <div
      className="absolute right-3 top-3 z-10 flex items-center gap-1 rounded-md border border-black/10 bg-white/95 p-1 shadow-md shadow-black/10 backdrop-blur"
      aria-label="Tree view controls"
    >
      {onFollowGrowthChange && (
        <label className="flex min-h-9 cursor-pointer items-center gap-1.5 border-r border-black/10 px-2 text-xs font-medium">
          <input type="checkbox" checked={followGrowth} onChange={(event) => onFollowGrowthChange(event.target.checked)} className="accent-tree" />
          Follow growth
        </label>
      )}
      <GraphControlButton label="Fit entire tree" icon={Focus} onClick={onFit} />
      <GraphControlButton label="Zoom in" icon={ZoomIn} onClick={onZoomIn} />
      <GraphControlButton label="Zoom out" icon={ZoomOut} onClick={onZoomOut} />
      {onToggleExpanded ? (
        <GraphControlButton
          label={expanded ? "Collapse tree viewer" : "Expand tree viewer"}
          icon={expanded ? Minimize2 : Maximize2}
          onClick={onToggleExpanded}
          separated
        />
      ) : null}
    </div>
  );
}

function GraphControlButton({
  label,
  icon: Icon,
  onClick,
  separated = false,
}: {
  label: string;
  icon: LucideIcon;
  onClick: () => void;
  separated?: boolean;
}) {
  return (
    <span className={["group relative", separated ? "ml-1 border-l border-black/10 pl-1" : ""].join(" ")}>
      <button
        type="button"
        aria-label={label}
        onClick={onClick}
        className="flex h-9 w-9 items-center justify-center rounded-sm text-ink/65 transition hover:bg-black/5 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus"
      >
        <Icon aria-hidden="true" size={18} strokeWidth={1.8} />
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute right-0 top-full z-20 mt-2 hidden whitespace-nowrap rounded-sm bg-ink px-2 py-1.5 text-xs text-white shadow-lg group-hover:block group-focus-within:block"
      >
        {label}
      </span>
    </span>
  );
}
