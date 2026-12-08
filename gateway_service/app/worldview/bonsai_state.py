from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from threading import RLock
from uuid import uuid4

from app.schemas.bonsai import (
    AgentEvaluation,
    AgentId,
    BonsaiEdge,
    BonsaiEvaluationStatus,
    BonsaiGrowthOperation,
    BonsaiNode,
    BonsaiTree,
    GeneratedChildNode,
    NodeEvaluations,
)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


@dataclass
class BonsaiStateStore:
    trees: dict[tuple[str, str], BonsaiTree] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock)

    def create_tree(self, *, session_id: str, seed_thesis: str) -> BonsaiTree:
        tree_id = _new_id("tree")
        root_node_id = _new_id("node")
        root = BonsaiNode(
            node_id=root_node_id,
            parent_id=None,
            thesis=seed_thesis.strip(),
            depth=0,
            children_ids=[],
            evaluations=NodeEvaluations(),
        )
        tree = BonsaiTree(
            tree_id=tree_id,
            session_id=session_id,
            root_node_id=root_node_id,
            nodes=[root],
            edges=[],
            evaluation_status=BonsaiEvaluationStatus.idle,
            evaluation_errors=[],
        )
        with self._lock:
            self.trees[(session_id, tree_id)] = tree
        return tree.model_copy(deep=True)

    def get_tree(self, *, session_id: str, tree_id: str) -> BonsaiTree | None:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            return tree.model_copy(deep=True) if tree is not None else None

    def get_node(
        self, *, session_id: str, tree_id: str, node_id: str
    ) -> BonsaiNode | None:
        tree = self.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            return None
        return next((node for node in tree.nodes if node.node_id == node_id), None)

    def add_children(
        self,
        *,
        session_id: str,
        tree_id: str,
        parent_id: str,
        child_nodes: list[GeneratedChildNode],
        evaluations: list[NodeEvaluations] | None = None,
        node_ids: list[str] | None = None,
    ) -> tuple[BonsaiTree | None, list[str]]:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                return None, []
            parent = self._find_node(tree, parent_id)
            if parent is None:
                return None, []
            if parent.children_ids:
                raise ValueError("Node has already been expanded")
            if evaluations is not None and len(evaluations) != len(child_nodes):
                raise ValueError("Expected evaluations for each child")
            if node_ids is not None and (
                len(node_ids) != len(child_nodes)
                or len(set(node_ids)) != len(node_ids)
                or any(n.node_id in node_ids for n in tree.nodes)
            ):
                raise ValueError("Expected unique new IDs for each child")

            created_ids: list[str] = []
            for index, generated in enumerate(child_nodes):
                node_id = node_ids[index] if node_ids is not None else _new_id("node")
                child = BonsaiNode(
                    node_id=node_id,
                    parent_id=parent_id,
                    thesis=generated.display_text,
                    debate_position=generated.debate_position,
                    new_contribution=generated.new_contribution,
                    bm25_keywords=generated.bm25_keywords,
                    depth=parent.depth + 1,
                    children_ids=[],
                    evaluations=(
                        evaluations[index].model_copy(deep=True)
                        if evaluations is not None
                        else NodeEvaluations()
                    ),
                )
                parent.children_ids.append(node_id)
                tree.nodes.append(child)
                tree.edges.append(BonsaiEdge(source=parent_id, target=node_id))
                created_ids.append(node_id)

            if created_ids:
                tree.evaluation_status = (
                    BonsaiEvaluationStatus.complete
                    if evaluations is not None
                    else BonsaiEvaluationStatus.evaluating
                )
                tree.evaluation_errors = []
            return tree.model_copy(deep=True), created_ids

    def set_growth_operation(
        self, *, session_id: str, tree_id: str, operation: BonsaiGrowthOperation
    ) -> None:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                raise ValueError("Tree not found")
            tree.growth_operation = operation.model_copy(deep=True)

    def record_candidate_pool(
        self, *, session_id: str, tree_id: str, record: dict
    ) -> None:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                raise ValueError("Tree not found")
            for index, existing in enumerate(tree.candidate_pool_runs):
                if existing["run_id"] == record["run_id"]:
                    tree.candidate_pool_runs[index] = deepcopy(record)
                    return
            tree.candidate_pool_runs.append(deepcopy(record))

    def set_evaluation(
        self,
        *,
        session_id: str,
        tree_id: str,
        node_id: str,
        agent_id: AgentId,
        evaluation: AgentEvaluation,
    ) -> bool:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                return False
            node = self._find_node(tree, node_id)
            if node is None:
                return False
            setattr(node.evaluations, agent_id, evaluation)
            return True

    def mark_evaluation_complete(self, *, session_id: str, tree_id: str) -> bool:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                return False
            if tree.evaluation_status != BonsaiEvaluationStatus.failed:
                tree.evaluation_status = BonsaiEvaluationStatus.complete
            return True

    def mark_evaluation_failed(
        self, *, session_id: str, tree_id: str, error: str
    ) -> bool:
        with self._lock:
            tree = self.trees.get((session_id, tree_id))
            if tree is None:
                return False
            tree.evaluation_status = BonsaiEvaluationStatus.failed
            tree.evaluation_errors.append(error)
            return True

    def clear(self) -> None:
        with self._lock:
            self.trees.clear()

    @staticmethod
    def _find_node(tree: BonsaiTree, node_id: str) -> BonsaiNode | None:
        return next((node for node in tree.nodes if node.node_id == node_id), None)


bonsai_state_store = BonsaiStateStore()
