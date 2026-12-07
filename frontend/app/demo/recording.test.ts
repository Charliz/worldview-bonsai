import { describe, expect, it } from "vitest";
import { readRecording, frameAt } from "./recording";
import { growthPlaceholders } from "../../components/bonsai/growthPlaceholders";
import consensus from "./recordings/consensus_first.json";
import breadth from "./recordings/breadth_first.json";
import tension from "./recordings/tension_first.json";
import greedy from "./recordings/greedy_tension.json";

describe.each([consensus, breadth, tension, greedy])("$experiment.policy recording", raw => {
  it("reveals only recorded children, with matching metrics and debates", () => {
    const r = readRecording(raw);
    const { trace } = r.experiment;
    const ids = new Set([r.tree.root_node_id]);
    for (let i = 0; i <= trace.length; i++) {
      const frame = frameAt(r, i);
      expect(new Set(frame.tree.nodes.map(n => n.node_id))).toEqual(ids);
      expect(frame.tree.nodes.flatMap(n => n.children_ids).every(id => ids.has(id))).toBe(true);
      expect(frame.tree.edges.every(e => ids.has(e.source) && ids.has(e.target))).toBe(true);
      expect(frame.experiment.generated_node_count).toBe(ids.size - 1);
      const pending = growthPlaceholders(frame.tree, new Set());
      expect(pending.edges.map(edge => edge.target)).toEqual(trace[i]?.created_node_ids ?? []);
      expect(pending.edges.every(edge => edge.animated && edge.source === trace[i].selection.node_id)).toBe(true);
      if (i > 0) expect(frame.analysis?.tree_metrics).toEqual(trace[i - 1].tree_metrics);
      if (i < trace.length) {
        expect(ids.has(trace[i].selection.node_id!)).toBe(true);
        trace[i].created_node_ids.forEach(id => ids.add(id));
      }
    }
    ids.delete(r.tree.root_node_id);
    expect(new Set(Object.keys(r.debates))).toEqual(ids);
    expect(Object.values(r.debates).every(d => Object.values(d).every(text => text.trim()))).toBe(true);
  });
});
