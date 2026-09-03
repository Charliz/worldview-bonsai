"use client";

export type InspectorTab = "overview" | "cambridge" | "heidelberg";

const tabs: Array<{ value: InspectorTab; label: string }> = [
  { value: "overview", label: "Overview" },
  { value: "cambridge", label: "Cambridge" },
  { value: "heidelberg", label: "Heidelberg" },
];

export function InspectorTabs({
  activeTab,
  onChange,
}: {
  activeTab: InspectorTab;
  onChange: (tab: InspectorTab) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Node analysis views"
      className="grid grid-cols-3 rounded-md border border-black/15 bg-white p-1"
    >
      {tabs.map((tab) => (
        <button
          key={tab.value}
          type="button"
          role="tab"
          aria-selected={activeTab === tab.value}
          tabIndex={activeTab === tab.value ? 0 : -1}
          onClick={() => onChange(tab.value)}
          onKeyDown={(event) => {
            if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
              return;
            }
            event.preventDefault();
            const currentIndex = tabs.findIndex((item) => item.value === activeTab);
            const nextIndex = event.key === "Home"
              ? 0
              : event.key === "End"
                ? tabs.length - 1
                : (currentIndex + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
            onChange(tabs[nextIndex]!.value);
            const tabButtons = event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>(
              '[role="tab"]',
            );
            window.requestAnimationFrame(() => tabButtons?.[nextIndex]?.focus());
          }}
          className={[
            "h-8 rounded-sm px-2 text-xs font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus/50",
            activeTab === tab.value
              ? "bg-ink text-white"
              : "text-ink/65 hover:bg-black/5 hover:text-ink",
          ].join(" ")}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
