import { describe, expect, it } from "vitest";

import { agentEvaluationSchema, bonsaiNodeSchema } from "./schemas";

const rootNode = {
  node_id: "root",
  parent_id: null,
  thesis: "A seed thesis.",
  debate_position: null,
  new_contribution: null,
  depth: 0,
};

describe("bonsaiNodeSchema", () => {
  it("accepts a root without generation metadata", () => {
    expect(bonsaiNodeSchema.safeParse(rootNode).success).toBe(true);
  });

  it("accepts a child with complete generation metadata", () => {
    expect(
      bonsaiNodeSchema.safeParse({
        ...rootNode,
        node_id: "child",
        parent_id: "root",
        debate_position: "challenges",
        new_contribution: "Offers a competing cause.",
        depth: 1,
      }).success,
    ).toBe(true);
  });

  it("rejects incomplete child generation metadata", () => {
    expect(
      bonsaiNodeSchema.safeParse({
        ...rootNode,
        node_id: "child",
        parent_id: "root",
        new_contribution: "Offers a competing cause.",
        depth: 1,
      }).success,
    ).toBe(false);
  });

  it("rejects generation metadata on a root", () => {
    expect(
      bonsaiNodeSchema.safeParse({
        ...rootNode,
        debate_position: "supports",
      }).success,
    ).toBe(false);
  });
});

describe("agentEvaluationSchema", () => {
  const evaluation = {
    agent_id: "cambridge", stance: "undecided", decision: "keep",
    alignment_score: 0, corpus_resonance: 0, candidate_basis: "",
    grounding_corrected: false, reason: "Unresolved",
  };
  it("keeps undecided separate from support", () => {
    expect(agentEvaluationSchema.parse(evaluation).stance).toBe("undecided");
  });
  it("rejects a verdict or score inconsistent with the stance", () => {
    expect(agentEvaluationSchema.safeParse({ ...evaluation, decision: "prune" }).success).toBe(false);
    expect(agentEvaluationSchema.safeParse({ ...evaluation, alignment_score: 1 }).success).toBe(false);
  });
  it("requires a quote for support and opposition", () => {
    expect(agentEvaluationSchema.safeParse({ ...evaluation, stance: "oppose", decision: "prune", alignment_score: -1 }).success).toBe(false);
    expect(agentEvaluationSchema.safeParse({ ...evaluation, stance: "support", alignment_score: 1, candidate_basis: "Claim" }).success).toBe(true);
  });
  it("allows an unscored skipped evaluation only", () => {
    const skipped = { ...evaluation, decision: "skipped", stance: null, alignment_score: null, corpus_resonance: null };
    expect(agentEvaluationSchema.safeParse(skipped).success).toBe(true);
    expect(agentEvaluationSchema.safeParse({ ...skipped, stance: "undecided" }).success).toBe(false);
  });
});
