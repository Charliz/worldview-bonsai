import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { BonsaiExperiment } from "@/lib/types";
import { ExperimentProgress } from "./ExperimentProgress";

const experiment: BonsaiExperiment = {
  experiment_id: "experiment", session_id: "session", tree_id: "tree",
  seed_thesis: "Shared standards matter.", policy: "tension_first", node_budget: 12,
  status: "sprouting", generated_node_count: 3, active_selection: null,
  trace: [], next_choice: null, final_analysis: null, stop_reason: null, error: null,
};

function render(value: BonsaiExperiment | null, startingBudget?: number) {
  return renderToStaticMarkup(<ExperimentProgress experiment={value} startingBudget={startingBudget} tree={null}
    selectedNodeId={null} onSelectNode={() => {}} />);
}

describe("ExperimentProgress", () => {
  it("shows the same preparing header before and after the first response", () => {
    expect(render(null, 12)).toBe(render({ ...experiment, status: "pending", generated_node_count: 0 }));
    expect(render(null, 12)).toContain('aria-label="Policy growth sequence"');
  });

  it("keeps branch selection out of the generating header", () => {
    const html = render({ ...experiment, active_selection: {
      policy: experiment.policy, tree_id: "tree", node_id: "child", frontier_size: 1,
      reason: "Only eligible branch.", priority_score: null, components: null, ranked_candidates: [],
    } });
    expect(html.split("<nav")[0]).toBe(render(experiment).split("<nav")[0]);
    expect(html).toContain('aria-current="step"');
    expect(html).toContain("Generating");
    expect(html).not.toContain("animate-pulse");
  });

  it.each(["pending", "sprouting", "evaluating"] as const)("keeps activity visible during %s", (status) => {
    const html = render({ ...experiment, status });
    expect(html).toContain('data-running="true"');
    expect(html).toContain('data-waiting="false"');
    expect(html).toContain('style="width:25%"');
    expect(html).toContain('role="progressbar"');
    expect(html).toContain('aria-valuenow="3"');
    expect(html).toContain('aria-valuemax="12"');
  });

  it.each(["complete", "failed"] as const)("stops activity when %s", (status) => {
    const html = render({ ...experiment, status });
    expect(html).toContain('data-running="false"');
    expect(html).toContain('data-waiting="false"');
    expect(html).not.toContain("animate-pulse");
    expect(html).toContain('style="width:25%"');
  });

  it("does not invent progress before generation or stop activity during final evaluation", () => {
    expect(render({ ...experiment, status: "pending", generated_node_count: 0 }))
      .toContain('style="width:0%"');
    const html = render({ ...experiment, status: "evaluating", generated_node_count: 12 });
    expect(html).toContain('style="width:100%"');
    expect(html).toContain('data-running="true"');
    expect(html).toContain('aria-valuetext="Evaluating: 12 of 12 nodes"');
  });

  it("renders nothing without an experiment", () => {
    expect(render(null)).toBe("");
  });

  it.each(["pending", "sprouting", "evaluating", "complete", "failed"] as const)(
    "animates the empty gray track only while active: %s", (status) => {
      const html = render({ ...experiment, status, generated_node_count: 0 });
      const active = status !== "complete" && status !== "failed";
      expect(html).toContain(`data-waiting="${active}"`);
      expect(html).toContain('style="width:0%"');
      expect(html).toContain('aria-valuenow="0"');
    },
  );
});
