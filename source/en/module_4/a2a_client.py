"""Module 4, pattern 5: A2A, the client side.

The coordinator from agents_as_tools.py, with one change: the change analyst is now
remote, from a2a_server.py. A2AAgent reads the remote agent's card and communicates with it
over the protocol; here, it becomes a tool for the coordinator.

Run from the source/en folder, with the server running in another terminal:
    python -m module_4.a2a_client
"""

import asyncio

from strands import Agent, tool
from strands.agent import A2AAgent

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from common.steps import ShowSteps
from module_4.agents_as_tools import COORDINATOR, create_specialist
from module_4.incident import TASK, accuracy, read_alert, runbook_read

remote = A2AAgent(endpoint="http://127.0.0.1:9000")


@tool
async def change_analyst(question: str) -> str:
    """Asks the change analyst, an agent from another team, a question over A2A. It knows about deployments and recent
    configuration changes and says which ones match the symptom.

    Args:
        question: What to investigate, including the symptom's start time.
    """
    outcome = await remote.invoke_async(question)
    return str(outcome)


def main() -> None:
    card = asyncio.run(remote.get_agent_card())  # the card says who the remote agent is and what it does
    print(f"Remote agent: {card.name}: {card.description}\n")
    coordinator = Agent(
        model=build_model(),
        system_prompt=COORDINATOR,
        tools=[
            read_alert,
            runbook_read,
            create_specialist("log_analyst").as_tool(),
            create_specialist("metrics_analyst").as_tool(),
            change_analyst,
        ],
        callback_handler=ShowSteps(show_time=True),
    )
    with Stopwatch() as elapsed_time:
        outcome = coordinator(TASK)
    print(f"\n\ncorrect: {accuracy(str(outcome))}")
    # The remote agent's tokens are not included in the count: it runs on the server, which belongs to another team.
    print(take_measurement("coordinator + A2A", outcome, elapsed_time.seconds).line())


if __name__ == "__main__":
    main()
