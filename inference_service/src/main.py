import logging
import os
from typing import Any, Literal

import openai
from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field

# Initialize the FastAPI app
app = FastAPI()

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def read_bounded_float(
    name: str,
    *,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    raw_value = os.getenv(name, str(default))
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number") from exc
    if not minimum <= value <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}")
    return value


def read_optional_reasoning_effort() -> Literal["low", "medium", "high"] | None:
    raw_value = os.getenv("LLM_REASONING_EFFORT", "").strip().lower()
    if not raw_value:
        return None
    if raw_value == "low":
        return "low"
    if raw_value == "medium":
        return "medium"
    if raw_value == "high":
        return "high"
    raise RuntimeError("LLM_REASONING_EFFORT must be low, medium, high, or empty")


# Set API client
client_name = os.getenv("CLIENT_NAME")
if client_name == "nebius":
    client = OpenAI(
        base_url="https://api.tokenfactory.nebius.com/v1/",
        api_key=os.environ.get("NEBIUS_API_KEY"),
    )
elif client_name == "deepinfra":
    if not os.getenv("DEEPINFRA_API_KEY"):
        raise RuntimeError("CLIENT_NAME=deepinfra requires DEEPINFRA_API_KEY")
    client = OpenAI(
        base_url="https://api.deepinfra.com/v1/openai",
        api_key=os.environ["DEEPINFRA_API_KEY"],
    )
elif client_name == "openrouter":
    if not os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("CLIENT_NAME=openrouter requires OPENROUTER_API_KEY")
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    )
else:
    client = OpenAI(
        api_key=os.environ.get("OPENAI_API_KEY"),
    )

# Set model name
model_name = os.getenv("MODEL_NAME")
temperature = read_bounded_float(
    "LLM_TEMPERATURE",
    default=0.0,
    minimum=0.0,
    maximum=2.0,
)
top_p = read_bounded_float(
    "LLM_TOP_P",
    default=1.0,
    minimum=0.0,
    maximum=1.0,
)
reasoning_effort = read_optional_reasoning_effort()


class Message(BaseModel):
    text: str
    role: str


class ChatRequest(BaseModel):
    message: str
    chat_history: list[Message]
    response_format: dict[str, Any] | None = None
    max_tokens: int | None = None
    max_retries: int | None = Field(default=None, ge=0, le=2)


class ChatResponse(BaseModel):
    response: str
    finish_reason: str | None = None


class RuntimeMetadata(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    provider: str
    model_name: str
    temperature: float | None = None
    top_p: float | None = None
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    sampling_source: Literal["explicit", "provider_default"]


@app.get("/metadata")
async def runtime_metadata() -> RuntimeMetadata:
    return RuntimeMetadata(
        provider=(
            client_name
            if client_name in ("nebius", "deepinfra", "openrouter")
            else "openai"
        ),
        model_name=model_name or "unconfigured",
        temperature=temperature,
        top_p=top_p,
        reasoning_effort=reasoning_effort,
        sampling_source="explicit",
    )


@app.post("/chat/")
def chat_gpt(chat_request: ChatRequest) -> ChatResponse:
    # FastAPI runs sync handlers in its thread pool so the blocking SDK call
    # does not prevent other NPC requests from being processed concurrently.
    try:
        request_kwargs: dict[str, Any] = {
            "model": model_name,
            "temperature": temperature,
            "top_p": top_p,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                *[
                    {"role": msg.role, "content": msg.text}
                    for msg in chat_request.chat_history
                ],
                {"role": "user", "content": chat_request.message},
            ],
        }
        if chat_request.response_format is not None:
            request_kwargs["response_format"] = chat_request.response_format
        if chat_request.max_tokens is not None:
            request_kwargs["max_tokens"] = chat_request.max_tokens
        if reasoning_effort is not None:
            # The pinned OpenAI SDK predates this top-level argument. extra_body
            # forwards it to compatible providers without requiring an SDK upgrade.
            request_kwargs["extra_body"] = {
                "reasoning_effort": reasoning_effort,
            }

        if (
            client_name == "deepinfra"
            and os.getenv("DEEPINFRA_SERVICE_TIER") == "priority"
        ):
            request_kwargs.setdefault("extra_body", {})["service_tier"] = "priority"
        if client_name == "openrouter":
            request_kwargs.setdefault("extra_body", {})["provider"] = {
                "only": ["parasail"],
                "allow_fallbacks": False,
                "require_parameters": True,
            }

        request_client = (
            client
            if chat_request.max_retries is None
            else client.with_options(max_retries=chat_request.max_retries)
        )
        response = request_client.chat.completions.create(
            **request_kwargs,
        )
        choice = response.choices[0]
        return ChatResponse(
            response=choice.message.content,
            finish_reason=choice.finish_reason,
        )
    except openai.OpenAIError as e:
        # Log the error with traceback
        logger.error(f"OpenAI API error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"OpenAI API error: {str(e)}")
    except Exception as e:
        # Log unexpected errors
        logger.error(f"Unexpected error: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"An unexpected error occurred: {str(e)}"
        )
