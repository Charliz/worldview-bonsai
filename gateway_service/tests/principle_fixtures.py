from app.worldview.principle_scoring import CATALOGUE, SIZE


def empty_annotation(agent_id):
    return {"redundancies": [], "readings": {
        identifier: 0
        for identifier in CATALOGUE["rankings"][agent_id][:SIZE]
    }}


def principle_fields(agent_id, *, skipped=False):
    return {
        "principle_annotation": None if skipped else empty_annotation(agent_id),
        "worldview_alignment": None,
        "principle_coverage": None if skipped else 0,
    }
