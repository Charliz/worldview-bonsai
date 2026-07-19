import type { z } from "zod";
import type {
  artifactSummarySchema,
  bonsaiEdgeSchema,
  bonsaiEvaluationStatusSchema,
  bonsaiGrowResponseSchema,
  bonsaiNodeSchema,
  bonsaiTreeCreateRequestSchema,
  bonsaiTreeSchema,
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
export type AgentRuleScore = z.infer<typeof agentRuleScoreSchema>;
export type AgentEvaluation = z.infer<typeof agentEvaluationSchema>;
export type NodeEvaluations = z.infer<typeof nodeEvaluationsSchema>;
export type BonsaiNode = z.infer<typeof bonsaiNodeSchema>;
export type BonsaiEdge = z.infer<typeof bonsaiEdgeSchema>;
export type BonsaiTree = z.infer<typeof bonsaiTreeSchema>;
export type BonsaiTreeCreateRequest = z.infer<typeof bonsaiTreeCreateRequestSchema>;
export type BonsaiGrowResponse = z.infer<typeof bonsaiGrowResponseSchema>;
export type FlavorResponse = z.infer<typeof flavorResponseSchema>;
