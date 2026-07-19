import { z } from "zod";
import {
  sessionArtifactsResponseSchema,
  sessionCreateRequestSchema,
  sessionCreateResponseSchema,
} from "./schemas";
import type {
  SessionArtifactsResponse,
  SessionCreateRequest,
  SessionCreateResponse,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

type ApiClientOptions = {
  baseUrl?: string;
  adminKey?: string;
};

function readDefaultBaseUrl(): string {
  return process.env.NEXT_PUBLIC_GATEWAY_URL ?? "http://localhost:8001";
}

function readDefaultAdminKey(): string | undefined {
  return process.env.NEXT_PUBLIC_ADMIN_KEY;
}

export async function requestJson<TSchema extends z.ZodTypeAny>(
  path: string,
  schema: TSchema,
  options: RequestInit & ApiClientOptions = {},
): Promise<z.output<TSchema>> {
  const { baseUrl = readDefaultBaseUrl(), adminKey = readDefaultAdminKey(), headers, ...fetchOptions } = options;
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Content-Type", "application/json");
  if (adminKey) {
    requestHeaders.set("Authorization", adminKey);
  }

  const response = await fetch(`${baseUrl}${path}`, {
    ...fetchOptions,
    headers: requestHeaders,
  });

  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json") ? await response.json() : await response.text();

  if (!response.ok) {
    const detail = typeof payload === "object" && payload !== null && "detail" in payload ? payload.detail : payload;
    throw new ApiError(`Worldview API request failed with ${response.status}`, response.status, detail);
  }

  return schema.parse(payload);
}

export async function createSession(
  payload: SessionCreateRequest = {},
  options?: ApiClientOptions,
): Promise<SessionCreateResponse> {
  const body = sessionCreateRequestSchema.parse(payload);
  return requestJson("/sessions", sessionCreateResponseSchema, {
    ...options,
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listSessionArtifacts(
  sessionId: string,
  options?: ApiClientOptions,
): Promise<SessionArtifactsResponse> {
  return requestJson(`/sessions/${sessionId}/artifacts`, sessionArtifactsResponseSchema, {
    ...options,
    method: "GET",
  });
}
