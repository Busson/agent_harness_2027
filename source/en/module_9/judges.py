"""Evaluators for Module 9's lab.

Strands Evals LLM judges use Bedrock when no model is passed.
And, in an experiment saved as JSON, the model becomes just the text "model_id": when
reading the file back (Experiment.from_file or strands-evals run), this text is
treated as a Bedrock id. The subclasses below solve both issues: they always
use the book's model (STRANDS_MODEL) and save themselves with model_id "book".

In the CLI, register them with --custom-evaluator judges:OutputJudge (and the others).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from strands_evals.evaluators import Evaluator, OutputEvaluator, TrajectoryEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.models import build_model  # noqa: E402


def _book_model(model):
    # A ready-made Model is passed through; text or None becomes the book's model.
    return build_model() if model is None or isinstance(model, str) else model


class OutputJudge(OutputEvaluator):
    """OutputEvaluator with the book's model."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_book_model(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "book"}


class TrajectoryJudge(TrajectoryEvaluator):
    """TrajectoryEvaluator with the book's model."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_book_model(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "book"}


DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|\b(?:December|Dec\.?) \d{1,2}\b|\b\d{1,2} December\b", re.I)


class FreightRule(Evaluator[str, str]):
    """Deterministic: only mention a delivery estimate if freight was checked.

    Reads the trajectory returned by the task (the systems' audit record).
    The rule applies when the case has metadata["needs_shipping"] and also when the
    response cites a date, even if the question was not about delivery. The
    first version looked only at the metadata and let version B through when it said
    "delivery estimate 16/12" in a status question without checking freight."""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        cites_date = bool(DATA.search(case.actual_output or ""))
        if not ((case.metadata or {}).get("needs_shipping") or cites_date):
            return [EvaluationOutput(score=1.0, test_pass=True, reason="does not apply")]
        consulted = "consult_freight" in (case.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulted), test_pass=consulted,
                                 reason="checked freight" if consulted else "responded without checking freight")]
