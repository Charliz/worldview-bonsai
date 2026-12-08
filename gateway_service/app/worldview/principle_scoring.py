"""Shared rank-discount scoring for runtime evaluation and offline trials."""

import json
import math
from pathlib import Path

CATALOGUE = json.loads(Path(__file__).with_name("npc_principles.json").read_text())
SIZE = CATALOGUE["recommended_size"]
READINGS = {"supports", "opposes", "not_addressed"}
RATING_POSITIONS = {1: "supports", 0: "not_addressed", -1: "opposes"}


def selected_principles(agent_id):
    ids = CATALOGUE["rankings"][agent_id][:SIZE]
    by_id = {item["id"]: item for item in CATALOGUE["principles"]}
    return [
        {key: by_id[identifier][key] for key in ("id", "name", "preference", "limit")}
        for identifier in ids
    ]


def rank_weights(ordered_ids):
    """Re-rank the retained items, then normalize over those items only."""
    if not ordered_ids or any(
        not isinstance(item, str) or not item.strip() for item in ordered_ids
    ):
        raise ValueError("Provide a nonempty list of principle IDs.")
    if len(set(ordered_ids)) != len(ordered_ids):
        raise ValueError("Principle IDs must be unique.")
    discounts = [1 / math.log2(rank + 1) for rank in range(1, len(ordered_ids) + 1)]
    total = math.fsum(discounts)
    return dict(zip(ordered_ids, (value / total for value in discounts)))


def score_positions(weights, readings, redundancies=()):
    """Calculate weighted alignment, excluding explicitly redundant readings."""
    if (
        not weights
        or any(
            type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0
            for weight in weights.values()
        )
        or not math.isclose(math.fsum(weights.values()), 1, rel_tol=0, abs_tol=1e-12)
    ):
        raise ValueError("Principle weights must be positive, finite, and sum to one.")
    if not set(readings) <= set(weights):
        raise ValueError("Readings must refer to retained principles.")
    addressed = set()
    for identifier, reading in readings.items():
        if (
            not isinstance(reading, dict)
            or set(reading) != {"position"}
            or reading["position"] not in READINGS
        ):
            raise ValueError("Each reading needs a supported position value.")
        if reading["position"] == "not_addressed":
            continue
        addressed.add(identifier)

    grouped_ids = set()
    excluded = []
    for group in redundancies:
        if (
            not isinstance(group, dict)
            or set(group) != {"principles", "reason"}
            or not isinstance(group["reason"], str)
            or not group["reason"].strip()
        ):
            raise ValueError("A redundancy group needs principles and an explanation.")
        identifiers = group["principles"]
        if (
            not isinstance(identifiers, list)
            or len(identifiers) < 2
            or any(not isinstance(identifier, str) for identifier in identifiers)
            or len(set(identifiers)) != len(identifiers)
            or not set(identifiers) <= addressed
        ):
            raise ValueError(
                "Redundancy groups need distinct, addressed principle IDs."
            )
        if grouped_ids.intersection(identifiers):
            raise ValueError("A principle cannot belong to multiple redundancy groups.")
        grouped_ids.update(identifiers)
        if len({readings[identifier]["position"] for identifier in identifiers}) != 1:
            raise ValueError("Redundant readings cannot have conflicting positions.")
        # Only explicitly redundant readings compete for one vote, regardless of quote sharing.
        winner = min(
            identifiers, key=lambda identifier: (-weights[identifier], identifier)
        )
        excluded.extend(
            identifier for identifier in identifiers if identifier != winner
        )
    counted = sorted(addressed - set(excluded))
    support = math.fsum(
        weights[identifier]
        for identifier in counted
        if readings[identifier]["position"] == "supports"
    )
    opposition = math.fsum(
        weights[identifier]
        for identifier in counted
        if readings[identifier]["position"] == "opposes"
    )
    coverage = min(1.0, support + opposition)
    conditional = support / (support + opposition) if coverage else None
    alignment = 0.5 + coverage * (conditional - 0.5) if coverage else None
    return {
        "supported_weight": support,
        "opposed_weight": opposition,
        "coverage": coverage,
        "conditional_alignment": conditional,
        "alignment_score": alignment,
        "counted_principles": sorted(counted),
        "excluded_overlaps": sorted(excluded),
        "not_addressed": sorted(
            identifier
            for identifier in weights
            if identifier not in readings
            or readings[identifier]["position"] == "not_addressed"
        ),
    }


def score_annotation(agent_id, annotation):
    """Require each shortlisted principle exactly once, then apply rank weights."""
    ids = CATALOGUE["rankings"][agent_id][:SIZE]
    ratings = annotation["readings"]
    if not isinstance(ratings, dict) or set(ratings) != set(ids):
        raise ValueError("Every selected principle must be evaluated exactly once.")
    if any(
        type(value) is not int or value not in RATING_POSITIONS
        for value in ratings.values()
    ):
        raise ValueError("Principle ratings must be integers: -1, 0, or 1.")
    readings = {
        identifier: {"position": RATING_POSITIONS[value]}
        for identifier, value in ratings.items()
    }
    return score_positions(rank_weights(ids), readings, annotation["redundancies"])
