import { z } from "zod";
import { bonsaiExperimentSchema, bonsaiTreeSchema, flavorResponseSchema } from "../../lib/schemas";

export function readRecording(raw: {
  experiment: { trace: { created_node_ids: string[] }[] };
  tree: object;
  debates: unknown;
}) {
  const tree = bonsaiTreeSchema.parse({ ...raw.tree, session_id: "recording" });
  const nodes = new Map(tree.nodes.map(node => [node.node_id, node]));
  const experiment = bonsaiExperimentSchema.parse({
    ...raw.experiment, session_id: "recording",
    trace: raw.experiment.trace.map(step => ({
      ...step, created_nodes: step.created_node_ids.map(id => ({ ...nodes.get(id), children_ids: [] })),
    })),
  });
  const debates = z.record(flavorResponseSchema).parse(raw.debates);
  return { experiment, tree, debates };
}

export type Recording = ReturnType<typeof readRecording>;

export function frameAt({ experiment, tree }: Recording, step: number) {
  const final = experiment.final_analysis;
  if (step === experiment.trace.length) return { experiment, tree, analysis: final };
  const trace = experiment.trace.slice(0, step);
  const ids = new Set([tree.root_node_id, ...trace.flatMap(s => s.created_node_ids)]);
  const last = trace.at(-1);
  const next = experiment.trace[step];
  return {
    experiment: {
      ...experiment, trace, generated_node_count: ids.size - 1, status: "sprouting" as const,
      active_selection: next.selection, next_choice: null,
      stop_reason: null, final_analysis: null,
    },
    tree: {
      ...tree,
      growth_operation: next.selection.node_id ? {
        operation_id: `replay-${next.step_index}`, parent_id: next.selection.node_id,
        node_ids: next.created_node_ids, status: "generating" as const,
        completed: 0, total: next.created_node_ids.length, agent_status: {}, error: null,
      } : null,
      nodes: tree.nodes.filter(n => ids.has(n.node_id)).map(n => ({
        ...n, children_ids: n.children_ids.filter(id => ids.has(id)),
      })), edges: tree.edges.filter(e => ids.has(e.target)),
    },
    analysis: last && final ? {
      ...final, node_metrics: final.node_metrics.filter(n => ids.has(n.node_id)), tree_metrics: last.tree_metrics,
    } : null,
  };
}
