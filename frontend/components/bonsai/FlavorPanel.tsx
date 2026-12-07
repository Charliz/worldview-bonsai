"use client";

import { skipToken, useQuery } from "@tanstack/react-query";
import { createContext, useContext } from "react";
import type { FlavorResponse } from "@/lib/types";
import { ApiError } from "@/lib/api";
import { readNodeFlavor } from "@/lib/bonsaiApi";

type FlavorPanelProps = {
  sessionId: string | null;
  treeId: string | null;
  nodeId: string;
};

export const RecordedDebates = createContext<Record<string, FlavorResponse> | null>(null);

export function FlavorPanel({ sessionId, treeId, nodeId }: FlavorPanelProps) {
  const debates = useContext(RecordedDebates);
  const recorded = debates?.[nodeId];
  const { data: flavor, isFetching, error, refetch } = useQuery({
    queryKey: ["node-debate", sessionId, treeId, nodeId],
    queryFn: recorded ? () => recorded : !debates && sessionId && treeId ? () => readNodeFlavor(sessionId, treeId, nodeId) : skipToken,
    enabled: false,
    gcTime: Infinity,
    retry: false,
  });

  if (debates && !recorded) return null;
  return (
    <section className="border-t border-black/10 pt-3">
      {!flavor && <button
        type="button"
        onClick={() => void refetch({ cancelRefetch: false })}
        disabled={isFetching || (!recorded && (!sessionId || !treeId))}
        className="rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-semibold text-ink transition hover:border-ink/40 disabled:cursor-not-allowed disabled:text-ink/35"
      >
        {isFetching ? "Reading..." : "Read Full Debate"}
      </button>}
      {error ? <p className="mt-3 text-sm leading-6 text-red-700">{formatError(error)}</p> : null}
      {flavor ? (
        <div className="mt-4 space-y-3 text-sm leading-6 text-ink/75">
          <h3 className="font-semibold text-ink">Full debate</h3>
          <p>
            <span className="font-semibold text-ink">Cambridge:</span> {flavor.cambridge}
          </p>
          <p>
            <span className="font-semibold text-ink">Heidelberg:</span> {flavor.heidelberg}
          </p>
          <p>
            <span className="font-semibold text-ink">Moderator:</span> {flavor.moderator}
          </p>
        </div>
      ) : null}
    </section>
  );
}

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === "string") {
      return error.detail;
    }
    return `Flavor request failed with ${error.status}.`;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Flavor request failed.";
}
