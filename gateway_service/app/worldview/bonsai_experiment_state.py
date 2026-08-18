from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from uuid import uuid4

from app.schemas.bonsai_analysis import (
    BonsaiAnalysis,
    BonsaiSearchPolicy,
    BonsaiSearchSuggestion,
)
from app.schemas.bonsai_experiment import (
    BonsaiExperiment,
    BonsaiExperimentStatus,
    BonsaiExperimentStopReason,
    BonsaiExperimentTraceStep,
)


def _new_experiment_id() -> str:
    return f"experiment_{uuid4().hex}"


@dataclass
class BonsaiExperimentStateStore:
    experiments: dict[tuple[str, str], BonsaiExperiment] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock)

    def create(
        self,
        *,
        session_id: str,
        tree_id: str,
        seed_thesis: str,
        policy: BonsaiSearchPolicy,
        node_budget: int,
    ) -> BonsaiExperiment:
        experiment = BonsaiExperiment(
            experiment_id=_new_experiment_id(),
            session_id=session_id,
            tree_id=tree_id,
            seed_thesis=seed_thesis,
            policy=policy,
            node_budget=node_budget,
        )
        with self._lock:
            self.experiments[(session_id, experiment.experiment_id)] = experiment
        return experiment.model_copy(deep=True)

    def get(self, *, session_id: str, experiment_id: str) -> BonsaiExperiment | None:
        with self._lock:
            experiment = self.experiments.get((session_id, experiment_id))
            return experiment.model_copy(deep=True) if experiment is not None else None

    def set_phase(
        self,
        *,
        session_id: str,
        experiment_id: str,
        status: BonsaiExperimentStatus,
        selection: BonsaiSearchSuggestion,
        generated_node_count: int | None = None,
    ) -> bool:
        if status not in {
            BonsaiExperimentStatus.sprouting,
            BonsaiExperimentStatus.evaluating,
        }:
            raise ValueError("Experiment phase must be sprouting or evaluating")
        with self._lock:
            experiment = self.experiments.get((session_id, experiment_id))
            if experiment is None:
                return False
            experiment.status = status
            experiment.active_selection = selection
            if generated_node_count is not None:
                experiment.generated_node_count = generated_node_count
            return True

    def append_step(
        self,
        *,
        session_id: str,
        experiment_id: str,
        step: BonsaiExperimentTraceStep,
    ) -> bool:
        with self._lock:
            experiment = self.experiments.get((session_id, experiment_id))
            if experiment is None:
                return False
            experiment.trace.append(step)
            experiment.generated_node_count = step.tree_metrics.generated_node_count
            return True

    def complete(
        self,
        *,
        session_id: str,
        experiment_id: str,
        final_analysis: BonsaiAnalysis,
        stop_reason: BonsaiExperimentStopReason,
        next_choice: BonsaiSearchSuggestion | None = None,
    ) -> bool:
        with self._lock:
            experiment = self.experiments.get((session_id, experiment_id))
            if experiment is None:
                return False
            experiment.status = BonsaiExperimentStatus.complete
            experiment.generated_node_count = (
                final_analysis.tree_metrics.generated_node_count
            )
            experiment.active_selection = None
            experiment.next_choice = next_choice
            experiment.final_analysis = final_analysis
            experiment.stop_reason = stop_reason
            experiment.error = None
            return True

    def fail(
        self,
        *,
        session_id: str,
        experiment_id: str,
        error: str,
        final_analysis: BonsaiAnalysis | None = None,
    ) -> bool:
        with self._lock:
            experiment = self.experiments.get((session_id, experiment_id))
            if experiment is None:
                return False
            experiment.status = BonsaiExperimentStatus.failed
            experiment.active_selection = None
            experiment.final_analysis = final_analysis
            if final_analysis is not None:
                experiment.generated_node_count = (
                    final_analysis.tree_metrics.generated_node_count
                )
            experiment.error = error
            return True

    def clear(self) -> None:
        with self._lock:
            self.experiments.clear()


bonsai_experiment_state_store = BonsaiExperimentStateStore()
