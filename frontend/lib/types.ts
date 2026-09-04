import type { z } from "zod";
import type {
  artifactSummarySchema,
  bonsaiEdgeSchema,
  bonsaiAnalysisSchema,
  bonsaiEvaluationStatusSchema,
  bonsaiExperimentCreateRequestSchema,
  bonsaiExperimentSchema,
  bonsaiExperimentStatusSchema,
  bonsaiExperimentStopReasonSchema,
  bonsaiExperimentTraceStepSchema,
  bonsaiGrowResponseSchema,
  bonsaiNodeMetricsSchema,
  bonsaiNodeSchema,
  bonsaiSearchPolicySchema,
  bonsaiSearchCandidateScoreSchema,
  bonsaiSearchScoreComponentsSchema,
  bonsaiSearchSuggestionSchema,
  bonsaiTreeCreateRequestSchema,
  bonsaiTreeMetricsSchema,
  bonsaiTreeSchema,
  branchRoleSchema,
  evaluationDecisionSchema,
  generatorStatusSchema,
  agentEvaluationSchema,
  agentRuleScoreSchema,
  flavorResponseSchema,
  nodeEvaluationsSchema,
  periodHintSchema,
  sessionArtifactsResponseSchema,
  sessionCreateRequestSchema,
  sessionCreateResponseSchema,
} from "./schemas";

export type PeriodHint = z.infer<typeof periodHintSchema>;

export type SessionCreateRequest = z.infer<typeof sessionCreateRequestSchema>;
export type SessionCreateResponse = z.infer<typeof sessionCreateResponseSchema>;

export type ArtifactSummary = z.infer<typeof artifactSummarySchema>;
export type SessionArtifactsResponse = z.infer<typeof sessionArtifactsResponseSchema>;

export type EvaluationDecision = z.infer<typeof evaluationDecisionSchema>;
export type BonsaiEvaluationStatus = z.infer<typeof bonsaiEvaluationStatusSchema>;
export type GeneratorStatus = z.infer<typeof generatorStatusSchema>;
export type BranchRole = z.infer<typeof branchRoleSchema>;
export type AgentRuleScore = z.infer<typeof agentRuleScoreSchema>;
export type AgentEvaluation = z.infer<typeof agentEvaluationSchema>;
export type NodeEvaluations = z.infer<typeof nodeEvaluationsSchema>;
export type BonsaiNode = z.infer<typeof bonsaiNodeSchema>;
export type BonsaiEdge = z.infer<typeof bonsaiEdgeSchema>;
export type BonsaiTree = z.infer<typeof bonsaiTreeSchema>;
export type BonsaiTreeCreateRequest = z.infer<typeof bonsaiTreeCreateRequestSchema>;
export type BonsaiGrowResponse = z.infer<typeof bonsaiGrowResponseSchema>;
export type BonsaiNodeMetrics = z.infer<typeof bonsaiNodeMetricsSchema>;
export type BonsaiTreeMetrics = z.infer<typeof bonsaiTreeMetricsSchema>;
export type BonsaiAnalysis = z.infer<typeof bonsaiAnalysisSchema>;
export type BonsaiSearchPolicy = z.infer<typeof bonsaiSearchPolicySchema>;
export type BonsaiSearchCandidateScore = z.infer<typeof bonsaiSearchCandidateScoreSchema>;
export type BonsaiSearchScoreComponents = z.infer<typeof bonsaiSearchScoreComponentsSchema>;
export type BonsaiSearchSuggestion = z.infer<typeof bonsaiSearchSuggestionSchema>;
export type BonsaiExperimentStatus = z.infer<typeof bonsaiExperimentStatusSchema>;
export type BonsaiExperimentStopReason = z.infer<typeof bonsaiExperimentStopReasonSchema>;
export type BonsaiExperimentCreateRequest = z.infer<typeof bonsaiExperimentCreateRequestSchema>;
export type BonsaiExperimentTraceStep = z.infer<typeof bonsaiExperimentTraceStepSchema>;
export type BonsaiExperiment = z.infer<typeof bonsaiExperimentSchema>;
export type FlavorResponse = z.infer<typeof flavorResponseSchema>;
