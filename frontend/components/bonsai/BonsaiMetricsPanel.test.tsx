import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { BonsaiAnalysis } from "@/lib/types";
import { BonsaiMetricsPanel } from "./BonsaiMetricsPanel";

function analysis(): BonsaiAnalysis {
  return {
    tree_id: "tree",
    node_metrics: [{
      node_id: "child", cambridge_alignment: 0.7, heidelberg_alignment: 0.41,
      alignment_gap: 0.29, parent_divergence: 0.8, sibling_divergence: 0.9,
      novelty: 0.85, corpus_resonance: 0.2, master_survivor: true,
    }],
    tree_metrics: {
      generated_node_count: 12, evaluated_node_count: 12, master_survivor_count: 8,
      cambridge_only_survivor_count: 1, heidelberg_only_survivor_count: 1,
      rejected_by_both_count: 2, maximum_master_depth: 3,
      generator_calls_made: 4, evaluator_calls_made: 24, evaluator_calls_skipped: 0,
      total_llm_calls: 28, cambridge_prune_rate: 0.25, heidelberg_prune_rate: 0.25,
      agent_disagreement_rate: 2 / 12, average_worldview_tension: 0.1,
      maximum_worldview_tension: 0.29, tension_per_llm_call: 0.01,
      average_parent_child_divergence: 0.89, minimum_parent_child_divergence: 0.73,
    },
  };
}

describe("whole-tree metrics panel", () => {
  it("shows three headlines and keeps secondary outcomes and calls in collapsed details", () => {
    const html = renderToStaticMarkup(<BonsaiMetricsPanel analysis={analysis()} isLoading={false} />);
    const [summary, details] = html.split('hidden=""');
    expect(summary).toContain("8 / 12");
    expect(summary).toContain("Pruning disagreement");
    expect(summary).toContain("17%");
    expect(summary).toContain("Largest alignment gap");
    expect(summary).toContain("0.290");
    expect(summary).toContain('aria-expanded="false"');
    expect(summary).not.toContain("LLM calls");
    expect(details).toContain("Kept by Cambridge only");
    expect(details).toContain("Kept by Heidelberg only");
    expect(details).toContain("Pruned by both");
    expect(details).toContain("LLM calls");
    expect(details).not.toContain("Kept by both");
    expect(details?.match(/<dl\b/g)).toHaveLength(1);
    expect(html).toContain("flex-wrap");
    expect(html).toContain("font-mono tabular-nums");
    expect(html).not.toContain("text-lg");
    expect(html).not.toContain("border-y");
    for (const removed of ["Master survivors", "Generated nodes", "Maximum tension",
      "Evaluator calls saved", "Cambridge pruned", "Heidelberg pruned", "parent-child divergence"]) {
      expect(html).not.toContain(removed);
    }
  });

  it("uses completed nodes as the denominator and reports pending nodes separately", () => {
    const current = analysis();
    current.tree_metrics.generated_node_count = 15;
    const html = renderToStaticMarkup(<BonsaiMetricsPanel analysis={current} isLoading />);
    expect(html).toContain("8 / 12");
    expect(html).toContain("3 pending");
    expect(html).toContain('aria-busy="true"');
  });

  it("distinguishes an unscored tree from a measured zero gap", () => {
    const empty = analysis();
    empty.node_metrics = [];
    empty.tree_metrics.generated_node_count = 0;
    empty.tree_metrics.evaluated_node_count = 0;
    empty.tree_metrics.master_survivor_count = 0;
    empty.tree_metrics.maximum_worldview_tension = 0;
    const root = renderToStaticMarkup(<BonsaiMetricsPanel analysis={empty} isLoading={false} />);
    expect(root).toContain("0 / 0");
    expect(root).not.toContain("0.000");
    expect(root).not.toContain("pending");
    const scored = analysis();
    scored.node_metrics[0].alignment_gap = 0;
    scored.tree_metrics.maximum_worldview_tension = 0;
    expect(renderToStaticMarkup(<BonsaiMetricsPanel analysis={scored} isLoading={false} />)).toContain("0.000");
    expect(renderToStaticMarkup(<BonsaiMetricsPanel analysis={null} isLoading />)).not.toContain("0 / 0");
  });
});
