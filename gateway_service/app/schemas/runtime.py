from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class LlmRuntimeMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    provider: str
    model_name: str
    temperature: float | None = None
    top_p: float | None = None
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    sampling_source: Literal["explicit", "provider_default"]
