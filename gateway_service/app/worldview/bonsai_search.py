from __future__ import annotations

from dataclasses import dataclass

from app.schemas.bonsai import BonsaiNode, BonsaiTree
from app.schemas.bonsai_analysis import (
    BonsaiNodeMetrics,
    BonsaiSearchCandidateScore,
    BonsaiSearchPolicy,
    BonsaiSearchScoreComponents,
    BonsaiSearchSuggestion,
)
from app.worldview.bonsai_metrics import analyze_bonsai_tree


@dataclass(frozen=True)
class _SearchCandidate:
    node: BonsaiNode
    metrics: BonsaiNodeMetrics
    position: int


def suggest_next_node(
    tree: BonsaiTree,
    policy: BonsaiSearchPolicy,
    *,
    lineage_parent_id: str | None = None,
) -> BonsaiSearchSuggestion:
    """Select one unexpanded node kept by both characters; Greedy requires its active parent."""

    root = next(
        (node for node in tree.nodes if node.node_id == tree.root_node_id), None
    )
    if root is not None and not root.children_ids:
        return BonsaiSearchSuggestion(
            tree_id=tree.tree_id,
            policy=policy,
            node_id=root.node_id,
            frontier_size=1,
            ranked_candidates=[
                BonsaiSearchCandidateScore(node_id=root.node_id, depth=root.depth)
            ],
            reason="The root is the only branch available for initial growth.",
        )

    analysis = analyze_bonsai_tree(tree)
    metrics_by_id = {metrics.node_id: metrics for metrics in analysis.node_metrics}

    if policy == BonsaiSearchPolicy.greedy_tension:
        if lineage_parent_id is None:
            raise ValueError("Greedy Tension requires an active lineage parent")
        if not any(node.node_id == lineage_parent_id for node in tree.nodes):
            raise ValueError("Greedy Tension lineage parent not found")

        lineage_frontier = [
            _SearchCandidate(
                node=node, metrics=metrics_by_id[node.node_id], position=position
            )
            for position, node in enumerate(tree.nodes)
            if node.parent_id == lineage_parent_id
            and not node.children_ids
            and metrics_by_id[node.node_id].master_survivor
        ]
        if not lineage_frontier:
            return BonsaiSearchSuggestion(
                tree_id=tree.tree_id,
                policy=policy,
                node_id=None,
                frontier_size=0,
                reason="The active Greedy Tension lineage has no unexpanded child kept by both characters.",
            )

        ranked = _rank_by_tension(lineage_frontier)
        priority, selected = ranked[0]
        return _suggestion(
            tree=tree,
            policy=policy,
            selected=selected,
            frontier_size=len(lineage_frontier),
            priority_score=priority,
            ranked_candidates=[
                _candidate_score(candidate, candidate_priority)
                for candidate_priority, candidate in ranked
            ],
            reason=(
                "Selected the highest-priority child kept by both characters within the active "
                "Greedy Tension lineage."
            ),
        )

    frontier = [
        _SearchCandidate(
            node=node, metrics=metrics_by_id[node.node_id], position=position
        )
        for position, node in enumerate(tree.nodes)
        if node.node_id != tree.root_node_id
        and not node.children_ids
        and metrics_by_id[node.node_id].master_survivor
    ]

    if not frontier:
        return BonsaiSearchSuggestion(
            tree_id=tree.tree_id,
            policy=policy,
            node_id=None,
            frontier_size=0,
            reason="No unexpanded branches kept by both characters are available.",
        )

    if policy == BonsaiSearchPolicy.breadth_first:
        ranked = sorted(frontier, key=lambda item: (item.node.depth, item.position))
        selected = ranked[0]
        return _suggestion(
            tree=tree,
            policy=policy,
            selected=selected,
            frontier_size=len(frontier),
            priority_score=None,
            ranked_candidates=[
                _candidate_score(candidate, None) for candidate in ranked
            ],
            reason="Selected the shallowest unexpanded branch kept by both characters.",
        )

    if policy == BonsaiSearchPolicy.tension_first:
        ranked = _rank_by_tension(frontier, prefer_shallow_ties=True)
        priority, selected = ranked[0]
        return _suggestion(
            tree=tree,
            policy=policy,
            selected=selected,
            frontier_size=len(frontier),
            priority_score=priority,
            ranked_candidates=[
                _candidate_score(candidate, candidate_priority)
                for candidate_priority, candidate in ranked
            ],
            reason="Selected the branch with the highest weighted alignment gap, branch novelty, and corpus resonance priority.",
        )

    if policy == BonsaiSearchPolicy.consensus_first:
        scored = [
            (_consensus_priority(candidate.metrics), candidate)
            for candidate in frontier
        ]
        ranked = sorted(
            scored,
            key=lambda item: (
                item[0] is None,
                -(item[0] or 0),
                item[1].node.depth,
                item[1].position,
            ),
        )
        priority, selected = ranked[0]
        return _suggestion(
            tree=tree,
            policy=policy,
            selected=selected,
            frontier_size=len(frontier),
            priority_score=priority,
            ranked_candidates=[
                _candidate_score(candidate, candidate_priority)
                for candidate_priority, candidate in ranked
            ],
            reason="Selected the branch with the strongest shared alignment, novelty, and corpus resonance.",
        )

    raise ValueError(f"Unsupported Bonsai search policy: {policy}")


