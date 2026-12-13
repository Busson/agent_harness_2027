"""Module 4, pattern 1: agents as tools.

A coordinator receives the task and decides which specialists to call, in what order, and how many
times. Each specialist is a complete Agent, with its own prompt and tools, wrapped
by as_tool(): to the coordinator, it is just another tool.

The path is not written anywhere: the coordinator's model chooses it.

Run from the source/en folder:
    python -m module_4.agents_as_tools
"""

from strands import Agent

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from common.steps import ShowSteps
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read

COORDINATOR = """You coordinate incident response for an online store.
Read the alert and the runbook, consult the specialists you need, and close with:
severity, root cause with evidence, and the first recommended action. Be brief."""


def create_specialist(name: str) -> Agent:
    prompt, tools = SPECIALISTS[name]
    return Agent(
        name=name,
        # The description is what the coordinator reads to decide when to call this specialist.
        description=prompt.split(".")[0] + ".",
        model=build_model(),
        system_prompt=prompt,
        tools=tools,
        callback_handler=None,
    )


def create_coordinator() -> Agent:
    specialists = [create_specialist(name).as_tool() for name in SPECIALISTS]
    return Agent(
        model=build_model(),
        system_prompt=COORDINATOR,
        tools=[read_alert, runbook_read, *specialists],
        callback_handler=ShowSteps(show_time=True),
    )


def resolve():
    """Runs the pattern and returns (response text, measurement)."""
    coordinator = create_coordinator()
    with Stopwatch() as elapsed_time:
        outcome = coordinator(TASK)
    return str(outcome), take_measurement("agents as tools", outcome, elapsed_time.seconds)


if __name__ == "__main__":
    text, measurement = resolve()
    print(f"\n\ncorrectness: {accuracy(text)}")
    print(measurement.line())
