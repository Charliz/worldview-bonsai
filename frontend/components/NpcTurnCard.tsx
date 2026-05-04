import { useMemo } from "react";
import type { NpcTurnPayload } from "@/lib/types";

function formatEvidenceKind(kind: string): string {
  if (kind === "artifact") {
    return "Artifact evidence";
  }
  if (kind === "native_chunk") {
    return "Native source";
  }
  if (kind === "comparative_chunk") {
    return "Comparative source";
  }
  return kind.replace("_", " ");
}

export function NpcTurnCard({ turn, index }: { turn: NpcTurnPayload; index: number }) {
  const evidenceLabels = useMemo(() => {
    const labels = new Set(turn.evidence.map((item) => formatEvidenceKind(item.kind)));
    return Array.from(labels);
  }, [turn.evidence]);

  return (
    <article className="rounded-3xl border border-black/10 bg-white/80 p-5 shadow-sm shadow-black/5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-clay">Speaker {index + 1}</p>
          <h3 className="mt-1 font-display text-2xl text-ink">{turn.display_name ?? turn.npc_id}</h3>
          {turn.pack_id ? <p className="mt-1 text-xs text-ink/50">{turn.pack_id}</p> : null}
        </div>
        <span className="rounded-full bg-sage/15 px-3 py-1 text-xs font-medium text-ink/70">{turn.npc_id}</span>
      </div>
      <p className="whitespace-pre-wrap text-base leading-8 text-ink/80">{turn.message_text}</p>
      {evidenceLabels.length > 0 ? (
        <div className="mt-5 flex flex-wrap gap-2">
          {evidenceLabels.map((label) => (
            <span key={label} className="rounded-full border border-black/10 bg-parchment px-3 py-1 text-xs text-ink/65">
              {label}
            </span>
          ))}
        </div>
      ) : null}
    </article>
  );
}
