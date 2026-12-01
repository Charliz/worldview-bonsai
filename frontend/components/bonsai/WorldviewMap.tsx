"use client";

import { useEffect, useRef, useState } from "react";
import type { BonsaiTree } from "@/lib/types";
import type { LensState } from "./visibility";
import { Tooltip } from "./tooltips";
import { groupVisibleMarkers, worldviewMapData, type MapGroup } from "./worldviewMapData";

const ticks = [0, 0.25, 0.5, 0.75, 1];

export function WorldviewMap({ tree, lenses, revealed, selectedId, onSelect }: {
  tree: BonsaiTree;
  lenses: LensState;
  revealed: ReadonlySet<string>;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const { groups: coordinates, plotted, total } = worldviewMapData(tree, lenses, revealed);
  const plotRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const hasPoints = plotted > 0;
  useEffect(() => {
    const plot = plotRef.current;
    if (!plot) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(plot);
    return () => observer.disconnect();
  }, [hasPoints]);
  const groups = groupVisibleMarkers(coordinates, width);
  const [chooserId, setChooser] = useState<string | null>(null);
  const chooser = groups.find(g => g.entries.length > 1 && g.entries.some(e => e.id === chooserId));
  const chooserRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const choices = chooser?.entries ?? [];
  useEffect(() => {
    if (!chooserId) return;
    chooserRef.current?.querySelector("button")?.focus({ preventScroll: true });
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && !chooserRef.current?.contains(event.target) && !triggerRef.current?.contains(event.target)) {
        setChooser(null);
      }
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [chooserId]);
  function inspect(group: MapGroup, trigger: HTMLButtonElement) {
    const ids = group.entries.map(e => e.id);
    triggerRef.current = trigger;
    if (ids.length > 1) {
      setChooser(ids[0]);
    } else {
      setChooser(null);
      onSelect(group.entries[0].id);
    }
  }
  return (
    <section aria-label="Worldview map" className={`flex min-w-0 flex-auto flex-col rounded-md border border-separator bg-white p-4 ${hasPoints ? "" : "min-h-[12rem]"}`}>
      <div className="mx-auto flex w-full max-w-[42rem] flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="flex items-center gap-2"><i aria-hidden className="h-2 w-2 rounded-full bg-ink/70" />Same pruning decision</span>
          <span className="flex items-center gap-2"><i aria-hidden className="h-2 w-2 rotate-45 bg-tree" />One kept, one pruned</span>
          <span className="flex items-center gap-2"><i aria-hidden className="w-4 border-t border-dashed border-ink/55" />Equal alignment</span>
        </div>
        <span className="tabular-nums">
          {plotted} plotted{total > plotted && <> · <Tooltip label="The map needs a score from both NPCs. An NPC may have stopped following this branch earlier, or the thesis may take no clear position for or against any of that NPC’s principles.">
            <button type="button" className="cursor-help underline decoration-dotted underline-offset-4">{total - plotted} missing a score</button>
          </Tooltip></>}
        </span>
      </div>
      {plotted === 0 ? (
        <p className="m-auto px-4 text-center text-sm text-muted">No revealed nodes with both alignment scores in this lens yet.</p>
      ) : (
        <div className="ml-9 mr-4 mb-12 mt-12 grid min-h-[min(15rem,60vw)] flex-auto place-items-center [container-type:size]">
          <div ref={plotRef} className="relative aspect-square w-[min(100cqw,100cqh)] border-b border-l border-ink/40">
            <p className="absolute bottom-full left-0 mb-3 text-xs font-semibold text-muted">Heidelberg alignment</p>
            <svg aria-hidden="true" viewBox="0 0 100 100" className="absolute inset-0 h-full w-full" fill="none">
              {ticks.slice(1).map(t => <path key={t} d={`M${100*t} 0v100 M0 ${100*(1-t)}h100`} className="stroke-separator opacity-60" vectorEffect="non-scaling-stroke" />)}
              <path d="M0 100L100 0" className="stroke-ink/45" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
            </svg>
            {ticks.map(t => (
              <div key={t} aria-hidden="true" className="pointer-events-none text-[11px] tabular-nums text-muted">
                <span className="absolute right-full mr-2 translate-y-1/2" style={{ bottom: `${100*t}%` }}>{t}</span>
                <span className="absolute top-full mt-2 -translate-x-1/2" style={{ left: `${100*t}%` }}>{t}</span>
              </div>
            ))}
            <p className="absolute right-0 top-full mt-7 text-xs font-semibold text-muted">Cambridge alignment</p>
            {groups.map(group => {
              const { x, y, entries } = group;
              const key = `${x}:${y}`;
              const first = entries[0];
              const grouped = entries.length > 1;
              const selected = entries.some(e => e.id === selectedId);
              const summary = grouped ? `${entries.length} overlapping theses · Choose one` : first.thesis;
              const scores = `Cambridge ${x.toFixed(3)} · Heidelberg ${y.toFixed(3)}`;
              return (
                <div key={key} className="absolute flex -translate-x-1/2 translate-y-1/2 focus-within:z-10 hover:z-10" style={{ left: `${100*x}%`, bottom: `${100*y}%` }}>
                  <Tooltip label={chooser ? null : <span><span className="line-clamp-3">{summary}</span>{!grouped && <><strong className="mt-1 block">{first.outcome}</strong>{scores}</>}</span>}>
                    <button type="button" aria-label={grouped ? summary : `${summary} · ${first.outcome} · ${scores}`} aria-pressed={selected}
                      className="grid h-6 w-6 place-items-center rounded-full focus-visible:outline-focus"
                      onClick={event => inspect(group, event.currentTarget)}>
                      <span className={[
                        grouped ? "grid h-5 min-w-5 place-items-center rounded-full border border-ink/50 bg-white px-1 text-xs font-semibold"
                          : first.split ? "h-2.5 w-2.5 rotate-45 bg-tree" : "h-2.5 w-2.5 rounded-full bg-ink/70",
                        selected ? "ring-2 ring-focus ring-offset-2" : "",
                      ].join(" ")}>{grouped ? entries.length : null}</span>
                    </button>
                  </Tooltip>
                </div>
              );
            })}
            {chooser && choices.length > 0 && (
              <div ref={chooserRef} role="dialog" aria-label={`Choose a thesis (${choices.length})`}
                className="absolute z-20 w-72 max-w-full overflow-y-auto overscroll-contain rounded-md border border-separator bg-white p-1 shadow-md"
                style={{
                  left: `clamp(0px, calc(${chooser.x * 100}% - 9rem), max(0px, 100% - 18rem))`,
                  [chooser.y >= 0.5 ? "top" : "bottom"]: `calc(${100 * Math.min(chooser.y, 1 - chooser.y)}% + 14px)`,
                  maxHeight: `min(16rem, calc(${100 * Math.max(chooser.y, 1 - chooser.y)}% - 14px))`,
                }}
                onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setChooser(null); }}
                onKeyDown={e => {
                  if (e.key === "Escape") {
                    e.stopPropagation();
                    setChooser(null);
                    triggerRef.current?.focus({ preventScroll: true });
                  }
                }}>
                <p className="px-2 py-1.5 text-xs font-semibold text-muted">Choose a thesis ({choices.length})</p>
                {choices.map(entry => (
                  <button key={entry.id} type="button" aria-pressed={entry.id === selectedId}
                    onClick={() => {
                      setChooser(null);
                      triggerRef.current?.focus({ preventScroll: true });
                      onSelect(entry.id);
                    }}
                    className="block w-full rounded-sm px-2 py-2 text-left text-sm hover:bg-surface-muted focus-visible:outline-focus aria-pressed:bg-surface-muted">
                    <span className="line-clamp-2">{entry.thesis}</span>
                    <span className="mt-1 flex items-center gap-2 text-xs tabular-nums text-muted">
                      <i aria-label={entry.outcome} role="img"
                        className={entry.split ? "h-2 w-2 rotate-45 bg-tree" : "h-2 w-2 rounded-full bg-ink/70"} />
                      Cambridge {entry.x.toFixed(3)} · Heidelberg {entry.y.toFixed(3)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
