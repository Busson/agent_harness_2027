"""Module 4, pattern 4: Swarm, overview only (module 5 is entirely about it).

In Swarm, there is no coordinator or edge. Each specialist receives a tool to pass
the work to another (handoff_to_agent), and the path emerges from the task: whoever has the turn decides
whom to pass it to, until someone responds without passing it onward. The limits (max_handoffs, timeouts)
are what prevent the work from bouncing from one to another indefinitely.

Run from the source/en folder:
    python -m module_4.swarm_view
"""

from strands import Agent
from strands.multiagent import Swarm

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read


def main() -> None:
    triage = Agent(
        name="triage",
        model=build_model(),
        system_prompt="You perform incident triage using the alert and runbook, and pass the investigation "
        "to the analysts. Whoever has the root cause with evidence closes the response: severity, cause, and first action.",
        tools=[read_alert, runbook_read],
        callback_handler=None,
    )
    analysts = [
        Agent(name=name, model=build_model(), system_prompt=prompt, tools=tools, callback_handler=None)
        for name, (prompt, tools) in SPECIALISTS.items()
    ]
    agent_swarm = Swarm([triage, *analysts], entry_point=triage, max_handoffs=8, execution_timeout=300)

    with Stopwatch() as elapsed_time:
        outcome = agent_swarm(TASK)
    print("path:", " → ".join(node.node_id for node in outcome.node_history))
    last = outcome.node_history[-1].node_id
    text = str(outcome.results[last].result)
    print(f"\n{text}\n\ncorrect: {accuracy(text)}")
    print(take_measurement("swarm", outcome, elapsed_time.seconds, calls=model_calls([triage, *analysts])).line())


if __name__ == "__main__":
    main()
