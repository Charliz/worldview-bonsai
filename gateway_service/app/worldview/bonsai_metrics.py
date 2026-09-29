from __future__ import annotations

from collections import defaultdict
from math import sqrt

from app.schemas.bonsai import (
    AgentEvaluation,
    BonsaiNode,
    BonsaiTree,
    EvaluationDecision,
)
from app.schemas.bonsai_analysis import (
    BonsaiAnalysis,
    BonsaiNodeMetrics,
    BonsaiTreeMetrics,
)
from app.worldview.bonsai_retrieval import meaningful_terms


def analyze_bonsai_tree(tree: BonsaiTree) -> BonsaiAnalysis:
    """Calculate reproducible metrics from stored tree state only."""

    nodes_by_id = {node.node_id: node for node in tree.nodes}
    siblings_by_parent: dict[str, list[BonsaiNode]] = defaultdict(list)
    for node in tree.nodes:
        if node.parent_id is not None:
            siblings_by_parent[node.parent_id].append(node)

    node_metrics = [
        calculate_node_metrics(
            node=node,
            parent=nodes_by_id.get(node.parent_id) if node.parent_id else None,
            siblings=(
                siblings_by_parent.get(node.parent_id, []) if node.parent_id else []
            ),
        )
        for node in tree.nodes
    ]
    metrics_by_id = {metrics.node_id: metrics for metrics in node_metrics}

    generated_nodes = [node for node in tree.nodes if node.node_id != tree.root_node_id]
    settled_nodes = [
        node
        for node in generated_nodes
        if node.evaluations.cambridge is not None
        and node.evaluations.heidelberg is not None
    ]

    master_survivors = [
        node
        for node in settled_nodes
        if _is_kept(node.evaluations.cambridge)
        and _is_kept(node.evaluations.heidelberg)
    ]
    cambridge_only = [
        node
        for node in settled_nodes
        if _is_kept(node.evaluations.cambridge)
        and not _is_kept(node.evaluations.heidelberg)
    ]
    heidelberg_only = [
        node
        for node in settled_nodes
        if not _is_kept(node.evaluations.cambridge)
        and _is_kept(node.evaluations.heidelberg)
    ]
    rejected_by_both = [
        node
        for node in settled_nodes
        if not _is_kept(node.evaluations.cambridge)
        and not _is_kept(node.evaluations.heidelberg)
    ]

    all_evaluations = [
        evaluation
        for node in generated_nodes
        for evaluation in (node.evaluations.cambridge, node.evaluations.heidelberg)
        if evaluation is not None
    ]
    evaluator_calls_made = sum(
        evaluation.decision in {EvaluationDecision.keep, EvaluationDecision.prune}
        for evaluation in all_evaluations
    )
    evaluator_calls_skipped = sum(
        evaluation.decision == EvaluationDecision.skipped
        for evaluation in all_evaluations
    )
    cambridge_decisions = [
        decision
        for node in generated_nodes
        if (decision := _direct_decision(node.evaluations.cambridge)) is not None
    ]
    heidelberg_decisions = [
        decision
        for node in generated_nodes
        if (decision := _direct_decision(node.evaluations.heidelberg)) is not None
    ]
    paired_decisions = [
        (cambridge, heidelberg)
        for node in generated_nodes
        if (cambridge := _direct_decision(node.evaluations.cambridge)) is not None
        and (heidelberg := _direct_decision(node.evaluations.heidelberg)) is not None
    ]
    generator_calls_made = sum(bool(node.children_ids) for node in tree.nodes)
    # Selected nodes already contribute to the legacy counts above. Include pool
    # work that did not become visible nodes, including unsuccessful attempts.
    for run in tree.candidate_pool_runs:
        generator_calls_made += run["generator_calls"] - int(run["status"] == "committed")
        evaluator_calls_made += run["evaluator_calls"] - run["selected_evaluations"]
    total_llm_calls = generator_calls_made + evaluator_calls_made

    tensions = [
        metrics_by_id[node.node_id].worldview_tension
        for node in generated_nodes
        if metrics_by_id[node.node_id].worldview_tension is not None
    ]
    tension_sum = sum(tensions)
    average_tension = tension_sum / len(tensions) if tensions else 0.0
    maximum_tension = max(tensions, default=0.0)
    parent_divergences = [
        metrics_by_id[node.node_id].parent_divergence for node in generated_nodes
    ]

    return BonsaiAnalysis(
        tree_id=tree.tree_id,
        node_metrics=node_metrics,
        tree_metrics=BonsaiTreeMetrics(
            generated_node_count=len(generated_nodes),
            evaluated_node_count=len(settled_nodes),
            master_survivor_count=len(master_survivors),
            cambridge_only_survivor_count=len(cambridge_only),
            heidelberg_only_survivor_count=len(heidelberg_only),
            rejected_by_both_count=len(rejected_by_both),
            maximum_master_depth=max(
                (node.depth for node in master_survivors), default=0
            ),
            generator_calls_made=generator_calls_made,
            evaluator_calls_made=evaluator_calls_made,
            evaluator_calls_skipped=evaluator_calls_skipped,
            total_llm_calls=total_llm_calls,
            cambridge_prune_rate=_rate(
                sum(
                    decision == EvaluationDecision.prune
                    for decision in cambridge_decisions
                ),
                len(cambridge_decisions),
            ),
            heidelberg_prune_rate=_rate(
                sum(
                    decision == EvaluationDecision.prune
                    for decision in heidelberg_decisions
                ),
                len(heidelberg_decisions),
            ),
            agent_disagreement_rate=_rate(
                sum(
                    cambridge != heidelberg
                    for cambridge, heidelberg in paired_decisions
                ),
                len(paired_decisions),
            ),
            average_worldview_tension=_rounded(average_tension),
            maximum_worldview_tension=_rounded(maximum_tension),
            tension_per_llm_call=(
                _rounded(tension_sum / total_llm_calls) if total_llm_calls else 0.0
            ),
            average_parent_child_divergence=(
                _rounded(sum(parent_divergences) / len(parent_divergences))
                if parent_divergences
                else None
            ),
            minimum_parent_child_divergence=(
                min(parent_divergences) if parent_divergences else None
            ),
        ),
    )


