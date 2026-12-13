"""Generates a suite of cases with Strands Evals' ExperimentGenerator.

The generator receives the context (data and tools) and returns cases with input,
expected output, and expected trajectory, plus a rubric for the judge. The result
is written to experiments/raw_generated.json. It does NOT go directly into CI:
review each case and save the revised version in experiments/support.json.

    python generate_cases.py            # 10 cases
    python generate_cases.py --cases 4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE / "subagents"))

from pydantic import create_model  # noqa: E402
from strands_evals.evaluators import OutputEvaluator  # noqa: E402
from strands_evals.generators import ExperimentGenerator  # noqa: E402

from common.metrics import Stopwatch  # noqa: E402
from common.models import build_model  # noqa: E402
from data import SHIPPING, ORDERS  # noqa: E402

CONTEXT = f"""Support agent for an online store, in English.
Tools:
- consult_order(order_id): status, items, payment (order system).
- consult_freight(order_id): current delivery timeframe, status, and shipping cost (carrier).
- reschedule_delivery(order_id, new_date): refuses delivered orders and carriers that do not allow rescheduling.
Rule: the delivery timeframe is valid only when provided by the carrier (consult_freight).
Orders: {json.dumps(ORDERS, ensure_ascii=False)}
Shipping: {json.dumps(SHIPPING, ensure_ascii=False)}"""

TASK = ("Answer customer questions about orders, delivery timeframes, delays, shipping, and rescheduling, "
          "using only the data from the tools.")


async def main(n: int) -> None:
    generator = ExperimentGenerator[str, str](
        str, str,
        include_expected_output=True,
        include_expected_trajectory=True,
        model=build_model(),
    )
    # In version 1.13.2, the generator ignores trajectory_type and declares the trajectory as
    # list[Any]. Strict structured output from OpenAI rejects this schema ("schema
    # must have a 'type' key"), and no cases are generated. Workaround: recreate the
    # internal case model with list[str].
    generator._Case = create_model("_Case", name=(str, ...), input=(str, ...),
                                 expected_output=(str, ...), expected_trajectory=(list[str], ...))
    with Stopwatch() as c:
        experiment = await generator.from_context_async(
            CONTEXT, TASK, num_cases=n, evaluator=OutputEvaluator)
    output_data = HERE / "experiments" / "raw_generated.json"
    output_data.parent.mkdir(exist_ok=True)
    experiment.to_file(str(output_data))
    print(f"{len(experiment.cases)} cases in {c.seconds:.1f} s -> {output_data.relative_to(HERE)}")
    for case in experiment.cases:
        print(f"\n[{case.name}] {case.input}\n  expected: {case.expected_output}\n"
              f"  trajectory: {case.expected_trajectory}")
    scoring_rubric = getattr(experiment.evaluators[0], "rubric", None)
    print(f"\nGenerated rubric:\n{scoring_rubric}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=int, default=10)
    asyncio.run(main(p.parse_args().cases))
