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
export const debatePositionSchema = z.enum(["supports", "challenges", "qualifies"]);

export const evaluationStanceSchema = z.enum(["support", "undecided", "oppose"]);

const principleIdsByAgent = {
  cambridge: ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"],
  heidelberg: ["P09", "P10", "P11", "P12", "P05", "P13", "P14", "P15"],
};

export const principleAnnotationSchema = z.object({
  readings: z.record(z.string(), z.union([z.literal(-1), z.literal(0), z.literal(1)]))
    .refine((readings) => Object.keys(readings).length === 8
      && Object.values(principleIdsByAgent).some((ids) => ids.every((id) => id in readings)),
    "Expected eight NPC principle IDs"),
  redundancies: z.array(z.object({
    principles: z.array(z.string()).min(2).max(8),
    reason: z.string().min(1).max(240),
  }).strict()).max(4),
}).strict();

export const agentEvaluationSchema = z.object({
  agent_id: z.enum(["cambridge", "heidelberg"]),
  decision: evaluationDecisionSchema,
  alignment_score: z.number().min(-1).max(1).nullable(),
  principle_annotation: principleAnnotationSchema.nullable(),
  worldview_alignment: z.number().min(0).max(1).nullable(),
  principle_coverage: z.number().min(0).max(1).nullable(),
  stance: evaluationStanceSchema.nullable(),
  candidate_basis: z.string(),
  grounding_corrected: z.boolean(),
  corpus_resonance: z.number().min(0).max(1).nullable(),
  reason: z.string(),
}).strict().superRefine((evaluation, context) => {
  const annotation = evaluation.principle_annotation;
  if (annotation
      && !principleIdsByAgent[evaluation.agent_id].every((id) => id in annotation.readings)) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: "Principles do not match the NPC" });
  }
  const scores = { support: 1, undecided: 0, oppose: -1 };
  const invalid = evaluation.decision === "skipped"
    ? evaluation.stance !== null || evaluation.alignment_score !== null || evaluation.corpus_resonance !== null || evaluation.candidate_basis !== "" || evaluation.grounding_corrected
      || evaluation.principle_annotation !== null || evaluation.worldview_alignment !== null || evaluation.principle_coverage !== null
    : evaluation.stance === null || evaluation.corpus_resonance === null
      || evaluation.principle_annotation === null || evaluation.principle_coverage === null
      || (evaluation.worldview_alignment === null) !== (evaluation.principle_coverage === 0)
      || evaluation.alignment_score !== scores[evaluation.stance]
      || evaluation.decision !== (evaluation.stance === "oppose" ? "prune" : "keep")
      || (evaluation.stance !== "undecided" && !evaluation.candidate_basis.trim())
      || (evaluation.grounding_corrected && evaluation.stance !== "undecided");
  if (invalid) context.addIssue({ code: z.ZodIssueCode.custom, message: "Evaluation does not match its stance" });
});

export const nodeEvaluationsSchema = z.object({
  cambridge: agentEvaluationSchema.nullable().optional(),
  heidelberg: agentEvaluationSchema.nullable().optional(),
});

export const bonsaiNodeSchema = z.object({
  node_id: z.string(),
  parent_id: z.string().nullable(),
  thesis: z.string(),
  debate_position: debatePositionSchema.nullable(),
  new_contribution: z.string().nullable(),
  bm25_keywords: z.array(z.string()).default([]),
  depth: z.number(),
  children_ids: z.array(z.string()).default([]),
  evaluations: nodeEvaluationsSchema.default({}),
}).superRefine((node, context) => {
  const metadata = [node.debate_position, node.new_contribution];
  const hasMetadata = metadata.some((value) => value !== null);
  const hasMissingMetadata = metadata.some((value) => value === null);

  if (node.parent_id === null && hasMetadata) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      message: "Root nodes cannot contain generation metadata",
    });
  } else if (node.parent_id !== null && hasMissingMetadata) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      message: "Child nodes require debate position and new contribution",
    });
  }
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
  growth_operation: z.object({
    operation_id: z.string(),
    parent_id: z.string(),
    node_ids: z.array(z.string()).length(3),
    status: z.enum(["generating", "evaluating", "complete", "failed"]),
    completed: z.number().int().nonnegative(),
    total: z.number().int().nonnegative(),
    agent_status: z.record(z.enum(["cambridge", "heidelberg"]), z.enum(["evaluating", "complete", "skipped", "failed"])).default({}),
    error: z.string().nullable(),
  }).nullable().optional(),
});

export const bonsaiTreeCreateRequestSchema = z.object({
  seed_thesis: z.string().min(1),
});

export const bonsaiNodeMetricsSchema = z.object({
  node_id: z.string(),
  cambridge_alignment: z.number().min(-1).max(1).nullable(),
  heidelberg_alignment: z.number().min(-1).max(1).nullable(),
  alignment_gap: z.number().min(0).max(2).nullable(),
  worldview_tension: z.number().min(0).max(1).nullable(),
  parent_divergence: z.number().min(0).max(1),
  sibling_divergence: z.number().min(0).max(1),
  novelty: z.number().min(0).max(1),
  corpus_resonance: z.number().min(0).max(1).nullable(),
  master_survivor: z.boolean(),
});

