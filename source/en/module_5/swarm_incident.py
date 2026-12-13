"""Module 5: the incident response Swarm, followed live.

The script uses stream_async to show each handoff (multiagent_handoff event) with the
message the agent left for the next one. When the communication specialist is about to publish
the note, the tool requests approval with an interrupt: the Swarm stops with status INTERRUPTED, you
respond in the terminal, and it continues from where it stopped.

At the end, it shows the status, the path (node_history), the shared context, the tokens and, if the
Swarm stopped because of a limit, which one.

Run from the source/en folder:
    python -m module_5.swarm_incident            # approve the note in the terminal
    python -m module_5.swarm_incident --approve  # approve automatically
    python -m module_5.swarm_incident --vague    # with vague agent descriptions
"""

import argparse
import asyncio
import json
import logging

from strands.multiagent.base import Status

from common.metrics import CallCounter, Stopwatch
from module_4.incident import accuracy
from module_5.team import VAGUE_DESCRIPTIONS, TASK, create_agents, create_swarm


class StopReason(logging.Handler):
    """The Swarm logs, at DEBUG level, why it stopped; this handler stores the message."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.reason: str | None = None

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "stopping execution" in message:
            self.reason = message.split("reason=<", 1)[-1].split(">", 1)[0]


def listen_reason() -> StopReason:
    handler = StopReason()
    logger = logging.getLogger("strands.multiagent.swarm")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False
    return handler


async def follow(agent_swarm, user_input, current_state: dict):
    """Runs (or resumes) the Swarm, prints the handoffs, and returns the result."""
    outcome = None
    async for event_record in agent_swarm.stream_async(user_input, invocation_state=current_state):
        kind = event_record.get("type")
        if kind == "multiagent_node_start":
            print(f"→ {event_record['node_id']} started")
        elif kind == "multiagent_handoff":
            message = event_record.get("message", "")
            print(f"  handed off: {event_record['from_node_ids'][0]} → {event_record['to_node_ids'][0]}: {message[:160]}")
        elif kind == "multiagent_result":
            outcome = event_record["result"]
    return outcome


def respond_interrupts(outcome, approve: bool) -> list[dict]:
    responses = []
    for interruption in outcome.interrupts:
        print(f"\n[approval requested: {interruption.name}]")
        print(json.dumps(interruption.reason, ensure_ascii=False, indent=2))
        response_data = "yes" if approve else input("Publish? (yes, or say what to change) ").strip()
        responses.append({"interruptResponse": {"interruptId": interruption.id, "response": response_data}})
    return responses


def run(label: str, agents, agent_swarm, approve: bool, current_state: dict | None = None):
    """Runs to completion, responding to interrupts. Returns (final text, measurement, result)."""
    current_state = current_state or {"automatic_approval": False}
    reason = listen_reason()
    counter = CallCounter(agents)  # each resumption returns a result containing only its portion
    user_input = TASK
    with Stopwatch() as elapsed_time:
        while True:
            outcome = asyncio.run(follow(agent_swarm, user_input, current_state))
            counter.calculate_total(outcome)
            if outcome.status != Status.INTERRUPTED:
                break
            user_input = respond_interrupts(outcome, approve)
    file_path = [node.node_id for node in outcome.node_history]
    last = file_path[-1] if file_path else None
    text = str(outcome.results[last].result) if last in outcome.results else ""
    print(f"\nstatus: {outcome.status.value}" + (f" | stopped because: {reason.reason}" if reason.reason else ""))
    print("path:", " → ".join(file_path))
    print("shared context:", json.dumps(agent_swarm.shared_context.context, ensure_ascii=False)[:600])
    return text, counter.measurement(label, elapsed_time.seconds), outcome


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--approve", action="store_true", help="approve the note without asking")
    arguments.add_argument("--vague", action="store_true", help="use vague descriptions for the agents")
    options = arguments.parse_args()

    agents = create_agents(descriptions=VAGUE_DESCRIPTIONS if options.vague else None)
    agent_swarm = create_swarm(agents)
    text, measurement, _ = run("swarm", agents, agent_swarm, options.approve)
    print(f"\n{text}\n\naccuracy: {accuracy(text)}")
    print(measurement.line())


if __name__ == "__main__":
    main()
