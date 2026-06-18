from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class FlavorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cambridge: str
    heidelberg: str
    moderator: str
