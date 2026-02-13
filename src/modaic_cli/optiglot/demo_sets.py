"""Functions for creating few-shot demonstration sets."""

from __future__ import annotations

import random
from dataclasses import dataclass
from dataclasses import field
from logging import getLogger
from typing import TYPE_CHECKING
from typing import Any

from modaic_cli.optiglot.evaluator import Evaluator
from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.models.schema import RPCLM
from modaic_cli.optiglot.optimizers.bootstrap import BootstrapFewShot
from modaic_cli.optiglot.optimizers.vanilla import LabeledFewShot


if TYPE_CHECKING:
    from modaic_cli.optiglot.models.rollout import RPCRolloutResponse


logger = getLogger(__name__)

DemoList = list[dict[str, Any]]
DemoCandidateMap = dict[int, list[DemoList]]

_SPECIAL_SET_COUNT = 3
_LABELS_ONLY_INDEX = -(_SPECIAL_SET_COUNT - 1)


def create_minibatch(
    trainset: DemoList,
    batch_size: int = 50,
    rng: random.Random | None = None,
) -> DemoList:
    """Create a minibatch from the trainset.

    Returns:
        A randomly sampled subset of the trainset.

    """
    batch_size = min(batch_size, len(trainset))
    rng = rng or random
    sampled_indices = rng.sample(range(len(trainset)), batch_size)
    return [trainset[idx] for idx in sampled_indices]


def eval_candidate_program(
    batch_size: int,
    trainset: DemoList,
    candidate_program: RPCModule,
    evaluator: Evaluator,
    rng: random.Random | None = None,
) -> RPCRolloutResponse:
    """Evaluate a candidate program on the trainset.

    Returns:
        The rollout response from the evaluation.

    """
    if batch_size >= len(trainset):
        return evaluator.evaluate(
            candidate_program,
            devset=trainset,
        )
    return evaluator.evaluate(
        candidate_program,
        devset=create_minibatch(trainset, batch_size, rng),
    )


def _log_set_progress(
    set_idx: int,
    shuffled_count: int,
) -> None:
    current = set_idx + _SPECIAL_SET_COUNT + 1
    total = shuffled_count + _SPECIAL_SET_COUNT
    logger.info('Creating demo set %s/%s', current, total)


@dataclass(frozen=True)
class FewShotDemoSetBuilder:
    """Builds N different few-shot demo sets for each predictor."""

    student: RPCModule
    num_candidate_sets: int
    trainset: DemoList
    max_labeled_demos: int
    max_bootstrapped_demos: int
    evaluator: Evaluator
    metric_threshold: float | None = None
    teacher_lm: RPCLM | None = None
    max_rounds: int = 1
    labeled_sample: bool = True
    min_num_samples: int = 1
    teacher: RPCModule | None = None
    valset: DemoList | None = None
    include_non_bootstrapped: bool = True
    seed: int = 0
    rng: random.Random | None = field(default=None)

    def build(self) -> DemoCandidateMap:
        """Create demo candidate sets for all predictors.

        Returns:
            Dictionary mapping predictor index to list of demo lists.

        """
        demo_candidates = self._init_candidates()
        active_rng = self.rng or random.Random(self.seed)  # noqa: S311 - deterministic shuffle for ML, not crypto
        shuffled_count = self.num_candidate_sets - _SPECIAL_SET_COUNT

        for set_idx in range(-_SPECIAL_SET_COUNT, shuffled_count):
            _log_set_progress(set_idx, shuffled_count)
            program = self._compile_candidate(set_idx, active_rng)
            self._collect_demos(program, demo_candidates)

        return demo_candidates

    @property
    def _predictor_names(self) -> list[str]:
        return list(self.student.named_predictors.keys())

    def _init_candidates(self) -> DemoCandidateMap:
        return {idx: [] for idx, _ in enumerate(self._predictor_names)}

    def _collect_demos(
        self,
        program: RPCModule,
        demo_candidates: DemoCandidateMap,
    ) -> None:
        for pred_idx, pred_name in enumerate(self._predictor_names):
            predictor = program.named_predictors[pred_name]
            demo_candidates[pred_idx].append(predictor.demos)

    def _compile_candidate(
        self,
        set_idx: int,
        rng: random.Random,
    ) -> RPCModule:
        """Compile a single candidate program for the given set index.

        Returns:
            The compiled candidate program.

        """
        trainset_copy = list(self.trainset)

        if set_idx == -_SPECIAL_SET_COUNT and self.include_non_bootstrapped:
            return self.student.reset_copy()

        is_labels_only = (
            set_idx == _LABELS_ONLY_INDEX
            and self.max_labeled_demos > 0
            and self.include_non_bootstrapped
        )
        if is_labels_only:
            return self._compile_labels_only(trainset_copy)

        return self._bootstrap(trainset_copy, rng, shuffled=(set_idx != -1))

    def _compile_labels_only(self, trainset_copy: DemoList) -> RPCModule:
        teleprompter = LabeledFewShot(
            num_demos=self.max_labeled_demos,
            evaluator=self.evaluator,
        )
        return teleprompter.compile(
            self.student,
            trainset=trainset_copy,
            valset=self.valset,
            sample=self.labeled_sample,
        )

    def _bootstrap(
        self,
        trainset_copy: DemoList,
        rng: random.Random,
        *,
        shuffled: bool = False,
    ) -> RPCModule:
        boot_demos = self.max_bootstrapped_demos
        if shuffled:
            rng.shuffle(trainset_copy)
            boot_demos = rng.randint(
                self.min_num_samples,
                self.max_bootstrapped_demos,
            )

        teleprompter = BootstrapFewShot(
            metric_threshold=self.metric_threshold,
            max_bootstrapped_demos=boot_demos,
            max_labeled_demos=self.max_labeled_demos,
            max_rounds=self.max_rounds,
            teacher_lm=self.teacher_lm,
            evaluator=self.evaluator,
        )
        return teleprompter.compile(
            self.student,
            teacher=self.teacher,
            trainset=trainset_copy,
            valset=self.valset,
        )
