"use client";

import type { Node, NodeProps } from "@xyflow/react";
import { Handle, Position } from "@xyflow/react";
import type { NodeDisplayStatus } from "./displayState";
import { Tooltip } from "./tooltips";

export type BonsaiNodeData = Record<string, unknown> & {
  thesis: string;
  depth: number;
  status: NodeDisplayStatus;
  failureLog: string;
  suggested: boolean;
  suggestionLabel?: string;
  policyStep?: number;
  nextChoiceStep?: number;
};

export type BonsaiFlowNode = Node<BonsaiNodeData, "bonsai">;

const statusClasses: Record<NodeDisplayStatus, string> = {
  pending: "border-stone-300 bg-white text-ink shadow-black/5",
  green: "border-emerald-700 bg-emerald-700 text-white shadow-emerald-900/15",
  stump: "border-stone-400 bg-stone-300/60 text-stone-700 opacity-70 shadow-black/5",
  hidden: "hidden",
};

const statusLabel: Record<NodeDisplayStatus, string> = {
  pending: "Pending",
  green: "Alive",
  stump: "Stump",
  hidden: "Hidden",
};

export function BonsaiNode({ data, selected }: NodeProps<BonsaiFlowNode>) {
  const tooltipLabel = data.status === "stump"
    ? data.failureLog
    : data.nextChoiceStep !== undefined
      ? `Policy selection ${data.nextChoiceStep}; not expanded`
      : data.policyStep !== undefined
        ? `Expanded at policy step ${data.policyStep}`
        : data.suggested
          ? data.suggestionLabel ?? "Suggested by the selected growth guide"
          : statusLabel[data.status];

  return (
    <Tooltip label={tooltipLabel}>
      <div
        className={[
          "relative h-[132px] w-[280px] rounded-md border p-4 shadow-lg transition",
          selected ? "ring-2 ring-clay ring-offset-2" : "",
          data.suggested && data.policyStep === undefined && data.nextChoiceStep === undefined
            ? "outline outline-4 outline-[#d6a84b] outline-offset-2"
            : "",
          statusClasses[data.status],
        ].join(" ")}
      >
        {data.policyStep !== undefined ? (
          <span
            aria-label={`Expanded at policy step ${data.policyStep}`}
            className="absolute -left-3 -top-3 z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-[#1a73e8] text-xs font-semibold text-white shadow-md"
          >
            {data.policyStep}
          </span>
        ) : data.nextChoiceStep !== undefined ? (
          <span
            aria-label={`Policy selection ${data.nextChoiceStep}; not expanded`}
            className="absolute -left-3 -top-3 z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 border-dashed border-[#b7862c] bg-white text-[#8b651f] shadow-md"
          >
            {data.nextChoiceStep}
          </span>
        ) : null}
        <Handle type="target" position={Position.Top} className="!h-2 !w-2 !border-0 !bg-ink/50" />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs font-semibold uppercase tracking-[0.18em] opacity-75">D{data.depth}</span>
          <span className="rounded-sm border border-current/20 px-2 py-1 text-[11px] font-semibold uppercase tracking-[0.14em]">
            {statusLabel[data.status]}
          </span>
        </div>
        <p className="mt-3 line-clamp-4 text-sm leading-5">{data.thesis}</p>
        <Handle type="source" position={Position.Bottom} className="!h-2 !w-2 !border-0 !bg-ink/50" />
      </div>
    </Tooltip>
  );
}
