import type { BonsaiTree } from "@/lib/types";
import { computeHiddenNodeIds, type LensState } from "./visibility";

type MapEntry = {
  x: number;
  y: number;
  id: string;
  thesis: string;
  outcome: string;
  split: boolean;
};

export type MapGroup = { x: number; y: number; entries: MapEntry[] };

export function groupVisibleMarkers(groups: MapGroup[], width: number) {
  if (width <= 0) return groups;
  const visible: MapGroup[] = [];
  for (const group of groups) {
    let marker = group;
    // Merging two dots creates a wider badge; check its footprint again.
    for (;;) {
      const index = visible.findIndex(other =>
        Math.hypot(other.x - marker.x, other.y - marker.y) * width <
        (other.entries.length > 1 ? 10 : 5) + (marker.entries.length > 1 ? 10 : 5));
      if (index < 0) break;
      const [other] = visible.splice(index, 1);
      const entries = [...other.entries, ...marker.entries];
      marker = {
        x: entries.reduce((sum, entry) => sum + entry.x, 0) / entries.length,
        y: entries.reduce((sum, entry) => sum + entry.y, 0) / entries.length,
        entries,
      };
    }
    visible.push(marker);
  }
  return visible;
}

export function worldviewMapData(tree: BonsaiTree, lenses: LensState, revealed: ReadonlySet<string>) {
  const hidden = computeHiddenNodeIds(tree, lenses, revealed);
  const groups = new Map<string, MapGroup>();
  let total = 0;
  let plotted = 0;
  for (const node of tree.nodes) {
    if (node.node_id === tree.root_node_id || hidden.has(node.node_id) || !revealed.has(node.node_id)) continue;
    total++;
    const { cambridge, heidelberg } = node.evaluations ?? {};
    const x = cambridge?.worldview_alignment;
    const y = heidelberg?.worldview_alignment;
    if (!cambridge || !heidelberg || x == null || y == null) continue;
    const key = `${x}:${y}`;
    const group = groups.get(key) ?? { x, y, entries: [] };
    group.entries.push({
      id: node.node_id, thesis: node.thesis, x, y, split: cambridge.decision !== heidelberg.decision,
      outcome: cambridge.decision === heidelberg.decision
        ? (cambridge.decision === "keep" ? "Both kept" : "Both pruned")
        : (cambridge.decision === "keep" ? "Cambridge kept · Heidelberg pruned" : "Cambridge pruned · Heidelberg kept"),
    });
    groups.set(key, group);
    plotted++;
  }
  return { groups: [...groups.values()], plotted, total };
}
