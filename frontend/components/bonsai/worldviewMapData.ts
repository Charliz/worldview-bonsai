import type { AgentEvaluation, BonsaiTree } from "@/lib/types";
import { computeHiddenNodeIds, type LensState } from "./visibility";

type MapEntry = {
  id: string;
  thesis: string;
  cambridge: AgentEvaluation["stance"];
  heidelberg: AgentEvaluation["stance"];
  split: boolean;
};

export type MapGroup = { x: number; y: number; entries: MapEntry[] };

export function overlappingGroups(groups: MapGroup[], anchor: MapGroup, plot: { width: number; height: number }, targetSize: number) {
  return groups.filter(g => Math.abs(g.x - anchor.x) * plot.width < targetSize
    && Math.abs(g.y - anchor.y) * plot.height < targetSize);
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
      id: node.node_id, thesis: node.thesis, cambridge: cambridge.stance,
      heidelberg: heidelberg.stance, split: cambridge.decision !== heidelberg.decision,
    });
    groups.set(key, group);
    plotted++;
  }
  return { groups: [...groups.values()], plotted, total };
}
