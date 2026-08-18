from __future__ import annotations

import asyncio
import logging

from app.schemas.bonsai import BonsaiEvaluationStatus, BonsaiTree, GeneratorStatus
from app.schemas.bonsai_analysis import BonsaiSearchPolicy
from app.schemas.bonsai_experiment import (
    BonsaiExperiment,
    BonsaiExperimentCreateRequest,
    BonsaiExperimentStatus,
    BonsaiExperimentStopReason,
    BonsaiExperimentTraceStep,
)
from app.worldview.bonsai_engine import BonsaiEngine, bonsai_engine
from app.worldview.bonsai_experiment_state import (
    BonsaiExperimentStateStore,
    bonsai_experiment_state_store,
)
from app.worldview.bonsai_metrics import analyze_bonsai_tree
from app.worldview.bonsai_search import suggest_next_node
from app.worldview.bonsai_state import BonsaiStateStore, bonsai_state_store

logger = logging.getLogger(__name__)


class BonsaiExperimentRunner:
    def __init__(
        self,
        *,
        experiment_store: BonsaiExperimentStateStore | None = None,
        tree_store: BonsaiStateStore | None = None,
        engine: BonsaiEngine | None = None,
    ) -> None:
        self.experiment_store = experiment_store or bonsai_experiment_state_store
        self.tree_store = tree_store or bonsai_state_store
        self.engine = engine or bonsai_engine
        self._tasks: set[asyncio.Task[None]] = set()

    def create_experiment(
        self,
        *,
        session_id: str,
        request: BonsaiExperimentCreateRequest,
    ) -> BonsaiExperiment:
        tree = self.tree_store.create_tree(
            session_id=session_id,
            seed_thesis=request.seed_thesis,
        )
        return self.experiment_store.create(
            session_id=session_id,
            tree_id=tree.tree_id,
            seed_thesis=request.seed_thesis,
            policy=request.policy,
            node_budget=request.node_budget,
        )

    def start_experiment(
        self,
        *,
        session_id: str,
        request: BonsaiExperimentCreateRequest,
    ) -> BonsaiExperiment:
        experiment = self.create_experiment(session_id=session_id, request=request)
        task = asyncio.create_task(
            self.run_experiment(
                session_id=session_id,
                experiment_id=experiment.experiment_id,
            )
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return experiment

    def get_experiment(
        self,
        *,
        session_id: str,
        experiment_id: str,
    ) -> BonsaiExperiment | None:
        return self.experiment_store.get(
            session_id=session_id,
            experiment_id=experiment_id,
        )

    async def run_experiment(
        self,
        *,
        session_id: str,
        experiment_id: str,
    ) -> None:
        experiment = self._require_pending_experiment(
            session_id=session_id,
            experiment_id=experiment_id,
        )

        try:
            while experiment.generated_node_count < experiment.node_budget:
                tree = self._require_tree(experiment)
                lineage_parent_id = (
                    experiment.trace[-1].selection.node_id
                    if experiment.policy == BonsaiSearchPolicy.greedy_tension
                    and experiment.trace
                    else None
                )
                selection = suggest_next_node(
                    tree,
                    experiment.policy,
                    lineage_parent_id=lineage_parent_id,
                )
                if selection.node_id is None:
                    stop_reason = (
                        BonsaiExperimentStopReason.lineage_exhausted
                        if experiment.policy == BonsaiSearchPolicy.greedy_tension
                        else BonsaiExperimentStopReason.frontier_exhausted
                    )
                    self._complete(
                        experiment=experiment,
                        tree=tree,
                        stop_reason=stop_reason,
                    )
                    return

                self.experiment_store.set_phase(
                    session_id=session_id,
                    experiment_id=experiment_id,
                    status=BonsaiExperimentStatus.sprouting,
                    selection=selection,
                )
                grow_result = await self.engine.grow(
                    session_id=session_id,
                    tree_id=experiment.tree_id,
                    node_id=selection.node_id,
                    schedule_evaluation=False,
                )
                if grow_result.status == GeneratorStatus.anachronism_error:
                    raise ValueError(
                        grow_result.error_message
                        or "The seed thesis could not be translated into the historical setting."
                    )
                if len(grow_result.created_node_ids) != 3:
                    raise ValueError(
                        "Experiment growth must create exactly three child nodes"
                    )

                generated_node_count = experiment.generated_node_count + len(
                    grow_result.created_node_ids
                )
                if generated_node_count > experiment.node_budget:
                    raise ValueError("Experiment growth exceeded its node budget")

                self.experiment_store.set_phase(
                    session_id=session_id,
                    experiment_id=experiment_id,
                    status=BonsaiExperimentStatus.evaluating,
                    selection=selection,
                    generated_node_count=generated_node_count,
                )
                await self.engine.evaluate_nodes(
                    session_id=session_id,
                    tree_id=experiment.tree_id,
                    node_ids=grow_result.created_node_ids,
                )

                evaluated_tree = self._require_tree(experiment)
                if evaluated_tree.evaluation_status == BonsaiEvaluationStatus.failed:
                    detail = (
                        evaluated_tree.evaluation_errors[-1]
                        if evaluated_tree.evaluation_errors
                        else "Unknown error"
                    )
                    raise ValueError(f"Agent evaluation failed: {detail}")
                if evaluated_tree.evaluation_status != BonsaiEvaluationStatus.complete:
                    raise ValueError("Agent evaluation did not reach a complete state")

                analysis = analyze_bonsai_tree(evaluated_tree)
                nodes_by_id = {node.node_id: node for node in evaluated_tree.nodes}
                step = BonsaiExperimentTraceStep(
                    step_index=len(experiment.trace) + 1,
                    selection=selection,
                    created_node_ids=grow_result.created_node_ids,
                    created_nodes=[
                        nodes_by_id[node_id] for node_id in grow_result.created_node_ids
                    ],
                    tree_metrics=analysis.tree_metrics,
                )
                self.experiment_store.append_step(
                    session_id=session_id,
                    experiment_id=experiment_id,
                    step=step,
                )
                experiment = self._require_experiment(
                    session_id=session_id,
                    experiment_id=experiment_id,
                )

            self._complete(
                experiment=experiment,
                tree=self._require_tree(experiment),
                stop_reason=BonsaiExperimentStopReason.budget_exhausted,
            )
        # The background task reports failures through experiment state.
        except Exception as exc:
            logger.warning(
                "bonsai_experiment_failed experiment_id=%s error=%s",
                experiment_id,
                exc,
            )
            tree = self.tree_store.get_tree(
                session_id=session_id,
                tree_id=experiment.tree_id,
            )
            final_analysis = analyze_bonsai_tree(tree) if tree is not None else None
            self.experiment_store.fail(
                session_id=session_id,
                experiment_id=experiment_id,
                error=str(exc),
                final_analysis=final_analysis,
            )

    def _complete(
        self,
        *,
        experiment: BonsaiExperiment,
        tree: BonsaiTree,
        stop_reason: BonsaiExperimentStopReason,
    ) -> None:
        next_choice = None
        if stop_reason == BonsaiExperimentStopReason.budget_exhausted:
            lineage_parent_id = (
                experiment.trace[-1].selection.node_id
                if experiment.policy == BonsaiSearchPolicy.greedy_tension
                and experiment.trace
                else None
            )
            suggestion = suggest_next_node(
                tree,
                experiment.policy,
                lineage_parent_id=lineage_parent_id,
            )
            if suggestion.node_id is not None:
                next_choice = suggestion

        self.experiment_store.complete(
            session_id=experiment.session_id,
            experiment_id=experiment.experiment_id,
            final_analysis=analyze_bonsai_tree(tree),
            stop_reason=stop_reason,
            next_choice=next_choice,
        )

    def _require_pending_experiment(
        self,
        *,
        session_id: str,
        experiment_id: str,
    ) -> BonsaiExperiment:
        experiment = self._require_experiment(
            session_id=session_id,
            experiment_id=experiment_id,
        )
        if experiment.status != BonsaiExperimentStatus.pending:
            raise ValueError("Experiment has already started")
        return experiment

    def _require_experiment(
        self,
        *,
        session_id: str,
        experiment_id: str,
    ) -> BonsaiExperiment:
        experiment = self.experiment_store.get(
            session_id=session_id,
            experiment_id=experiment_id,
        )
        if experiment is None:
            raise ValueError("Experiment not found")
        return experiment

    def _require_tree(self, experiment: BonsaiExperiment) -> BonsaiTree:
        tree = self.tree_store.get_tree(
            session_id=experiment.session_id,
            tree_id=experiment.tree_id,
        )
        if tree is None:
            raise ValueError("Experiment tree not found")
        return tree


bonsai_experiment_runner = BonsaiExperimentRunner()
