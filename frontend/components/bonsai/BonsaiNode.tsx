"use client";

import type { Node, NodeProps } from "@xyflow/react";
import { Handle, Position } from "@xyflow/react";
import { LoaderCircle, LocateFixed } from "lucide-react";
import type { NodeDisplayStatus } from "./displayState";
import { nodeStateLabel, nodeTooltipLabel } from "./nodePresentation";
import { Tooltip } from "./tooltips";

export type BonsaiNodeData = Record<string, unknown> & {
  thesis: string;
  depth: number;
  isRoot: boolean;
  status: NodeDisplayStatus;
  evaluationsResolved: boolean;
  failureLog: string;
  suggested: boolean;
  suggestionLabel?: string;
  policyStep?: number;
  policyName?: string;
  nextChoiceStep?: number;
  loading?: string;
};

export type BonsaiFlowNode = Node<BonsaiNodeData, "bonsai">;

const statusClasses: Record<NodeDisplayStatus, string> = {
  pending: "border-stone-300 bg-white text-ink shadow-black/5",
  green: "border-tree bg-tree text-white shadow-tree-dark/15",
  stump: "border-pruned/45 bg-pruned/20 text-ink/55 opacity-75 shadow-black/5",
  hidden: "hidden",
};

export function BonsaiNode({ data, selected }: NodeProps<BonsaiFlowNode>) {
  const stateLabel = data.loading ? "Preparing" : nodeStateLabel(data.status, data.isRoot);
  const tooltipLabel = data.loading ?? nodeTooltipLabel({
    status: data.status,
    isRoot: data.isRoot,
    evaluationsResolved: data.evaluationsResolved,
    failureLog: data.failureLog,
    suggested: data.suggested,
    suggestionLabel: data.suggestionLabel,
    policyStep: data.policyStep,
    policyName: data.policyName,
    nextChoiceStep: data.nextChoiceStep,
  });

  return (
    <Tooltip label={tooltipLabel}>
      <div
        aria-busy={Boolean(data.loading)}
        className={[
          "relative h-[132px] w-[280px] rounded-md border p-4 shadow-lg transition",
          selected ? "ring-2 ring-focus ring-offset-2" : "",
          statusClasses[data.status],
        ].join(" ")}
      >
        {data.policyStep !== undefined ? (
          <span
            aria-label={tooltipLabel}
            className="absolute -left-3 -top-3 z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-ink/80 text-xs font-semibold text-white shadow-md"
          >
            {data.policyStep}
          </span>
        ) : data.nextChoiceStep !== undefined ? (
          <span
            aria-label={tooltipLabel}
            className="absolute -left-3 -top-3 z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 border-dashed border-tree bg-white text-tree shadow-md"
          >
            {data.nextChoiceStep}
          </span>
        ) : data.suggested ? (
          <span
            aria-label={tooltipLabel}
            className="absolute -left-3 -top-3 z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 border-tree bg-white text-tree shadow-md"
          >
            <LocateFixed aria-hidden="true" size={14} />
          </span>
        ) : null}
        <Handle type="target" position={Position.Top} className="!h-2 !w-2 !border-0 !bg-ink/50" />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs font-semibold uppercase tracking-[0.18em] opacity-75">D{data.depth}</span>
          <span className="rounded-sm border border-current/20 px-2 py-1 text-[11px] font-semibold uppercase tracking-[0.14em]">
            {stateLabel}
          </span>
        </div>
        {data.loading ? (
          <div className="mt-3 flex items-center gap-2 text-sm leading-5 text-muted">
            <LoaderCircle size={16} aria-hidden="true" className="shrink-0 motion-safe:animate-spin" />
            <span>{data.loading}</span>
          </div>
        ) : <p className="mt-3 line-clamp-4 text-sm leading-5">{data.thesis}</p>}
        <Handle type="source" position={Position.Bottom} className="!h-2 !w-2 !border-0 !bg-ink/50" />
      </div>
    </Tooltip>
  );
}
