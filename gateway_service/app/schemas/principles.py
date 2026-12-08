"""Compact principle annotations shared by live evaluation and the offline trial."""

from typing import Annotated

from app.worldview.principle_scoring import CATALOGUE, SIZE
from pydantic import BaseModel, ConfigDict, Field, create_model


class StrictObject(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Rating = Annotated[int, Field(strict=True, ge=-1, le=1)]


def reading_model(agent_id):
    # Closed objects let structured decoding require all eight IDs without extra keys.
    return create_model(
        f"{agent_id.capitalize()}Readings",
        __base__=StrictObject,
        **{
            identifier: (Rating, ...)
            for identifier in CATALOGUE["rankings"][agent_id][:SIZE]
        },
    )


CambridgeReadings = reading_model("cambridge")
HeidelbergReadings = reading_model("heidelberg")


class Redundancy(StrictObject):
    principles: list[str] = Field(min_length=2, max_length=8)
    reason: str = Field(min_length=1, max_length=240)


class PrincipleAnnotation(StrictObject):
    readings: CambridgeReadings | HeidelbergReadings
    redundancies: list[Redundancy] = Field(max_length=4)
