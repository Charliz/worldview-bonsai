"use client";

import { useMemo } from "react";
import { Info } from "lucide-react";
import type { BonsaiExperiment, BonsaiSearchPolicy, BonsaiTree } from "@/lib/types";
import {
  buildExperimentSelectionTrail,
  type ExperimentSelectionTrailItem,
} from "./experimentSelectionTrailModel";
import {
  trailMarkerCaption,
  trailMarkerTooltip,
} from "./experimentSelectionTrailPresentation";
import { Tooltip } from "./tooltips";

type ExperimentSelectionTrailProps = {
  experiment: BonsaiExperiment | null;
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
    () => experiment ? buildExperimentSelectionTrail(experiment, tree) : [],
    [experiment, tree],
  );

  return (
    <nav
      className="mt-2 flex h-12 min-w-0 items-center gap-2 sm:gap-4"
      aria-label="Policy growth sequence"
      aria-live="off"
    >
      <div className="flex shrink-0 items-center gap-1">
        <h3 className="text-xs font-semibold text-ink/60">
          Growth sequence
        </h3>
        <Tooltip label="Steps in growth order. A solid green outline marks the growing branch. A dashed outline marks the next recommendation.">
          <button
            type="button"
            aria-label="About the growth sequence"
            className="flex h-6 w-6 items-center justify-center rounded-sm text-ink/40 transition hover:bg-black/5 hover:text-ink/70"
          >
            <Info aria-hidden="true" size={14} />
          </button>
        </Tooltip>
      </div>

      <div className="bonsai-scroll-region min-w-0 flex-1 overflow-x-auto">
        <ol className="flex w-max items-center p-1">
          {experiment && items.map((item, index) => (
            <li key={item.nodeId} className="flex items-center">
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
                    "h-0 w-4 border-t sm:w-6",
                    items[index + 1]?.kind === "next_choice"
                      ? "border-dashed border-tree/70"
                      : "border-ink/20",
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
  const tooltip = `${trailMarkerTooltip(item, policy)} D${item.depth} · ${trailMarkerCaption(item, policy)}`;

  return (
    <Tooltip label={tooltip}>
      <button
        type="button"
        aria-label={`${tooltip}: ${item.thesis}`}
        aria-current={item.kind === "active" ? "step" : undefined}
        aria-pressed={selected}
        onClick={() => onSelect(item.nodeId)}
        className="group rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
      >
        <span
          className={[
            "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums",
            isNextChoice
              ? "border-2 border-dashed border-tree bg-white text-tree group-hover:bg-tree-soft"
              : item.kind === "active"
                ? "border-2 border-tree bg-tree-soft text-tree"
                : "border-2 border-ink/75 bg-ink/75 text-white group-hover:bg-ink",
            selected ? "ring-2 ring-focus ring-offset-2" : "",
          ].join(" ")}
        >
          {item.stepNumber}
        </span>
      </button>
    </Tooltip>
  );
}