def _suggestion(
    *,
    tree: BonsaiTree,
    policy: BonsaiSearchPolicy,
    selected: _SearchCandidate,
    frontier_size: int,
    priority_score: float | None,
    ranked_candidates: list[BonsaiSearchCandidateScore],
    reason: str,
) -> BonsaiSearchSuggestion:
    return BonsaiSearchSuggestion(
        tree_id=tree.tree_id,
        policy=policy,
        node_id=selected.node.node_id,
        frontier_size=frontier_size,
        priority_score=priority_score,
        components=_score_components(selected.metrics),
        ranked_candidates=ranked_candidates,
        reason=(
            "Weighted alignment is unavailable for this frontier; selected by depth and tree order."
            if priority_score is None and policy != BonsaiSearchPolicy.breadth_first
            else reason
        ),
    )


def _candidate_score(
    candidate: _SearchCandidate,
    priority_score: float | None,
) -> BonsaiSearchCandidateScore:
    return BonsaiSearchCandidateScore(
        node_id=candidate.node.node_id,
        depth=candidate.node.depth,
        priority_score=priority_score,
        components=_score_components(candidate.metrics),
    )


def _score_components(metrics: BonsaiNodeMetrics) -> BonsaiSearchScoreComponents | None:
    if (
        metrics.cambridge_alignment is None
        or metrics.heidelberg_alignment is None
        or metrics.alignment_gap is None
        or metrics.corpus_resonance is None
    ):
        return None

    return BonsaiSearchScoreComponents(
        alignment_gap=metrics.alignment_gap,
        shared_alignment=_rounded(
            min(
                metrics.cambridge_alignment,
                metrics.heidelberg_alignment,
            )
        ),
        novelty=metrics.novelty,
        corpus_resonance=metrics.corpus_resonance,
    )


def _tension_priority(metrics: BonsaiNodeMetrics) -> float | None:
    components = _score_components(metrics)
    if components is None:
        return None
    return _rounded(
        0.60 * components.alignment_gap
        + 0.25 * components.novelty
        + 0.15 * components.corpus_resonance
    )


def _rank_by_tension(
    candidates: list[_SearchCandidate],
    *,
    prefer_shallow_ties: bool = False,
) -> list[tuple[float | None, _SearchCandidate]]:
    scored = [
        (_tension_priority(candidate.metrics), candidate) for candidate in candidates
    ]
    return sorted(
        scored,
        key=lambda item: (
            item[0] is None,
            -(item[0] or 0),
            item[1].node.depth if prefer_shallow_ties else 0,
            item[1].position,
        ),
    )


def _consensus_priority(metrics: BonsaiNodeMetrics) -> float | None:
    components = _score_components(metrics)
    if components is None:
        return None
    return _rounded(
        0.60 * components.shared_alignment
        + 0.25 * components.novelty
        + 0.15 * components.corpus_resonance
    )


def _rounded(value: float) -> float:
    return round(value, 6)
