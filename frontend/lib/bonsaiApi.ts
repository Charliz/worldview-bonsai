import {
  bonsaiGrowResponseSchema,
  bonsaiTreeCreateRequestSchema,
  bonsaiTreeSchema,
  flavorResponseSchema,
} from "./schemas";
import type {
  BonsaiGrowResponse,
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
