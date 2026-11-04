import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AgentEvaluationSummary } from "./AgentEvaluationSummary";
import { AgentEvaluationView } from "./AgentEvaluationView";

describe("NPC judgments", () => {
  it("shows each stance rather than treating every survivor as support", () => {
    for (const stance of ["support", "undecided", "oppose"] as const) {
      const evaluation = {
        agent_id: "cambridge" as const,
        decision: stance === "oppose" ? "prune" as const : "keep" as const,
        stance, alignment_score: stance === "support" ? 1 : stance === "oppose" ? -1 : 0,
        candidate_basis: "An inspectable claim", grounding_corrected: false,
        corpus_resonance: 0, reason: "A clear explanation",
        worldview_alignment: null, principle_coverage: 0,
        principle_annotation: { redundancies: [], readings:
          Object.fromEntries(Array.from({ length: 8 }, (_, i) => [`P0${i + 1}`, 0 as const])) },
      };
      const summary = renderToStaticMarkup(<AgentEvaluationSummary agentName="Cambridge" evaluation={evaluation} />);
      expect(summary).toContain(stance);
      expect(summary).toContain("A clear explanation");
      const detail = renderToStaticMarkup(<AgentEvaluationView agentName="Cambridge" evaluation={evaluation} />);
      expect(detail).toContain("An inspectable claim");
      expect(detail).toContain("NPC interpretation");
      expect(detail).toContain('aria-label="Explain alignment"');
      expect(detail).not.toContain("Semantic Precision");
    }
  });
});
