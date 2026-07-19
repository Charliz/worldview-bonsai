import { z } from "zod";

export const periodHintSchema = z.enum(["mid_19c", "late_19c", "early_20c"]);

export const sessionCreateRequestSchema = z.object({
  npc_ids: z.array(z.string()).optional(),
  period_hint: periodHintSchema.nullish(),
});

export const sessionCreateResponseSchema = z.object({
  session_id: z.string(),
  npc_ids: z.array(z.string()),
  period_hint: periodHintSchema.nullable().optional(),
});

export const artifactSummarySchema = z.object({
  id: z.string(),
  pack_id: z.string(),
  title: z.string(),
  teaser: z.string(),
  tags: z.array(z.string()),
});

export const sessionArtifactsResponseSchema = z.object({
  session_id: z.string(),
  artifacts: z.array(artifactSummarySchema),
});

export const evaluationDecisionSchema = z.enum(["keep", "prune", "skipped"]);
export const bonsaiEvaluationStatusSchema = z.enum(["idle", "evaluating", "complete", "failed"]);
export const generatorStatusSchema = z.enum(["success", "anachronism_error"]);

export const ruleScoreValueSchema = z.union([z.literal(-1), z.literal(0), z.literal(1)]);

export const agentRuleScoreSchema = z.object({
  rule: z.string(),
  score: ruleScoreValueSchema,
  reason: z.string(),
});

export const agentEvaluationSchema = z.object({
  agent_id: z.enum(["cambridge", "heidelberg"]),
  decision: evaluationDecisionSchema,
  alignment_score: z.number().min(-1).max(1).nullable(),
  rule_scores: z.array(agentRuleScoreSchema),
  corpus_resonance: z.number().min(0).max(1).nullable(),
  reason: z.string(),
});

export const nodeEvaluationsSchema = z.object({
  cambridge: agentEvaluationSchema.nullable().optional(),
  heidelberg: agentEvaluationSchema.nullable().optional(),
});

export const bonsaiNodeSchema = z.object({
  node_id: z.string(),
  parent_id: z.string().nullable().optional(),
  thesis: z.string(),
  bm25_keywords: z.array(z.string()).default([]),
  depth: z.number(),
  children_ids: z.array(z.string()).default([]),
  evaluations: nodeEvaluationsSchema.default({}),
});

export const bonsaiEdgeSchema = z.object({
  source: z.string(),
  target: z.string(),
});

export const bonsaiTreeSchema = z.object({
  tree_id: z.string(),
  session_id: z.string(),
  root_node_id: z.string(),
  nodes: z.array(bonsaiNodeSchema),
  edges: z.array(bonsaiEdgeSchema),
  evaluation_status: bonsaiEvaluationStatusSchema,
  evaluation_errors: z.array(z.string()).default([]),
});

export const bonsaiTreeCreateRequestSchema = z.object({
  seed_thesis: z.string().min(1),
});

export const bonsaiGrowResponseSchema = z.object({
  tree: bonsaiTreeSchema,
  created_node_ids: z.array(z.string()),
  status: generatorStatusSchema.default("success"),
  error_message: z.string().nullable().optional(),
});

export const flavorResponseSchema = z.object({
  cambridge: z.string(),
  heidelberg: z.string(),
  moderator: z.string(),
});
