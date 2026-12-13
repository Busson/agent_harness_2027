"""Module 4, pattern 5: A2A, the server side.

Imagine that the deployment history belongs to another team, which maintains its own
agent. With the Agent-to-Agent protocol, this team publishes the agent as an HTTP service, with a card
(agent card) that states the name, description, and skills. Users do not see the prompt, the
model, or the tools: they only send messages and receive responses.

Run from the source/en folder, in a terminal, and leave it open:
    python -m module_4.a2a_server
The card is available at http://127.0.0.1:9000/.well-known/agent-card.json
"""

import logging

from strands import Agent
from strands.multiagent.a2a import A2AServer

from common.models import build_model
from module_4.incident import SPECIALISTS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_analyst(_context: str | None = None) -> Agent:
    """Creates a new analyst for each A2A conversation (context)."""
    prompt, tools = SPECIALISTS["change_analyst"]
    return Agent(
        name="change_analyst",
        description="Analyzes the store's recent deployments and configuration changes and identifies which ones match a symptom.",
        model=build_model(),
        system_prompt=prompt,
        tools=tools,
        callback_handler=None,
    )


if __name__ == "__main__":
    # agent_factory creates one agent per context: conversations from different customers do not get mixed.
    host_server = A2AServer(agent_factory=create_analyst, host="127.0.0.1", port=9000)
    host_server.serve()