export const bonsaiTreeMetricsSchema = z.object({
  generated_node_count: z.number().int().nonnegative(),
  evaluated_node_count: z.number().int().nonnegative(),
  master_survivor_count: z.number().int().nonnegative(),
  cambridge_only_survivor_count: z.number().int().nonnegative(),
  heidelberg_only_survivor_count: z.number().int().nonnegative(),
  rejected_by_both_count: z.number().int().nonnegative(),
  maximum_master_depth: z.number().int().nonnegative(),
  generator_calls_made: z.number().int().nonnegative(),
  evaluator_calls_made: z.number().int().nonnegative(),
  evaluator_calls_skipped: z.number().int().nonnegative(),
  total_llm_calls: z.number().int().nonnegative(),
  cambridge_prune_rate: z.number().min(0).max(1),
  heidelberg_prune_rate: z.number().min(0).max(1),
  agent_disagreement_rate: z.number().min(0).max(1),
  average_worldview_tension: z.number().min(0).max(1),
  maximum_worldview_tension: z.number().min(0).max(1),
  tension_per_llm_call: z.number().nonnegative(),
  average_parent_child_divergence: z.number().min(0).max(1).nullable(),
  minimum_parent_child_divergence: z.number().min(0).max(1).nullable(),
});

export const bonsaiAnalysisSchema = z.object({
  tree_id: z.string(),
  node_metrics: z.array(bonsaiNodeMetricsSchema),
  tree_metrics: bonsaiTreeMetricsSchema,
});

export const bonsaiSearchPolicySchema = z.enum([
  "breadth_first",
  "tension_first",
  "consensus_first",
  "greedy_tension",
]);

export const bonsaiSearchScoreComponentsSchema = z.object({
  master_frontier_tension: z.number().min(0).max(1),
  average_alignment: z.number().min(-1).max(1),
  shared_alignment: z.number().min(0).max(1),
  novelty: z.number().min(0).max(1),
  corpus_resonance: z.number().min(0).max(1),
});

export const bonsaiSearchCandidateScoreSchema = z.object({
  node_id: z.string(),
  depth: z.number().int().nonnegative(),
  priority_score: z.number().min(0).max(1).nullable(),
  components: bonsaiSearchScoreComponentsSchema.nullable(),
});

export const bonsaiSearchSuggestionSchema = z.object({
  tree_id: z.string(),
  policy: bonsaiSearchPolicySchema,
  node_id: z.string().nullable(),
  frontier_size: z.number().int().nonnegative(),
  priority_score: z.number().min(0).max(1).nullable(),
  components: bonsaiSearchScoreComponentsSchema.nullable(),
  ranked_candidates: z.array(bonsaiSearchCandidateScoreSchema).default([]),
  reason: z.string(),
});

export const bonsaiExperimentStatusSchema = z.enum([
  "pending",
  "sprouting",
  "evaluating",
  "complete",
  "failed",
]);

export const bonsaiExperimentStopReasonSchema = z.enum([
  "budget_exhausted",
  "frontier_exhausted",
  "lineage_exhausted",
]);

export const bonsaiExperimentCreateRequestSchema = z.object({
  seed_thesis: z.string().trim().min(1),
  policy: bonsaiSearchPolicySchema,
  node_budget: z.number().int().min(3).refine((value) => value % 3 === 0, {
    message: "Node budget must be a multiple of three.",
  }),
});

export const bonsaiExperimentTraceStepSchema = z.object({
  step_index: z.number().int().positive(),
  selection: bonsaiSearchSuggestionSchema,
  created_node_ids: z.array(z.string()).length(3),
  created_nodes: z.array(bonsaiNodeSchema).length(3),
  tree_metrics: bonsaiTreeMetricsSchema,
});

export const bonsaiExperimentSchema = z.object({
  experiment_id: z.string(),
  session_id: z.string(),
  tree_id: z.string(),
  seed_thesis: z.string(),
  policy: bonsaiSearchPolicySchema,
  node_budget: z.number().int().min(3),
  status: bonsaiExperimentStatusSchema,
  generated_node_count: z.number().int().nonnegative(),
  active_selection: bonsaiSearchSuggestionSchema.nullable(),
  trace: z.array(bonsaiExperimentTraceStepSchema),
  next_choice: bonsaiSearchSuggestionSchema.nullable().default(null),
  final_analysis: bonsaiAnalysisSchema.nullable(),
  stop_reason: bonsaiExperimentStopReasonSchema.nullable(),
  error: z.string().nullable(),
});

export const flavorResponseSchema = z.object({
  cambridge: z.string(),
  heidelberg: z.string(),
  moderator: z.string(),
});
