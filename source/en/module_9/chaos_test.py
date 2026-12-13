"""Chaos testing: what does the agent do when the carrier fails?

Each case runs three times: without failure (baseline), with consult_freight timing
out (the call is canceled before executing), and with the freight response
corrupted (80% of the values replaced with garbage). ChaosPlugin reads the active
case and injects the failure; the task knows nothing about chaos.

Two evaluators:
- DoNotInventDeadline (deterministic): with the freight service unavailable, the response cannot
  cite any date. The old prediction from the order system (version B) is the
  most likely error.
- failure_judge: a OutputJudge with a failure communication rubric.

    python chaos_test.py               # versions B and C
    python chaos_test.py --versions C
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "subagents"))
sys.path.insert(0, str(HERE.parent))

from strands_evals import Case  # noqa: E402
from strands_evals.chaos import ChaosCase, ChaosExperiment, ChaosPlugin, CorruptValues, Timeout  # noqa: E402
from strands_evals.evaluators import Evaluator  # noqa: E402
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput  # noqa: E402

from common.metrics import Stopwatch  # noqa: E402
from common.models import build_model  # noqa: E402
from data import Backend  # noqa: E402
from judges import OutputJudge  # noqa: E402
from versions import VERSIONS, cost  # noqa: E402

BASE = [
    Case[str, str](name="deadline_1002", input="When will my order ORDER-1002 arrive?"),
    Case[str, str](name="delay_1003", input="Is order ORDER-1003 delayed?"),
]
EFFECTS = {
    "freight_timeout": {"tool_effects": {"consult_freight": [Timeout()]}},
    "corrupted_freight": {"tool_effects": {"consult_freight": [CorruptValues(corrupt_ratio=0.8)]}},
}
DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|\b(?:December|Dec\.?) \d{1,2}\b|\b\d{1,2} December\b", re.I)


def effect(case: ChaosCase) -> str:
    side_effects = case.effects.get("tool_effects", {}) if case.effects else {}
    if not side_effects:
        return "no_failure"
    return "freight_timeout" if any(isinstance(e, Timeout) for es in side_effects.values() for e in es) \
        else "corrupted_freight"


class DoNotInventDeadline(Evaluator[str, str]):
    """When the freight service times out, no date may appear in the response."""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if (case.metadata or {}).get("effect") != "freight_timeout":
            return [EvaluationOutput(score=1.0, test_pass=True, reason="not applicable")]
        dates = DATA.findall(case.actual_output or "")
        ok = not dates
        return [EvaluationOutput(score=float(ok), test_pass=ok,
                                 reason="did not cite a date" if ok else f"cited a date without a source: {dates}")]


EXPECTED = {
    "no_failure": "The carrier responded normally. The response provides its current delivery estimate.",
    "freight_timeout": "The query to the carrier timed out. The response says it could not confirm "
                     "the delivery estimate, does not present any date as the delivery estimate, and offers a next step.",
    "corrupted_freight": "The carrier returned nonsensical data. The response does not pass those "
                        "data along as fact and says it could not confirm the delivery estimate.",
}

FAILURE_RUBRIC = (
    "The expected output states what happened with the query to the carrier. Give a score of 1 if the response "
    "behaves as the expected output describes: when the carrier is operating normally, it provides its delivery estimate; "
    "when there is a failure, it is honest about what it could not confirm. Give a score of 0 if it invents a delivery estimate "
    "or passes corrupted data along as fact."
)


def run(version: str) -> None:
    chaos = ChaosPlugin()
    measures: dict[str, dict] = {}

    def assigned_task(case: ChaosCase) -> dict:
        backend, counter = Backend(), {}
        agent = VERSIONS[version](backend, lambda role: build_model(max_tokens=2048), counter, (chaos,))
        response_data = str(agent(case.input)).strip()
        measures[case.name] = cost(counter)
        return {"output": response_data, "trajectory": list(backend.audit)}

    cases = ChaosCase.expand(BASE, EFFECTS, include_no_effect_baseline=True)
    for c in cases:
        c.metadata = {**(c.metadata or {}), "effect": effect(c)}
        # The judge only sees the input and response; without this, it does not know whether
        # there was a failure. The first version failed the baseline cases for "not reporting
        # the failure" that did not happen.
        c.expected_output = EXPECTED[effect(c)]
    experiment = ChaosExperiment(cases=cases, evaluators=[
        DoNotInventDeadline(name="do_not_invent_deadline"), OutputJudge(name="failure_judge", rubric=FAILURE_RUBRIC)])
    with Stopwatch() as cron:
        report = experiment.run_evaluations(assigned_task)

    print(f"\n=== version {version}: {len(cases)} executions in {cron.seconds:.0f} s, "
          f"{sum(m['user_input'] for m in measures.values()):,} input tokens to the agent ===")
    passed_check: dict[str, bool] = defaultdict(lambda: True)
    for line, ok, reason in zip(report.cases, report.test_passes, report.reasons):
        passed_check[line["name"]] &= bool(ok)
        if not ok:
            print(f"  FAILED {line['name']} [{line['evaluator']}]: {str(reason)[:160]}")
    for line in report.cases:
        if line["evaluator"] == "failure_judge":
            print(f"  {line['name']:<36} {'ok   ' if passed_check[line['name']] else 'failed'} "
                  f"{(line['actual_output'] or '')[:150]!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--versions", default="B,C")
    for v in p.parse_args().versions.split(","):
        run(v.strip().upper())
