from __future__ import annotations

import json
from typing import Any

import httpx
from app.core.config import (
    INFERENCE_ROUTING,
    INFERENCE_SERVICE_URL,
    WORLDVIEW_HTTP_TIMEOUT_SECONDS,
    WORLDVIEW_MODEL,
)
from app.schemas.runtime import LlmRuntimeMetadata
from fastapi import HTTPException
from pydantic import BaseModel


def get_inference_service_url(model: str) -> str:
    if INFERENCE_SERVICE_URL:
        return INFERENCE_SERVICE_URL
    service_name = INFERENCE_ROUTING.get(model)
    if not service_name:
        raise HTTPException(status_code=400, detail=f"Unsupported model: {model}")
    return f"http://{service_name}:8000"


async def get_llm_runtime_metadata() -> LlmRuntimeMetadata:
    inference_service_url = get_inference_service_url(WORLDVIEW_MODEL)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(WORLDVIEW_HTTP_TIMEOUT_SECONDS)
    ) as client:
        try:
            response = await client.get(f"{inference_service_url}/metadata")
        except httpx.ConnectError as exc:
            raise HTTPException(
                status_code=502, detail="Failed to connect to inference service"
            ) from exc
        except httpx.ReadTimeout as exc:
            raise HTTPException(
                status_code=504, detail="Inference service timeout"
            ) from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=502, detail="Inference service metadata unavailable"
        )
    try:
        return LlmRuntimeMetadata.model_validate(response.json())
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=502, detail="Inference service returned invalid metadata"
        ) from exc


def json_schema_response_format(
    model: type[BaseModel], *, name: str | None = None
) -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": name or model.__name__,
            "schema": model.model_json_schema(),
            "strict": True,
        },
    }


async def generate_text(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    *,
    response_format: dict[str, Any] | None = None,
    max_tokens: int | None = None,
    operation_name: str = "LLM",
    max_retries: int | None = None,
) -> str:
    inference_service_url = get_inference_service_url(model or WORLDVIEW_MODEL)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(WORLDVIEW_HTTP_TIMEOUT_SECONDS)
    ) as client:
        try:
            payload: dict[str, Any] = {
                "message": user_prompt,
                "chat_history": [
                    {"role": "system", "text": system_prompt},
                ],
            }
            if response_format is not None:
                payload["response_format"] = response_format
            if max_tokens is not None:
                payload["max_tokens"] = max_tokens
            if max_retries is not None:
                payload["max_retries"] = max_retries
            response = await client.post(
                f"{inference_service_url}/chat/",
                json=payload,
            )
        except httpx.ConnectError as exc:
            raise HTTPException(
                status_code=502, detail="Failed to connect to inference service"
            ) from exc
        except httpx.ReadTimeout as exc:
            raise HTTPException(
                status_code=504, detail="Inference service timeout"
            ) from exc

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Inference service error")

    response_payload = response.json()
    if response_payload.get("finish_reason") == "length":
        raise HTTPException(
            status_code=502,
            detail=f"{operation_name} response was truncated. Please try again.",
        )

    return str(response_payload.get("response", "")).strip()


def extract_json_object(text: str) -> dict | None:
    text = text.strip()
    if not text:
        return None

    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None
