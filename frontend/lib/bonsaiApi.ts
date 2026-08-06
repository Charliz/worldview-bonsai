import {
  bonsaiAnalysisSchema,
  bonsaiExperimentCreateRequestSchema,
  bonsaiExperimentSchema,
  bonsaiGrowResponseSchema,
  bonsaiSearchSuggestionSchema,
  bonsaiTreeCreateRequestSchema,
  bonsaiTreeSchema,
  flavorResponseSchema,
} from "./schemas";
import type {
  BonsaiAnalysis,
  BonsaiExperiment,
  BonsaiExperimentCreateRequest,
  BonsaiGrowResponse,
  BonsaiSearchPolicy,
  BonsaiSearchSuggestion,
  BonsaiTree,
  BonsaiTreeCreateRequest,
  FlavorResponse,
} from "./types";
import { requestJson } from "./api";

type ApiClientOptions = {
  baseUrl?: string;
  adminKey?: string;
};

export async function createBonsaiTree(
  sessionId: string,
  payload: BonsaiTreeCreateRequest,
  options?: ApiClientOptions,
): Promise<BonsaiTree> {
  const body = bonsaiTreeCreateRequestSchema.parse(payload);
  return requestJson(`/sessions/${sessionId}/bonsai/trees`, bonsaiTreeSchema, {
    ...options,
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getBonsaiTree(
  sessionId: string,
  treeId: string,
  options?: ApiClientOptions,
): Promise<BonsaiTree> {
  return requestJson(`/sessions/${sessionId}/bonsai/trees/${treeId}`, bonsaiTreeSchema, {
    ...options,
    method: "GET",
  });
}

export async function growBonsaiNode(
  sessionId: string,
  treeId: string,
  nodeId: string,
  options?: ApiClientOptions,
): Promise<BonsaiGrowResponse> {
  return requestJson(`/sessions/${sessionId}/bonsai/trees/${treeId}/nodes/${nodeId}/grow`, bonsaiGrowResponseSchema, {
    ...options,
    method: "POST",
  });
}

export async function getBonsaiAnalysis(
  sessionId: string,
  treeId: string,
  options?: ApiClientOptions,
): Promise<BonsaiAnalysis> {
  return requestJson(`/sessions/${sessionId}/bonsai/trees/${treeId}/analysis`, bonsaiAnalysisSchema, {
    ...options,
    method: "GET",
  });
}

export async function getBonsaiSearchSuggestion(
  sessionId: string,
  treeId: string,
  policy: BonsaiSearchPolicy,
  options?: ApiClientOptions,
): Promise<BonsaiSearchSuggestion> {
  const query = new URLSearchParams({ policy });
  return requestJson(
    `/sessions/${sessionId}/bonsai/trees/${treeId}/analysis/suggestion?${query.toString()}`,
    bonsaiSearchSuggestionSchema,
    {
      ...options,
      method: "GET",
    },
  );
}

export async function createBonsaiExperiment(
  sessionId: string,
  payload: BonsaiExperimentCreateRequest,
  options?: ApiClientOptions,
): Promise<BonsaiExperiment> {
  const body = bonsaiExperimentCreateRequestSchema.parse(payload);
  return requestJson(`/sessions/${sessionId}/bonsai/experiments`, bonsaiExperimentSchema, {
    ...options,
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getBonsaiExperiment(
  sessionId: string,
  experimentId: string,
  options?: ApiClientOptions,
): Promise<BonsaiExperiment> {
  return requestJson(
    `/sessions/${sessionId}/bonsai/experiments/${experimentId}`,
    bonsaiExperimentSchema,
    {
      ...options,
      method: "GET",
    },
  );
}

export async function readNodeFlavor(
  sessionId: string,
  treeId: string,
  nodeId: string,
  options?: ApiClientOptions,
): Promise<FlavorResponse> {
  return requestJson(`/sessions/${sessionId}/bonsai/trees/${treeId}/nodes/${nodeId}/flavor`, flavorResponseSchema, {
    ...options,
    method: "POST",
  });
}
