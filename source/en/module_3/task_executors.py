"""Module 3: concurrent or sequential tool executors.

When the model requests several tools in the same response, the executor decides how to run them.
The Agent's default is ConcurrentToolExecutor, which runs them all at the same time. The
SequentialToolExecutor runs them one at a time, in the requested order: use it when one tool
depends on the previous one's effect, or when the system on the other side cannot handle parallelism.

Each quote below takes 2 seconds. The script asks the same question with both executors.

Run from the source/en folder:
    python -m module_3.task_executors
"""

import asyncio
from typing import Literal

from strands import Agent, tool
from strands.tools.executors import ConcurrentToolExecutor, SequentialToolExecutor

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps

PRICES = {"Fast": 42.9, "Economy": 27.5, "Express": 68.0}
QUESTION = "Quote shipping for a 3 kg box to Bahia with the three carriers and tell me which one is the cheapest."


@tool
async def quote_freight(carrier: Literal["Fast", "Economy", "Express"], uf_destination: str, weight_kg: float) -> dict:
    """Quotes shipping with a partner carrier. Each quote queries its system and takes time.

    Args:
        carrier: Carrier to query.
        uf_destination: Destination state abbreviation, such as "BA".
        weight_kg: Package weight in kilograms.
    """
    await asyncio.sleep(2)
    return {"carrier": carrier, "price": round(PRICES[carrier] + 3.1 * weight_kg, 2)}


def main() -> None:
    measures = []
    for label, executor in [("concurrent", ConcurrentToolExecutor()), ("sequential", SequentialToolExecutor())]:
        agent = Agent(
            model=build_model(), tools=[quote_freight], tool_executor=executor, callback_handler=ShowSteps()
        )
        print(f"\n=== {label}")
        with Stopwatch() as elapsed_time:
            outcome = agent(QUESTION)
        print()
        measures.append(take_measurement(label, outcome, elapsed_time.seconds))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
