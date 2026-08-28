"use client";

import { useMemo } from "react";
import { Info } from "lucide-react";
import type { BonsaiExperiment, BonsaiSearchPolicy, BonsaiTree } from "@/lib/types";
import {
  buildExperimentSelectionTrail,
  type ExperimentSelectionTrailItem,
} from "./experimentSelectionTrailModel";
import {
  trailCaptionTooltip,
  trailMarkerCaption,
  trailMarkerTooltip,
} from "./experimentSelectionTrailPresentation";
import { Tooltip } from "./tooltips";

type ExperimentSelectionTrailProps = {
  experiment: BonsaiExperiment;
  tree: BonsaiTree | null;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
};

export function ExperimentSelectionTrail({
  experiment,
  tree,
  selectedNodeId,
  onSelectNode,
}: ExperimentSelectionTrailProps) {
  const items = useMemo(
    () => buildExperimentSelectionTrail(experiment, tree),
    [experiment, tree],
  );
  if (items.length === 0) {
    return null;
  }

  return (
    <nav
      className="mt-3 border-t border-black/10 pt-3"
      aria-label="Policy growth sequence"
      aria-live="off"
    >
      <div className="flex items-center gap-1.5">
        <h3 className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/45">
          Growth sequence
        </h3>
        <Tooltip label="Expanded branches in order; the outlined marker is next.">
          <button
            type="button"
            aria-label="About the growth sequence"
            className="flex h-6 w-6 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink/70"
          >
            <Info aria-hidden="true" size={14} />
          </button>
        </Tooltip>
      </div>

      <div className="mt-2 overflow-x-auto pb-2 pt-2">
        <ol className="flex min-w-max items-start px-2">
          {items.map((item, index) => (
            <li key={`${item.kind}-${item.nodeId}`} className="flex items-start">
              <TrailMarker
                item={item}
                policy={experiment.policy}
                selected={selectedNodeId === item.nodeId}
                onSelect={onSelectNode}
              />
              {index < items.length - 1 ? (
                <span
                  aria-hidden="true"
                  className={[
                    "mt-4 h-0 w-10 border-t-2 sm:w-14",
                    items[index + 1]?.kind === "next_choice"
                      ? "border-dashed border-[#b7862c]/65"
                      : "border-[#1a73e8]/35",
                  ].join(" ")}
                />
              ) : null}
            </li>
          ))}
        </ol>
      </div>
    </nav>
  );
}

function TrailMarker({
  item,
  policy,
  selected,
  onSelect,
}: {
  item: ExperimentSelectionTrailItem;
  policy: BonsaiSearchPolicy;
  selected: boolean;
  onSelect: (nodeId: string) => void;
}) {
  const isNextChoice = item.kind === "next_choice";
  const tooltip = trailMarkerTooltip(item, policy);
  const caption = trailMarkerCaption(item, policy);

  return (
    <button
      type="button"
      title={tooltip}
      aria-label={`${tooltip}: ${item.thesis}`}
      aria-current={selected ? "step" : undefined}
      onClick={() => onSelect(item.nodeId)}
      className="group flex w-16 flex-col items-center gap-1 text-center focus:outline-none"
    >
      <span
        className={[
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold transition",
          isNextChoice
            ? "border-2 border-dashed border-[#b7862c] bg-white text-[#8b651f] group-hover:bg-[#fff8e8]"
            : "border-2 border-[#1a73e8] bg-[#1a73e8] text-white group-hover:bg-[#1558b0]",
          selected ? "ring-2 ring-clay ring-offset-2" : "",
        ].join(" ")}
      >
        {item.stepNumber}
      </span>
      <span className="text-[10px] font-semibold uppercase tracking-normal text-ink/45">
        {isNextChoice ? `D${item.depth} Next` : `D${item.depth}`}
      </span>
      <span
        title={trailCaptionTooltip(item, policy)}
        className="text-[11px] tabular-nums text-ink/55"
      >
        {caption}
      </span>
    </button>
  );
}