def calculate_node_metrics(
    *,
    node: BonsaiNode,
    parent: BonsaiNode | None,
    siblings: list[BonsaiNode],
) -> BonsaiNodeMetrics:
    cambridge = node.evaluations.cambridge
    heidelberg = node.evaluations.heidelberg
    cambridge_alignment = _alignment(cambridge)
    heidelberg_alignment = _alignment(heidelberg)

    alignment_gap = None
    tension = None
    if cambridge_alignment is not None and heidelberg_alignment is not None:
        alignment_gap = _rounded(abs(cambridge_alignment - heidelberg_alignment))
        tension = _rounded(alignment_gap / 2)

    resonances = [
        evaluation.corpus_resonance
        for evaluation in (cambridge, heidelberg)
        if evaluation is not None and evaluation.corpus_resonance is not None
    ]
    corpus_resonance = (
        _rounded(sum(resonances) / len(resonances)) if resonances else None
    )

    parent_divergence = _parent_divergence(node=node, parent=parent)
    sibling_divergence = _sibling_divergence(node=node, siblings=siblings)

    return BonsaiNodeMetrics(
        node_id=node.node_id,
        cambridge_alignment=cambridge_alignment,
        heidelberg_alignment=heidelberg_alignment,
        alignment_gap=alignment_gap,
        worldview_tension=tension,
        parent_divergence=parent_divergence,
        sibling_divergence=sibling_divergence,
        novelty=_branch_novelty(
            parent_divergence=parent_divergence,
            sibling_divergence=sibling_divergence,
        ),
        corpus_resonance=corpus_resonance,
        master_survivor=_is_kept(cambridge) and _is_kept(heidelberg),
    )


def _alignment(evaluation: AgentEvaluation | None) -> float | None:
    if evaluation is None or evaluation.decision == EvaluationDecision.skipped:
        return None
    return evaluation.alignment_score


def _is_kept(evaluation: AgentEvaluation | None) -> bool:
    return evaluation is not None and evaluation.decision == EvaluationDecision.keep


def _direct_decision(evaluation: AgentEvaluation | None) -> EvaluationDecision | None:
    if evaluation is None or evaluation.decision == EvaluationDecision.skipped:
        return None
    return evaluation.decision


def _rate(numerator: int, denominator: int) -> float:
    return _rounded(numerator / denominator) if denominator else 0.0


def _parent_divergence(*, node: BonsaiNode, parent: BonsaiNode | None) -> float:
    if parent is None:
        return 1.0
    return _rounded(
        1.0
        - _jaccard_similarity(
            meaningful_terms(node.thesis), meaningful_terms(parent.thesis)
        )
    )


def _sibling_divergence(*, node: BonsaiNode, siblings: list[BonsaiNode]) -> float:
    other_siblings = [
        sibling for sibling in siblings if sibling.node_id != node.node_id
    ]
    if not other_siblings:
        return 1.0

    node_terms = meaningful_terms(node.thesis)
    maximum_similarity = max(
        _jaccard_similarity(node_terms, meaningful_terms(sibling.thesis))
        for sibling in other_siblings
    )
    return _rounded(1.0 - maximum_similarity)


def _branch_novelty(*, parent_divergence: float, sibling_divergence: float) -> float:
    return _rounded(sqrt(parent_divergence * sibling_divergence))


def _jaccard_similarity(left: set[str], right: set[str]) -> float:
    union = left | right
    if not union:
        return 1.0
    return len(left & right) / len(union)


def _rounded(value: float) -> float:
    return round(value, 6)
