import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { NodeMetricsView } from "./NodeMetricsView";
import { PolicyRankingView } from "./PolicyRankingView";

vi.mock("./tooltips", () => ({
  Tooltip: ({ label, children }: { label: React.ReactNode; children: React.ReactNode }) => (
    <>{children}<span role="tooltip">{label}</span></>
  ),
}));

describe("weighted metric presentation", () => {
  it("shows weighted alignment and a single gap metric", () => {
    const html = renderToStaticMarkup(<NodeMetricsView isRoot={false} metrics={{
      node_id: "node", cambridge_alignment: 0.554, heidelberg_alignment: 0,
      alignment_gap: 0.554, parent_divergence: 0.7, sibling_divergence: 0.8,
      novelty: 0.75, corpus_resonance: 0.2, master_survivor: true,
    }} />);
    expect(html).toContain("Cambridge alignment");
    expect(html).toContain("Heidelberg alignment");
    expect(html).toContain("0.554");
    expect(html).toContain("0.000");
    expect(html).toContain("Alignment gap");
    expect(html).not.toContain("Global tension");
    expect(html).toContain("Word differences between this thesis and its parent.");
    expect(html).toContain("Word differences between this thesis and its most similar sibling.");
    expect(html).toContain("Retained by both NPCs. Each may support the thesis or remain undecided.");
  });

  it("explains policy priorities while preserving formulas and node calculations", () => {
    for (const policy of ["tension_first", "greedy_tension", "consensus_first"] as const) {
      const html = renderToStaticMarkup(<PolicyRankingView context={{
        policy, score: 0.291, status: "available", snapshot: null,
        components: { alignment_gap: 0.078, shared_alignment: 0.6, novelty: 0.916, corpus_resonance: 0.1 },
      }} />);
      expect(html).toContain(policy === "consensus_first"
        ? "Prioritizes branches with stronger alignment from both NPCs"
        : "Prioritizes branches with larger alignment gaps");
      expect(html).toContain("branch novelty");
      expect(html).toContain("This node");
      expect(html).toContain("0.291");
      expect(html).not.toContain("Alignment gap is the difference");
      if (policy === "consensus_first") {
        expect(html).toContain("Shared alignment = the lower NPC alignment score.");
      }
    }
  });

  it("separates missing priority from zero and labels history", () => {
    const context = {
      policy: "tension_first" as const, score: null, status: "available" as const,
      components: null, snapshot: null,
    };
    const missing = renderToStaticMarkup(<PolicyRankingView context={context} />);
    expect(missing).toContain("Tension priority");
    expect(missing).toContain("Not scored");
    expect(missing).toContain("Scored branches rank first");
    const selected = renderToStaticMarkup(<PolicyRankingView context={{
      ...context, score: 0, status: "selected", snapshot: "selected",
    }} />);
    expect(selected).toContain("Priority when selected");
    expect(selected).toContain("0.000");
    expect(selected).not.toContain("Not scored");
    const root = renderToStaticMarkup(<NodeMetricsView isRoot metrics={null} />);
    expect(root).toContain("Unscored");
    expect(root).toContain("Seed");
  });
});
