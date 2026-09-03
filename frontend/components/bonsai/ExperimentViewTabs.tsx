import type { ReactNode } from "react";

export type ExperimentView = "current" | "completed";

type ExperimentViewTabsProps = {
  view: ExperimentView;
  completedCount: number;
  onChange: (view: ExperimentView) => void;
};

export function ExperimentViewTabs({
  view,
  completedCount,
  onChange,
}: ExperimentViewTabsProps) {
  return (
    <div
      role="tablist"
      aria-label="Experiment views"
      className="flex min-h-11 items-end gap-6 border-b border-separator/70 bg-white px-4"
    >
      <ViewTab
        id="experiment-current-tab"
        panelId="experiment-current-panel"
        selected={view === "current"}
        onClick={() => onChange("current")}
      >
        Current run
      </ViewTab>
      <ViewTab
        id="experiment-completed-tab"
        panelId="experiment-completed-panel"
        selected={view === "completed"}
        onClick={() => onChange("completed")}
      >
        Completed ({completedCount})
      </ViewTab>
    </div>
  );
}

function ViewTab({
  id,
  panelId,
  selected,
  onClick,
  children,
}: {
  id: string;
  panelId: string;
  selected: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      id={id}
      type="button"
      role="tab"
      aria-controls={panelId}
      aria-selected={selected}
      tabIndex={selected ? 0 : -1}
      onClick={onClick}
      className={[
        "h-11 whitespace-nowrap border-b-2 px-1 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus/50",
        selected
          ? "border-ink text-ink"
          : "border-transparent text-ink/45 hover:border-black/20 hover:text-ink/75",
      ].join(" ")}
    >
      {children}
    </button>
  );
}
