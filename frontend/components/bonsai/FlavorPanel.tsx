"use client";

import { useState } from "react";
import { ApiError } from "@/lib/api";
import { readNodeFlavor } from "@/lib/bonsaiApi";
import type { FlavorResponse } from "@/lib/types";

type FlavorPanelProps = {
  sessionId: string | null;
  treeId: string | null;
  nodeId: string;
};

export function FlavorPanel({ sessionId, treeId, nodeId }: FlavorPanelProps) {
  const [flavor, setFlavor] = useState<FlavorResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleReadDebate() {
    if (!sessionId || !treeId) {
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      setFlavor(await readNodeFlavor(sessionId, treeId, nodeId));
    } catch (nextError) {
      setError(formatError(nextError));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="rounded-md border border-black/10 bg-white p-3">
      <button
        type="button"
        onClick={handleReadDebate}
        disabled={isLoading || !sessionId || !treeId}
        className="rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-semibold text-ink transition hover:border-ink/40 disabled:cursor-not-allowed disabled:text-ink/35"
      >
        {isLoading ? "Reading..." : "Read Full Debate"}
      </button>
      {error ? <p className="mt-3 text-sm leading-6 text-red-700">{error}</p> : null}
      {flavor ? (
        <div className="mt-4 space-y-3 text-sm leading-6 text-ink/75">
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
    </div>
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
