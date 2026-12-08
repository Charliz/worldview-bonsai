from app.worldview.principle_scoring import CATALOGUE, SIZE, score_annotation


def empty_annotation(agent_id):
    return {
        "redundancies": [],
        "readings": {
            identifier: 0 for identifier in CATALOGUE["rankings"][agent_id][:SIZE]
        },
    }


def principle_fields(agent_id, *, skipped=False, ratings=None):
    annotation = empty_annotation(agent_id)
    if ratings:
        annotation["readings"].update(ratings)
    score = score_annotation(agent_id, annotation)
    return {
        "principle_annotation": None if skipped else annotation,
        "worldview_alignment": None if skipped else score["alignment_score"],
        "principle_coverage": None if skipped else score["coverage"],
    }
