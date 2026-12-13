"""Module 3: a long-running background task with Background Tasks.

The delivery report takes 20 seconds. In the foreground, the agent loop stops and waits.
In the background, the call immediately returns a notice that the task has started, the model
continues with the other questions, and the result arrives on its own when ready: Strands delivers
it as if the model had called manage_background_task to retrieve it.

The seconds in brackets show when each step happened.

Run from the source/en folder:
    python -m module_3.background
"""

from strands import Agent

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.internal_base import search_orders, generate_delivery_report

QUESTION = (
    "Generate the delivery report for November 2026. "
    "In the meantime, tell me how many orders are in transit and their total value."
)

# always: these tools always run in the background.
# agentic: the model chooses, using an extra parameter that Strands adds to the tool.
# never: never. Here, only the report goes to the background, and the model does not choose anything.
BACKGROUND = {"always": [generate_delivery_report], "agentic": []}


def run(label: str, background_tasks) -> object:
    agent = Agent(
        model=build_model(),
        tools=[search_orders, generate_delivery_report],
        background_tasks=background_tasks,
        callback_handler=ShowSteps(show_time=True),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print()
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("foreground", None), run("background", BACKGROUND)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
